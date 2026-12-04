"""Proportional suitability never promotes references or guesses visual facts."""

from dataclasses import replace

import pytest

from vscs.application.caps.asset_criticality import AssetCriticality
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicReview,
    CinematicReviewFile,
    Criterion,
    Finding,
    Suitability,
    VisualObservation,
    assess_cinematic,
)
from vscs.application.caps.shot_reference_requirements import (
    ApprovedCoverage,
    ReferenceAction,
    ReferenceRequirement,
    ShotReferenceReport,
)
from vscs.domain.caps import CanonicalReferenceView

VIEW = CanonicalReferenceView


def report(
    classification=AssetCriticality.FEATURED,
    action=ReferenceAction.REUSE,
    view=VIEW.MASTER,
    orientation="",
):
    return ShotReferenceReport(
        "snapshot",
        "report",
        (
            ReferenceRequirement(
                "asset",
                "shot",
                classification,
                view,
                action,
                "Current demand",
                ("master",),
                orientation=orientation,
            ),
        ),
        (ApprovedCoverage("asset", "master", VIEW.MASTER, "digest", "1"),),
        (),
    )


def review(current, criterion=None, finding=Finding.PASS, impact=False):
    requirement = current.requirements[0]
    observations = tuple(
        VisualObservation(
            criterion=item,
            finding=finding if item is criterion else Finding.PASS,
            explanation="Operator inspected the actual reference.",
            affects_shot=impact if item is criterion else False,
            affects_continuity=False,
            violates_explicit_requirement=False,
        )
        for item in Criterion
    )
    return CinematicReviewFile(
        reference_report_fingerprint=current.fingerprint,
        reviews=(
            CinematicReview(
                asset_id="asset",
                shot_id="shot",
                view=requirement.view,
                orientation=requirement.orientation,
                reference_id="master",
                image_sha256="digest",
                reference_version="1",
                reviewer="Operator",
                observations=observations,
            ),
        ),
    )


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (ReferenceAction.REUSE, Suitability.REVIEW),
        (ReferenceAction.REVIEW, Suitability.REVIEW),
        (ReferenceAction.REQUIRED, Suitability.PREPARATION),
        (ReferenceAction.OPTIONAL, Suitability.OPTIONAL),
        (ReferenceAction.NONE, Suitability.NONE),
    ],
)
def test_no_implicit_visual_pass(action, expected):
    result = assess_cinematic(report(action=action))
    assert result.decisions[0].decision is expected
    assert result.advisory_only
    assert not result.scope_complete


@pytest.mark.parametrize(
    "classification",
    [AssetCriticality.FEATURED, AssetCriticality.SUPPORTING, AssetCriticality.BACKGROUND],
)
def test_nonmaterial_detail_does_not_trigger_correction(classification):
    current = report(classification=classification)
    result = assess_cinematic(current, review(current, Criterion.DETAIL, Finding.MINOR))
    assert result.decisions[0].decision is Suitability.REUSE
    assert result.decisions[0].deferred_minor_findings


def test_hero_detail_needs_explicit_pass():
    current = report(classification=AssetCriticality.HERO)
    assert (
        assess_cinematic(current, review(current, Criterion.DETAIL, Finding.MINOR))
        .decisions[0]
        .decision
        is Suitability.REVIEW
    )


@pytest.mark.parametrize("classification", list(AssetCriticality)[:-1])
def test_visible_defect_never_waived(classification):
    current = report(classification=classification)
    result = assess_cinematic(current, review(current, Criterion.DETAIL, Finding.MINOR, True))
    assert result.decisions[0].decision is Suitability.CORRECT


def test_current_master_can_be_reviewed_for_specific_orientation():
    current = report(
        action=ReferenceAction.REVIEW, view=VIEW.PRIMARY_THREE_QUARTER, orientation="front-left"
    )
    result = assess_cinematic(current, review(current))
    assert result.decisions[0].decision is Suitability.REUSE
    assert result.decisions[0].orientation == "front-left"
    assert current.requirements[0].action is ReferenceAction.REVIEW


def test_missing_or_stale_observations():
    current = report()
    original = review(current)
    missing = original.reviews[0].model_copy(update={"observations": ()})
    result = assess_cinematic(current, original.model_copy(update={"reviews": (missing,)}))
    assert result.decisions[0].decision is Suitability.REVIEW
    stale = original.reviews[0].model_copy(update={"image_sha256": "changed"})
    with pytest.raises(ValueError, match="stale"):
        assess_cinematic(current, original.model_copy(update={"reviews": (stale,)}))
    with pytest.raises(ValueError, match="different reference report"):
        assess_cinematic(replace(current, fingerprint="changed"), original)


def test_missing_authority_cannot_be_waived():
    current = report(action=ReferenceAction.REQUIRED)
    with pytest.raises(ValueError, match="cannot be waived"):
        assess_cinematic(current, review(current))


def test_unattributed_view_cannot_be_accepted():
    current = report(action=ReferenceAction.REVIEW, view=None)
    with pytest.raises(ValueError, match="Unattributed"):
        assess_cinematic(current, review(current))


def test_duplicate_and_out_of_scope_reviews():
    current = report()
    original = review(current)
    with pytest.raises(ValueError, match="Duplicate"):
        assess_cinematic(current, original.model_copy(update={"reviews": original.reviews * 2}))
    with pytest.raises(ValueError, match="outside"):
        assess_cinematic(replace(current, requirements=()), original)


def test_minor_without_impact_evidence_stays_unresolved():
    current = report()
    original = review(current, Criterion.DETAIL, Finding.MINOR)
    items = tuple(
        item.model_copy(update={"affects_continuity": None})
        if item.criterion is Criterion.DETAIL
        else item
        for item in original.reviews[0].observations
    )
    updated = original.reviews[0].model_copy(update={"observations": items})
    result = assess_cinematic(current, original.model_copy(update={"reviews": (updated,)}))
    assert result.decisions[0].decision is Suitability.REVIEW


def test_explicit_requirement_violation_overrides_pass():
    current = report()
    original = review(current)
    items = tuple(
        item.model_copy(update={"violates_explicit_requirement": True})
        if item.criterion is Criterion.DETAIL
        else item
        for item in original.reviews[0].observations
    )
    updated = original.reviews[0].model_copy(update={"observations": items})
    result = assess_cinematic(current, original.model_copy(update={"reviews": (updated,)}))
    assert result.decisions[0].decision is Suitability.CORRECT
