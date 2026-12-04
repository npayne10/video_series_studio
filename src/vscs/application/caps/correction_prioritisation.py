"""Prioritize current cinematic findings without granting correction authority."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from vscs.application.caps.asset_criticality import AssetCriticality
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicDecision,
    CinematicReport,
    Criterion,
    Finding,
    Suitability,
)
from vscs.application.caps.shot_reference_requirements import ShotReferenceReport
from vscs.domain.caps import CanonicalReferenceView

POLICY = "W2.6.4-v1"


class Priority(StrEnum):
    BLOCKING = "P0"
    HIGH = "P1"
    MODERATE = "P2"
    LOW = "P3"
    NEGLIGIBLE = "P4"


class WorkAction(StrEnum):
    PREPARE = "investigate_required_coverage"
    CORRECT = "resolve_material_defect"
    REVIEW = "obtain_missing_evidence"
    DEFER = "defer_minor_refinement"
    REUSE = "reuse_reviewed_reference"
    NONE = "no_work"


class GenerationRisk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CorrectionEstimate(BaseModel):
    """Optional human estimate, not a quote, budget or execution authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset_id: str
    shot_id: str
    view: CanonicalReferenceView | None
    orientation: str = ""
    reviewer: str = Field(min_length=1)
    basis: str = Field(min_length=12, max_length=2000)
    effort_minutes: int | None = Field(default=None, ge=0)
    estimated_cost_usd_cents: int | None = Field(default=None, ge=0)
    generation_risk: GenerationRisk | None = None
    previous_attempts: int | None = Field(default=None, ge=0)


class CorrectionEstimateFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cinematic_report_fingerprint: str
    estimates: tuple[CorrectionEstimate, ...]


@dataclass(frozen=True, slots=True)
class CorrectionWorkItem:
    asset_id: str
    shot_id: str
    classification: AssetCriticality | None
    view: CanonicalReferenceView | None
    orientation: str
    reference_id: str | None
    image_sha256: str
    priority: Priority
    action: WorkAction
    reasons: tuple[str, ...]
    deferred_minor_findings: tuple[str, ...]
    shot_duration_seconds: int | None
    alternative_reference_ids: tuple[str, ...]
    estimate: CorrectionEstimate | None
    next_step: str


@dataclass(frozen=True, slots=True)
class CorrectionPriorityReport:
    cinematic_report_fingerprint: str
    reference_report_fingerprint: str
    fingerprint: str
    items: tuple[CorrectionWorkItem, ...]
    scope_complete: bool = False
    advisory_only: bool = True
    execution_authorized: bool = False


def _key(
    item: CinematicDecision | CorrectionEstimate,
) -> tuple[str, str, CanonicalReferenceView | None, str]:
    return item.asset_id, item.shot_id, item.view, item.orientation


def _policy(decision: CinematicDecision) -> tuple[Priority, WorkAction, str]:
    if decision.decision is Suitability.PREPARATION:
        return (
            Priority.BLOCKING,
            WorkAction.PREPARE,
            "Check existing registration and approval before commissioning new references.",
        )
    if decision.decision is Suitability.CORRECT:
        material = tuple(
            item
            for item in decision.observations
            if item.finding is not Finding.UNKNOWN
            and (
                item.finding is Finding.MATERIAL
                or item.affects_shot is True
                or item.affects_continuity is True
                or item.violates_explicit_requirement is True
            )
        )
        if not material or not decision.reference_id or not decision.image_sha256:
            raise ValueError("Correction requires confirmed image-bound material evidence")
        blocking = any(
            item.affects_continuity is True
            or item.violates_explicit_requirement is True
            or item.criterion in {Criterion.IDENTITY, Criterion.CONTINUITY, Criterion.TECHNICAL}
            or (
                item.criterion is Criterion.VIEWPOINT
                and decision.view is not CanonicalReferenceView.MASTER
            )
            for item in material
        )
        return (
            Priority.BLOCKING if blocking else Priority.HIGH,
            WorkAction.CORRECT,
            "Review approved alternatives and the smallest governed repair; do not retry blindly.",
        )
    if decision.decision is Suitability.REVIEW:
        return (
            Priority.MODERATE,
            WorkAction.REVIEW,
            "Resolve uncertainty by inspecting current evidence; no correction is yet justified.",
        )
    if decision.decision is Suitability.REUSE:
        if decision.deferred_minor_findings:
            return (
                Priority.LOW,
                WorkAction.DEFER,
                "Reuse the reviewed reference; defer nonmaterial refinements.",
            )
        return Priority.NEGLIGIBLE, WorkAction.REUSE, "Reuse within the reviewed shot scope."
    if decision.decision is Suitability.OPTIONAL:
        return Priority.LOW, WorkAction.NONE, "Avoid dedicated optional background preparation."
    if decision.decision is Suitability.NONE:
        return Priority.NEGLIGIBLE, WorkAction.NONE, "No visual preparation for this shot."
    raise ValueError("Unsupported cinematic decision")


