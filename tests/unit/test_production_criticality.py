"""Regression for conservative governed asset usage mapping."""

from dataclasses import replace

import pytest

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.production_criticality import binding_usage
from vscs.application.story.asset_resolver import (
    AssetBindingStatus,
    ShotAssetBinding,
    ShotAssetVisualScope,
)
from vscs.domain.assets.models import AssetCategory


def binding() -> ShotAssetBinding:
    return ShotAssetBinding("binding", "shot", 1, "Prop", "Requirement", AssetCategory.PROP)


@pytest.mark.parametrize(
    ("current", "exempt", "subject", "expected"),
    [
        (True, True, False, (AssetUsage.CONTEXT_ONLY, False)),
        (False, True, False, (AssetUsage.UNKNOWN, None)),
        (True, False, False, (AssetUsage.UNKNOWN, None)),
        (True, True, True, (AssetUsage.UNKNOWN, None)),
    ],
)
def test_context_scope(
    current: bool,
    exempt: bool,
    subject: bool,
    expected: tuple[AssetUsage, bool | None],
) -> None:
    item = replace(binding(), visual_scope=ShotAssetVisualScope.SETTING_CONTEXT)
    assert (
        binding_usage(item, current=current, scope_exempt=exempt, subject_bound=subject) == expected
    )


def test_default_draft_visibility_is_unknown() -> None:
    assert binding_usage(binding(), current=True, scope_exempt=False, subject_bound=False) == (
        AssetUsage.UNKNOWN,
        None,
    )


def test_ready_physical_binding_does_not_establish_prominence() -> None:
    item = replace(binding(), status=AssetBindingStatus.READY)
    assert binding_usage(item, current=True, scope_exempt=False, subject_bound=False) == (
        AssetUsage.UNKNOWN,
        True,
    )
