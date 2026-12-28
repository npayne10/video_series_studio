"""Offline, editable inspection aids. Only current scoped reviews can supply evidence."""

from dataclasses import dataclass

from vscs.application.caps.correction_prioritisation import CorrectionWorkItem
from vscs.application.caps.production_preparation import PreparationAssessment
from vscs.application.caps.proportional_cinematic_acceptance import (
    AssessmentScope,
    Criterion,
    Finding,
    Suitability,
    VisualObservation,
)
from vscs.application.caps.shot_reference_requirements import ApprovedCoverage
from vscs.domain.caps.production_contract import CanonicalReferenceView

MASTER = CanonicalReferenceView.MASTER


@dataclass(frozen=True)
class InspectionDraft:
    context: str
    observations: tuple[VisualObservation, ...]
    pass_notes: dict[Criterion, str]


def _appearance(
    current: PreparationAssessment, item: CorrectionWorkItem, ref: ApprovedCoverage
) -> tuple[str, tuple[VisualObservation, ...]]:
    # Never read historical/stale entries or infer approval from coverage alone.
    masters = [
        r for r in current.references.coverage if r.asset_id == item.asset_id and r.view is MASTER
    ]
    if (
        masters != [ref]
        or item.view is not MASTER
        or item.orientation
        or not item.classification
        or current.visual_reviews.reference_report_fingerprint != current.references.fingerprint
        or current.cinematic.reference_report_fingerprint != current.references.fingerprint
    ):
        return "", ()
    sources = [
        r
        for r in current.visual_reviews.reviews
        if r.asset_id == item.asset_id
        and r.shot_id != item.shot_id
        and r.view is MASTER
        and not r.orientation
        and r.reference_id == ref.reference_id
    ]
    if not sources:
        return "", ()
    eligible = []
    for source in sorted(sources, key=lambda r: r.shot_id):
        decisions = [
            d
            for d in current.cinematic.decisions
            if d.asset_id == source.asset_id
            and d.shot_id == source.shot_id
            and d.view is MASTER
            and not d.orientation
            and d.reference_id == ref.reference_id
            and d.image_sha256 == ref.sha256
            and d.observations == source.observations
        ]
        if (
            not source.reviewer.strip()
            or source.image_sha256 != ref.sha256
            or source.reference_version != ref.version
            or len(decisions) != 1
            or decisions[0].decision is not Suitability.REUSE
        ):
            return "Source review incomplete or inconsistent. Inspect independently.", ()
        eligible.append((source, decisions[0]))
    first, decision = eligible[0]
    drafts = []
    for criterion in (Criterion.IDENTITY, Criterion.GEOMETRY):
        matches = [o for r, _ in eligible for o in r.observations if o.criterion is criterion]
        if len(matches) != len(eligible) or any(
            o.finding is not Finding.PASS
            or o.shot_requirement.strip()
            or o.assessment_scope not in (None, AssessmentScope.ASSET_APPEARANCE)
            or o.affects_shot
            or o.affects_continuity
            or o.violates_explicit_requirement
            for o in matches
        ):
            continue
        drafts.append(
            VisualObservation(
                criterion=criterion,
                finding=Finding.PASS,
                assessment_scope=AssessmentScope.ASSET_APPEARANCE,
                explanation=matches[0].explanation,
                image_evidence=matches[0].image_evidence,
            )
        )
    if not drafts:
        return "", ()
    names = ", ".join(o.criterion.value for o in drafts)
    return (
        f"Check {names} from {first.shot_id} ({first.reviewer}, class {decision.classification}) "
        f"against this shot (class {item.classification}). Reassess framing, detail, static continuity and technical quality.",
        tuple(drafts),
    )


def inspection_draft(
    current: PreparationAssessment,
    item: CorrectionWorkItem,
    ref: ApprovedCoverage,
    measurements: str,
    *,
    existing: bool = False,
) -> InspectionDraft:
    pair = item.asset_id, item.shot_id
    name = next(
        (
            name
            for _, asset, name, _, valid, exempt in current.snapshot.binding_context
            if asset == item.asset_id and valid and not exempt and name
        ),
        item.asset_id,
    )
    role = f"{name} · {item.shot_id} · class {item.classification or '?'}"
    context = [role]
    for classification in current.planning.decisions:
        if (classification.asset_id, classification.shot_id) == pair:
            context.append(
                f"{classification.usage.value} ({classification.reviewer}) — {classification.reason}"
            )
    views = [v for v in current.planning.view_requests if (v.asset_id, v.shot_id) == pair]
    for v in views:
        context.append(
            f"{v.view or 'No dedicated viewpoint'} {v.orientation} ({v.reviewer}) — {v.reason}"
        )
    source, observations = ("", ()) if existing else _appearance(current, item, ref)
    if source:
        context.insert(0, source)
    if (
        not existing
        and item.view is MASTER
        and ref.view is MASTER
        and not item.orientation
        and len(views) == 1
        and views[0].view is None
        and not views[0].orientation
        and views[0].reason.strip()
        and views[0].reviewer.strip()
    ):
        observations += (
            VisualObservation(
                criterion=Criterion.VIEWPOINT,
                finding=Finding.NOT_APPLICABLE,
                explanation=("No dedicated viewpoint required. " + views[0].reason)[:2000],
                affects_shot=False,
                affects_continuity=False,
                violates_explicit_requirement=False,
                assessment_scope=AssessmentScope.ASSET_VIEWPOINT,
            ),
        )
    # These sentences describe an operator-selected Pass. Never infer one from measurements.
    angle = f"{item.view} {item.orientation}".strip()
    notes = {
        Criterion.IDENTITY: f"{name} is identifiable by its visible outline and distinguishing features in {ref.reference_id}.",
        Criterion.GEOMETRY: f"{name} has consistent visible proportions and contours without distortions.",
        Criterion.VIEWPOINT: f"The {angle} view of {name} shows the required features for {item.shot_id}.",
        Criterion.DETAIL: f"{role} — visible surface features remain legible at the required scale.",
        Criterion.CONTINUITY: f"{name} retains consistent markings, colours and proportions for {item.shot_id}.",
        Criterion.TECHNICAL: f"{measurements} No visible technical defect obscures {name} in {item.shot_id}.",
    }
    return InspectionDraft("\n".join(context), observations, notes)
