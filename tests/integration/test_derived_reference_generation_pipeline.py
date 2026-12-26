"""Integration coverage for Phase 18.2.11.2.5 derived reference generation."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from vscs.application.assets import AssetService
from vscs.application.assets.canonical_creation import CanonicalAssetCreationService
from vscs.application.caps import CanonicalReferenceService, CAPService, ReferenceLibraryService
from vscs.application.caps.derived_reference_generation import (
    DerivedReferenceGenerationError,
    DerivedReferenceGenerationService,
    DerivedReferenceGeneratorRegistry,
    GeneratedDerivedReference,
)
from vscs.application.caps.openai_master_approval import MasterApprovalService
from vscs.application.caps.openai_master_candidates import (
    ImageConsent,
    ImageOutput,
    ImageSettings,
    MasterCandidateService,
    MasterImageRequest,
)
from vscs.application.caps.openai_master_preparation import MasterPreparation
from vscs.application.caps.openai_master_review import FieldFinding, MasterCandidateReviewService
from vscs.application.caps.shot_reference_requirements import read_approved_coverage
from vscs.application.projects import ProjectService
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.domain.assets import AssetCategory, AssetCreate
from vscs.domain.caps import (
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceOrigin,
    CanonicalReferenceView,
    CAPCreate,
)
from vscs.infrastructure.ai.derived_reference_provider import OfflineDerivedReferencePreviewProvider


def _options(tmp_path: Path) -> BootstrapOptions:
    return BootstrapOptions(
        mode=StartupMode.TEST,
        config_path=tmp_path / "settings.yaml",
        plugin_root=tmp_path / "plugins",
        configure_logging=False,
        discover_plugins=False,
        load_plugins=False,
        validate_environment=False,
    )


def _prepare(tmp_path: Path):
    context = build_application_context(_options(tmp_path))
    projects = context.services.require(ProjectService)
    project = tmp_path / "Production"
    projects.create(project, name="Production")
    master = project / "references" / "tug_master.png"
    master.parent.mkdir(parents=True)
    master.write_bytes(b"master-image")
    assets = context.services.require(AssetService)
    caps = context.services.require(CAPService)
    references = context.services.require(CanonicalReferenceService)
    library = ReferenceLibraryService(references)
    creation = CanonicalAssetCreationService(assets, caps, references, library)
    creation.create(
        AssetCreate(
            asset_id="CAP-SHP-904",
            name="Derived Tug",
            category=AssetCategory.SHIP,
            description="A canonical Guild towing ship.",
        ),
        Path("references/tug_master.png"),
        confirmed_chatgpt_master=True,
        actor="Neill",
    )
    registry = DerivedReferenceGeneratorRegistry()
    registry.register(OfflineDerivedReferencePreviewProvider())
    service = DerivedReferenceGenerationService(references, library, registry)
    return context, project, references, library, service


def test_selected_views_become_master_linked_candidates(tmp_path: Path) -> None:
    context, project, references, library, service = _prepare(tmp_path)
    provider = OfflineDerivedReferencePreviewProvider()

    created = service.generate(
        "CAP-SHP-904",
        (CanonicalReferenceView.FRONT, CanonicalReferenceView.TOP),
        provider_name=provider.name,
        actor="Neill",
    )

    assert len(created) == 2
    entries = library.list_for_cap("CAP-SHP-904")
    master = next(entry for entry in entries if entry.family is CanonicalReferenceFamily.MASTER)
    derived = [entry for entry in entries if entry.origin is CanonicalReferenceOrigin.VSCS_DERIVED]
    assert {entry.view for entry in derived} == {
        CanonicalReferenceView.FRONT,
        CanonicalReferenceView.TOP,
    }
    assert all(entry.parent_reference_id == master.reference_id for entry in derived)
    assert all(entry.lifecycle is CanonicalReferenceLifecycle.CANDIDATE for entry in derived)
    for reference_id in created:
        reference = references.get(reference_id)
        assert (project / reference.file_path).exists()
    context.shutdown()


def test_duplicate_active_view_is_rejected(tmp_path: Path) -> None:
    context, _project, _references, _library, service = _prepare(tmp_path)
    provider = OfflineDerivedReferencePreviewProvider()
    service.generate(
        "CAP-SHP-904",
        (CanonicalReferenceView.REAR,),
        provider_name=provider.name,
    )

    with pytest.raises(DerivedReferenceGenerationError, match="already exist"):
        service.generate(
            "CAP-SHP-904",
            (CanonicalReferenceView.REAR,),
            provider_name=provider.name,
        )
    context.shutdown()


def test_geometry_camera_provenance_is_retained_in_candidate_notes(tmp_path: Path) -> None:
    """Physical camera evidence enters ordinary governed Candidate registration."""
    context, _project, references, library, service = _prepare(tmp_path)

    class EvidenceProvider:
        name = "Review-bound geometry camera test"
        production_capable = True

        def generate(self, request):
            return GeneratedDerivedReference(
                filename="front.png",
                content=b"image-bytes",
                media_type="image/png",
                provider_name=self.name,
                provenance={
                    "geometry_sha256": "a" * 64,
                    "camera_pose": {"projection": "ORTHO", "view": request.view.value},
                    "authority": "operator-attested geometry; derived Candidate only",
                },
            )

    service.providers.register(EvidenceProvider())
    ids = service.generate(
        "CAP-SHP-904", (CanonicalReferenceView.FRONT,), provider_name=EvidenceProvider.name
    )
    assert len(ids) == 1
    record = references.get(ids[0])
    assert '"geometry_sha256": "' + "a" * 64 + '"' in record.notes
    assert '"projection": "ORTHO"' in record.notes
    entry = next(
        item
        for item in library.list_for_cap("CAP-SHP-904")
        if item.view is CanonicalReferenceView.FRONT
    )
    assert entry.lifecycle is CanonicalReferenceLifecycle.CANDIDATE
    context.shutdown()


@pytest.mark.parametrize("corrected", [False, True])
def test_reviewed_api_master_drives_existing_production_references(
    tmp_path: Path, corrected: bool
) -> None:
    context = build_application_context(_options(tmp_path))
    try:
        projects = context.services.require(ProjectService)
        root = tmp_path / "APIProduction"
        projects.create(root, name="API Production")
        assets = context.services.require(AssetService)
        caps = context.services.require(CAPService)
        references = context.services.require(CanonicalReferenceService)
        asset_id = "CAP-SHP-905"
        assets.create(
            AssetCreate(
                asset_id=asset_id,
                name="API Tug",
                category=AssetCategory.SHIP,
                description="Reviewed towing ship.",
            )
        )
        caps.create(CAPCreate(asset_id=asset_id, title="API Tug", canonical_description="Tug"))
        plan = MasterPreparation(
            "STORY-001",
            asset_id,
            "story",
            "context",
            "spec",
            "review",
            (("geometry", "Reviewed housing"),),
            (),
            (),
            "{}",
            "Reviewed housing",
            "No additions",
            (),
        )
        request = MasterImageRequest(
            str(root.resolve()), plan, ImageSettings("test-image-model", "medium", 2), "1024x1024"
        )
        candidate_service = MasterCandidateService(
            SimpleNamespace(projects=projects, references=references)
        )
        candidate_service.prepare = Mock(return_value=request)
        stream = BytesIO()
        Image.new("RGB", (16, 16)).save(stream, format="PNG")
        raw = stream.getvalue()
        provider = Mock()
        provider.generate.return_value = ImageOutput(raw)
        consent = ImageConsent.confirmed(request, "Operator")
        original = candidate_service.generate(request, consent, provider)
        approvals = MasterApprovalService(candidate_service)
        library = ReferenceLibraryService(references)
        assert not library.list_for_cap(asset_id)
        with pytest.raises(FileNotFoundError):
            approvals.approve_and_lock(request, consent.attempt_id, "Operator")
        reviews = MasterCandidateReviewService(candidate_service)
        accepted = (FieldFinding("geometry", "accept", "Housing matches"),)
        first = reviews.record(
            request,
            consent.attempt_id,
            "Operator",
            (FieldFinding("geometry", "reject", "Check housing"),) if corrected else accepted,
        )
        review = first
        if corrected:
            with pytest.raises(ValueError, match="All accepted"):
                approvals.approve_and_lock(request, consent.attempt_id, "Operator")
            review = reviews.revise(request, first, "Operator", accepted, "Confirmed housing")
            with pytest.raises(ValueError, match="Review changed"):
                approvals.approve_and_lock(
                    request, consent.attempt_id, "Operator", expected_review=first
                )
            assert not library.list_for_cap(asset_id)
        entry = approvals.approve_and_lock(
            request, consent.attempt_id, "Operator", expected_review=review
        )
        provider.generate.assert_called_once()
        assert entry.origin is CanonicalReferenceOrigin.OPENAI_API_MASTER
        assert entry.lifecycle is CanonicalReferenceLifecycle.LOCKED
        assert entry.source_sha256 == review.image_sha256
        record = references.get(entry.reference_record_id)
        assert review.filename in record.notes
        master = root / record.file_path
        assert master != original
        assert master.read_bytes() == original.read_bytes() == raw
        assert assets.get(asset_id).file_path == record.file_path
        assert library.production_reference(record.id).origin is entry.origin
        with pytest.raises(ValueError, match="Existing authority"):
            approvals.approve_and_lock(request, consent.attempt_id, "Operator")
        registry = DerivedReferenceGeneratorRegistry()
        preview = OfflineDerivedReferencePreviewProvider()
        registry.register(preview)
        service = DerivedReferenceGenerationService(references, library, registry)
        assert service.master_authority_state(asset_id)[0]
        ids = service.generate(
            asset_id, (CanonicalReferenceView.FRONT,), provider_name=preview.name
        )
        derived = library.get(ids[0])
        assert derived.lifecycle is CanonicalReferenceLifecycle.CANDIDATE
        assert derived.parent_reference_id == entry.reference_id
        assert derived.source_master_version == record.version
        coverage, warnings = read_approved_coverage(root, references, (asset_id,))
        assert not warnings
        assert len(coverage) == 1
        master.write_bytes(b"tampered")
        assert not service.master_authority_state(asset_id)[0]
        coverage, warnings = read_approved_coverage(root, references, (asset_id,))
        assert not coverage
        assert warnings
        assert original.read_bytes() == raw
        provider.generate.assert_called_once()
    finally:
        context.shutdown()


def test_oriented_candidate_preserves_locked_master_and_blocks_duplicates(tmp_path: Path):
    context, project, references, library, service = _prepare(tmp_path)
    try:
        asset_id = "CAP-SHP-904"
        master = next(
            entry
            for entry in library.list_for_cap(asset_id)
            if entry.family is CanonicalReferenceFamily.MASTER
        )
        source = project / references.get(master.reference_record_id).file_path
        before = source.read_bytes()
        expected = (master.reference_id, sha256(before).hexdigest())
        stream = BytesIO()
        Image.new("RGB", (32, 32)).save(stream, format="PNG")
        provider = Mock()
        provider.name = "Mock oriented production provider"
        provider.production_capable = True
        provider.generate.return_value = GeneratedDerivedReference(
            "candidate.png", stream.getvalue(), "image/png", provider.name
        )
        service.providers.register(provider)
        verify = Mock()
        view = CanonicalReferenceView.PRIMARY_THREE_QUARTER
        kwargs = {
            "provider_name": provider.name,
            "orientation": "front-left",
            "expected_master": expected,
            "assert_source_current": verify,
            "shot_scope": ("SHT-001", "review-fingerprint"),
        }
        ids = service.generate(asset_id, (view,), **kwargs)
        assert len(ids) == 1
        entry = library.get(ids[0])
        assert entry.orientation == "front-left"
        assert entry.lifecycle is CanonicalReferenceLifecycle.CANDIDATE
        assert entry.parent_reference_id == master.reference_id
        request = provider.generate.call_args.args[0]
        assert request.orientation == "front-left"
        assert "asset's own left side" in request.prompt
        assert "not the right side" in request.prompt
        assert "SHT-001" in references.get(ids[0]).notes
        assert "review-fingerprint" in references.get(ids[0]).notes
        assert verify.call_count == 2
        with pytest.raises(DerivedReferenceGenerationError, match="already exist"):
            service.generate(asset_id, (view,), **kwargs)
        provider.generate.assert_called_once()
        with pytest.raises(DerivedReferenceGenerationError, match="before generation"):
            service.generate(
                asset_id, (view,), **(kwargs | {"expected_master": ("wrong", expected[1])})
            )
        provider.generate.assert_called_once()
        other = service.generate(asset_id, (view,), **(kwargs | {"orientation": "front-right"}))
        assert library.get(other[0]).orientation == "front-right"
        assert provider.generate.call_count == 2
        assert source.read_bytes() == before
        assert (
            library.get(master.reference_record_id).lifecycle is CanonicalReferenceLifecycle.LOCKED
        )
    finally:
        context.shutdown()
