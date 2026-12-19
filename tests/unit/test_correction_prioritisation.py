"""Correction priorities preserve material requirements and avoid unnecessary work."""

from dataclasses import replace

import pytest

from vscs.application.caps.asset_criticality import AssetCriticality
from vscs.application.caps.correction_prioritisation import (
    CorrectionEstimate,
    CorrectionEstimateFile,
    GenerationRisk,
    Priority,
    WorkAction,
    prioritize_corrections,
)
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicReview,
    CinematicReviewFile,
    Criterion,
    Finding,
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


def requirements():
    return ShotReferenceReport(
        "snapshot",
        "reference-report",
        (
            ReferenceRequirement(
                "bay",
                "shot",
                AssetCriticality.FEATURED,
                VIEW.MASTER,
                ReferenceAction.REQUIRED,
                "No verified MASTER",
            ),
            ReferenceRequirement(
                "console",
                "shot",
                AssetCriticality.FEATURED,
                VIEW.MASTER,
                ReferenceAction.REUSE,
                "Approved",
                ("console-master",),
            ),
            ReferenceRequirement(
                "workstation",
                "shot",
                AssetCriticality.SUPPORTING,
                VIEW.MASTER,
                ReferenceAction.REUSE,
                "Approved",
                ("workstation-master",),
            ),
            ReferenceRequirement(
                "camera",
                "shot",
                AssetCriticality.CONTEXTUAL,
                None,
                ReferenceAction.NONE,
                "Offscreen",
            ),
        ),
        (
            ApprovedCoverage("console", "console-master", VIEW.MASTER, "digest1", "1"),
            ApprovedCoverage("console", "console-front", VIEW.FRONT, "digest2", "1"),
            ApprovedCoverage("workstation", "workstation-master", VIEW.MASTER, "digest3", "1"),
        ),
        (),
    )


def reviewed(refs, *, continuity=False, explicit=False, material=True):
    reviews = []
    for asset, digest in (("console", "digest1"), ("workstation", "digest3")):
        primary = asset == "console"
        observations = tuple(
            VisualObservation(
                criterion=criterion,
                finding=(
                    Finding.MATERIAL
                    if primary and material and criterion is Criterion.DETAIL
                    else Finding.MINOR
                    if not primary and criterion is Criterion.DETAIL
                    else Finding.PASS
                ),
                explanation="Controlled operator observation for regression.",
                affects_shot=primary and material and criterion is Criterion.DETAIL,
                affects_continuity=primary and continuity and criterion is Criterion.DETAIL,
                violates_explicit_requirement=primary
                and explicit
                and criterion is Criterion.DETAIL,
            )
            for criterion in Criterion
        )
        reviews.append(
            CinematicReview(
                asset_id=asset,
                shot_id="shot",
                view=VIEW.MASTER,
                reference_id=f"{asset}-master",
                image_sha256=digest,
                reference_version="1",
                reviewer="Operator",
                observations=observations,
            )
        )
    return assess_cinematic(
        refs,
        CinematicReviewFile(reference_report_fingerprint=refs.fingerprint, reviews=tuple(reviews)),
    )


def test_realistic_unreviewed_routing():
    refs = requirements()
    current = assess_cinematic(refs)
    report = prioritize_corrections(current, refs, {"shot": 18})
    assert [item.priority for item in report.items] == [
        Priority.BLOCKING,
        Priority.MODERATE,
        Priority.MODERATE,
        Priority.NEGLIGIBLE,
    ]
    assert report.items[0].action is WorkAction.PREPARE
    assert not any(item.action is WorkAction.CORRECT for item in report.items)
    assert all(item.shot_duration_seconds == 18 for item in report.items)
    assert not report.execution_authorized and report.advisory_only and not report.scope_complete


@pytest.mark.parametrize(("continuity", "explicit"), [(True, False), (False, True), (True, True)])
def test_mandatory_material_defect_never_deprioritized(continuity, explicit):
    refs = requirements()
    current = reviewed(refs, continuity=continuity, explicit=explicit)
    estimate = CorrectionEstimate(
        asset_id="console",
        shot_id="shot",
        view=VIEW.MASTER,
        reviewer="Operator",
        basis="Deliberately expensive correction estimate.",
        effort_minutes=999,
        estimated_cost_usd_cents=99999,
        generation_risk=GenerationRisk.HIGH,
        previous_attempts=99,
    )
    report = prioritize_corrections(
        current,
        refs,
        {"shot": 18},
        CorrectionEstimateFile(
            cinematic_report_fingerprint=current.fingerprint, estimates=(estimate,)
        ),
    )
    item = next(item for item in report.items if item.asset_id == "console")
    assert item.priority is Priority.BLOCKING and item.action is WorkAction.CORRECT
    assert item.estimate == estimate
    assert item.alternative_reference_ids == ("console-front",)


def test_material_and_minor_are_distinct():
    refs = requirements()
    current = reviewed(refs)
    report = prioritize_corrections(current, refs, {"shot": 18})
    items = {item.asset_id: item for item in report.items}
    assert items["console"].priority is Priority.HIGH
    assert items["console"].action is WorkAction.CORRECT
    assert items["workstation"].priority is Priority.LOW
    assert items["workstation"].action is WorkAction.DEFER
    assert items["workstation"].deferred_minor_findings
    assert items["camera"].action is WorkAction.NONE


def test_clean_reuse_has_no_correction():
    refs = requirements()
    report = prioritize_corrections(reviewed(refs, material=False), refs, {})
    item = next(item for item in report.items if item.asset_id == "console")
    assert item.priority is Priority.NEGLIGIBLE and item.action is WorkAction.REUSE
    assert item.shot_duration_seconds is None


def test_stale_report_and_missing_decisions_rejected():
    refs = requirements()
    current = reviewed(refs)
    with pytest.raises(ValueError, match="revisions differ"):
        prioritize_corrections(current, replace(refs, fingerprint="changed"), {})
    with pytest.raises(ValueError, match="uniquely match"):
        prioritize_corrections(replace(current, decisions=current.decisions[:-1]), refs, {})


def test_unconfirmed_estimate_rejected():
    refs = requirements()
    current = assess_cinematic(refs)
    estimate = CorrectionEstimate(
        asset_id="console",
        shot_id="shot",
        view=VIEW.MASTER,
        reviewer="Operator",
        basis="Unverified work estimate.",
    )
    estimates = CorrectionEstimateFile(
        cinematic_report_fingerprint=current.fingerprint, estimates=(estimate,)
    )
    with pytest.raises(ValueError, match="unconfirmed"):
        prioritize_corrections(current, refs, {}, estimates)
    with pytest.raises(ValueError, match="different cinematic report"):
        prioritize_corrections(
            current,
            refs,
            {},
            estimates.model_copy(update={"cinematic_report_fingerprint": "stale"}),
        )


def test_repeatable_fingerprint_and_duration_binding():
    refs = requirements()
    current = reviewed(refs)
    first = prioritize_corrections(current, refs, {"shot": 18})
    assert first == prioritize_corrections(current, refs, {"shot": 18})
    assert first.fingerprint != prioritize_corrections(current, refs, {"shot": 20}).fingerprint
    with pytest.raises(ValueError, match="positive integers"):
        prioritize_corrections(current, refs, {"shot": -1})
