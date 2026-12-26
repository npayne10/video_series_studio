from __future__ import annotations

from pathlib import Path

import pytest

from vscs.application.acpp.reference_roles import (
    ReferenceClass,
    ReferencePriority,
    ReferenceRole,
    ReferenceSubjectType,
)
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringError,
    SuitabilityReferenceReview,
    SuitabilityReviewTarget,
)
from vscs.application.governed_reference_suitability_review import (
    GovernedReferenceSuitabilityReviewService,
)
from vscs.application.production_package import (
    ProductionPackage,
    ProductionPackageProvenance,
    ProductionPackageStatus,
)


class _Projects:
    def __init__(self, root: Path) -> None:
        self.project_directory = root


def _package() -> ProductionPackage:
    assets = (
        {
            "production": {
                "asset_id": "CAP-CHR-003",
                "category": "character",
                "role": "Dialogue Speaker",
                "canonical_reference": "assets/sandra.png",
            }
        },
        {
            "production": {
                "asset_id": "CAP-CHR-001",
                "category": "character",
                "role": "Supporting Character",
                "canonical_reference": "assets/james.png",
            }
        },
        {
            "production": {
                "asset_id": "CAP-LOC-008",
                "category": "location",
                "role": "Location",
                "canonical_reference": "assets/bridge.png",
            }
        },
    )
    references = tuple(
        {
            "asset_id": item["production"]["asset_id"],
            "canonical_reference": item["production"]["canonical_reference"],
        }
        for item in assets
    )
    return ProductionPackage(
        package_id="PP-SHT-002",
        shot_id="EP-001-SCN-001-SHT-002",
        schema_version="1.0",
        source_fingerprint="source",
        package_fingerprint="package",
        provenance=ProductionPackageProvenance("PIP", "source", "PRV", "review"),
        story_context={},
        shot={},
        assets=assets,
        camera={},
        lighting={},
        environment={},
        action_performance={},
        continuity={},
        style={},
        dialogue=(),
        effects=(),
        references=references,
        universal_description={},
        provider_outputs={},
        validation={},
        status=ProductionPackageStatus.COMPILING,
    )


def _review(
    source: Path,
    *,
    asset_id: str | None = None,
    role: ReferenceRole = ReferenceRole.SCENE_COMPOSITION_ANCHOR,
    contains_subjects: tuple[str, ...] = (),
    contains_environments: tuple[str, ...] = (),
) -> SuitabilityReferenceReview:
    return SuitabilityReferenceReview(
        reference_id=f"REF-{asset_id or 'COMPOSITION'}",
        asset_id=asset_id,
        role=role,
        reference_class=(
            ReferenceClass.CANONICAL_MASTER if asset_id else ReferenceClass.SHOT_COMPOSITE
        ),
        subject_type=(
            ReferenceSubjectType.CHARACTER if asset_id else ReferenceSubjectType.MULTI_SUBJECT_SCENE
        ),
        priority=ReferencePriority.REQUIRED,
        source_path=str(source),
        canonical_source_id=asset_id,
        label="Reviewed reference",
        width=1280,
        height=720,
        provider_ready=True,
        provider_profiles=("production-video-16x9",),
        framing_type="shot_composition",
        coverage="full_required_scene",
        required_features_visible=True,
        identity_visible=True,
        full_required_asset_visible=True,
        contains_subjects=contains_subjects,
        contains_environments=contains_environments,
    )


def test_approval_requires_every_governed_visual_asset_to_be_covered(tmp_path: Path) -> None:
    package = _package()
    source = tmp_path / "composition.png"
    source.write_bytes(b"composition")
    service = GovernedReferenceSuitabilityReviewService(_Projects(tmp_path))  # type: ignore[arg-type]

    with pytest.raises(
        GovernedReferenceSuitabilityAuthoringError,
        match="CAP-CHR-001, CAP-LOC-008",
    ):
        service.approve_and_resolve(
            package,
            target=SuitabilityReviewTarget(),
            references=(_review(source, contains_subjects=("CAP-CHR-003",)),),
        )


def test_approval_rejects_reversed_direct_character_identity_roles(tmp_path: Path) -> None:
    package = _package()
    sandra = tmp_path / "sandra.png"
    james = tmp_path / "james.png"
    bridge = tmp_path / "bridge.png"
    for path in (sandra, james, bridge):
        path.write_bytes(path.name.encode("utf-8"))
    service = GovernedReferenceSuitabilityReviewService(_Projects(tmp_path))  # type: ignore[arg-type]

    with pytest.raises(
        GovernedReferenceSuitabilityAuthoringError,
        match=r"CAP-CHR-003.*primary_identity",
    ):
        service.approve_and_resolve(
            package,
            target=SuitabilityReviewTarget(),
            references=(
                _review(
                    sandra,
                    asset_id="CAP-CHR-003",
                    role=ReferenceRole.SECONDARY_IDENTITY,
                ),
                _review(
                    james,
                    asset_id="CAP-CHR-001",
                    role=ReferenceRole.PRIMARY_IDENTITY,
                ),
                _review(
                    bridge,
                    asset_id="CAP-LOC-008",
                    role=ReferenceRole.ENVIRONMENT_REFERENCE,
                ),
            ),
        )


