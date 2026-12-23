"""Legacy CAP migration is an offline, reviewed Draft-only metadata update."""

import hashlib
import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from vscs.application.assets import AssetService
from vscs.application.assets.canonical_creation import CanonicalAssetCreationService
from vscs.application.caps import CanonicalReferenceService, CAPService, ReferenceLibraryService
from vscs.application.caps.completeness import REQUIRED_FIELDS
from vscs.application.caps.design_completion import (
    DesignFieldReview,
    DesignReviewPackage,
    DetailDecision,
    DetailOrigin,
)
from vscs.application.caps.document_import import (
    CAPDocumentImportError,
    CAPDocumentImportService,
    preview_cap_document,
)
from vscs.application.caps.legacy_document_import import LEGACY_IMPORT_KEY, preview_legacy_cap
from vscs.application.caps.review_snapshot import load_review_snapshot
from vscs.application.caps.structured_knowledge import CAPStructuredKnowledgeService
from vscs.application.caps.structured_specification import CAPStructuredSpecificationService
from vscs.application.projects import ProjectService
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.domain.assets import AssetCategory, AssetCreate
from vscs.domain.caps import CAPStatus, CAPUpdate
from vscs.presentation.dialogs.cap_document_import_dialog import CAPDocumentImportDialog

ASSET_ID = "CAP-SHP-999"
SOURCE = """01_CAP.md
Canonical Asset Package
Version: 2.0
________________________________________
Production Metadata
Field\tValue
CAP ID\tCAP-SHP-999
Asset Name\tExample
Category\tShip
Status\tLOCKED (Pending Reference Approval)
Version\t2.0
________________________________________
Visual Design Intent
Exploration, not aggression.
________________________________________
Canonical Identity
Vessel Type
Exploration ship
________________________________________
Registry
OLD Example
________________________________________
Physical Specifications
Overall Length
200 metres
________________________________________
Beam
Approximately 70 metres
________________________________________
Exterior Design
Hull Architecture
Streamlined silhouette.
________________________________________
Hull Materials
Composite hull.
________________________________________
Guild Identification
OLD EXAMPLE
________________________________________
Propulsion System
Main Engines
Four engines (source claim).
________________________________________
Manoeuvring Thrusters
Distributed reaction control thrusters.
________________________________________
Mission Role
Deep-space exploration.
________________________________________
Defensive Systems
Defensive energy shielding.
________________________________________
Lighting
Navigation lights.
________________________________________
Lighting
Sunlight only.
________________________________________
Continuity Rules
Preserve architecture.
________________________________________
Approved Variants
Cruise, docked.
________________________________________
Production Notes
Do not exaggerate reflections.
"""


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "legacy.md"
    path.write_bytes(SOURCE.replace("\n", "\r\n").encode())
    return path


@pytest.fixture
def project(tmp_path):
    context = build_application_context(
        BootstrapOptions(
            mode=StartupMode.TEST,
            config_path=tmp_path / "settings.yaml",
            plugin_root=tmp_path / "plugins",
            configure_logging=False,
            discover_plugins=False,
            load_plugins=False,
            validate_environment=False,
        )
    )
    root = tmp_path / "Project"
    context.services.require(ProjectService).create(root, name="Disposable CAP import")
    assets = context.services.require(AssetService)
    caps = context.services.require(CAPService)
    references = context.services.require(CanonicalReferenceService)
    library = ReferenceLibraryService(references)
    image = root / "references" / "master.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"synthetic test authority, not a real ChatGPT image")
    master = CanonicalAssetCreationService(assets, caps, references, library).create(
        AssetCreate(
            asset_id=ASSET_ID,
            name="Example",
            category=AssetCategory.SHIP,
            description="Fixture",
        ),
        Path("references/master.png"),
        confirmed_chatgpt_master=True,
        actor="Fixture Operator",
    )
    try:
        yield caps, references, library, master, image
    finally:
        context.shutdown()


