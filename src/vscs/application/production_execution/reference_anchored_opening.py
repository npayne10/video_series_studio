"""AP2-OPEN-03: bounded CPU composition from reviewed canonical viewpoint evidence.

No semantic viewpoint inference, inpainting, image-model submission, mirroring,
subject reconstruction or canonical writes. The operator confirms the proposed
source/bounds against the current governed opening; final suitability is separate.
"""

from __future__ import annotations

import io
import json
import math
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import cast

from PIL import Image, ImageChops

from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    OpeningImageInput,
    OpeningImageOutput,
    ShotOpeningCandidateError,
)
from vscs.application.production_execution.shot_opening_preparation import (
    OpeningReferenceInput,
    ShotOpeningRequest,
    canonical_json,
    digest,
)

PROVIDER_ID = "local-reference-anchored-opening"
WORKFLOW_ID = "reference-anchored-opening.v1"
_POLICY = (
    "v1: single prop; approved full-coverage derivative; neutral smooth edge;"
    " row-edge-average background contrast >40; full source isotropic LANCZOS;"
    " subject-centered; nearest-edge extension; PNG; no crop or flip"
)
WORKFLOW_SHA256 = digest(_POLICY.encode())
Bounds = tuple[int, int, int, int]


def eligible_references(request: ShotOpeningRequest) -> tuple[OpeningReferenceInput, ...]:
    """Propose only current reviewed views, never infer handedness from a filename."""
    intent = json.loads(request.authority_json)["intent"]
    assets = intent["opening_assets"]
    if (
        len(request.opening_asset_ids) != 1
        or request.opening_asset_ids != request.required_asset_ids
        or len(assets) != 1
        or assets[0]["category"] != "prop"
    ):
        raise ShotOpeningCandidateError(
            "Reference-anchored v1 supports exactly one required frame-zero prop; "
            "use the separately governed composition route for other scenes"
        )
    eligible = {
        evidence["reference_id"]
        for evidence in intent["reference_evidence"]
        if evidence["reference_class"] == "provider_ready_derivative"
        and all(
            evidence["coverage"].get(key) is True
            for key in (
                "required_features_visible",
                "identity_visible",
                "full_required_asset_visible",
            )
        )
    }
    refs = tuple(ref for ref in request.references if ref.reference_id in eligible)
    if not refs:
        raise ShotOpeningCandidateError(
            "No current approved full-coverage supplementary viewpoint reference. "
            "Resolve governed asset/reference evidence first."
        )
    return refs


def governed_height_range(request: ShotOpeningRequest) -> tuple[float, float]:
    """Recognize explicit numeric image-height ranges; do not infer a pose or viewpoint."""
    camera = json.loads(request.authority_json)["intent"]["camera"]
    texts = [camera.get("composition", ""), *camera.get("camera_constraints", [])]
    ranges = [
        (float(lo), float(hi))
        for text in texts
        for lo, hi in re.findall(
            r"(\d+(?:\.\d+)?)\s*[-\u2013\u2014]\s*(\d+(?:\.\d+)?)\s*%\s*"
            r"(?:of (?:the )?image height|subject height)",
            str(text),
            flags=re.IGNORECASE,
        )
    ]
    lo = max([40.0, *(item[0] for item in ranges)])
    hi = min([85.0, *(item[1] for item in ranges)])
    if lo > hi:
        raise ShotOpeningCandidateError("Governed height range is conflicting or unsupported")
    return lo, hi


def _decode(raw: bytes) -> Image.Image:
    with Image.open(io.BytesIO(raw)) as source:
        if source.mode != "RGB":
            raise ShotOpeningCandidateError("Reference-anchored v1 requires an opaque RGB image")
        if source.getexif().get(274, 1) != 1:
            raise ShotOpeningCandidateError(
                "Source requires an orientation transform; not supported"
            )
        return source.copy()


