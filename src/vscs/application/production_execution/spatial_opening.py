"""AP3-AUTO-13: deterministic placement of reviewed orbital silhouettes.

Coordinates denote visible centres, ship width and planet diameter as fractions
of the canvas. A heading is a human observation of the source, never a transform.
"""

from __future__ import annotations

import io
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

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

PROVIDER_ID = "local-orbital-composition"
WORKFLOW_ID = "orbital-composition.v1"
_POLICY = "v1: reviewed heading; alpha or dark silhouette; no overlap; isotropic LANCZOS; fixed sparse stars"
_ERROR = ShotOpeningCandidateError


@dataclass(frozen=True, slots=True)
class Placement:
    asset_id: str
    reference_id: str
    x: float
    y: float
    size: float
    heading: str = ""


def layout_context(request: ShotOpeningRequest) -> tuple[dict[str, str], str]:
    intent = json.loads(request.authority_json)["intent"]
    kinds = {a["asset_id"]: a["category"] for a in intent["opening_assets"]}
    if (
        intent["environment"].get("environment_context") not in ("orbital_space", "deep_space")
        or set(kinds.values()) != {"ship", "planet"}
        or list(kinds.values()).count("planet") != 1
        or set(kinds) != set(request.opening_asset_ids)
        or set(kinds).intersection(request.later_asset_ids)
        or not set(request.required_asset_ids) <= set(kinds)
        or min(request.width, request.height) < 64
        or request.width * request.height > 16_777_216
        or not (2 <= len(kinds) <= 5)
    ):
        raise _ERROR(
            "Select an orbital opening with one planet and one to four distinct governed ships."
        )
    direction = intent["camera"].get("screen_direction")
    heading = {"left_to_right": "right", "right_to_left": "left"}.get(direction, "")
    return kinds, heading


def _subject(ref: OpeningReferenceInput, root: Path, planet: bool) -> Image.Image:
    with Image.open(io.BytesIO(ref.read_verified(root))) as source:
        if source.getexif().get(274, 1) != 1:
            raise _ERROR("Resolve source orientation before composition.")
        image = source.convert("RGBA")
    alpha = image.getchannel("A")
    if alpha.tobytes().count(255) == image.width * image.height:
        # A conservative matte proposal for an isolated object on near-black space.
        # Close small gaps before flood-filling the surrounding dark background.
        mask = image.convert("L")
        mask.thumbnail((640, 640), Image.Resampling.BOX)
        mask = mask.filter(ImageFilter.MedianFilter(5)).point(lambda v: 255 if v > 14 else 0)
        if mask.getpixel((0, 0)) != 0:
            raise _ERROR("Use an isolated transparent or dark-space reference.")
        mask = mask.filter(ImageFilter.MaxFilter(5))
        ImageDraw.floodfill(mask, (0, 0), 128)
        alpha = mask.point(lambda v: 0 if v == 128 else 255).resize(
            image.size, Image.Resampling.BILINEAR
        )
        image.putalpha(alpha)
    box = alpha.getbbox()
    if not box or min(box[0], box[1], image.width - box[2], image.height - box[3]) < 1:
        raise _ERROR(
            f"{ref.asset_id}: cannot verify complete isolated bounds. Supply a reviewed full view with clear margins."
        )
    subject = image.crop(box)
    if min(subject.size) < 12:
        raise _ERROR("Isolated subject is too small to verify.")
    if planet:
        # Reject cut discs, rectangular mattes and detached bright background objects.
        mask64 = subject.getchannel("A").resize((64, 64), Image.Resampling.BOX)
        if not 0.94 <= subject.width / subject.height <= 1.06 or any(
            (math.hypot(x - 31.5, y - 31.5) < 28 and not mask64.getpixel((x, y)))
            or (math.hypot(x - 31.5, y - 31.5) > 34 and mask64.getpixel((x, y)))
            for x in range(64)
            for y in range(64)
        ):
            raise _ERROR(
                f"{ref.asset_id}: full planetary disc unavailable. Review a complete canonical view."
            )
    return subject


def _source(request: ShotOpeningRequest, layer: Placement) -> OpeningReferenceInput:
    refs = [
        ref
        for ref in request.references
        if ref.asset_id == layer.asset_id and ref.reference_id == layer.reference_id
    ]
    evidence = [
        e
        for e in json.loads(request.authority_json)["intent"]["reference_evidence"]
        if e["asset_id"] == layer.asset_id and e["reference_id"] == layer.reference_id
    ]
    if (
        len(refs) != 1
        or len(evidence) != 1
        or evidence[0]["reference_class"] not in {"canonical_master", "provider_ready_derivative"}
        or not all(
            evidence[0]["coverage"].get(key) is True
            for key in (
                "required_features_visible",
                "identity_visible",
                "full_required_asset_visible",
            )
        )
    ):
        raise _ERROR(
            f"{layer.asset_id}: select a current, identity-visible, complete reviewed reference."
        )
    return refs[0]


