"""Bind generated openings to the existing governed ReferencePlan approval gate."""

from __future__ import annotations

import json
from pathlib import Path

from vscs.application.acpp.reference_roles import (
    ReferenceClass,
    ReferencePriority,
    ReferenceRole,
    ShotReference,
)
from vscs.application.governed_reference_plan_source import GovernedReferencePlanSource
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
    SuitabilityReviewTarget,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    ShotOpeningCandidateError,
    ShotOpeningCandidateService,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningPreparationService,
)
from vscs.application.production_package import ProductionPackage


def is_generated_opening_path(path: str | Path) -> bool:
    """Recognize the dedicated namespace even when a candidate is relabelled."""
    return "opening candidates" in {
        part.casefold() for part in Path(str(path).replace("\\", "/")).parts
    }


def validate_generated_opening(
    package: ProductionPackage,
    target: SuitabilityReviewTarget,
    reference: ShotReference,
    reviewed_by: str,
    review_note: str,
    authoring: GovernedReferenceSuitabilityAuthoringService,
    source: GovernedReferencePlanSource,
) -> None:
    """Fail closed on stale intent, tampered bytes, missing human review or wrong role."""
    root = authoring.project_directory.resolve(strict=True)
    path = Path(reference.source_path)
    if not path.is_absolute():
        path = root / path
    if not is_generated_opening_path(path) and not is_generated_opening_path(path.resolve()):
        return
    if (
        reference.role is not ReferenceRole.START_FRAME_REFERENCE
        or reference.reference_class is not ReferenceClass.SHOT_COMPOSITE
        or reference.priority is not ReferencePriority.REQUIRED
        or reference.asset_id
        or reference.canonical_source_id
        or not reference.provider_ready
        or target.profile_id not in reference.provider_profiles
        or not reference.coverage.required_features_visible
        or not reference.coverage.identity_visible
        or not reference.coverage.full_required_asset_visible
        or not reviewed_by.strip()
        or not review_note.strip()
    ):
        raise ShotOpeningCandidateError(
            "Generated opening requires a named human review, notes and explicit required "
            "Shot-composite visibility, identity and completeness approval"
        )
    request = ShotOpeningPreparationService(None, source, authoring).prepare_for_package(
        package, target
    )
    try:
        manifest = path.parent / "attempt.json"
        if manifest.is_symlink() or manifest.is_junction() or not manifest.is_file():
            raise ValueError("Missing current attempt")
        payload = json.loads(manifest.read_text(encoding="utf-8"))
        configuration = OpeningImageConfiguration(**payload["provider"])
        candidate = ShotOpeningCandidateService.inspect_current_request(
            request, configuration, path.parent.name
        )
        if (
            candidate.image_path != path
            or reference.file_checksum != candidate.sha256
            or (reference.width, reference.height) != (candidate.width, candidate.height)
        ):
            raise ValueError("Candidate is not the exact reviewed attempt")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ShotOpeningCandidateError(
            "Generated opening attempt is stale, incomplete or changed; prepare/review again"
        ) from exc
    declared = {
        item.strip().upper()
        for item in (
            *reference.contains_subjects,
            *reference.contains_props,
            *reference.contains_environments,
        )
    }
    if not set(request.required_asset_ids) <= declared <= set(request.opening_asset_ids):
        raise ShotOpeningCandidateError(
            "Opening review must identify every required frame-zero asset and no later-only asset"
        )