def _review(proposal, *, include_propulsion=False):
    spec = proposal.review_specification()
    rows = []
    for key in dict.fromkeys((*REQUIRED_FIELDS[spec.category], *spec.canonical_attributes)):
        original = spec.canonical_attributes.get(key, "")
        edit = key in {"registry", "markings"}
        accept = (
            bool(original)
            and key != "source_variants"
            and (key != "propulsion" or include_propulsion)
        )
        rows.append(
            DesignFieldReview(
                field=key,
                proposed_value=original,
                final_value="NEW Example" if edit else original if accept else "",
                decision=DetailDecision.EDIT
                if edit
                else DetailDecision.ACCEPT
                if accept
                else DetailDecision.DEFER,
                origin=DetailOrigin.DESIGN_PROPOSAL,
                evidence="Current operator confirmed registry; old prefix is incorrect"
                if edit
                else "",
            )
        )
    return DesignReviewPackage(
        asset_id=spec.asset_id,
        base_fingerprint=spec.fingerprint(),
        fields=tuple(rows),
        reviewer="Fixture Operator",
    )


def test_preview_preserves_source_provenance_and_repeated_sections(source):
    original = source.read_bytes()
    proposal = preview_cap_document(source)[0]
    assert proposal == preview_legacy_cap(source)
    legacy = preview_legacy_cap(source)
    assert legacy.source_id == ASSET_ID
    assert legacy.source_version == "2.0"
    assert legacy.source_sha256 == hashlib.sha256(original).hexdigest()
    assert [item.text for item in legacy.source_sections if item.heading == "Lighting"] == [
        "Navigation lights.",
        "Sunlight only.",
    ]
    attributes = legacy.review_specification().canonical_attributes
    assert "Approximately 70 metres" in attributes["dimensions"]
    assert source.read_bytes() == original


@pytest.mark.parametrize(
    "payload",
    [
        b"\xff",
        b"\x00",
        SOURCE.replace("Category\tShip", "Category\tProp").encode(),
        SOURCE.replace("Version: 2.0", "Version: 3.0").encode(),
        SOURCE.replace("CAP ID\tCAP-SHP-999", "CAP ID\tCAP-SHP-999\nCAP ID\tCAP-SHP-998").encode(),
        b"x" * 1_000_001,
    ],
)
def test_reject_invalid_source(tmp_path, payload):
    path = tmp_path / "invalid.txt"
    path.write_bytes(payload)
    with pytest.raises(CAPDocumentImportError):
        preview_cap_document(path)


def test_reviewed_import_preserves_locked_master_and_original_files(project, source):
    caps, references, library, master, image = project
    importer = CAPDocumentImportService(CAPStructuredSpecificationService(caps))
    proposal = preview_legacy_cap(source)
    cap = caps.get(ASSET_ID)
    asset = caps.assets.get(ASSET_ID)
    reference = references.get(master.reference_record_id)
    library_entry = library.get(master.reference_record_id)
    image_bytes = image.read_bytes()
    legacy_bytes = source.read_bytes()
    assert cap.status is CAPStatus.DRAFT
    review = _review(proposal)
    result = importer.apply_legacy_reviewed(
        proposal, source_path=source, expected_cap=cap, review=review
    )
    saved = caps.get(ASSET_ID)
    assert saved.model_dump(exclude={"production_metadata", "updated_at"}) == cap.model_dump(
        exclude={"production_metadata", "updated_at"}
    )
    assert caps.assets.get(ASSET_ID) == asset
    assert references.get(master.reference_record_id) == reference
    assert library.get(master.reference_record_id) == library_entry
    assert image.read_bytes() == image_bytes
    assert source.read_bytes() == legacy_bytes
    assert result.canonical_attributes["registry"] == "NEW Example"
    assert "propulsion" not in result.canonical_attributes
    assert "OLD" not in result.master_prompt
    assert "Four engines" not in result.master_prompt
    assert result.allowed_variants == {}
    assert saved.version == cap.version
    audit = json.loads(saved.production_metadata[LEGACY_IMPORT_KEY])
    assert audit["source_version"] == "2.0"
    assert audit["source_sha256"] == proposal.source_sha256
    assert audit["canon_approved"] is False
    original_registry = next(row for row in audit["review_fields"] if row["field"] == "registry")
    assert "OLD Example" in original_registry["source_excerpt"]
    assert original_registry["final_value"] == "NEW Example"
    spec, persisted_review, _diagnostic = load_review_snapshot(saved.production_metadata)
    assert spec == result and persisted_review is not None
    provider = Mock()
    knowledge = CAPStructuredKnowledgeService(caps, provider).propose_from_reviewed_cap(ASSET_ID)
    assert any(
        fact.key == "registry" and fact.value == "NEW Example" for fact in knowledge.knowledge.facts
    )
    assert "Do not exaggerate reflections." in knowledge.production_notes
    provider.generate_cap.assert_not_called()
    with pytest.raises(CAPDocumentImportError, match="revision review"):
        importer.apply_legacy_reviewed(
            proposal, source_path=source, expected_cap=saved, review=review
        )
    assert caps.get(ASSET_ID) == saved