def _sky(width: int, height: int) -> Image.Image:
    sky = Image.new("RGBA", (width, height), (2, 4, 9, 255))
    for i in range(width * height // 2400):
        point = bytes.fromhex(digest(f"orbital-v1:{i}".encode()))
        level = 60 + point[8] % 150
        sky.putpixel(
            (int.from_bytes(point[:4]) % width, int.from_bytes(point[4:8]) % height),
            (level, level, level + 12, 255),
        )
    return sky


def render_layout(request: ShotOpeningRequest, layers: tuple[Placement, ...]) -> bytes:
    """Non-persistent preview. It may show an unsuitable source heading."""
    kinds, _ = layout_context(request)
    width, height = request.width, request.height
    if tuple(layer.asset_id for layer in layers) != request.opening_asset_ids:
        raise _ERROR("Place every opening asset exactly once in governed order.")
    sky = _sky(width, height)
    boxes: list[tuple[int, int, int, int]] = []
    for layer in layers:
        if not all(type(v) in (int, float) and 0 < v < 1 for v in (layer.x, layer.y, layer.size)):
            raise _ERROR("Use finite fractional positions and sizes inside the canvas.")
        planet = kinds[layer.asset_id] == "planet"
        src = _subject(_source(request, layer), Path(request.project), planet)
        scale = layer.size * (height / src.height if planet else width / src.width)
        w, h = round(src.width * scale), round(src.height * scale)
        x, y = round(layer.x * width - w / 2), round(layer.y * height - h / 2)
        if min(w, h) < 8 or min(x, y, width - x - w, height - y - h) < 1:
            raise _ERROR(f"{layer.asset_id}: adjust size and centre to keep clear margins.")
        if any(x < r and x + w > left and y < b and y + h > t for left, t, r, b in boxes):
            raise _ERROR("Separate the visible asset bounds before review.")
        boxes.append((x, y, x + w, y + h))
        sky.alpha_composite(src.resize((w, h), Image.Resampling.LANCZOS), (x, y))
    output = io.BytesIO()
    sky.convert("RGB").save(output, format="PNG")
    return output.getvalue()


def check_heading(request: ShotOpeningRequest, layers: tuple[Placement, ...]) -> None:
    kinds, heading = layout_context(request)
    if tuple(layer.asset_id for layer in layers) != request.opening_asset_ids:
        raise _ERROR("Spatial layout does not match the governed opening.")
    planet = next(layer for layer in layers if kinds[layer.asset_id] == "planet")
    if planet.heading:
        raise _ERROR("A planet cannot have a bow heading.")
    for ship in layers:
        if ship == planet:
            continue
        if ship.heading not in ("left", "right"):
            raise _ERROR(f"{ship.asset_id}: inspect and record the actual bow in the source.")
        if len(layers) == 2:
            if not heading:
                raise _ERROR("Resolve the approach screen direction before saving.")
            if ship.heading != heading:
                raise _ERROR(f"Select an approved {heading}-facing view. Mirroring is prohibited.")
            if not ((ship.x < 0.5 < planet.x) if heading == "right" else (planet.x < 0.5 < ship.x)):
                raise _ERROR(
                    "Position the carrier and destination on opposite sides with the planet ahead."
                )


@dataclass(frozen=True, slots=True)
class SpatialOpeningProvider:
    layers: tuple[Placement, ...]
    reviewed_by: str
    preview_sha256: str

    def configuration_for(self, request: ShotOpeningRequest) -> OpeningImageConfiguration:
        check_heading(request, self.layers)
        if not self.reviewed_by.strip() or len(self.preview_sha256) != 64:
            raise _ERROR("Confirm the exact preview and enter the reviewer name.")
        settings = canonical_json(
            {
                "placements": [asdict(layer) for layer in self.layers],
                "sources": [_source(request, layer).sha256 for layer in self.layers],
                "reviewed_by": self.reviewed_by,
                "preview_sha256": self.preview_sha256,
                "background": "sparse-stars-v1",
                "request": request.fingerprint,
            }
        )
        return OpeningImageConfiguration(
            PROVIDER_ID,
            "deterministic-cpu-raster",
            WORKFLOW_ID,
            digest(_POLICY.encode()),
            settings,
            request.width,
            request.height,
            len(request.references),
        )

    def preview(self, request: ShotOpeningRequest) -> bytes:
        check_heading(request, self.layers)
        raw = render_layout(request, self.layers)
        if digest(raw) != self.preview_sha256:
            raise _ERROR("Composition changed. Inspect a fresh preview.")
        return raw

    def generate(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        inputs: tuple[OpeningImageInput, ...],
        attempt_id: str,
    ) -> OpeningImageOutput:
        if (
            configuration != self.configuration_for(request)
            or tuple(i.reference for i in inputs) != request.references
            or any(digest(i.content) != i.reference.sha256 for i in inputs)
        ):
            raise _ERROR("Spatial opening inputs or placement changed.")
        return OpeningImageOutput(self.preview(request), f"local-cpu:{attempt_id}")


def restore_layout(
    request: ShotOpeningRequest, configuration: OpeningImageConfiguration
) -> SpatialOpeningProvider:
    try:
        data = json.loads(configuration.settings_json)
        provider = SpatialOpeningProvider(
            tuple(Placement(**item) for item in data["placements"]),
            data["reviewed_by"],
            data["preview_sha256"],
        )
        if provider.configuration_for(request) != configuration:
            raise ValueError("Configuration changed")
        return provider
    except (KeyError, TypeError, ValueError, AttributeError, StopIteration) as exc:
        raise _ERROR("Invalid or stale spatial opening configuration") from exc
