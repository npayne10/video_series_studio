"""Read-only proposals for recurring canonical references. Never copies consent."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from vscs.application.acpp.reference_roles import ReferenceRole
from vscs.application.cinematic_reveal import formation_end
from vscs.application.continuity_compiler import ContinuityCompilerService
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
    SuitabilityReviewTarget,
)
from vscs.application.production_execution.shot_boundary_keyframes import GovernedShotBoundaryStore
from vscs.application.production_package import ProductionPackage, ProductionPackageService
from vscs.application.timed_asset_presence import TimedAssetKind, TimedAssetPresencePlan
from vscs.application.timed_asset_presence_authoring import TimedAssetPresenceAuthoringService


@dataclass(frozen=True)
class Reuse:
    source: str
    digest: str
    framing: str
    coverage: str
    features: bool
    identity: bool
    complete: bool


@dataclass(frozen=True)
class Advice:
    boundary: str
    timing: str
    roles: dict[str, ReferenceRole]
    history: dict[str, tuple[Reuse, ...]]
    issues: dict[str, str]
    fingerprint: str


def cinematic_roles(
    plan: TimedAssetPresencePlan, carried: set[str]
) -> tuple[dict[str, ReferenceRole], str]:
    ships = [row for row in plan.presences if row.asset_kind is TimedAssetKind.SHIP]
    opening = {row.asset_id for row in ships if row.from_frame == 0}
    roles = {}
    notes = []
    for row in ships:
        if not row.from_frame or row.introduction.value != "reveal":
            continue
        end = formation_end(row)
        if end is not None:
            roles[row.asset_id] = ReferenceRole.GROUP_IDENTITY
            notes.append(
                f"{row.asset_id} · one design for multiple ships · absent at opening · reveal {row.from_frame}\u2013{end} · review count and spacing in the guide"
            )
        else:
            roles[row.asset_id] = ReferenceRole.SECONDARY_IDENTITY
            notes.append(f"{row.asset_id} · absent at opening · visible from {row.from_frame}")
    if roles and len(opening) == 1 and opening <= carried:
        lead = next(iter(opening))
        roles[lead] = ReferenceRole.PRIMARY_IDENTITY
        notes.insert(0, f"{lead} · continuing lead vessel")
    return roles, " | ".join(notes)


def compatible(
    record: dict[str, Any],
    raw: str,
    target: SuitabilityReviewTarget,
    key: str,
    path: Path,
    checksum: str,
    width: int,
    height: int,
    subject: str,
) -> Reuse:
    """Verify the exact reviewed file, resolved row and provider scope together."""
    provenance = record["provenance"]
    plan = record["reference_plan"]
    shot = record["shot_id"]
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if (
        provenance.get("source") != "live-explicit-suitability"
        or provenance.get("suitability_file_checksum") != digest
    ):
        raise ValueError("review changed or missing provenance")
    review = json.loads(raw)
    if review["shot_id"] != shot or plan["status"] != "passed" or plan.get("shot_id", shot) != shot:
        raise ValueError("no passing shot review")
    if (
        not target.provider_id
        or review["target"] != asdict(target)
        or plan["target"] != review["target"]
    ):
        raise ValueError("provider or target differs")
    matches = [
        ref
        for ref in review["references"]
        if ref.get("asset_id") == key
        and ref.get("reference_class") == "canonical_master"
        and Path(ref["source_path"]).resolve() == path
    ]
    if len(matches) != 1:
        raise ValueError("missing or conflicting MASTER")
    ref = matches[0]
    resolved = [r for r in plan["references"] if r.get("reference_id") == ref["reference_id"]]
    if (
        len(resolved) != 1
        or any(
            resolved[0].get(k) != ref[k]
            for k in (
                "asset_id",
                "canonical_source_id",
                "reference_class",
                "role",
                "priority",
                "coverage",
                "provider_ready",
                "provider_profiles",
                "file_checksum",
                "width",
                "height",
            )
        )
        or Path(resolved[0]["source_path"]).resolve() != path
    ):
        raise ValueError("resolved reference differs")
    if (
        not checksum
        or ref["file_checksum"] != checksum
        or (ref["width"], ref["height"]) != (width, height)
        or min(width, height) <= 0
    ):
        raise ValueError("image changed")
    if (
        ref["canonical_source_id"] != key
        or ref["subject_type"] != subject
        or ref["provider_ready"] is not True
        or target.profile_id not in ref["provider_profiles"]
    ):
        raise ValueError("incompatible identity or readiness")
    if any(
        set(ref.get(k, ())) - {key}
        for k in ("contains_subjects", "contains_props", "contains_environments")
    ):
        raise ValueError("composition coverage is shot-specific")
    cov = ref["coverage"]
    if any(
        not isinstance(cov[k], bool)
        for k in ("identity_visible", "required_features_visible", "full_required_asset_visible")
    ) or any(
        not isinstance(cov[k], str) or cov[k] in ("", "unknown")
        for k in ("framing_type", "coverage")
    ):
        raise ValueError("incomplete review")
    return Reuse(
        shot,
        digest,
        cov["framing_type"],
        cov["coverage"],
        cov["required_features_visible"],
        cov["identity_visible"],
        cov["full_required_asset_visible"],
    )


def discover(
    packages: ProductionPackageService,
    authoring: GovernedReferenceSuitabilityAuthoringService,
    package: ProductionPackage,
    target: SuitabilityReviewTarget,
    masters: dict[str, tuple[Path, str, int, int, str]],
    fps: int,
) -> Advice:
    if not packages.is_current(package):
        raise ValueError("Production package changed. Reopen the review.")
    store = authoring.suitability.store
    root = authoring.project_directory.resolve()
    previous, carried = ContinuityCompilerService(authoring.projects, packages).reveal_predecessor(
        package
    )
    boundary = ""
    if previous:
        boundaries = GovernedShotBoundaryStore(root)
        if boundaries.current_closing(previous.shot_id):
            frame = boundaries.require_current_closing(previous.shot_id)
            boundary = f"{previous.shot_id} · verified closing frame {frame.frame_index} · {frame.boundary_id}"
        else:
            boundary = f"{previous.shot_id} · no published closing frame"
    roles: dict[str, ReferenceRole] = {}
    timing = ""
    if package.timed_asset_presence:
        plan = TimedAssetPresencePlan.from_dict(package.timed_asset_presence)
        if plan.shot_id != package.shot_id:
            raise ValueError("Timing belongs to a different shot")
        roles, timing = cinematic_roles(plan, carried)
    elif package.action_performance and package.validation.get("action_performance_complete"):
        service = TimedAssetPresenceAuthoringService(packages, store)
        proposal = service.reveal_proposal(
            service.default_context(package.shot_id, frames_per_second=fps)
        )
        if proposal:
            roles, timing = cinematic_roles(proposal.plan, carried)
            timing = "Proposed timing · " + timing
    history: dict[str, tuple[Reuse, ...]] = {}
    issues: dict[str, str] = {}
    records = store.review_history(package.shot_id)
    for record in records:
        shot = record["shot_id"]
        keys = {
            asset_id
            for row in record["reference_plan"]["references"]
            if isinstance(row, dict) and isinstance(asset_id := row.get("asset_id"), str)
        } & masters.keys()
        if not keys:
            continue
        earlier = packages.current_package(shot)
        if earlier is None:
            continue
        raw = (
            authoring.review_file(shot).read_text(encoding="utf-8")
            if authoring.review_file(shot).is_file()
            else ""
        )
        candidates = {
            (r.asset_id, Path(r.source_path).resolve())
            for r in authoring.candidates_for_package(earlier)
            if not r.supplementary
        }
        for key in keys:
            path, checksum, width, height, subject = masters[key]
            try:
                if not path.is_relative_to(root) or (key, path) not in candidates:
                    raise ValueError("canonical source changed")
                match = compatible(record, raw, target, key, path, checksum, width, height, subject)
                if any(
                    (old.framing, old.coverage, old.features, old.identity, old.complete)
                    != (
                        match.framing,
                        match.coverage,
                        match.features,
                        match.identity,
                        match.complete,
                    )
                    for old in history.get(key, ())
                ):
                    raise ValueError("conflicting historical coverage")
                history[key] = (*history.get(key, ()), match)
            except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
                issues.setdefault(key, f"{shot} · {exc}")
    for key in issues:
        history.pop(key, None)
    return Advice(boundary, timing, roles, history, issues, package.package_fingerprint)
