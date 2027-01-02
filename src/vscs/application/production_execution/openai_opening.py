"""Reviewed orbital layout to a single consent-bound OpenAI Images edit."""

from __future__ import annotations

import io
import json
from dataclasses import asdict

from PIL import Image, ImageDraw

from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    ShotOpeningCandidateError,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningRequest,
    canonical_json,
    digest,
)
from vscs.application.production_execution.spatial_opening import (
    Placement,
    check_heading,
    layout_context,
)

PROVIDER_ID = "openai-opening"
WORKFLOW_ID = "openai.orbital-opening.v2"
MODELS = (
    "gpt-image-2.6-sunburst",
    "gpt-image-2.6-flare",
    "gpt-image-2.5-sunburst",
    "gpt-image-2.5-flare",
    "gpt-image-2",
    "gpt-image-2-2026-04-21",
)
QUALITIES = ("low", "medium", "high")
ENDPOINT = "https://api.openai.com/v1"
# Standard Images API rates. Review against https://developers.openai.com/api/docs/pricing
BILLING = (
    "Paid OpenAI API edit. Standard USD rates per million tokens: $5 text input, "
    "$8 image input, $30 image output. Example only: 3,000 text + 4,000 image input "
    "+ 2,000 output tokens cost $0.107. Actual usage varies with references, model "
    "and quality. This is not a spending cap. A failed local review can still incur a charge."
)