def propose_bounds(image: Image.Image) -> Bounds:
    """Conservative contrast proposal, not a semantic segmentation or acceptance."""
    w, h = image.size
    if min(w, h) < 64:
        raise ShotOpeningCandidateError("Source is too small for the bounded composition route")
    edges = (
        image.crop((0, 0, w, 1)),
        image.crop((0, h - 1, w, h)),
        image.crop((0, 0, 1, h)),
        image.crop((w - 1, 0, w, h)),
    )
    for edge in edges:
        pixels = [
            cast(tuple[int, int, int], edge.getpixel((x, y)))
            for y in range(edge.height)
            for x in range(edge.width)
        ]
        if (
            any(max(pixel) - min(pixel) > 24 or min(pixel) < 80 for pixel in pixels)
            or any(
                max(abs(a - b) for a, b in zip(first, second, strict=True)) > 12
                for first, second in pairwise(pixels)
            )
            or any(max(channel) - min(channel) > 100 for channel in zip(*pixels, strict=True))
        ):
            raise ShotOpeningCandidateError(
                "Source borders are not suitable for neutral-background extension"
            )
    # Estimate a smooth neutral backdrop from the average of the original
    # left and right border on each row. This is deliberately only a high-contrast proposal.
    backdrop = Image.blend(
        edges[2].resize((w, h), Image.Resampling.NEAREST),
        edges[3].resize((w, h), Image.Resampling.NEAREST),
        0.5,
    )
    difference = ImageChops.difference(image, backdrop)
    r, g, b = difference.split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), b).point(
        lambda value: 255 if value > 40 else 0
    )
    bounds = mask.getbbox()
    margin = max(2, round(min(w, h) * 0.015))
    if (
        bounds is None
        or bounds[0] < margin
        or bounds[1] < margin
        or bounds[2] > w - margin
        or bounds[3] > h - margin
        or bounds[2] - bounds[0] < w * 0.1
        or bounds[3] - bounds[1] < h * 0.2
    ):
        raise ShotOpeningCandidateError(
            "No reliable isolated subject bounds. Resolve the reviewed source; "
            "no guess, crop or generative fallback is permitted."
        )
    return bounds


@dataclass(frozen=True, slots=True)
class AnchoredPlacement:
    bounds: Bounds
    height_percent: float
    source_size: tuple[int, int]
    offset: tuple[int, int]


def placement_for(
    source: Image.Image, bounds: Bounds, target: tuple[int, int], height_percent: float
) -> AnchoredPlacement:
    w, h = target
    if (
        not math.isfinite(height_percent)
        or not 40 <= height_percent <= 85
        or w <= 0
        or h <= 0
        or w * h > 16_777_216
    ):
        raise ShotOpeningCandidateError("Invalid or unsupported subject height/canvas")
    x0, y0, x1, y1 = bounds
    scale = h * height_percent / 100 / (y1 - y0)
    sw, sh = max(1, round(source.width * scale)), max(1, round(source.height * scale))
    left = round(w / 2 - (x0 + x1) / 2 * sw / source.width)
    top = round(h / 2 - (y0 + y1) / 2 * sh / source.height)
    if left < 0 or top < 0 or left + sw > w or top + sh > h:
        raise ShotOpeningCandidateError(
            "Full source cannot fit at the reviewed subject placement; "
            "cropping or resizing to a different composition is not permitted"
        )
    return AnchoredPlacement(bounds, height_percent, (sw, sh), (left, top))


