"""W2.5.3: local candidate MASTER is never silently treated as ChatGPT-authored."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from vscs.application.assets.canonical_creation import (
    CanonicalAssetCreationError,
    CanonicalAssetCreationService,
)
from vscs.application.caps.visual_identity_preparation import VisualIdentityPreparation
from vscs.domain.assets import AssetCategory
from vscs.domain.caps import (
    CanonicalReferenceLifecycle,
    CanonicalReferenceOrigin,
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    CAPStatus,
)


def _fixture(tmp_path: Path, monkeypatch):
    asset_id = "CAP-PRP-001"
    image = (
        tmp_path
        / "Canonical Assets"
        / asset_id
        / "Images"
        / "Visual Candidates"
        / "requalified.png"
    )
    image.parent.mkdir(parents=True)
    image.write_bytes(b"\x89PNG\r\n\x1a\nreviewed-workstation")
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    relative = image.relative_to(tmp_path)
    manifest_path = (
        tmp_path / "Canonical Assets" / asset_id / ".metadata" / "visual" / "requalified.json"
    )
    manifest_path.parent.mkdir(parents=True)
    manifest = {
        "asset_id": asset_id,
        "governance": "non-authoritative_candidate_not_MASTER",
        "image_sha256": digest,
        "prompt": "Current revised review",
        "specification_fingerprint": "current-spec",
        "review_fingerprint": "current-review",
        "requalification": {
            "no_image_generation": True,
            "not_canonical_approval": True,
            "source_image_sha256": digest,
            "source_reference_id": 1,
        },
    }
    manifest_path.write_text(json.dumps(manifest))
    evaluation = (
        tmp_path
        / "Canonical Assets"
        / asset_id
        / ".metadata"
        / "evaluation"
        / "requalified.abc.candidate_quality.json"
    )
    evaluation.parent.mkdir(parents=True)
    report = {
        "reference_id": 7,
        "image_sha256": digest,
        "specification_fingerprint": "current-spec",
        "review_fingerprint": "current-review",
        "evaluation_type": "vscs_cap_visual_candidate_quality",
    }
    evaluation.write_text(json.dumps(report))
    cap = SimpleNamespace(id=3, status=CAPStatus.DRAFT)
    candidate = SimpleNamespace(
        id=7,
        role=CanonicalReferenceRole.SUPPLEMENTARY,
        status=CanonicalReferenceStatus.CANDIDATE,
        locked=False,
        file_path=relative,
        description="Current revised review",
    )
    project = SimpleNamespace(project_directory=tmp_path)
    asset = SimpleNamespace(asset_id=asset_id, name="Maintenance workstation")
    assets = SimpleNamespace(projects=project, get=Mock(return_value=asset), update=Mock())
    assets.update.return_value = asset
    caps = SimpleNamespace(get=Mock(return_value=cap))
    refs = SimpleNamespace(
        list_for_cap=Mock(return_value=(candidate,)),
        create=Mock(return_value=SimpleNamespace(id=21)),
        unlock=Mock(),
        delete=Mock(),
    )
    library = SimpleNamespace(
        list_for_cap=Mock(return_value=()),
        register_master=Mock(),
        approve=Mock(),
        lock=Mock(
            return_value=SimpleNamespace(
                reference_id="CAP-PRP-001-REF-0021",
                lifecycle=CanonicalReferenceLifecycle.LOCKED,
            )
        ),
    )
    prep = VisualIdentityPreparation(
        asset_id=asset_id,
        title=asset.name,
        category=AssetCategory.PROP,
        specification_fingerprint="current-spec",
        review_fingerprint="current-review",
        accepted_fields=(("components", "square corners"),),
        deferred_fields=(),
        continuity_context=(),
        dependency_asset_ids=(),
        blockers=(),
        master_candidate_prompt="Accepted workstation",
        negative_prompt="",
        required_reference_views=(),
        missing_reference_views=(),
    )
    monkeypatch.setattr(
        "vscs.application.caps.visual_identity_preparation.prepare_visual_identity",
        lambda *_args: prep,
    )
    return CanonicalAssetCreationService(assets, caps, refs, library), relative, report, evaluation


def test_explicit_local_master_preserves_origin_and_evidence(tmp_path, monkeypatch):
    service, image, _report, _path = _fixture(tmp_path, monkeypatch)
    result = service.register_requalified_local_master(
        "CAP-PRP-001",
        image,
        reviewer="Neill Payne",
        rationale="Accepted square corners, sloped returns and round feet",
    )
    assert result.lifecycle is CanonicalReferenceLifecycle.LOCKED
    assert service.library.register_master.call_args.kwargs["origin"] is (
        CanonicalReferenceOrigin.HUMAN_APPROVED_LOCAL_MASTER
    )
    assert "not ChatGPT-authored" in service.references.create.call_args.args[1].description
    assert "round feet" in service.library.approve.call_args.kwargs["note"]
    service.assets.update.assert_called_once()
    master_file = service.references.create.call_args.args[1].file_path
    assert master_file != image
    assert "MASTER" in master_file.parts
    assert (tmp_path / master_file).read_bytes() == (tmp_path / image).read_bytes()


def test_local_master_requires_fresh_quality_evidence_and_human_review(tmp_path, monkeypatch):
    service, image, report, evaluation = _fixture(tmp_path, monkeypatch)
    with pytest.raises(CanonicalAssetCreationError, match="Reviewer"):
        service.register_requalified_local_master(
            "CAP-PRP-001", image, reviewer="", rationale="accept existing image"
        )
    report["specification_fingerprint"] = "stale"
    evaluation.write_text(json.dumps(report))
    with pytest.raises(CanonicalAssetCreationError, match="fresh Visual Candidate Quality Review"):
        service.register_requalified_local_master(
            "CAP-PRP-001", image, reviewer="Neill", rationale="Accepted visible workstation design"
        )
    service.references.create.assert_not_called()
