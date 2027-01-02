"""Masked refinement of a verified guided opening. No writes to the parent."""

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from vscs.application.production_execution.openai_opening import (
    ENDPOINT,
    MODELS,
    PROVIDER_ID,
    QUALITIES,
    WORKFLOW_ID,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    ShotOpeningCandidateError,
    ShotOpeningCandidateService,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningRequest,
    canonical_json,
    digest,
    verified_raster,
)

REFINEMENT = "openai.opening-refinement.v1"
Box = tuple[int, int, int, int]
_ERROR = ShotOpeningCandidateError


@dataclass(frozen=True)
class Refinement:
    source: Path
    checksum: str
    boxes: tuple[Box, ...]
    instruction: str


def verified_parent(request: ShotOpeningRequest, source: Path) -> bytes:
    directory = ShotOpeningCandidateService._attempt_directory(
        request, source.parent.parent.name, source.parent.name
    )
    manifest = directory / "attempt.json"
    if source != directory / "candidate.png" or manifest.is_symlink() or not manifest.is_file():
        raise _ERROR("Select a current guided opening candidate from this shot.")
    try:
        config = OpeningImageConfiguration(
            **json.loads(manifest.read_text(encoding="utf-8"))["provider"]
        )
        if config.provider_id != PROVIDER_ID or config.workflow_id != WORKFLOW_ID:
            raise _ERROR("Select the original AP3-AUTO-15 guided candidate.")
        parent = ShotOpeningCandidateService.inspect_current_request(
            request, config, directory.name
        )
        raw = parent.image_path.read_bytes()
        if (
            parent.image_path != source
            or digest(raw) != parent.sha256
            or verified_raster(raw) != ("PNG", 1280, 720)
        ):
            raise _ERROR("Invalid refinement source.")
        return raw
    except (KeyError, OSError, TypeError, ValueError) as exc:
        raise _ERROR(
            "Guided opening is stale or unavailable. Select the original current candidate."
        ) from exc


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def make_mask(boxes: tuple[Box, ...]) -> bytes:
    if not boxes:
        raise _ERROR("Select at least one correction area.")
    mask = Image.new("RGBA", (1280, 720), (0, 0, 0, 255))
    draw = ImageDraw.Draw(mask)
    for box in boxes:
        x, y, right, bottom = box
        if not all(type(n) is int for n in box) or not (
            0 <= x < right <= 1280 and 0 <= y < bottom <= 720
        ):
            raise _ERROR("Invalid correction area.")
        draw.rectangle((x, y, right - 1, bottom - 1), fill=(0, 0, 0, 0))
    if mask.getchannel("A").getbbox() is None:
        raise _ERROR("Leave the rest of the composition protected.")
    return _png(mask)


def build_refinement(
    request: ShotOpeningRequest, edit: Refinement, model: str, quality: str
) -> OpeningImageConfiguration:
    if model not in MODELS or quality not in QUALITIES:
        raise _ERROR("Select a supported model and quality.")
    raw = verified_parent(request, edit.source)
    if digest(raw) != edit.checksum or not edit.instruction.strip():
        raise _ERROR("Verify the source and enter a specific correction.")
    mask = make_mask(edit.boxes)
    refs = [
        {"asset_id": r.asset_id, "reference_id": r.reference_id, "sha256": r.sha256}
        for r in request.references
    ]
    identities = "\n".join(f"Image {i}: {r.asset_id}" for i, r in enumerate(request.references, 2))
    prompt = (
        "Edit Image 1 in place at 1280x720. Only repair the transparent mask areas. "
        "Keep all surrounding pixels, perspective, positions, scale, lighting, silhouette, "
        "heading and geography fixed. Match adjacent seams and panel details. "
        "Use these approved identity images only as evidence for the correction:\n"
        f"{identities}\nRequested local repair: {edit.instruction.strip()}\n"
        "Keep existing approved markings legible in the correct orientation. Never invent lettering. "
        "Do not mirror, reframe, add assets or expose hidden components. "
        "Do not infer engine count from visible exhausts. Return one complete frame without annotations."
    )
    if len(prompt) > 32000:
        raise _ERROR("Shorten the correction.")
    settings = canonical_json(
        {
            "request": request.fingerprint,
            "endpoint": ENDPOINT + "/images/edits",
            "parent_fingerprint": edit.source.parent.parent.name,
            "parent_attempt": edit.source.parent.name,
            "parent_sha256": edit.checksum,
            "boxes": edit.boxes,
            "mask_sha256": digest(mask),
            "instruction": edit.instruction.strip(),
            "inputs": refs,
            "prompt": prompt,
            "quality": quality,
            "size": "1280x720",
            "output_format": "png",
            "n": 1,
        }
    )
    return OpeningImageConfiguration(
        PROVIDER_ID, model, REFINEMENT, digest(REFINEMENT.encode()), settings, 1280, 720, 15
    )


def refinement_inputs(
    request: ShotOpeningRequest, config: OpeningImageConfiguration
) -> tuple[bytes, bytes]:
    try:
        data = json.loads(config.settings_json)
        directory = ShotOpeningCandidateService._attempt_directory(
            request, data["parent_fingerprint"], data["parent_attempt"]
        )
        edit = Refinement(
            directory / "candidate.png",
            data["parent_sha256"],
            tuple(tuple(b) for b in data["boxes"]),
            data["instruction"],
        )
        if config != build_refinement(request, edit, config.model, data["quality"]):
            raise ValueError("Changed settings")
        raw = edit.source.read_bytes()
        mask = make_mask(edit.boxes)
        if digest(raw) != edit.checksum or digest(mask) != data["mask_sha256"]:
            raise ValueError("Changed inputs")
        return raw, mask
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        raise _ERROR("Refinement inputs changed or are invalid. Review again.") from exc


def protect_frame(parent: bytes, mask: bytes, result: bytes, *, inspect: bool = False) -> bytes:
    if verified_raster(result) != ("PNG", 1280, 720):
        raise _ERROR("Refinement requires an exact 1280 x 720 PNG.")
    with (
        Image.open(io.BytesIO(parent)) as base,
        Image.open(io.BytesIO(mask)) as stencil,
        Image.open(io.BytesIO(result)) as output,
    ):
        original = base.convert("RGBA")
        edited = output.convert("RGBA")
        merged = Image.composite(original, edited, stencil.getchannel("A"))
        if inspect and merged.tobytes() != edited.tobytes():
            raise _ERROR("Protected opening pixels changed.")
        if merged.tobytes() == original.tobytes():
            raise _ERROR("No visible region was modified. Check usage before retrying.")
        return _png(merged)