def _guide_png(layers: tuple[Placement, ...]) -> bytes:
    """Render validated placements only. Flat tones carry no identity or lighting."""
    canvas = Image.new("RGB", (1280, 720), "black")
    draw = ImageDraw.Draw(canvas)
    for layer in layers:
        span = round(layer.size * (1280 if layer.heading else 720))
        height = max(3, round(span * 0.16)) if layer.heading else span
        left = round(layer.x * 1280 - span / 2)
        top = round(layer.y * 720 - height / 2)
        right, bottom = left + span - 1, top + height - 1
        if span < 4 or min(left, top, 1279 - right, 719 - bottom) < 1:
            raise ShotOpeningCandidateError("Enlarge the guide shape or leave clear pixel margins.")
        if not layer.heading:
            draw.ellipse((left, top, right, bottom), fill="#a0a0a0")
            continue
        stern, bow = (left, right) if layer.heading == "right" else (right, left)
        shoulder = round(stern + (bow - stern) * 0.80)
        draw.polygon(
            [
                (stern, top),
                (shoulder, top),
                (bow, (top + bottom) // 2),
                (shoulder, bottom),
                (stern, bottom),
            ],
            fill="#e0e0e0",
        )
    stream = io.BytesIO()
    canvas.save(stream, format="PNG")
    return stream.getvalue()


def checked_layout_guide(config: OpeningImageConfiguration) -> bytes:
    settings = json.loads(config.settings_json)
    raw = _guide_png(tuple(Placement(**p) for p in settings["placements"]))
    if digest(raw) != settings["layout_guide"]["sha256"]:
        raise ShotOpeningCandidateError("Layout guide changed. Review the request again.")
    return raw


def build_opening_config(
    request: ShotOpeningRequest, layers: tuple[Placement, ...], model: str, quality: str
) -> OpeningImageConfiguration:
    if model not in MODELS or quality not in QUALITIES:
        raise ShotOpeningCandidateError("Choose a supported image model and explicit quality.")
    if (request.width, request.height) != (1280, 720):
        raise ShotOpeningCandidateError("This orbital workflow requires a 1280 x 720 canvas.")
    kinds, _ = layout_context(request)
    check_heading(request, layers)
    refs = request.references
    if (
        not 2 <= len(refs) <= 15
        or len({r.reference_id for r in refs}) != len(refs)
        or {r.asset_id for r in refs} != set(kinds)
    ):
        raise ShotOpeningCandidateError(
            "Require 2 to 15 distinct frame-zero references. Reserve one input for the layout guide."
        )
    evidence = json.loads(request.authority_json)["intent"]["reference_evidence"]
    if [(e["asset_id"], e["reference_id"]) for e in evidence] != [
        (r.asset_id, r.reference_id) for r in refs
    ] or any(
        e["reference_class"] not in ("canonical_master", "provider_ready_derivative")
        for e in evidence
    ):
        raise ShotOpeningCandidateError("Reference order or canonical evidence changed.")
    lines = [
        "Compose one original frame-zero still from the following approved visual identities.",
        "Use a true change of viewpoint for an opposing source bow. Never reflect the image, "
        "reverse lettering or duplicate the subject. Use each identity once.",
        "Target layout: centres measured from the upper left. Keep all silhouettes within "
        "the frame with clear margins. A source image can show different framing or heading.",
    ]
    guide_index = len(refs) + 1
    lines.extend(
        [
            f"Images 1 through {len(refs)} supply identity only. Image {guide_index} is the spatial layout guide only.",
            "Use the entire guide canvas unchanged for framing. Replace each disc with the corresponding "
            "planet at its exact centre and diameter. Replace each tapered block with the corresponding "
            "ship centred at that position, matching its full width. The pointed end marks the bow. "
            "Use the approved hull proportions and viewpoint. Preserve the empty gaps and outer margins. "
            "Never render guide shapes, tones, labels, arrows or overlays. Do not zoom or recentre.",
        ]
    )
    boxes: list[tuple[float, float, float, float]] = []
    for layer in layers:
        if not all(type(v) in (float, int) and 0 < v < 1 for v in (layer.x, layer.y, layer.size)):
            raise ShotOpeningCandidateError("Invalid layout percentage.")
        selected = next(
            (
                i
                for i, r in enumerate(refs, 1)
                if r.reference_id == layer.reference_id and r.asset_id == layer.asset_id
            ),
            0,
        )
        if not selected:
            raise ShotOpeningCandidateError("Layout references an unreviewed or mismatched asset.")
        planet = kinds[layer.asset_id] == "planet"
        ref = refs[selected - 1]
        # Check approximate guide bounds only. A new view can change the silhouette.
        w = layer.size * 720 / 1280 if planet else layer.size
        h = layer.size if planet else w * max(0.16, ref.height / ref.width) * 1280 / 720
        x, y = layer.x - w / 2, layer.y - h / 2
        if min(x, y, 1 - x - w, 1 - y - h) <= 0 or any(
            x < right and x + w > left and y < bottom and y + h > top
            for left, top, right, bottom in boxes
        ):
            raise ShotOpeningCandidateError("Separate the layout boxes and leave clear margins.")
        boxes.append((x, y, x + w, y + h))
        detail = (
            "height, complete distant planetary disc"
            if planet
            else f"width, bow points {layer.heading}, stern and engines opposite"
        )
        lines.append(
            f"Image {selected} ({layer.asset_id}): centre X {layer.x:.1%}, Y {layer.y:.1%}, {layer.size:.1%} {detail}."
        )
    # Reference IDs are audit keys. A legacy BACKGROUND_IDENTITY name is
    # misleading when its reviewed role is now primary.
    governed = request.prompt
    for ref in refs:
        governed = governed.replace(f" ({ref.reference_id}):", ":")
    if any(
        a.get("name", "").strip().casefold() == "xorix"
        for a in json.loads(request.authority_json)["intent"]["opening_assets"]
    ):
        lines.append(
            "Xorix must match the reference geography. No Earth continents, artificial planetary lights or moons."
        )
    lines.extend(
        [
            "No extra planets, unsupported celestial bodies or extra vessels. Use sparse stars. Preserve physical markings without inventing text.",
            governed,
        ]
    )
    prompt = "\n".join(lines)
    if len(prompt) > 32000:
        raise ShotOpeningCandidateError(
            "Opening prompt exceeds 32,000 characters. Review the governed content."
        )
    guide = _guide_png(layers)
    settings = canonical_json(
        {
            "endpoint": ENDPOINT + "/images/edits",
            "request": request.fingerprint,
            "placements": [asdict(layer) for layer in layers],
            "inputs": [
                {"asset_id": r.asset_id, "reference_id": r.reference_id, "sha256": r.sha256}
                for r in refs
            ],
            "layout_guide": {
                "index": guide_index,
                "filename": "layout-guide.png",
                "sha256": digest(guide),
                "size": "1280x720",
            },
            "quality": quality,
            "size": "1280x720",
            "n": 1,
            "output_format": "png",
            "prompt": prompt,
        }
    )
    return OpeningImageConfiguration(
        PROVIDER_ID, model, WORKFLOW_ID, digest(WORKFLOW_ID.encode()), settings, 1280, 720, 15
    )


def validate_opening_config(request: ShotOpeningRequest, config: OpeningImageConfiguration) -> None:
    from vscs.application.production_execution.opening_refinement import (
        REFINEMENT,
        refinement_inputs,
    )

    if config.workflow_id == REFINEMENT:
        refinement_inputs(request, config)
        return
    try:
        values = json.loads(config.settings_json)
        layers = tuple(Placement(**p) for p in values["placements"])
        if build_opening_config(request, layers, config.model, values["quality"]) != config:
            raise ValueError("Reconstruction mismatch")
    except (KeyError, TypeError, ValueError, AttributeError, StopIteration) as exc:
        raise ShotOpeningCandidateError("Invalid or stale OpenAI opening configuration.") from exc