def _sort_key(
    item: CorrectionWorkItem,
) -> tuple[str, str, int, float, int, float, float, str, str, str, str]:
    # Cost/risk/attempts only break ties AFTER priority and prominence.
    # Unknown estimates are not free, and shot runtime is not screen time.
    estimate = item.estimate
    risk = estimate.generation_risk if estimate else None
    return (
        item.priority.value,
        item.classification.value if item.classification else "Z",
        -(item.shot_duration_seconds or 0),
        estimate.previous_attempts
        if estimate and estimate.previous_attempts is not None
        else float("inf"),
        {GenerationRisk.LOW: 0, GenerationRisk.MEDIUM: 1, GenerationRisk.HIGH: 2}[risk]
        if risk is not None
        else 3,
        estimate.estimated_cost_usd_cents
        if estimate and estimate.estimated_cost_usd_cents is not None
        else float("inf"),
        estimate.effort_minutes
        if estimate and estimate.effort_minutes is not None
        else float("inf"),
        item.asset_id,
        item.shot_id,
        item.view.value if item.view else "",
        item.orientation,
    )


def prioritize_corrections(
    cinematic: CinematicReport,
    references: ShotReferenceReport,
    shot_durations: dict[str, int],
    estimate_file: CorrectionEstimateFile | None = None,
) -> CorrectionPriorityReport:
    """Use freshly recomputed reports; never load an arbitrary saved decision as authority."""
    if cinematic.reference_report_fingerprint != references.fingerprint:
        raise ValueError("Cinematic and reference evidence revisions differ")
    expected = {
        (item.asset_id, item.shot_id, item.view, item.orientation): item
        for item in references.requirements
    }
    actual = {_key(item): item for item in cinematic.decisions}
    if (
        len(expected) != len(references.requirements)
        or len(actual) != len(cinematic.decisions)
        or expected.keys() != actual.keys()
    ):
        raise ValueError("Cinematic decisions do not uniquely match current requirements")
    if any(
        actual[key].classification != requirement.classification
        for key, requirement in expected.items()
    ):
        raise ValueError("Cinematic classification changed")
    if any(type(seconds) is not int or seconds <= 0 for seconds in shot_durations.values()):
        raise ValueError("Shot durations must be positive integers")
    estimates: dict[tuple[str, str, CanonicalReferenceView | None, str], CorrectionEstimate] = {}
    if estimate_file is not None:
        if estimate_file.cinematic_report_fingerprint != cinematic.fingerprint:
            raise ValueError("Correction estimates belong to a different cinematic report")
        for estimate in estimate_file.estimates:
            key = _key(estimate)
            if key in estimates or key not in expected:
                raise ValueError("Duplicate or out-of-scope correction estimate")
            if not estimate.reviewer.strip() or not estimate.basis.strip():
                raise ValueError("Correction estimate requires reviewed provenance")
            estimates[key] = estimate
    items: list[CorrectionWorkItem] = []
    for decision in cinematic.decisions:
        priority, action, next_step = _policy(decision)
        supplied = estimates.get(_key(decision))
        if supplied is not None and action not in {WorkAction.PREPARE, WorkAction.CORRECT}:
            raise ValueError("Estimates cannot commission unconfirmed or optional corrections")
        alternatives = (
            tuple(
                sorted(
                    item.reference_id
                    for item in references.coverage
                    if item.asset_id == decision.asset_id
                    and item.reference_id != decision.reference_id
                )
            )
            if action in {WorkAction.CORRECT, WorkAction.REVIEW, WorkAction.PREPARE}
            else ()
        )
        items.append(
            CorrectionWorkItem(
                asset_id=decision.asset_id,
                shot_id=decision.shot_id,
                classification=decision.classification,
                view=decision.view,
                orientation=decision.orientation,
                reference_id=decision.reference_id,
                image_sha256=decision.image_sha256,
                priority=priority,
                action=action,
                reasons=decision.reasons,
                deferred_minor_findings=decision.deferred_minor_findings,
                shot_duration_seconds=shot_durations.get(decision.shot_id),
                alternative_reference_ids=alternatives,
                estimate=supplied,
                next_step=next_step,
            )
        )
    ordered = tuple(sorted(items, key=_sort_key))
    payload = json.dumps(
        [
            POLICY,
            cinematic.fingerprint,
            references.fingerprint,
            [asdict(item) for item in ordered],
        ],
        default=lambda value: value.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
    )
    fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return CorrectionPriorityReport(
        cinematic.fingerprint, references.fingerprint, fingerprint, ordered
    )
