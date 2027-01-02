"""AP3-AUTO-12 opening prompt regression tests. No provider or project writes."""

from copy import deepcopy
from typing import Any

import pytest

from vscs.application.governed_reference_suitability_authoring import SuitabilityReviewTarget
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningPreparationError,
    _opening_prompt,
)


def _arrival() -> dict[str, Any]:
    return {
        "opening_state": "The Mauritania is already approaching Xorix after emergence, under stable starlight.",
        "objective": "Establish the approach.",
        "constraints": ["No weapons fire."],
        "camera": {
            "composition": "Frame the Mauritania left of center in an oblique exterior view, with distant Xorix ahead on the right.",
            "screen_direction": "left_to_right",
            "shot_size": "wide",
            "camera_height_frame": "ship_relative",
            "camera_height_m": 0.0,
            "continuity_notes": "Maintain its left-to-right approach.",
        },
        "lighting": {"key_direction": "front_side"},
        "environment": {"environment_context": "orbital_space"},
        "opening_assets": [
            {
                "asset_id": "P",
                "category": "planet",
                "name": "Xorix",
                "visual_identity": "Emerald continents",
            },
            {
                "asset_id": "S",
                "category": "ship",
                "name": "Mauritania",
                "visual_identity": "Defensive Systems: Defensive Systems:\nPoint defence\nDimensions: Physical specifications\n620 metres\n"
                "Hull: HAdvanced ceramic-composite hull.\nMatte white\nInterior Relationships: Internal Architecture:\nMedical Bay\n"
                "Markings: Guild Identification:\nISG MAURITANIA\nMission Role: Mission Role:\nDiplomatic missions\n"
                "Propulsion: Propulsion System:\nFour rear-mounted fusion drive engines.\nJump System:\nGuild Jump Drive\n"
                "Silhouette: Exterior Design:\nLong, streamlined exploration profile.\nReviewed legacy design intent:\nHope",
            },
        ],
        "reference_evidence": [
            {
                "asset_id": key,
                "reference_id": ref,
                "reference_class": "canonical_master",
                "framing_type": frame,
            }
            for key, ref, frame in [
                ("P", "planet-ref", "wide_environment"),
                ("S", "legacy-id", "full_asset"),
            ]
        ],
    }


def _render(intent: dict[str, Any]) -> str:
    return _opening_prompt(
        intent,
        SuitabilityReviewTarget(),
        tuple(a["asset_id"] for a in intent["opening_assets"]),
        ("later",),
    )


def test_arrival_prompt_retains_authority_and_orders_references() -> None:
    intent = _arrival()
    original = deepcopy(intent)
    prompt = _render(intent)
    assert intent == original
    assert prompt == _render(intent)
    assert prompt.index("Image 1 = P (planet-ref)") < prompt.index("Image 2 = S (legacy-id)")
    for phrase in (
        "1280x720",
        "bow pointing screen right toward Xorix",
        "rear engines on the left",
        "full disc on the right",
        "Never mirror",
        "at the ship centre level",
        "Emerald continents",
        "Advanced ceramic",
        "Matte white",
        "ISG MAURITANIA",
        "Four rear-mounted",
        "streamlined",
        "No weapons fire",
        "front_side",
        "Excluded later asset IDs: later",
    ):
        assert phrase in prompt
    for phrase in (
        "Defensive Systems",
        "Medical Bay",
        "Diplomatic missions",
        "620 metres",
        "Jump Drive",
        "HAdvanced",
        "support/contact",
        "Hope",
    ):
        assert phrase not in prompt


@pytest.mark.parametrize("direction", ["right_to_left", "preserve_previous", ""])
def test_unresolved_heading_blocks_preparation(direction: str) -> None:
    intent = _arrival()
    intent["camera"]["screen_direction"] = direction
    with pytest.raises(ShotOpeningPreparationError, match="heading"):
        _render(intent)


@pytest.mark.parametrize("note", ["Bow points left.", "Moving right-to-left.", "Stern first."])
def test_opposing_physical_state_blocks_preparation(note: str) -> None:
    intent = _arrival()
    intent["opening_state"] += " " + note
    with pytest.raises(ShotOpeningPreparationError, match="heading"):
        _render(intent)


def test_other_names_reverse_approach_and_explicit_crop() -> None:
    intent = _arrival()
    intent["opening_assets"][0]["name"] = "Delta"
    intent["opening_assets"][1]["name"] = "Atlas"
    intent["opening_state"] = "Atlas is approaching Delta."
    intent["camera"].update(
        composition="Distant Delta ahead on the left, partly cropped.",
        screen_direction="right_to_left",
        continuity_notes="Maintain course.",
    )
    prompt = _render(intent)
    assert "bow pointing screen left toward Delta" in prompt
    assert "full disc" not in prompt


def test_unresolved_destination_side() -> None:
    intent = _arrival()
    intent["camera"]["composition"] = "Show Xorix ahead."
    with pytest.raises(ShotOpeningPreparationError, match="destination side"):
        _render(intent)


def test_camera_motion_alone_never_sets_heading() -> None:
    intent = _arrival()
    intent["opening_state"] = "Stationary ship."
    assert "bow pointing" not in _render(intent)
    intent = _arrival()
    intent["opening_assets"].append({"category": "ship", "name": "Other", "asset_id": "B"})
    assert "bow pointing" not in _render(intent)


def test_preserve_grounded_prop_and_contact() -> None:
    intent = _arrival()
    intent.update(
        environment={"environment_context": "interior"},
        opening_assets=[{"asset_id": "prop", "category": "prop", "visual_identity": "Flat base"}],
        reference_evidence=[],
        camera={},
        opening_state="Console resting on floor.",
    )
    prompt = _render(intent)
    assert "support/contact" in prompt and "Flat base" in prompt
    assert "bow pointing" not in prompt
