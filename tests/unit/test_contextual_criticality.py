"""Contextual composition regressions: explicit shot evidence, not assumed geometry."""

import pytest

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.contextual_criticality import interpret_composition
from vscs.application.story.shot_planning import ShotPlan


def interpret(action: str, name: str, *, setting: bool = False):
    shot = ShotPlan("shot", "scene", 1, "Title", "", "", 18, action)
    return interpret_composition(
        shot,
        name,
        registered_names=("diagnostic console", "maintenance workstation", "inspection bay"),
        is_setting=setting,
    )


@pytest.mark.parametrize(
    ("action", "name", "setting", "usage"),
    [
        (
            "The automated camera slowly approaches the diagnostic console, beside the workstation.",
            "diagnostic console",
            False,
            AssetUsage.PRIMARY,
        ),
        (
            "The camera glides through the inspection bay while holding the console in view.",
            "inspection bay",
            True,
            AssetUsage.PRIMARY,
        ),
        (
            "The maintenance workstation remains clearly visible beside the diagnostic console.",
            "maintenance workstation",
            False,
            AssetUsage.SECONDARY,
        ),
        (
            "The maintenance workstation stays in the background.",
            "maintenance workstation",
            False,
            AssetUsage.INCIDENTAL,
        ),
    ],
)
def test_contextual_positive(action, name, setting, usage):
    result = interpret(action, name, setting=setting)
    assert len(result.findings) == 1
    assert result.findings[0].usage is usage


@pytest.mark.parametrize(
    ("action", "name"),
    [
        (
            "The camera approaches the diagnostic console beside the maintenance workstation.",
            "maintenance workstation",
        ),
        (
            "The camera approaches the diagnostic console but it is not visible.",
            "diagnostic console",
        ),
        ("The camera approaches the diagnostic console cabinet.", "diagnostic console"),
        ("The inspection bay is mentioned in the story.", "inspection bay"),
        ("The camera could approach the diagnostic console.", "diagnostic console"),
        ("Do not show the diagnostic console.", "diagnostic console"),
    ],
)
def test_contextual_unknown(action, name):
    assert not interpret(action, name).findings


def test_shorter_name_not_promoted():
    shot = ShotPlan(
        "shot", "scene", 1, "Title", "", "", 18, "Camera approaches the diagnostic console."
    )
    result = interpret_composition(
        shot, "console", registered_names=("console", "diagnostic console"), is_setting=False
    )
    assert not result.findings
