"""Advisory, shot-scoped reference demand and read-only approved coverage."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

from vscs.application.caps.asset_criticality import AssetCriticality, AssetCriticalityAssessment
from vscs.application.caps.production_criticality import (
    CriticalityReview,
    ProductionCriticalityAdapter,
    ProductionCriticalitySnapshot,
)
from vscs.application.caps.reference_library import ReferenceLibraryStore
from vscs.application.caps.reference_service import (
    CanonicalReferenceError,
    CanonicalReferenceService,
)
from vscs.application.caps.service import CAPError
from vscs.domain.caps import CanonicalReferenceStatus, CanonicalReferenceType
from vscs.domain.caps.production_contract import (
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceView,
)

POLICY = "W2.6.2-v1"
_APPROVED = {CanonicalReferenceLifecycle.APPROVED, CanonicalReferenceLifecycle.LOCKED}


class ReferenceAction(StrEnum):
    REUSE = "reuse"
    REQUIRED = "required_missing"
    REVIEW = "review"
    OPTIONAL = "optional_reuse_only"
    NONE = "no_visual_preparation"


@dataclass(frozen=True, slots=True)
class ApprovedCoverage:
    asset_id: str
    reference_id: str
    view: CanonicalReferenceView
    sha256: str
    version: str


@dataclass(frozen=True, slots=True)
class ViewRequest:
    """Explicit operator attribution of a shot-local view; not a geometry approval."""

    asset_id: str
    shot_id: str
    view: CanonicalReferenceView | None
    field: str
    excerpt: str
    reviewer: str
    reason: str
    orientation: str = ""


@dataclass(frozen=True, slots=True)
class ReferenceRequirement:
    asset_id: str
    shot_id: str
    classification: AssetCriticality | None
    view: CanonicalReferenceView | None
    action: ReferenceAction
    reason: str
    reference_ids: tuple[str, ...] = ()
    source_excerpt: str = ""
    orientation: str = ""


@dataclass(frozen=True, slots=True)
class ShotReferenceReport:
    snapshot_fingerprint: str
    fingerprint: str
    requirements: tuple[ReferenceRequirement, ...]
    coverage: tuple[ApprovedCoverage, ...]
    warnings: tuple[str, ...]
    scope_complete: bool = False


def _file_digest(root: Path, path: Path) -> str:
    resolved = (root / path).resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("Reference is not a project-local file")
    with resolved.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_approved_coverage(
    root: Path,
    references: CanonicalReferenceService,
    asset_ids: tuple[str, ...],
) -> tuple[tuple[ApprovedCoverage, ...], tuple[str, ...]]:
    """Read library overlay and copied database, never synchronize or approve."""
    root = root.resolve(strict=True)
    store = ReferenceLibraryStore(root)
    if not store.path.resolve().is_relative_to(root):
        raise ValueError("Reference library escapes project")
    entries = store.load().entries
    coverage: list[ApprovedCoverage] = []
    warnings: list[str] = []
    for asset_id in sorted(set(asset_ids)):
        active = tuple(
            entry
            for entry in entries
            if entry.asset_id == asset_id and entry.lifecycle in _APPROVED
        )
        masters = tuple(
            entry
            for entry in active
            if entry.family is CanonicalReferenceFamily.MASTER
            and entry.lifecycle is CanonicalReferenceLifecycle.LOCKED
        )
        if len(masters) != 1:
            warnings.append(f"{asset_id}: no unique locked MASTER in library")
            continue
        master = masters[0]
        try:
            cap = references.caps.get(asset_id)
            record = references.get(master.reference_record_id)
            if (
                record.cap_id != cap.id
                or record.status is not CanonicalReferenceStatus.APPROVED
                or record.reference_type is not CanonicalReferenceType.IMAGE
                or not record.locked
                or not master.approved_by
                or not record.approved_by
            ):
                raise ValueError("MASTER approval or identity is not current")
            digest = _file_digest(root, record.file_path)
            if master.source_sha256 and digest != master.source_sha256:
                raise ValueError("Locked MASTER source hash mismatch")
        except (CAPError, CanonicalReferenceError, OSError, ValueError):
            warnings.append(f"{asset_id}: MASTER record or file cannot be verified")
            continue
        coverage.append(
            ApprovedCoverage(asset_id, master.reference_id, master.view, digest, record.version)
        )
        for entry in active:
            if entry.family is CanonicalReferenceFamily.MASTER:
                continue
            try:
                derived = references.get(entry.reference_record_id)
                if (
                    entry.parent_reference_id != master.reference_id
                    or entry.source_master_version != record.version
                    or derived.cap_id != cap.id
                    or derived.status is not CanonicalReferenceStatus.APPROVED
                    or derived.reference_type is not CanonicalReferenceType.IMAGE
                    or not entry.approved_by
                    or not derived.approved_by
                ):
                    raise ValueError("Derived reference authority is not current")
                digest = _file_digest(root, derived.file_path)
            except (CanonicalReferenceError, OSError, ValueError):
                warnings.append(f"{entry.reference_id}: derived record or lineage unverified")
                continue
            coverage.append(
                ApprovedCoverage(asset_id, entry.reference_id, entry.view, digest, derived.version)
            )
    return (
        tuple(sorted(coverage, key=lambda item: (item.asset_id, item.reference_id))),
        tuple(sorted(warnings)),
    )


def _view_evidence(snapshot: ProductionCriticalitySnapshot, request: ViewRequest) -> bool:
    fields = dict(snapshot.shot_context).get(request.shot_id, ())
    return (
        request.view is not CanonicalReferenceView.MASTER
        and (request.view is not None or not request.orientation)
        and bool(request.reviewer.strip() and request.reason.strip() and request.excerpt.strip())
        and any(field == request.field and request.excerpt in text for field, text in fields)
    )


def _view_hints(snapshot: ProductionCriticalitySnapshot, shot_id: str) -> tuple[str, ...]:
    """Expose actual viewpoint wording, without assigning shot-wide angle to every asset."""
    fields = dict(snapshot.shot_context).get(shot_id, ())
    pattern = r"\b(?:three[- ]quarter|front[- ]left|front[- ]right|rear view|side view|close[- ]up|detail insert|orbit)\b"
    return tuple(
        f"{field}: {clause.strip()}"
        for field, text in fields
        for clause in re.split(r"[.!?;\n]+", text)
        if re.search(pattern, clause, re.IGNORECASE)
    )


def build_requirements(
    snapshot: ProductionCriticalitySnapshot,
    assessments: tuple[AssetCriticalityAssessment, ...],
    coverage: tuple[ApprovedCoverage, ...],
    view_requests: tuple[ViewRequest, ...] = (),
) -> tuple[ReferenceRequirement, ...]:
    """Apply per-shot classifications; never substitute the episode maximum."""
    requests: dict[tuple[str, str], list[ViewRequest]] = {}
    for request in view_requests:
        pair = (request.asset_id, request.shot_id)
        if not _view_evidence(snapshot, request) or any(
            existing.view is None
            or request.view is None
            or (existing.view is request.view and existing.orientation == request.orientation)
            for existing in requests.get(pair, [])
        ):
            raise ValueError("View request requires current unique shot evidence and review")
        requests.setdefault(pair, []).append(request)
    results: list[ReferenceRequirement] = []
    for assessment in assessments:
        asset_id = assessment.asset_id
        for shot_id in assessment.missing_shot_ids:
            results.append(
                ReferenceRequirement(
                    asset_id, shot_id, None, None, ReferenceAction.REVIEW, "Missing shot evidence"
                )
            )
        for shot in assessment.shots:
            shot_id = shot.evidence[0].shot_id
            classification = shot.classification
            pair = (asset_id, shot_id)
            views = requests.pop(pair, [])
            if classification is None or shot.conflicts:
                if views:
                    raise ValueError("Cannot attribute views to unresolved classification")
                results.append(
                    ReferenceRequirement(
                        asset_id,
                        shot_id,
                        None,
                        None,
                        ReferenceAction.REVIEW,
                        "Classification unresolved; do not generate",
                    )
                )
                continue
            if classification is AssetCriticality.CONTEXTUAL:
                if views:
                    raise ValueError("Context-only asset cannot require visual views")
                results.append(
                    ReferenceRequirement(
                        asset_id,
                        shot_id,
                        classification,
                        None,
                        ReferenceAction.NONE,
                        "Current non-visible context; no visual preparation for this shot",
                    )
                )
                continue
            masters = tuple(
                item.reference_id
                for item in coverage
                if item.asset_id == asset_id and item.view is CanonicalReferenceView.MASTER
            )
            background = classification is AssetCriticality.BACKGROUND
            action = (
                ReferenceAction.REUSE
                if masters
                else ReferenceAction.OPTIONAL
                if background and not views
                else ReferenceAction.REQUIRED
            )
            results.append(
                ReferenceRequirement(
                    asset_id,
                    shot_id,
                    classification,
                    CanonicalReferenceView.MASTER,
                    action,
                    "Reuse canonical identity before commissioning additional views",
                    masters,
                )
            )
            for request in views:
                if request.view is None:
                    continue
                ids = tuple(
                    item.reference_id
                    for item in coverage
                    if item.asset_id == asset_id and item.view is request.view
                )
                # A generic three-quarter view has no left/right guarantee.
                action = (
                    ReferenceAction.REVIEW
                    if request.orientation
                    else ReferenceAction.REUSE
                    if ids and masters
                    else ReferenceAction.REQUIRED
                )
                results.append(
                    ReferenceRequirement(
                        asset_id,
                        shot_id,
                        classification,
                        request.view,
                        action,
                        "Confirm exact orientation against approved images"
                        if request.orientation
                        else "Explicit shot-local reviewed viewpoint",
                        ids,
                        request.excerpt,
                        request.orientation,
                    )
                )
            if not views and classification in {AssetCriticality.HERO, AssetCriticality.FEATURED}:
                hints = _view_hints(snapshot, shot_id)
                if hints:
                    results.append(
                        ReferenceRequirement(
                            asset_id,
                            shot_id,
                            classification,
                            None,
                            ReferenceAction.REVIEW,
                            "Confirm whether shot-wide viewpoint applies to this asset; "
                            "do not create additional views without attribution",
                            source_excerpt="\n".join(hints),
                        )
                    )
    if requests:
        raise ValueError("View request is outside selected classified shot scope")
    return tuple(results)


def plan_shot_references(
    adapter: ProductionCriticalityAdapter,
    snapshot: ProductionCriticalitySnapshot,
    decisions: tuple[CriticalityReview, ...],
    view_requests: tuple[ViewRequest, ...],
    source_root: Path,
    references: CanonicalReferenceService,
) -> ShotReferenceReport:
    assessments = adapter.review(snapshot, decisions)
    visible = tuple(
        item.asset_id
        for item in assessments
        if any(
            shot.classification is not None
            and shot.classification is not AssetCriticality.CONTEXTUAL
            for shot in item.shots
        )
    )
    coverage, warnings = read_approved_coverage(source_root, references, visible)
    report = reference_report_for_coverage(
        snapshot, assessments, decisions, view_requests, coverage, warnings
    )
    adapter.assert_fresh(snapshot)
    if (coverage, warnings) != read_approved_coverage(source_root, references, visible):
        raise ValueError("Reference coverage changed during assessment")
    return report


def reference_report_for_coverage(
    snapshot: ProductionCriticalitySnapshot,
    assessments: tuple[AssetCriticalityAssessment, ...],
    decisions: tuple[CriticalityReview, ...],
    view_requests: tuple[ViewRequest, ...],
    coverage: tuple[ApprovedCoverage, ...],
    warnings: tuple[str, ...],
) -> ShotReferenceReport:
    """Reconstruct an exact report identity from explicitly supplied verified evidence."""
    requirements = build_requirements(snapshot, assessments, coverage, view_requests)
    payload = [
        POLICY,
        snapshot.fingerprint,
        [asdict(item) for item in decisions],
        [asdict(item) for item in view_requests],
        [asdict(item) for item in requirements],
        [asdict(item) for item in coverage],
        warnings,
    ]
    fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return ShotReferenceReport(snapshot.fingerprint, fingerprint, requirements, coverage, warnings)