def test_complete_composition_review_can_approve_and_persist(tmp_path: Path) -> None:
    package = _package()
    source = tmp_path / "composition.png"
    source.write_bytes(b"composition")
    service = GovernedReferenceSuitabilityReviewService(_Projects(tmp_path))  # type: ignore[arg-type]

    plan = service.approve_and_resolve(
        package,
        target=SuitabilityReviewTarget(),
        references=(
            _review(
                source,
                contains_subjects=("CAP-CHR-003", "CAP-CHR-001"),
                contains_environments=("CAP-LOC-008",),
            ),
        ),
    )

    assert plan["status"] == "passed"
    assert plan["references"][0]["role"] == "scene_composition_anchor"


def test_opening_frame_button_preserves_explicit_review_and_detects_changed_file(
    tmp_path: Path, qapp, monkeypatch
) -> None:
    from dataclasses import replace

    from PIL import Image
    from PySide6.QtWidgets import QFileDialog

    from vscs.presentation.widgets.governed_reference_suitability_guided_dialog import (
        GovernedReferenceSuitabilityGuidedDialog,
    )

    _ = qapp
    package = _package()
    image = tmp_path / "opening.png"
    Image.new("RGB", (1280, 720), "gray").save(image)
    service = GovernedReferenceSuitabilityReviewService(_Projects(tmp_path))  # type: ignore[arg-type]
    dialog = GovernedReferenceSuitabilityGuidedDialog(service, package)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(image), "Images"))
    dialog.add_opening_frame_button.click()
    draft = next(
        item
        for item in dialog._selected_reviews()
        if item.role is ReferenceRole.START_FRAME_REFERENCE
    )
    assert draft.asset_id is None and draft.canonical_source_id is None
    assert draft.reference_class is ReferenceClass.SHOT_COMPOSITE
    assert draft.priority is ReferencePriority.REQUIRED
    assert (draft.width, draft.height) == (1280, 720)
    assert not draft.provider_ready and not draft.required_features_visible
    target = SuitabilityReviewTarget(provider_id="minimax-h3-ref2va")
    reviewed = replace(
        draft,
        provider_ready=True,
        required_features_visible=True,
        identity_visible=True,
        full_required_asset_visible=True,
        contains_subjects=("CAP-CHR-001", "CAP-CHR-003"),
        contains_environments=("CAP-LOC-008",),
    )
    service.save_review(package, target=target, references=(reviewed,))
    Image.new("RGB", (1280, 720), "blue").save(image)
    with pytest.raises(
        GovernedReferenceSuitabilityAuthoringError, match="changed since it was displayed"
    ):
        service.save_review(package, target=target, references=(reviewed,))
    reopened = GovernedReferenceSuitabilityGuidedDialog(service, package)
    stale = next(
        item
        for item in reopened._selected_reviews()
        if item.role is ReferenceRole.START_FRAME_REFERENCE
    )
    assert not stale.provider_ready and not stale.required_features_visible
    dialog.close()
    reopened.close()


def test_h3_opening_review_does_not_consume_direct_capacity(tmp_path: Path) -> None:
    from dataclasses import replace

    from PIL import Image

    from vscs.infrastructure.production_execution.provider_policy_profiles import (
        default_provider_policy_profile_registry,
    )

    package = _package()
    opening = tmp_path / "opening.png"
    supporting = tmp_path / "supporting.png"
    for image in (opening, supporting):
        Image.new("RGB", (1280, 720), "gray").save(image)
    service = GovernedReferenceSuitabilityReviewService(
        _Projects(tmp_path),  # type: ignore[arg-type]
        provider_policies=default_provider_policy_profile_registry(),
    )
    target = SuitabilityReviewTarget(provider_id="minimax-h3-ref2va")
    start = replace(
        _review(
            opening,
            role=ReferenceRole.START_FRAME_REFERENCE,
            contains_subjects=("CAP-CHR-001", "CAP-CHR-003"),
            contains_environments=("CAP-LOC-008",),
        ),
        reference_id="OPENING",
    )
    direct = _review(
        supporting,
        contains_subjects=("CAP-CHR-001", "CAP-CHR-003"),
        contains_environments=("CAP-LOC-008",),
    )
    plan = service.approve_and_resolve(package, target=target, references=(start, direct))
    assert plan["status"] == "passed"
    assert plan["provider_capacity_projection"]["selected_reference_ids"] == [direct.reference_id]
    assert {ref["reference_id"] for ref in plan["references"]} == {"OPENING", direct.reference_id}
    with pytest.raises(
        GovernedReferenceSuitabilityAuthoringError, match="exactly one Shot opening frame"
    ):
        service.approve_and_resolve(
            package,
            target=target,
            references=(start, replace(start, reference_id="OPENING-2"), direct),
        )