def render(source: Image.Image, target: tuple[int, int], placement: AnchoredPlacement) -> bytes:
    """Resize the entire source once, then extend only the surrounding canvas."""
    w, h = target
    sw, sh = placement.source_size
    x, y = placement.offset
    scaled = source.resize((sw, sh), Image.Resampling.LANCZOS)
    strip = Image.new("RGB", (w, sh))
    strip.paste(scaled, (x, 0))
    if x:
        strip.paste(scaled.crop((0, 0, 1, sh)).resize((x, sh), Image.Resampling.NEAREST), (0, 0))
    if x + sw < w:
        strip.paste(
            scaled.crop((sw - 1, 0, sw, sh)).resize((w - x - sw, sh), Image.Resampling.NEAREST),
            (x + sw, 0),
        )
    canvas = Image.new("RGB", target)
    canvas.paste(strip, (0, y))
    if y:
        canvas.paste(strip.crop((0, 0, w, 1)).resize((w, y), Image.Resampling.NEAREST), (0, 0))
    if y + sh < h:
        canvas.paste(
            strip.crop((0, sh - 1, w, sh)).resize((w, h - y - sh), Image.Resampling.NEAREST),
            (0, y + sh),
        )
    output = io.BytesIO()
    canvas.save(output, format="PNG")
    return output.getvalue()


class ReferenceAnchoredOpeningProvider:
    """Exact request-bound local CPU rendering; all other references remain evidence."""

    def __init__(self, reference_id: str, height_percent: float, reviewed_by: str) -> None:
        self.reference_id = reference_id
        self.height_percent = height_percent
        self.reviewed_by = reviewed_by.strip()

    def _source(self, request: ShotOpeningRequest) -> tuple[OpeningReferenceInput, Image.Image]:
        matches = [
            ref for ref in eligible_references(request) if ref.reference_id == self.reference_id
        ]
        if len(matches) != 1 or not self.reviewed_by:
            raise ShotOpeningCandidateError(
                "Explicit named review of one eligible source is required"
            )
        ref = matches[0]
        return ref, _decode(ref.read_verified(Path(request.project)))

    def configuration_for(self, request: ShotOpeningRequest) -> OpeningImageConfiguration:
        ref, source = self._source(request)
        lo, hi = governed_height_range(request)
        if not lo <= self.height_percent <= hi:
            raise ShotOpeningCandidateError(
                "Subject placement conflicts with governed camera height range"
            )
        placement = placement_for(
            source, propose_bounds(source), (request.width, request.height), self.height_percent
        )
        return OpeningImageConfiguration(
            PROVIDER_ID,
            "deterministic-cpu-raster",
            WORKFLOW_ID,
            WORKFLOW_SHA256,
            canonical_json(
                {
                    "reference_id": ref.reference_id,
                    "source_sha256": ref.sha256,
                    "subject_bounds": placement.bounds,
                    "subject_height_percent": placement.height_percent,
                    "source_size": placement.source_size,
                    "offset": placement.offset,
                    "viewpoint_and_bounds_reviewed_by": self.reviewed_by,
                }
            ),
            request.width,
            request.height,
            len(request.references),
        )

    def preview(self, request: ShotOpeningRequest) -> bytes:
        _, source = self._source(request)
        placement = placement_for(
            source, propose_bounds(source), (request.width, request.height), self.height_percent
        )
        return render(source, (request.width, request.height), placement)

    def generate(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        inputs: tuple[OpeningImageInput, ...],
        attempt_id: str,
    ) -> OpeningImageOutput:
        if configuration != self.configuration_for(request):
            raise ShotOpeningCandidateError("Anchored source or placement changed")
        if tuple(item.reference for item in inputs) != request.references or any(
            digest(item.content) != item.reference.sha256 for item in inputs
        ):
            raise ShotOpeningCandidateError("Anchored input evidence changed")
        return OpeningImageOutput(self.preview(request), f"local-cpu:{attempt_id}")


def validate_configuration(
    request: ShotOpeningRequest, configuration: OpeningImageConfiguration
) -> ReferenceAnchoredOpeningProvider:
    """Reconstruct from current governed evidence, never trust manifest-only placement."""
    try:
        settings = json.loads(configuration.settings_json)
        provider = ReferenceAnchoredOpeningProvider(
            settings["reference_id"],
            settings["subject_height_percent"],
            settings["viewpoint_and_bounds_reviewed_by"],
        )
        if provider.configuration_for(request) != configuration:
            raise ValueError("Configuration differs from current governed source and placement")
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ShotOpeningCandidateError("Invalid or stale anchored opening configuration") from exc
    return provider
