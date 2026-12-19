"""Deterministic advisory classification regression tests."""

from dataclasses import replace

import pytest

from vscs.application.caps.asset_criticality import (
    AssetCriticality,
    AssetCriticalityAssessment,
    AssetShotEvidence,
    AssetUsage,
    assess_asset_criticality,
)


def evidence(usage: AssetUsage = AssetUsage.PRIMARY) -> AssetShotEvidence:
    return AssetShotEvidence("asset", "story", "scene", "shot", "review", "revision", usage, True)


def assess(*items: AssetShotEvidence, complete: bool = True) -> AssetCriticalityAssessment:
    return assess_asset_criticality(
        asset_id="asset",
        scope_id="episode",
        evidence=items,
        expected_shot_ids=tuple(sorted({item.shot_id for item in items})),
        scope_complete=complete,
    )


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        (replace(evidence(), story_critical_visual_identity=True), AssetCriticality.HERO),
        (replace(evidence(), detailed_fidelity_required=True), AssetCriticality.HERO),
        (evidence(), AssetCriticality.FEATURED),
        (evidence(AssetUsage.SECONDARY), AssetCriticality.SUPPORTING),
        (evidence(AssetUsage.INCIDENTAL), AssetCriticality.BACKGROUND),
        (
            replace(evidence(AssetUsage.CONTEXT_ONLY), visible=False),
            AssetCriticality.CONTEXTUAL,
        ),
        (
            replace(evidence(AssetUsage.SECONDARY), material_interaction=True),
            AssetCriticality.FEATURED,
        ),
        (
            replace(evidence(AssetUsage.SECONDARY), material_continuity_dependency=True),
            AssetCriticality.FEATURED,
        ),
    ],
)
def test_classification(item: AssetShotEvidence, expected: AssetCriticality) -> None:
    result = assess(item)
    assert result.highest_evidenced_class == expected
    assert not result.review_required
    assert result.shots[0].reasons
    assert result.shots[0].evidence == (item,)


@pytest.mark.parametrize(
    "item",
    [
        replace(evidence(), visible=None),
        evidence(AssetUsage.UNKNOWN),
        replace(evidence(AssetUsage.CONTEXT_ONLY), visible=None),
        replace(evidence(AssetUsage.UNKNOWN), visible=False),
    ],
)
def test_missing_evidence(item: AssetShotEvidence) -> None:
    result = assess(item)
    assert result.highest_evidenced_class is None
    assert result.review_required
    assert result.shots[0].missing


def test_conflicts() -> None:
    result = assess(evidence(), replace(evidence(), visible=False))
    assert result.review_required
    assert result.highest_evidenced_class is None
    assert result.shots[0].conflicts


def test_aggregation_and_freshness() -> None:
    low = evidence(AssetUsage.INCIDENTAL)
    high = replace(evidence(), shot_id="shot-2")
    unknown = replace(evidence(AssetUsage.UNKNOWN), shot_id="shot-3", visible=None)
    result = assess(low, high, unknown)
    assert result.highest_evidenced_class == AssetCriticality.FEATURED
    assert result.review_required
    assert result == assess(unknown, high, low, low)
    assert (
        result.source_fingerprint
        != assess(low, replace(high, source_fingerprint="new"), unknown).source_fingerprint
    )
    assert low.usage == AssetUsage.INCIDENTAL


def test_scope_incomplete() -> None:
    assert assess(evidence(), complete=False).review_required
    assert assess().review_required
    result = assess_asset_criticality(
        asset_id="asset",
        scope_id="episode",
        evidence=(evidence(),),
        expected_shot_ids=("shot", "missing"),
        scope_complete=True,
    )
    assert result.review_required
    assert result.missing_shot_ids == ("missing",)
    assert result.highest_evidenced_class == AssetCriticality.FEATURED


def test_scope_mismatch() -> None:
    with pytest.raises(ValueError, match="outside"):
        assess(replace(evidence(), asset_id="other"))
    with pytest.raises(ValueError, match="conflicting"):
        assess(evidence(), replace(evidence(), scene_id="other"))
