"""Shot-specific cinematic suitability, independent of canonical approval.

Only explicit, image-bound human observations can establish suitability.
No score or minor-defect exemption overrides a material shot requirement.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from vscs.application.caps.asset_criticality import AssetCriticality
from vscs.application.caps.shot_reference_requirements import (
    ApprovedCoverage,
    ReferenceAction,
    ReferenceRequirement,
    ShotReferenceReport,
)
from vscs.domain.caps import CanonicalReferenceView

POLICY = "W2.6.3-v1"


class Criterion(StrEnum):
    IDENTITY = "identity"
    GEOMETRY = "geometry"
    VIEWPOINT = "viewpoint"
    DETAIL = "detail"
    CONTINUITY = "continuity"
    TECHNICAL = "technical"


class AssessmentScope(StrEnum):
    ASSET_APPEARANCE = "asset_appearance"
    ASSET_VIEWPOINT = "asset_viewpoint"
    STATIC_CONTINUITY = "static_continuity"
    TECHNICAL = "technical"
    SCENE_COMPOSITION = "scene_composition"
    VIDEO_TEMPORAL = "video_temporal"
    UNRESOLVED = "unresolved"


class Finding(StrEnum):
    PASS = "pass"
    MINOR = "minor"
    MATERIAL = "material"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class Suitability(StrEnum):
    REUSE = "reuse_recommended"
    REVIEW = "review_required"
    CORRECT = "material_correction_required"
    PREPARATION = "reference_preparation_required"
    OPTIONAL = "optional_no_dedicated_preparation"
    NONE = "no_visual_preparation"


class VisualObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    criterion: Criterion
    finding: Finding
    explanation: str = Field(min_length=12, max_length=2000)
    shot_requirement: str = ""
    # A minor imperfection must be explicitly assessed for visible impact.
    affects_shot: bool | None = None
    affects_continuity: bool | None = None
    violates_explicit_requirement: bool | None = None
    assessment_scope: AssessmentScope | None = None
    image_evidence: str = ""


class CinematicReview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_id: str
    shot_id: str
    view: CanonicalReferenceView | None
    orientation: str = ""
    reference_id: str
    image_sha256: str
    reference_version: str
    reviewer: str = Field(min_length=1)
    observations: tuple[VisualObservation, ...]
    proposal_fingerprint: str = ""
    proposal_provider: str = ""


class CinematicReviewFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reference_report_fingerprint: str
    reviews: tuple[CinematicReview, ...]


@dataclass(frozen=True, slots=True)
class CinematicDecision:
    asset_id: str
    shot_id: str
    classification: AssetCriticality | None
    view: CanonicalReferenceView | None
    orientation: str
    reference_id: str | None
    decision: Suitability
    reasons: tuple[str, ...]
    deferred_minor_findings: tuple[str, ...] = ()
    reviewer: str = ""
    image_sha256: str = ""
    observations: tuple[VisualObservation, ...] = ()


@dataclass(frozen=True, slots=True)
class CinematicReport:
    reference_report_fingerprint: str
    fingerprint: str
    decisions: tuple[CinematicDecision, ...]
    scope_complete: bool = False
    advisory_only: bool = True


def _key(
    item: ReferenceRequirement | CinematicReview,
) -> tuple[str, str, CanonicalReferenceView | None, str]:
    return item.asset_id, item.shot_id, item.view, item.orientation


def _bound_reference(
    requirement: ReferenceRequirement,
    review: CinematicReview,
    coverage: tuple[ApprovedCoverage, ...],
) -> ApprovedCoverage:
    matches = tuple(
        item
        for item in coverage
        if item.asset_id == requirement.asset_id and item.reference_id == review.reference_id
    )
    if len(matches) != 1:
        raise ValueError("Review must identify a unique approved reference for this asset")
    reference = matches[0]
    if (
        reference.sha256 != review.image_sha256
        or reference.version != review.reference_version
        or not review.reviewer.strip()
    ):
        raise ValueError("Cinematic review is stale or lacks reviewer identity")
    # A reviewed orientation may reuse a MASTER or other approved view. No
    # substitute is allowed for the MASTER identity requirement itself.
    if requirement.view is CanonicalReferenceView.MASTER:
        if reference.view is not CanonicalReferenceView.MASTER:
            raise ValueError("MASTER requirement must use the approved MASTER")
    elif (
        requirement.action is ReferenceAction.REUSE
        and reference.reference_id not in requirement.reference_ids
    ):
        raise ValueError("Review reference is outside required approved coverage")
    if requirement.action in {ReferenceAction.NONE, ReferenceAction.OPTIONAL}:
        raise ValueError("No dedicated visual review required for this requirement")
    if requirement.classification is None or requirement.action is ReferenceAction.REQUIRED:
        raise ValueError("Unresolved classification or missing coverage cannot be waived")
    if requirement.view is None:
        raise ValueError("Unattributed viewpoint requires planning review, not image acceptance")
    return reference


def _evaluate(requirement: ReferenceRequirement, review: CinematicReview) -> CinematicDecision:
    observations = {item.criterion: item for item in review.observations}
    if len(observations) != len(review.observations):
        raise ValueError("Duplicate cinematic criteria")
    material: list[str] = []
    unresolved: list[str] = []
    minor: list[str] = []
    for criterion in Criterion:
        item = observations.get(criterion)
        if item is None or item.finding is Finding.UNKNOWN:
            unresolved.append(f"{criterion.value}: no verified observation")
            continue
        if not item.explanation.strip():
            raise ValueError("Observation requires substantive evidence")
        impacts = (item.affects_shot, item.affects_continuity, item.violates_explicit_requirement)
        if item.finding is Finding.MATERIAL or any(value is True for value in impacts):
            material.append(f"{criterion.value}: {item.explanation}")
            continue
        if item.finding is Finding.PASS:
            continue
        if any(value is not False for value in impacts):
            unresolved.append(f"{criterion.value}: impact not explicitly assessed")
            continue
        if item.finding is Finding.NOT_APPLICABLE:
            # Identity and technical viability must always be checked. A
            # required viewpoint cannot be excluded from its own review.
            if criterion in {Criterion.IDENTITY, Criterion.TECHNICAL} or (
                criterion is Criterion.VIEWPOINT
                and requirement.view is not CanonicalReferenceView.MASTER
            ):
                unresolved.append(f"{criterion.value}: mandatory observation")
            elif criterion is Criterion.CONTINUITY:
                unresolved.append("continuity: must be assessed even for isolated shots")
            continue
        strict = requirement.classification is AssetCriticality.HERO
        if criterion in {Criterion.IDENTITY, Criterion.TECHNICAL} or (
            criterion is Criterion.VIEWPOINT
            and requirement.view is not CanonicalReferenceView.MASTER
        ):
            unresolved.append(f"{criterion.value}: confirm suitability, not minor waiver")
        elif strict and criterion in {Criterion.GEOMETRY, Criterion.DETAIL, Criterion.CONTINUITY}:
            unresolved.append(f"{criterion.value}: hero asset requires explicit pass")
        else:
            minor.append(f"{criterion.value}: {item.explanation}")
    if material:
        decision = Suitability.CORRECT
        reasons = tuple(material + unresolved)
    elif unresolved:
        decision = Suitability.REVIEW
        reasons = tuple(unresolved)
    else:
        decision = Suitability.REUSE
        reasons = ("Explicit observations support reference reuse within its shot scope",)
    return CinematicDecision(
        requirement.asset_id,
        requirement.shot_id,
        requirement.classification,
        requirement.view,
        requirement.orientation,
        review.reference_id,
        decision,
        reasons,
        tuple(minor),
        review.reviewer,
        review.image_sha256,
        review.observations,
    )


def assess_cinematic(
    report: ShotReferenceReport,
    review_file: CinematicReviewFile | None = None,
) -> CinematicReport:
    """Evaluate fresh requirements and optional explicit operator observations."""
    reviews: dict[tuple[str, str, CanonicalReferenceView | None, str], CinematicReview] = {}
    if review_file is not None:
        if review_file.reference_report_fingerprint != report.fingerprint:
            raise ValueError("Cinematic review belongs to a different reference report")
        for review in review_file.reviews:
            key = _key(review)
            if key in reviews:
                raise ValueError("Duplicate cinematic review for a shot requirement")
            reviews[key] = review
    decisions: list[CinematicDecision] = []
    for requirement in report.requirements:
        submitted_review = reviews.pop(_key(requirement), None)
        if submitted_review is not None:
            _bound_reference(requirement, submitted_review, report.coverage)
            decisions.append(_evaluate(requirement, submitted_review))
            continue
        action = requirement.action
        if action is ReferenceAction.NONE:
            decision = Suitability.NONE
        elif action is ReferenceAction.OPTIONAL:
            decision = Suitability.OPTIONAL
        elif action is ReferenceAction.REQUIRED:
            decision = Suitability.PREPARATION
        else:
            decision = Suitability.REVIEW
        reason = (
            "Approved coverage is not proof of cinematic suitability; inspect actual image"
            if action is ReferenceAction.REUSE
            else requirement.reason
        )
        decisions.append(
            CinematicDecision(
                requirement.asset_id,
                requirement.shot_id,
                requirement.classification,
                requirement.view,
                requirement.orientation,
                None,
                decision,
                (reason,),
            )
        )
    if reviews:
        raise ValueError("Cinematic review is outside current shot requirements")
    payload = json.dumps(
        [
            POLICY,
            report.fingerprint,
            review_file.model_dump(mode="json") if review_file else None,
        ],
        sort_keys=True,
        ensure_ascii=False,
    )
    fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return CinematicReport(report.fingerprint, fingerprint, tuple(decisions))