def test_legacy_ship_capabilities_are_category_grounded(project, source):
    caps, references, library, master, image = project
    importer = CAPDocumentImportService(CAPStructuredSpecificationService(caps))
    proposal = preview_legacy_cap(source)
    result = importer.apply_legacy_reviewed(
        proposal,
        source_path=source,
        expected_cap=caps.get(ASSET_ID),
        review=_review(proposal, include_propulsion=True),
    )
    assert "reaction control thrusters" in result.canonical_attributes["propulsion"]
    cap = caps.get(ASSET_ID)
    reference = references.get(master.reference_record_id)
    lineage = library.get(master.reference_record_id)
    image_bytes = image.read_bytes()
    source_bytes = source.read_bytes()
    provider = Mock()
    service = CAPStructuredKnowledgeService(caps, provider)
    proposed = service.propose_from_reviewed_cap(ASSET_ID)
    assert {row.capability for row in proposed.knowledge.functional_identity} == {
        "mission_role",
        "defensive_systems",
    }
    assert {row.key for row in proposed.knowledge.facts} == set(result.canonical_attributes)
    assert any("reaction control thrusters" in row.rule for row in proposed.knowledge.constraints)
    assert service.propose_from_reviewed_cap(ASSET_ID) == proposed
    provider.generate_cap.assert_not_called()
    assert caps.get(ASSET_ID) == cap
    assert references.get(master.reference_record_id) == reference
    assert library.get(master.reference_record_id) == lineage
    assert image.read_bytes() == image_bytes
    assert source.read_bytes() == source_bytes


def test_stale_source_and_target_and_unexplained_correction_refused(project, source):
    caps, *_ = project
    importer = CAPDocumentImportService(CAPStructuredSpecificationService(caps))
    proposal = preview_legacy_cap(source)
    cap = caps.get(ASSET_ID)
    review = _review(proposal)
    bad = review.model_copy(
        update={
            "fields": tuple(
                row.model_copy(update={"evidence": ""}) if row.field == "registry" else row
                for row in review.fields
            )
        }
    )
    with pytest.raises(CAPDocumentImportError, match="reason"):
        importer.apply_legacy_reviewed(proposal, source_path=source, expected_cap=cap, review=bad)
    original = source.read_bytes()
    source.write_bytes(original + b"\n")
    with pytest.raises(CAPDocumentImportError, match="source changed"):
        importer.apply_legacy_reviewed(
            proposal, source_path=source, expected_cap=cap, review=review
        )
    source.write_bytes(original)
    caps.update(ASSET_ID, CAPUpdate(title="Different title"))
    with pytest.raises(CAPDocumentImportError, match="target changed"):
        importer.apply_legacy_reviewed(
            proposal, source_path=source, expected_cap=cap, review=review
        )
    caps.update(ASSET_ID, CAPUpdate(status=CAPStatus.APPROVED))
    with pytest.raises(CAPDocumentImportError, match="not Draft"):
        importer.apply_legacy_reviewed(
            proposal, source_path=source, expected_cap=caps.get(ASSET_ID), review=review
        )
    assert LEGACY_IMPORT_KEY not in caps.get(ASSET_ID).production_metadata


def test_legacy_ui_preview_and_cancel_do_not_write(qtbot, project, source):
    caps, *_ = project
    cap = caps.get(ASSET_ID)
    dialog = CAPDocumentImportDialog(caps)
    qtbot.addWidget(dialog)
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(source), "")):
        dialog._choose()
    assert "source version" in dialog.preview.toPlainText().lower()
    assert "OLD Example" in dialog.preview.toPlainText()
    assert not dialog.attributes.isEnabled()
    assert dialog.target.currentData() == ASSET_ID
    with patch.object(QMessageBox, "warning") as warning:
        dialog.reject()
    warning.assert_not_called()
    assert caps.get(ASSET_ID) == cap
