"""Offline exercise of Xorix Orbit with a separate planetary MASTER."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from vscs.application.caps import openai_master_candidates as candidates
from vscs.application.caps import shot_reference_requirements as coverage
from vscs.application.caps.context_preparation import CAPContextManifest
from vscs.application.caps.design_completion import DESIGN_REVIEW_KEY
from vscs.application.caps.legacy_document_import import LEGACY_IMPORT_KEY, LEGACY_ORIGIN
from vscs.application.caps.openai_master_preparation import (
    PLANET_REVIEW,
    REVIEW_REQUIRED,
    OpenAIMasterPreparationService,
    associated_planet,
)
from vscs.application.caps.structured_specification import (
    SPECIFICATION_METADATA_KEY,
    CAPStructuredSpecification,
)
from vscs.domain.assets.models import AssetCategory, AssetStatus
from vscs.domain.caps import (
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceStatus,
    CanonicalReferenceType,
    CanonicalReferenceView,
    CAPStatus,
)

ENV = "CAP-ENV-004"
PLANET = "CAP-PLN-002"
GEO = (
    f"Geography:\nAssociated Planet\n{PLANET} — Xorix\n\nGeography:\nVisual Composition\nFull disc"
)


def test_only_explicit_unambiguous_planets():
    assert associated_planet(GEO, (PLANET,)) == PLANET
    assert associated_planet("Xorix " + PLANET, ("CAP-SHP-006",)) is None
    assert associated_planet("", (PLANET,)) == PLANET
    with pytest.raises(ValueError, match="Conflicting"):
        associated_planet(GEO, ("CAP-PLN-003",))
    with pytest.raises(ValueError, match="expected one"):
        associated_planet("Associated Planet: CAP-SHP-006", ())


@pytest.fixture
def orbit(tmp_path, monkeypatch):
    refs = Mock()
    refs.caps.assets.projects.project_directory = tmp_path
    spec = CAPStructuredSpecification(
        asset_id=ENV,
        category=AssetCategory.ENVIRONMENT,
        design_intent="Orbit",
        canonical_attributes={"geography": GEO},
        master_prompt="Orbit",
        origin=LEGACY_ORIGIN,
        source_document_sha256="a" * 64,
    )
    audit = {
        "version": 1,
        "result_fingerprint": "review",
        "reviewer": "Test",
        "story_fingerprint": "",
        "context_fingerprint": "",
        "image_authorized": False,
        "canon_approved": False,
        "fields": [{"field": "geography", "decision": "accept", "final_value": GEO}],
    }
    metadata = {
        SPECIFICATION_METADATA_KEY: spec.model_dump_json(),
        DESIGN_REVIEW_KEY: json.dumps(audit),
        LEGACY_IMPORT_KEY: json.dumps(
            {
                "source_sha256": spec.source_document_sha256,
                "specification_fingerprint": spec.fingerprint(),
                "image_authorized": False,
                "canon_approved": False,
            }
        ),
    }
    draft = SimpleNamespace(
        asset_id=ENV,
        title="Xorix Orbit",
        version="1.0",
        visual_identity="Xorix",
        production_notes="No stations",
        status=CAPStatus.DRAFT,
        production_metadata=metadata,
    )
    parent = SimpleNamespace(asset_id=PLANET, id=1, status=CAPStatus.DRAFT)
    refs.caps.get.side_effect = {ENV: draft, PLANET: parent}.__getitem__
    planet = SimpleNamespace(
        asset_id=PLANET, category=AssetCategory.PLANET, status=AssetStatus.APPROVED
    )
    refs.caps.assets.get.side_effect = {
        ENV: SimpleNamespace(
            asset_id=ENV,
            name=draft.title,
            category=AssetCategory.ENVIRONMENT,
            status=AssetStatus.APPROVED,
            description="Xorix from orbit",
        ),
        PLANET: planet,
    }.__getitem__

    def swap(asset_id, *, expected, replacement):
        assert asset_id == ENV and expected == draft.production_metadata
        draft.production_metadata = replacement

    refs.caps.repository.compare_and_swap_draft_metadata.side_effect = swap
    image = tmp_path / "planet.png"
    Image.new("RGB", (32, 32), "blue").save(image)
    refs.get.return_value = SimpleNamespace(
        cap_id=1,
        approved_by="Human",
        locked=True,
        status=CanonicalReferenceStatus.APPROVED,
        reference_type=CanonicalReferenceType.IMAGE,
        version="1.0",
        file_path=Path(image.name),
    )
    entry = SimpleNamespace(
        asset_id=PLANET,
        reference_id="planet-master",
        reference_record_id=1,
        approved_by="Human",
        source_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        family=CanonicalReferenceFamily.MASTER,
        lifecycle=CanonicalReferenceLifecycle.LOCKED,
        view=CanonicalReferenceView.MASTER,
    )
    store = Mock(path=tmp_path / "library.json")
    store.load.return_value.entries = (entry,)
    for module in (coverage, candidates):
        monkeypatch.setattr(module, "ReferenceLibraryStore", Mock(return_value=store))
    service = OpenAIMasterPreparationService(refs)
    service.visual.templates.coverage = Mock(
        return_value=SimpleNamespace(template=SimpleNamespace(required_views=()), present_views=())
    )
    service.context.prepare_context = Mock(
        return_value=CAPContextManifest("STORY-001", ENV, "story", "asset", (), (), "context")
    )
    return SimpleNamespace(
        service=service,
        draft=draft,
        planet=planet,
        image=image,
        library=store.load.return_value,
        record=refs.get.return_value,
        prepare=lambda: service.prepare("STORY-001", ENV),
    )


def test_inherited_pixels_and_separate_context_receipt(orbit):
    before = orbit.draft.production_metadata.copy()
    plan = orbit.prepare()
    assert plan.blockers == (REVIEW_REQUIRED,)
    assert orbit.draft.production_metadata == before
    with pytest.raises(ValueError, match="named reviewer"):
        orbit.service.confirm_environment_context(plan, " ")
    ready = orbit.service.confirm_environment_context(plan, "Reviewer")
    assert ready.ready and ready == orbit.prepare()
    assert "Exclude ships" in ready.prompt and ready.related[0].asset_id == PLANET
    assert orbit.draft.production_metadata == {
        **before,
        PLANET_REVIEW: orbit.draft.production_metadata[PLANET_REVIEW],
    }
    request = candidates.MasterImageRequest(
        str(orbit.image.parent),
        ready,
        candidates.ImageSettings("gpt-image-2", "medium", 2),
        "1536x1024",
    )
    service = candidates.MasterCandidateService(orbit.service)
    assert service._inputs(request) == (
        candidates.ImageInput(PLANET + ".png", orbit.image.read_bytes()),
    )
    orbit.record.version = "2.0"
    assert orbit.prepare().blockers == (REVIEW_REQUIRED,)
    orbit.image.write_bytes(b"changed")
    assert not orbit.prepare().ready
    with pytest.raises(ValueError, match="changed"):
        service._inputs(request)


def test_stale_context_requires_review(orbit):
    plan = orbit.prepare()
    context = orbit.service.context.prepare_context
    context.return_value = replace(context.return_value, fingerprint="changed")
    with pytest.raises(ValueError, match="changed"):
        orbit.service.confirm_environment_context(plan, "Reviewer")
    assert PLANET_REVIEW not in orbit.draft.production_metadata
    metadata = orbit.draft.production_metadata
    metadata[DESIGN_REVIEW_KEY] = json.dumps(
        {
            **json.loads(metadata[DESIGN_REVIEW_KEY]),
            "story_fingerprint": "story",
            "context_fingerprint": "context",
        }
    )
    assert "stale" in orbit.prepare().blockers[0]
    context.return_value = replace(context.return_value, fingerprint="context")
    assert orbit.prepare().ready


@pytest.mark.parametrize(
    "fault", ["missing", "duplicate", "unlocked", "other", "wrong_owner", "unapproved"]
)
def test_no_text_only_fallback(orbit, fault):
    if fault == "missing":
        orbit.image.unlink()
    elif fault == "duplicate":
        orbit.library.entries *= 2
    elif fault == "unlocked":
        orbit.record.locked = False
    elif fault == "other":
        orbit.planet.category = AssetCategory.SHIP
    elif fault == "wrong_owner":
        orbit.record.cap_id = 2
    else:
        orbit.planet.status = AssetStatus.DRAFT
    plan = orbit.prepare()
    assert not plan.ready and not plan.related
    assert any("inheritance blocked" in msg for msg in plan.blockers)


def test_independent_asset_through_candidate_review_without_planning(orbit, monkeypatch):
    from vscs.application.caps.openai_master_review import (
        FieldFinding,
        MasterCandidateReviewService,
    )

    service = orbit.service
    service.context.prepare_context.side_effect = AssertionError("Unexpected Shot discovery")
    service.stories.list_stories = Mock(side_effect=AssertionError("Unexpected Story lookup"))
    original = orbit.draft.production_metadata.copy()
    plan = service.prepare_independent(ENV)
    assert plan.ready and plan.story_id == plan.story_fingerprint == ""
    assert plan.related[0].asset_id == PLANET
    assert orbit.draft.production_metadata == original
    assert not (orbit.image.parent / "planning").exists()

    monkeypatch.setattr(
        candidates.ImageSettings,
        "resolve",
        lambda config: candidates.ImageSettings("test", "medium", 2),
    )
    worker = candidates.MasterCandidateService(service)
    request = worker.refresh(plan)
    provider = Mock()
    raw = orbit.image.read_bytes()
    provider.generate.return_value = candidates.ImageOutput(raw)
    consent = candidates.ImageConsent.confirmed(request, "Operator")
    with pytest.raises(ValueError, match="consent"):
        worker.generate(request, replace(consent, actor=""), provider)
    provider.generate.assert_not_called()
    path = worker.generate(request, consent, provider)
    assert path.name == "candidate.png" and path != orbit.image
    provider.generate.assert_called_once_with(
        request, (candidates.ImageInput(PLANET + ".png", raw),)
    )
    assert (
        json.loads((path.parent / "reservation.json").read_text(encoding="utf-8"))["request"][
            "preparation"
        ]["scope"]
        == "independent_asset"
    )
    reviews = MasterCandidateReviewService(worker)
    review = reviews.record(
        request,
        consent.attempt_id,
        "Human",
        (FieldFinding("geography", "accept", "Matched coastline"),),
    )
    assert reviews.reopen(request, consent.attempt_id) == review
    assert orbit.draft.production_metadata == original and orbit.image.read_bytes() == raw
    assert orbit.draft.status is CAPStatus.DRAFT
    assert not (orbit.image.parent / "planning").exists()
    orbit.record.version = "2.0"
    with pytest.raises(ValueError, match="changed"):
        reviews.reopen(request, consent.attempt_id)
    with pytest.raises(ValueError, match="changed"):
        worker.generate(request, consent, provider)
    provider.generate.assert_called_once()


def test_independent_optional_story_is_review_evidence_only(orbit):
    from vscs.application.story.lifecycle import StoryStatus

    story = SimpleNamespace(
        story_id="STORY-001",
        title="Xorix",
        description="The expedition arrives.",
        status=StoryStatus.APPROVED,
    )
    orbit.service.stories.story = Mock(return_value=story)
    independent = orbit.service.prepare_independent(ENV)
    plan = orbit.service.prepare_independent(ENV, story_id=story.story_id)
    assert plan.ready and plan.story_fingerprint
    assert story.description in plan.field_evidence and story.description not in plan.prompt
    assert plan.fingerprint != independent.fingerprint
    story.description = "Changed"
    assert (
        orbit.service.prepare_independent(ENV, story_id=story.story_id).fingerprint
        != plan.fingerprint
    )
    story.status = StoryStatus.DRAFT
    with pytest.raises(ValueError, match="Approved or Locked"):
        orbit.service.prepare_independent(ENV, story_id=story.story_id)
    assert orbit.service.prepare_independent(ENV) == independent
    orbit.service.context.prepare_context.assert_not_called()


def test_independent_preserves_production_blockers(orbit):
    service = orbit.service
    service.context.prepare_context.side_effect = ValueError("Missing planning file")
    assert service.prepare_independent(ENV).ready
    with pytest.raises(ValueError, match="Missing planning file"):
        service.prepare("STORY-001", ENV)
    metadata = orbit.draft.production_metadata
    original = metadata[DESIGN_REVIEW_KEY]
    metadata[DESIGN_REVIEW_KEY] = json.dumps({**json.loads(original), "context_fingerprint": "old"})
    assert not service.prepare_independent(ENV).ready
    metadata[DESIGN_REVIEW_KEY] = original
    orbit.record.locked = False
    assert not service.prepare_independent(ENV).ready
    orbit.record.locked = True
    metadata[LEGACY_IMPORT_KEY] = "{}"
    assert not service.prepare_independent(ENV).ready
    del metadata[DESIGN_REVIEW_KEY]
    assert not service.prepare_independent(ENV).ready


def test_independent_offline_dialog_defaults_to_asset(orbit, qtbot, monkeypatch):
    from PySide6.QtWidgets import QInputDialog, QMessageBox

    from vscs.application.caps import openai_master_preparation as prep
    from vscs.presentation.dialogs import story_cap_batch_dialog as batch
    from vscs.presentation.widgets.cap_visual_identity_preparation import (
        VisualIdentityPreparationDialog,
    )

    service = orbit.service
    monkeypatch.setattr(prep, "OpenAIMasterPreparationService", lambda refs: service)
    service.stories.list_stories = Mock(return_value=())
    report = Mock()
    warning = Mock()
    monkeypatch.setattr(batch, "CAPContextInspectionDialog", report)
    monkeypatch.setattr(QMessageBox, "warning", warning)
    monkeypatch.setattr(
        QInputDialog, "getItem", Mock(side_effect=AssertionError("Unexpected Story picker"))
    )
    dialog = VisualIdentityPreparationDialog(service.visual.prepare(ENV), service.visual)
    qtbot.addWidget(dialog)
    dialog.openai_prepare_button.click()
    service.stories.list_stories.assert_not_called()
    service.context.prepare_context.assert_not_called()
    warning.assert_not_called()
    text = report.call_args.args[0]
    assert "Independent asset" in text and "READY FOR REVIEW" in text and PLANET in text
    dialog.master_scope.setCurrentIndex(dialog.master_scope.findData("shot"))
    dialog.openai_prepare_button.click()
    assert "No approved Story" in warning.call_args.args[2]
    report.assert_called_once()
