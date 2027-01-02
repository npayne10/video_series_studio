"""Regression for asset versus scene/video scope and cache policy."""

import hashlib
import json
from dataclasses import asdict, replace

import pytest

from vscs.application.caps.asset_criticality import AssetCriticality
from vscs.application.caps.proportional_cinematic_acceptance import (
    AssessmentScope,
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
from vscs.application.caps.visual_proposals import (
    VisualContext,
    VisualProposal,
    asset_constraints,
    proposal_fingerprint,
    validate_proposal,
)
from vscs.domain.caps import CanonicalReferenceView as View

IMAGE = b"\x89PNG\r\n\x1a\ncontrolled image bytes"
ANGLE = "From a three-quarter front-left view"
COMPOSITION = "Keep the console and workstation visibly distinct"
ACTION = f"{ANGLE}, the camera advances slowly toward the console, showing it beside the separate workstation."
STATIC = "The freestanding console has an upright rectangular matte graphite-coated metal housing."
CONTROL = "The diagnostic console has exactly three small circular buttons."
TIMING = "A single brief status tone marks the end of diagnostics; the camera then settles and holds on the console."
SCOPES = {
    Criterion.IDENTITY: AssessmentScope.ASSET_APPEARANCE,
    Criterion.GEOMETRY: AssessmentScope.ASSET_APPEARANCE,
    Criterion.DETAIL: AssessmentScope.ASSET_APPEARANCE,
    Criterion.VIEWPOINT: AssessmentScope.ASSET_VIEWPOINT,
    Criterion.CONTINUITY: AssessmentScope.STATIC_CONTINUITY,
    Criterion.TECHNICAL: AssessmentScope.TECHNICAL,
}


def context(view=View.MASTER):
    return VisualContext(
        "report",
        ReferenceRequirement(
            "console",
            "shot",
            AssetCriticality.FEATURED,
            view,
            ReferenceAction.REUSE if view is View.MASTER else ReferenceAction.REVIEW,
            "Current reference requirement",
            ("master",),
            source_excerpt=ANGLE if view is not View.MASTER else "",
            orientation="front-left" if view is not View.MASTER else "",
        ),
        ApprovedCoverage("console", "master", View.MASTER, hashlib.sha256(IMAGE).hexdigest(), "1"),
        "Diagnostic console",
        (
            ("required_action", ACTION),
            ("production_objective", COMPOSITION),
            ("continuity_out", TIMING),
            ("shot_constraints", STATIC),
            ("shot_constraints", CONTROL),
            ("shot_constraints", "The console is beside the maintenance workstation."),
            ("shot_constraints", "The maintenance workstation has a lower shelf."),
            ("shot_constraints", "The shelf has three buttons."),
        ),
        "1024 x 1536; pass",
        ("Maintenance workstation", "Automated inspection camera"),
    )


def proposal(criterion=None, **changes):
    return VisualProposal(
        observations=tuple(
            VisualObservation(
                criterion=item,
                finding=Finding.PASS,
                explanation="Visible asset is compatible with the requirement.",
                assessment_scope=SCOPES[item],
                image_evidence="Visible coherent graphite housing and control shelf.",
                affects_shot=False,
                affects_continuity=False,
                violates_explicit_requirement=False,
            ).model_copy(update=changes if item is criterion else {})
            for item in Criterion
        )
    )


def finding(result, criterion):
    return next(item for item in result.observations if item.criterion is criterion)


def assess(ctx, result):
    ref = ctx.reference
    req = ctx.requirement
    report = ShotReferenceReport("snapshot", "report", (req,), (ref,), ())
    human = CinematicReview(
        asset_id=req.asset_id,
        shot_id=req.shot_id,
        view=req.view,
        orientation=req.orientation,
        reference_id=ref.reference_id,
        image_sha256=ref.sha256,
        reference_version=ref.version,
        reviewer="Operator",
        observations=result.observations,
    )
    return (
        assess_cinematic(
            report, CinematicReviewFile(reference_report_fingerprint="report", reviews=(human,))
        )
        .decisions[0]
        .decision
    )


@pytest.mark.parametrize(
    "scope", [AssessmentScope.SCENE_COMPOSITION, AssessmentScope.ASSET_VIEWPOINT]
)
def test_exact_console_false_material_viewpoint(scope):
    ctx = context()
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.VIEWPOINT,
            finding=Finding.MATERIAL,
            assessment_scope=scope,
            explanation="Console is isolated and not beside a separate workstation.",
            image_evidence="The workstation is missing from the composition.",
            shot_requirement=COMPOSITION,
            affects_shot=True,
            violates_explicit_requirement=True,
        ),
    )
    view = finding(result, Criterion.VIEWPOINT)
    assert view.finding is Finding.NOT_APPLICABLE
    assert not view.violates_explicit_requirement
    assert assess(ctx, result) is Suitability.REUSE
    assert result == validate_proposal(ctx, result)


def test_temporal_continuity_cannot_fail_or_pass_static_reference():
    ctx = context()
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.CONTINUITY,
            finding=Finding.MATERIAL,
            assessment_scope=AssessmentScope.VIDEO_TEMPORAL,
            explanation="No status tone or camera hold is visible.",
            image_evidence="A single frame does not demonstrate a status tone.",
            shot_requirement=TIMING,
            affects_continuity=True,
            violates_explicit_requirement=True,
        ),
    )
    assert finding(result, Criterion.CONTINUITY).finding is Finding.UNKNOWN
    assert assess(ctx, result) is Suitability.REVIEW
    assert assess(ctx, validate_proposal(ctx, proposal())) is Suitability.REUSE


