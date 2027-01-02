"""Preserve reviewed full-shot push-in and tracking authority in H3 conditioning."""

from __future__ import annotations

import re
from typing import Any

from vscs.application.production_execution.package_compilation import CompiledProductionPackage
from vscs.application.production_execution.provider_prompt import ProductionProviderPromptCompiler
from vscs.application.production_execution.provider_prompt_policy import (
    ProviderPromptPolicyError,
    ProviderPromptPolicyResult,
)
from vscs.application.production_execution.provider_span_governance import ProviderSpanGovernance
from vscs.application.production_execution.shot_opening_preparation import orbital_layout
from vscs.application.production_execution.span_scoped_provider_inputs import SpanReferenceSlot
from vscs.domain.camera_height import relative_height_text

TRACK_RULE = "H3-010-governed-tracking"
MOTION_RULE = "H3-009-governed-continuous-push-in"


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _text(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _constraints(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        return (_text(value),) if value.strip() else ()
    if isinstance(value, (tuple, list)):
        return tuple(text for item in value if (text := _text(item)))
    return ()


def _sentences(*values: str, exclude: str = "", tracking: bool = False) -> str:
    """Keep reviewed language; deduplicate whole sentences, not arbitrary fragments."""
    result: list[str] = []
    seen = {
        _tracking_key(sentence) if tracking else sentence.casefold().rstrip(".!?")
        for sentence in re.split(r"(?<=[.!?])\s+", _text(exclude))
        if sentence
    }
    for value in values:
        for sentence in re.split(r"(?<=[.!?])\s+", _text(value)):
            if not sentence:
                continue
            key = _tracking_key(sentence) if tracking else sentence.casefold().rstrip(".!?")
            if key not in seen:
                seen.add(key)
                result.append(sentence if sentence.endswith((".", "!", "?")) else sentence + ".")
    return " ".join(result)


def _tracking_asset(asset: dict[str, Any], opening: str, composition: str) -> dict[str, Any]:
    """Read the same governed requirement prefix used by span identity resolution."""
    name = _text(asset.get("name"))
    if not name:
        match = re.match(r"^(.+?)\s+is\s+required\b", _text(asset.get("requirement")), re.I)
        if match:
            name = match[1]
    # Accept a vessel's short form only when both reviewed fields corroborate it.
    if asset.get("category") == "ship" and (parts := re.fullmatch(r"[A-Z]{2,6} (.+)", name)):
        short = parts[1]
        if (
            not re.search(rf"\b{re.escape(name)}\b", opening, re.I)
            and re.search(rf"\b{re.escape(short)}\b", opening, re.I)
            and re.search(rf"\b{re.escape(short)}\b", composition, re.I)
        ):
            name = short
    return {**asset, "name": name}


def _tracking_key(sentence: str) -> str:
    """Collapse equivalent boilerplate without discarding distinct qualifiers."""
    key = sentence.casefold().rstrip(".!?")
    if re.fullmatch(
        r"one continuous(?: \d+(?:\.\d+)?[ -]second)?(?: tracking)? shot(?: from the approved frame-0 guide)?",
        key,
    ):
        return "one continuous shot"
    if key.startswith("no close-up characters, weapons fire, generated text"):
        return key.replace(", or title cards", " or title cards")
    if key in {
        "do not invent ship specifications or unsupported canon details",
        "do not introduce unsupported ship specifications or other canon details",
    }:
        return "no unsupported ship specifications or canon details"
    if key in {
        "show the aftermath of emergence without a complex jump-space effect",
        "show the aftermath of emergence, not a complex jump-space effect",
        "show the aftermath of emergence without introducing a complex jump-space effect",
    }:
        return "aftermath only"
    return key


def _tracking_guidance(
    production: dict[str, Any], camera: dict[str, Any], opening: str, seconds: float
) -> tuple[str, ...]:
    """Qualify explicit movement without guessing a subject heading from a camera pan."""
    action = _mapping(production.get("action_performance"))
    shot = _mapping(production.get("shot"))
    timing = _constraints(action.get("timing_notes"))
    evidence = _sentences(
        opening,
        _text(action.get("closing_state")),
        _text(action.get("temporal_narrative")),
        _text(action.get("performance_direction")),
        _text(shot.get("required_action")),
        _text(camera.get("composition")),
        _text(camera.get("movement_notes")),
        _text(camera.get("continuity_notes")),
        *_constraints(camera.get("camera_constraints")),
        *_constraints(shot.get("shot_constraints")),
        *timing,
    )
    direction = _text(camera.get("screen_direction")).casefold()
    destination = {"left_to_right": "right", "right_to_left": "left"}.get(direction)
    for clause in re.split(r"[.!?;]\s+", evidence.casefold()):
        if re.match(r"(?:never|do not|avoid|no)\b", clause):
            continue
        if re.match(
            r"(?:(?:the )?camera (?:remains |stays |is )?|keep (?:the )?camera |use a )(?:locked|static|stationary|fixed in place)\b",
            clause,
        ):
            raise ProviderPromptPolicyError("H3-010 tracking conflicts with a stationary camera")
        if destination:
            reverse = "left" if destination == "right" else "right"
            if re.search(rf"\b{destination}[-_ ]to[-_ ]{reverse}\b", clause):
                raise ProviderPromptPolicyError(
                    "H3-010 conflicting screen direction in reviewed shot"
                )
        for duration in re.findall(
            r"\b(\d+(?:\.\d+)?)[ -]second(?:s)? (?:continuous )?(?:shot|take)\b", clause
        ):
            if abs(float(duration) - seconds) > 0.001:
                raise ProviderPromptPolicyError(
                    "H3-010 shot duration conflicts with editorial frames"
                )
    assets = [asset for asset in (production.get("assets") or ()) if isinstance(asset, dict)]
    orbital: list[str] = []
    if {"ship", "planet"} <= {asset.get("category") for asset in assets}:
        composition = _text(camera.get("composition"))
        resolved = [_tracking_asset(asset, opening, composition) for asset in assets]
        orbital = orbital_layout(
            {
                "opening_assets": resolved,
                "opening_state": opening,
                "constraints": evidence,
                "environment": production.get("environment"),
            },
            camera,
        )
        if (
            len(orbital) == 1
            and re.search(r"\bapproach(?:ing|es)\b", opening, re.I)
            and re.search(r"\bahead\b", composition, re.I)
        ):
            raise ProviderPromptPolicyError(
                "H3-010 unresolved orbital heading. Check the governed ship and planet requirements, "
                "opening approach and destination side before generation."
            )
    return (
        f"One continuous {seconds:g}-second tracking shot from the approved frame-0 guide. "
        "Preserve its opening orientation, spatial relationships and direction of travel. "
        "Never mirror the guide or reverse markings.",
        *(orbital[1:] if orbital else ()),
        "Track alongside at a steady distance with the entire hull and the distant planet disc inside the wide frame through the closing hold."
        if len(orbital) > 1
        and _text(camera.get("shot_size")).lower() == "wide"
        and "alongside" in _text(camera.get("movement_notes")).lower()
        and "hold" in evidence.casefold()
        else "",
        "Preserve hull proportions and orbital attitude. Never invent hull lettering."
        if orbital
        else "",
    )


def compile_h3_motion_contract(
    compiled: CompiledProductionPackage,
    governance: ProviderSpanGovernance,
    reference_slots: tuple[SpanReferenceSlot, ...],
) -> ProviderPromptPolicyResult | None:
    """Use unscoped production prose only for an eligible full-shot span."""
    production = compiled.production_authority
    camera = _mapping(production.get("camera"))
    move = _text(camera.get("movement")).casefold()
    tracking = move == "track"
    if (
        move not in {"push_in", "track"}
        or governance.sequence_number != 1
        or governance.global_start_frame != 0
        or governance.local_frame_count != compiled.frame_count
        or governance.future_asset_ids
        or governance.has_character_introduction
    ):
        return None

    # Reusing unscoped production prose is safe only when all declared assets
    # are active throughout this one span. Retain the existing scoped policy
    # for any other topology rather than leaking excluded asset semantics.
    assets = production.get("assets")
    if isinstance(assets, (list, tuple)) and any(
        _text(asset.get("asset_id")).upper() not in governance.active_asset_ids
        for asset in assets
        if isinstance(asset, dict) and _text(asset.get("asset_id"))
    ):
        return None

    composition = _text(camera.get("composition"))
    movement_notes = _text(camera.get("movement_notes"))
    if not composition or not movement_notes:
        raise ProviderPromptPolicyError(
            f"{move} requires reviewed camera composition and movement notes"
        )
    # Explicit, affirmative contradictions in the reviewed movement prose need
    # human correction. Do not attempt to infer arbitrary natural-language intent.
    if not tracking:
        camera_prose = _sentences(
            composition,
            movement_notes,
            _text(camera.get("continuity_notes")),
            *_constraints(camera.get("camera_constraints")),
        )
        for sentence in re.split(r"(?<=[.!?])\s+", camera_prose):
            if re.match(
                r"^(?:the\s+)?camera\s+(?:remains?\s+locked|stays?\s+static|"
                r"is\s+(?:static|locked)|orbits?|pans?|tilts?|pulls?\s+back|zooms?\s+out)\b",
                sentence,
                re.IGNORECASE,
            ):
                raise ProviderPromptPolicyError(
                    "AP2-MOTION-01 push-in conflicts with reviewed camera prose; review Camera authority"
                )

    # Recompile non-camera scene prose from the same full-shot authority. This
    # avoids the optional coarse camera sentence and its word-budget truncation.
    # Future-asset scoping is preserved by the full-shot/no-future gate above.
    scene = ProductionProviderPromptCompiler().compile({**production, "camera": {}})
    if tracking and scene.omitted_optional_sections:
        raise ProviderPromptPolicyError(
            "H3-010 omitted scene instructions: " + ", ".join(scene.omitted_optional_sections)
        )
    shot = _mapping(production.get("shot"))
    action = _mapping(production.get("action_performance"))
    continuity = _mapping(production.get("continuity"))
    lighting = _mapping(production.get("lighting"))
    environment = _mapping(production.get("environment"))
    focal = camera.get("focal_length_mm")
    lens = (
        f"Maintain a fixed {focal:g} mm focal length."
        if isinstance(focal, (int, float)) and not isinstance(focal, bool) and focal > 0
        else ""
    )
    height = camera.get("camera_height_m")
    opening_height = (
        f"Opening camera height is {height:g} m."
        if isinstance(height, (int, float)) and not isinstance(height, bool) and height >= 0
        else ""
    )
    if relative := relative_height_text(camera):
        opening_height = f"Open with the camera {relative}."
    screen_direction = _text(camera.get("screen_direction"))
    direction = (
        f"Preserve governed screen direction: {screen_direction.replace('_', ' ')}."
        if screen_direction
        else ""
    )
    ref_declarations = tuple(
        f"{slot.picture_tag} is the authoritative reference for {slot.semantic_label}."
        for slot in reference_slots
    )
    # Unlike a generic negative keyword list, these are the explicit shot/camera
    # constraints, including affirmative coverage and natural occlusion clauses.
    opening = (
        _text(action.get("opening_state"))
        or _text(continuity.get("opening_state"))
        or _text(continuity.get("effective_opening_state"))
    )
    guidance: tuple[str, ...]
    if tracking:
        if compiled.frames_per_second <= 0:
            raise ProviderPromptPolicyError("H3-010 requires a positive editorial frame rate")
        guidance = _tracking_guidance(
            production, camera, opening, compiled.frame_count / compiled.frames_per_second
        )
        framing = " ".join(
            _text(camera.get(k)).replace("_", " ") for k in ("shot_size", "angle")
        ).strip()
        if framing:
            guidance += (f"Use {framing} framing.",)
    else:
        guidance = (
            "One continuous uninterrupted shot from the approved local frame-0 guide. "
            "The guide establishes the opening composition, physical pose, viewpoint and visible surfaces. "
            "Advance the camera along the initial viewing axis in a continuous push-in; "
            "retain the governed framing and viewpoint throughout. Use camera travel, not a zoom.",
        )
    positive = _sentences(
        *guidance,
        composition,
        *_constraints(camera.get("camera_constraints")),
        lens,
        opening_height,
        direction,
        _text(camera.get("focus_strategy")),
        *ref_declarations,
        "Reference images establish canonical identity and appearance; they are not alternative shots "
        "or target viewpoints. Preserve identity-critical geometry, materials, markings and component "
        "placement throughout, with naturally occluded features remaining occluded as governed.",
        opening,
        scene.positive_prompt,
        *_constraints(shot.get("shot_constraints")),
        *_constraints(lighting.get("lighting_constraints")),
        *_constraints(environment.get("environment_constraints")),
        tracking=tracking,
    )
    motion = _sentences(
        movement_notes,
        _text(camera.get("continuity_notes")),
        *(_constraints(action.get("timing_notes")) if tracking else ()),
        scene.motion_prompt,
        _text(action.get("closing_state")) or _text(continuity.get("closing_state")),
        "Maintain the reviewed tracking path and preserve identity throughout."
        if tracking
        else "Keep one uninterrupted trajectory, with no cuts, alternate views, abrupt reframing or orbit. "
        "Maintain the approved visual identity, lighting and environment from opening to closing.",
        exclude=positive,
        tracking=tracking,
    )
    if tracking:
        if re.search(r"\[shot\s+\d+", positive + " " + motion, re.I):
            raise ProviderPromptPolicyError("H3-010 tracking prose contains a reserved shot marker")
        positive = "integrated_multimodal_description: [Shot 1] " + positive
    already_conditioned = {
        _tracking_key(sentence) if tracking else sentence.casefold().rstrip(".!?")
        for sentence in re.split(r"(?<=[.!?])\s+", positive + " " + motion)
    }
    negative = "; ".join(
        dict.fromkeys(
            part.strip()
            for part in (
                *scene.negative_prompt.split("; "),
                "camera cut",
                "zoom instead of camera travel",
                "jump cut",
                "alternate viewpoint",
                "abrupt reframing",
                "unintended cropping",
                "identity drift",
                "invented components",
                "geometry deformation",
                "flicker",
            )
            if part.strip()
            and (_tracking_key(part.strip()) if tracking else part.strip().casefold().rstrip(".!?"))
            not in already_conditioned
        )
    )
    # A bounded, verifiable contract is preferable to truncation. This is an
    # application limit, not a claimed H3 token limit or a visual guarantee.
    word_count = len((positive + " " + motion + " " + negative).split())
    if word_count > 800:
        raise ProviderPromptPolicyError(
            f"{move} conditioning has {word_count} words (limit 800); review governed prose instead of truncating"
        )
    return ProviderPromptPolicyResult(
        provider_id="minimax-h3-ref2va",
        span_id=governance.span_id,
        positive_prompt=positive,
        motion_prompt=motion,
        negative_prompt=negative,
        learned_rules=(
            TRACK_RULE if tracking else MOTION_RULE,
            "opening_guide_composition_not_reference_view_switch",
        ),
        source_governance_fingerprint=governance.fingerprint,
    )
