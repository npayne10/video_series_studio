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
        asset_id=ENV, title="Xorix Orbit", status=CAPStatus.DRAFT, production_metadata=metadata
    )
    parent = SimpleNamespace(asset_id=PLANET, id=1, status=CAPStatus.DRAFT)
    refs.caps.get.side_effect = {ENV: draft, PLANET: parent}.__getitem__
    planet = SimpleNamespace(
        asset_id=PLANET, category=AssetCategory.PLANET, status=AssetStatus.APPROVED
    )
    refs.caps.assets.get.side_effect = {
        ENV: SimpleNamespace(asset_id=ENV, name=draft.title, category=AssetCategory.ENVIRONMENT),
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