def test_explicit_static_defect_remains_material():
    ctx = context()
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.DETAIL,
            finding=Finding.MATERIAL,
            shot_requirement=CONTROL,
            explanation="The console has only two buttons instead of three.",
            image_evidence="Two circular buttons visible on the control shelf.",
            affects_shot=True,
            violates_explicit_requirement=True,
        ),
    )
    assert finding(result, Criterion.DETAIL).finding is Finding.MATERIAL
    assert assess(ctx, result) is Suitability.CORRECT


def test_attributed_required_view_cannot_be_waived():
    ctx = context(View.PRIMARY_THREE_QUARTER)
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.VIEWPOINT,
            finding=Finding.MATERIAL,
            shot_requirement=ANGLE,
            explanation="The required left side is not visible.",
            image_evidence="Front and right face visible instead of left face.",
            affects_shot=True,
            violates_explicit_requirement=True,
        ),
    )
    assert finding(result, Criterion.VIEWPOINT).finding is Finding.MATERIAL
    assert assess(ctx, result) is Suitability.CORRECT
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.VIEWPOINT,
            finding=Finding.MATERIAL,
            shot_requirement=COMPOSITION,
            explanation="The other asset is not present.",
            image_evidence="No workstation beside the console.",
            affects_shot=True,
            violates_explicit_requirement=True,
        ),
    )
    assert finding(result, Criterion.VIEWPOINT).finding is Finding.UNKNOWN
    assert assess(ctx, result) is Suitability.REVIEW


def test_unattributed_constraints_not_machine_authority():
    ctx = context()
    allowed = asset_constraints(ctx)
    assert allowed == (STATIC.rstrip("."), CONTROL.rstrip("."))
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.DETAIL,
            finding=Finding.MATERIAL,
            shot_requirement="The shelf has three buttons.",
            explanation="The requirement is not independently attributed.",
            image_evidence="A lower shelf is visible on the image.",
            affects_shot=True,
            violates_explicit_requirement=True,
        ),
    )
    assert finding(result, Criterion.DETAIL).finding is Finding.UNKNOWN


def test_other_asset_without_quote_not_material():
    result = validate_proposal(
        context(),
        proposal(
            Criterion.DETAIL,
            finding=Finding.MATERIAL,
            explanation="The other asset is absent.",
            image_evidence="The workstation is not shown.",
            affects_shot=True,
        ),
    )
    assert finding(result, Criterion.DETAIL).finding is Finding.UNKNOWN


def test_missing_scope_and_evidence():
    ctx = context()
    with pytest.raises(ValueError, match="scope"):
        validate_proposal(ctx, proposal(Criterion.IDENTITY, assessment_scope=None))
    result = validate_proposal(ctx, proposal(Criterion.IDENTITY, image_evidence=""))
    assert finding(result, Criterion.IDENTITY).finding is Finding.UNKNOWN


def test_policy_revision_and_asset_context_change_cache_fingerprint():
    ctx = context()
    old_context = asdict(ctx)
    del old_context["other_asset_names"]
    old = hashlib.sha256(
        json.dumps(
            ["W2.6.6-visual-v1", old_context, "openai:test"],
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()
    now = proposal_fingerprint(ctx, IMAGE, "openai:test")
    assert now != old
    assert now != proposal_fingerprint(replace(ctx, other_asset_names=()), IMAGE, "openai:test")


@pytest.mark.parametrize(
    "quote,finding,explicit",
    [
        ("The console is required to have four buttons.", Finding.MATERIAL, True),
        ("Paraphrased description of console", Finding.PASS, False),
        ("", Finding.MATERIAL, True),
        ("   ", Finding.MATERIAL, True),
    ],
)
def test_unverified_quote_is_unknown_without_discarding_other_findings(quote, finding, explicit):
    ctx = context()
    original = proposal(
        Criterion.DETAIL,
        finding=finding,
        shot_requirement=quote,
        affects_shot=finding is Finding.MATERIAL,
        violates_explicit_requirement=explicit,
    )
    result = validate_proposal(ctx, original)
    affected = next(item for item in result.observations if item.criterion is Criterion.DETAIL)
    assert affected.finding is Finding.UNKNOWN
    assert not affected.shot_requirement
    assert not affected.violates_explicit_requirement
    assert not affected.affects_shot
    assert not affected.image_evidence
    assert "Unverified shot quotation" in affected.explanation
    assert all(
        item == before
        for item, before in zip(result.observations, original.observations, strict=True)
        if item.criterion is not Criterion.DETAIL
    )
    assert assess(ctx, result) is Suitability.REVIEW
    assert validate_proposal(ctx, result) == result


def test_unsupported_master_view_quote_is_not_silently_accepted():
    ctx = context()
    result = validate_proposal(
        ctx,
        proposal(
            Criterion.VIEWPOINT,
            finding=Finding.MATERIAL,
            shot_requirement="Invented viewpoint obligation",
            affects_shot=True,
            violates_explicit_requirement=True,
        ),
    )
    assert finding(result, Criterion.VIEWPOINT).finding is Finding.UNKNOWN
    assert assess(ctx, result) is Suitability.REVIEW
