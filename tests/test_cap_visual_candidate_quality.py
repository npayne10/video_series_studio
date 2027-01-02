"""B.5.26 candidate-quality review: evidence, consent and no implicit approval."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QMessageBox

from vscs.application.caps.saved_candidate_review import reopen_saved_candidate_review
from vscs.application.caps.visual_candidate_quality import (
    CandidateQualityError,
    CandidateQualityReviewService,
)
from vscs.application.caps.visual_identity_preparation import VisualIdentityPreparation
from vscs.application.siee.models import SemanticMetric, SemanticModelResult
from vscs.domain.assets.models import AssetCategory
from vscs.domain.caps import (
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    CanonicalReferenceType,
)
from vscs.presentation.widgets.cap_visual_candidate_quality import (
    CandidateQualityReportDialog,
    _review_selected,
)


def _scenario(tmp_path: Path):
    asset_id = "STORY-LOC-001"
    image_dir = tmp_path / "Canonical Assets" / asset_id / "Images" / "Visual Candidates"
    image_dir.mkdir(parents=True)
    image_path = image_dir / "room.png"
    image = QImage(960, 600, QImage.Format.Format_RGB32)
    image.fill(QColor(125, 125, 125))
    assert image.save(str(image_path), "PNG")
    digest = hashlib.sha256(image_path.read_bytes()).hexdigest()

    preparation = VisualIdentityPreparation(
        asset_id=asset_id,
        title="Engineering control room",
        category=AssetCategory.LOCATION,
        specification_fingerprint="spec-v1",
        review_fingerprint="review-v1",
        accepted_fields=(("layout", "A rectangular room with a single door."),),
        deferred_fields=("lighting", "architecture"),
        continuity_context=("The console sits beside the workstation.",),
        dependency_asset_ids=(),
        blockers=(),
        master_candidate_prompt="PROPOSED room",
        negative_prompt="no extra doors",
        required_reference_views=(),
        missing_reference_views=(),
    )
    manifest = tmp_path / "Canonical Assets" / asset_id / ".metadata" / "visual" / "room.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        json.dumps(
            {
                "asset_id": asset_id,
                "image_sha256": digest,
                "specification_fingerprint": "spec-v1",
                "review_fingerprint": "review-v1",
                "governance": "non-authoritative_candidate_not_MASTER",
                "prompt": "PROPOSED room",
            }
        ),
        encoding="utf-8",
    )
    reference = SimpleNamespace(
        id=7,
        cap_id=9,
        reference_type=CanonicalReferenceType.IMAGE,
        role=CanonicalReferenceRole.SUPPLEMENTARY,
        status=CanonicalReferenceStatus.CANDIDATE,
        locked=False,
        file_path=image_path.relative_to(tmp_path),
        description="PROPOSED room",
    )
    cap = SimpleNamespace(id=9, asset_id=asset_id, production_metadata={})
    asset = SimpleNamespace(
        asset_id=asset_id, name="Engineering control room", category=AssetCategory.LOCATION
    )
    refs = SimpleNamespace(
        get=Mock(return_value=reference),
        list_for_cap=Mock(return_value=(reference,)),
        approve=Mock(),
        archive=Mock(),
        set_primary=Mock(),
        caps=SimpleNamespace(
            get=Mock(return_value=cap),
            assets=SimpleNamespace(
                get=Mock(return_value=asset),
                projects=SimpleNamespace(project_directory=tmp_path),
            ),
        ),
    )
    service = CandidateQualityReviewService(refs)
    return service, refs, preparation, image_path, manifest


def _snapshot(service, prep, monkeypatch):
    monkeypatch.setattr(
        "vscs.application.caps.visual_candidate_quality.prepare_visual_identity",
        lambda *_args, **_kwargs: prep,
    )
    return service.snapshot("STORY-LOC-001", 7)


def test_local_candidate_quality_snapshot_checks_review_provenance(tmp_path, monkeypatch):
    service, _refs, prep, _image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    assert snap.reference_id == 7
    assert snap.accepted_fields == prep.accepted_fields
    assert snap.deferred_fields == prep.deferred_fields


def test_technical_only_review_is_explicitly_not_semantic_pass(tmp_path, monkeypatch):
    service, refs, prep, _image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    report = service.evaluate(snap)
    assert report.semantic is None
    assert report.decision in {"SEMANTIC_REVIEW_NOT_RUN", "REGENERATE_RECOMMENDED"}
    assert any("cannot identify objects" in item for item in report.recommendations)
    saved = service.save(report)
    payload = json.loads(saved.read_text(encoding="utf-8"))
    assert payload["governance"] == "advisory_only_no_approval"
    assert payload["semantic"] is None
    assert payload["deferred_fields"] == ["lighting", "architecture"]
    refs.approve.assert_not_called()
    refs.archive.assert_not_called()
    refs.set_primary.assert_not_called()


def test_semantic_model_receives_reviewed_fields_and_deferred_context(tmp_path, monkeypatch):
    service, _refs, prep, _image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    good = SemanticMetric(name="Review", score=85, summary="No decisive contradiction.")
    model = SemanticModelResult(
        prompt_adherence=good,
        category_validity=good,
        visible_text=good,
        canon_consistency=good,
        engineering_plausibility=good,
        cinematic_quality=good,
        violations=("An additional door may be visible.",),
        recommendations=("Check the second doorway against the reviewed floor plan.",),
        summary="Plausible room; door count needs operator review.",
    )
    provider = SimpleNamespace(
        provider_name="Fake vision",
        model_name="test",
        evaluate=Mock(return_value=model),
    )
    report = service.evaluate(snap, semantic_provider=provider)
    assert report.semantic is not None
    assert report.decision != "APPROVED"
    kwargs = provider.evaluate.call_args.kwargs
    assert "A rectangular room" in kwargs["visual_identity"]
    assert "lighting" in kwargs["production_notes"]
    assert "console sits beside" in kwargs["production_notes"]
    assert "additional door" in "\n".join(report.recommendations)


def test_changed_image_is_refused_before_review(tmp_path, monkeypatch):
    service, _refs, prep, image, _manifest = _scenario(tmp_path)
    _snapshot(service, prep, monkeypatch)
    image.write_bytes(b"tampered image")
    with pytest.raises(CandidateQualityError, match="provenance"):
        service.snapshot("STORY-LOC-001", 7)


def test_stale_cap_design_refuses_report_persistence(tmp_path, monkeypatch):
    service, refs, prep, _image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    result = service.evaluate(snap)
    monkeypatch.setattr(
        "vscs.application.caps.visual_candidate_quality.prepare_visual_identity",
        lambda *_a, **_kw: replace(prep, review_fingerprint="new-review"),
    )
    with pytest.raises(CandidateQualityError, match="provenance"):
        service.save(result)
    refs.approve.assert_not_called()


def test_wrong_reference_role_is_not_evaluated(tmp_path, monkeypatch):
    service, refs, prep, _image, _manifest = _scenario(tmp_path)
    refs.get.return_value.role = CanonicalReferenceRole.PRIMARY
    monkeypatch.setattr(
        "vscs.application.caps.visual_candidate_quality.prepare_visual_identity",
        lambda *_a, **_kw: prep,
    )
    with pytest.raises(CandidateQualityError, match="supplementary"):
        service.snapshot("STORY-LOC-001", 7)


def test_candidate_quality_ui_is_read_only(qtbot, tmp_path, monkeypatch):
    service, _refs, prep, _image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    result = service.evaluate(snap)
    dialog = CandidateQualityReportDialog(result, "local.report.json")
    qtbot.addWidget(dialog)
    assert dialog.findChild(QImage, "visualCandidateQualityDetails") is None
    from PySide6.QtWidgets import QPlainTextEdit

    detail = dialog.findChild(QPlainTextEdit, "visualCandidateQualityDetails")
    assert detail is not None and detail.isReadOnly()
    assert "NON-AUTHORITATIVE" in detail.toPlainText()


def test_operator_without_candidate_is_informed(qtbot, monkeypatch):
    widget = SimpleNamespace(
        reference_gallery=SimpleNamespace(selected_reference=lambda: None),
        profile=None,
    )
    messages = []
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *_args: messages.append("info"),
    )
    _review_selected(widget)
    assert messages == ["info"]


def test_operator_cancel_never_starts_semantic_or_offline_work(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QWidget

    from vscs.presentation.widgets import cap_visual_candidate_quality as ui

    service, refs, preparation, _image, _manifest = _scenario(tmp_path)
    snapshot = _snapshot(service, preparation, monkeypatch)
    service.snapshot = Mock(return_value=snapshot)
    service.evaluate = Mock()
    service.save = Mock()
    monkeypatch.setattr(ui, "CandidateQualityReviewService", lambda _refs: service)
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Cancel,
    )
    widget = QWidget()
    qtbot.addWidget(widget)
    widget.reference_gallery = SimpleNamespace(selected_reference=lambda: refs.get.return_value)
    widget.profile = SimpleNamespace(asset_id=preparation.asset_id)
    widget.reference_service = refs
    _review_selected(widget)
    service.evaluate.assert_not_called()
    service.save.assert_not_called()
    refs.approve.assert_not_called()


def test_offline_review_progress_explicitly_states_no_charge(qtbot):
    from PySide6.QtWidgets import QWidget

    from vscs.presentation.widgets.automation_progress import _OperationDialog

    host = QWidget()
    qtbot.addWidget(host)
    dialog = _OperationDialog("Candidate Quality Review", "STORY-LOC-001", host, may_charge=False)
    qtbot.addWidget(dialog)
    assert "no provider charge" in dialog.status_label.text().lower()


def test_paid_review_progress_discloses_possible_charge(qtbot):
    from PySide6.QtWidgets import QWidget

    from vscs.presentation.widgets.automation_progress import _OperationDialog

    host = QWidget()
    qtbot.addWidget(host)
    dialog = _OperationDialog("Candidate Quality Review", "STORY-LOC-001", host, may_charge=True)
    qtbot.addWidget(dialog)
    assert "may incur a charge" in dialog.status_label.text()


def test_repeated_reviews_preserve_individual_audit_files(tmp_path, monkeypatch):
    service, _refs, prep, _image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    report = service.evaluate(snap)
    first = service.save(report)
    second = service.save(report)
    assert first != second
    assert first.exists() and second.exists()
    assert (
        json.loads(first.read_text(encoding="utf-8"))["report_id"]
        != json.loads(second.read_text(encoding="utf-8"))["report_id"]
    )


def test_approved_primary_is_forwarded_only_as_a_separate_comparison_image(tmp_path, monkeypatch):
    service, refs, prep, image, _manifest = _scenario(tmp_path)
    primary = image.parent / "approved_primary.png"
    primary.write_bytes(image.read_bytes())
    refs.list_for_cap.return_value = (
        refs.get.return_value,
        SimpleNamespace(
            id=19,
            reference_type=CanonicalReferenceType.IMAGE,
            role=CanonicalReferenceRole.PRIMARY,
            status=CanonicalReferenceStatus.APPROVED,
            file_path=primary.relative_to(tmp_path),
        ),
    )
    snap = _snapshot(service, prep, monkeypatch)
    assert snap.primary_reference_path == primary
    good = SemanticMetric(name="Identity", score=85, summary="Consistent appearance")
    model = SemanticModelResult(
        prompt_adherence=good,
        category_validity=good,
        visible_text=good,
        canon_consistency=good,
        engineering_plausibility=good,
        cinematic_quality=good,
        summary="Candidate has plausible geometry",
    )
    provider = SimpleNamespace(
        provider_name="Fake vision",
        model_name="test",
        evaluate=Mock(return_value=model),
    )
    report = service.evaluate(snap, semantic_provider=provider)
    assert report.semantic is not None
    assert provider.evaluate.call_args.kwargs["primary_reference_path"] == primary


def _corrected_quality_scenario(tmp_path, monkeypatch):
    service, refs, prep, image, _manifest = _scenario(tmp_path)
    source = _snapshot(service, prep, monkeypatch)
    source_audit = (
        tmp_path
        / "Canonical Assets"
        / source.asset_id
        / ".metadata"
        / "evaluation"
        / "room.previous.candidate_quality.json"
    )
    source_audit.parent.mkdir(parents=True, exist_ok=True)
    source_audit.write_text(
        json.dumps(
            {
                "asset_id": source.asset_id,
                "reference_id": 7,
                "image_sha256": source.image_sha256,
                "technical": {"overall_score": 82},
                "semantic": {
                    "overall_score": 72,
                    "metrics": [
                        {"name": "Draft design consistency", "score": 45},
                    ],
                },
            }
        ),
        encoding="utf-8",
    )
    child = image.parent / "room_corrected.png"
    child.write_bytes(image.read_bytes())
    child_hash = hashlib.sha256(child.read_bytes()).hexdigest()
    provenance = {
        "asset_id": source.asset_id,
        "image_sha256": child_hash,
        "specification_fingerprint": prep.specification_fingerprint,
        "review_fingerprint": prep.review_fingerprint,
        "governance": "non-authoritative_candidate_not_MASTER",
        "prompt": "CORRECTED reviewed design",
        "regeneration": {
            "original_reference_id": 7,
            "parent_reference_id": 7,
            "attempt": 1,
            "source_quality_report": str(source_audit.relative_to(tmp_path)),
            "source_quality_report_sha256": hashlib.sha256(source_audit.read_bytes()).hexdigest(),
            "source_image_sha256": source.image_sha256,
        },
    }
    child_manifest = _manifest.with_name("room_corrected.json")
    child_manifest.write_text(json.dumps(provenance), encoding="utf-8")
    old_reference = refs.get.return_value
    new_reference = SimpleNamespace(
        id=8,
        cap_id=old_reference.cap_id,
        reference_type=old_reference.reference_type,
        role=old_reference.role,
        status=old_reference.status,
        locked=False,
        file_path=child.relative_to(tmp_path),
        description=provenance["prompt"],
    )
    refs.get.return_value = new_reference
    refs.list_for_cap.return_value = (old_reference, new_reference)
    return service, prep, child_manifest, source_audit


def test_corrected_quality_report_compares_to_saved_semantic_source(tmp_path, monkeypatch):
    service, prep, _manifest, _audit = _corrected_quality_scenario(tmp_path, monkeypatch)
    snap = service.snapshot(prep.asset_id, 8)
    assert snap.correction_attempt == 1
    assert snap.parent_reference_id == 7
    assert snap.previous_technical_score == 82
    assert snap.previous_semantic_score == 72
    assert snap.previous_design_consistency_score == 45
    report = service.evaluate(snap)
    comparison = report.as_dict()["correction_comparison"]
    assert comparison["previous_technical"] == 82
    assert comparison["current_semantic"] is None
    assert comparison["semantic_delta"] is None
    assert comparison["previous_design_consistency"] == 45


def test_corrected_quality_report_fails_when_source_audit_was_modified(tmp_path, monkeypatch):
    service, prep, _manifest, audit = _corrected_quality_scenario(tmp_path, monkeypatch)
    audit.write_text("{}", encoding="utf-8")
    with pytest.raises(CandidateQualityError, match="source evidence mismatch"):
        service.snapshot(prep.asset_id, 8)


def test_f542_candidate_review_triage_is_read_only_and_never_generates(
    qtbot, tmp_path, monkeypatch
):
    from PySide6.QtWidgets import QComboBox, QDialog, QPlainTextEdit, QPushButton

    service, refs, prep, _image, _manifest = _scenario(tmp_path)
    snapshot = _snapshot(service, prep, monkeypatch)
    technical = service.evaluate(snapshot)
    semantic = SimpleNamespace(
        decision=SimpleNamespace(value="regenerate"),
        overall_score=65,
        provider="Fake vision",
        model="fake-model",
        metrics=(),
        detected_features=(),
        violations=("The required door is absent from the room.",),
    )
    review = replace(technical, semantic=semantic)
    dialog = CandidateQualityReportDialog(review, "local.report.json", references=refs)
    qtbot.addWidget(dialog)
    button = dialog.findChild(QPushButton, "generalVisualCorrectionTriage")
    assert button is not None and button.isEnabled()
    child_dialogs = []

    def examine_triage_window(window):
        child_dialogs.append(window)
        fields = window.findChild(QComboBox, "generalTriageReviewedField")
        defect = window.findChild(QComboBox, "generalTriageDefectType")
        reason = window.findChild(QPlainTextEdit, "generalTriageObservedFailure")
        output = window.findChild(QPlainTextEdit, "generalTriageAssessment")
        classify = window.findChild(QPushButton, "generalTriageClassify")
        assert fields is not None and fields.currentData() == "layout"
        assert defect is not None
        assert reason is not None
        assert output is not None and output.isReadOnly()
        assert classify is not None
        assert "REQUIRES_HUMAN_VERIFICATION" in output.toPlainText()
        defect.setCurrentIndex(defect.findData("missing_component"))
        reason.setPlainText("The required reviewed doorway is missing.")
        classify.click()
        assert "reconstruct_component -> verify_design" in output.toPlainText()
        assert "No API call" in output.toPlainText()
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(QDialog, "exec", examine_triage_window)
    button.click()
    assert len(child_dialogs) == 1
    refs.approve.assert_not_called()
    refs.set_primary.assert_not_called()
    refs.archive.assert_not_called()


def _saved_semantic_scenario(tmp_path, monkeypatch):
    service, refs, prep, image, _manifest = _scenario(tmp_path)
    snap = _snapshot(service, prep, monkeypatch)
    metric = SemanticMetric(name="Continuity", score=72, summary="Needs review.")
    model = SemanticModelResult(
        prompt_adherence=metric,
        category_validity=metric,
        visible_text=metric,
        canon_consistency=metric,
        engineering_plausibility=metric,
        cinematic_quality=metric,
        violations=("Door count not established.",),
        summary="Saved semantic report for repeatable operator review.",
    )
    provider = SimpleNamespace(
        provider_name="Fake saved vision",
        model_name="mock-only",
        evaluate=Mock(return_value=model),
    )
    result = service.evaluate(snap, semantic_provider=provider)
    path = service.save(result)
    return service, refs, prep, image, result, path, provider


def test_saved_semantic_review_reopens_without_new_provider_call(tmp_path, monkeypatch):
    service, refs, _prep, image, original, path, provider = _saved_semantic_scenario(
        tmp_path, monkeypatch
    )
    before_image = image.read_bytes()
    before_report = path.read_bytes()
    before_names = set(path.parent.iterdir())
    calls = provider.evaluate.call_count
    restored, reopened_path = reopen_saved_candidate_review(service, "STORY-LOC-001", 7)
    assert reopened_path == path
    assert restored.as_dict() == original.as_dict()
    assert restored.semantic is not None
    assert provider.evaluate.call_count == calls
    assert path.read_bytes() == before_report
    assert image.read_bytes() == before_image
    assert set(path.parent.iterdir()) == before_names
    refs.approve.assert_not_called()
    refs.archive.assert_not_called()
    refs.set_primary.assert_not_called()


def test_saved_review_refuses_tampered_cap_fingerprint(tmp_path, monkeypatch):
    service, _refs, prep, _image, _original, _path, _provider = _saved_semantic_scenario(
        tmp_path, monkeypatch
    )
    monkeypatch.setattr(
        "vscs.application.caps.visual_candidate_quality.prepare_visual_identity",
        lambda *_args, **_kwargs: replace(prep, review_fingerprint="changed-cap"),
    )
    with pytest.raises(CandidateQualityError):
        reopen_saved_candidate_review(service, "STORY-LOC-001", 7)


def test_saved_review_refuses_tampered_source_image(tmp_path, monkeypatch):
    service, _refs, _prep, image, _original, _path, _provider = _saved_semantic_scenario(
        tmp_path, monkeypatch
    )
    image.write_bytes(b"tampered image bytes")
    with pytest.raises(CandidateQualityError):
        reopen_saved_candidate_review(service, "STORY-LOC-001", 7)


def test_saved_review_refuses_newest_stale_report_without_fallback(tmp_path, monkeypatch):
    service, _refs, _prep, _image, _original, path, _provider = _saved_semantic_scenario(
        tmp_path, monkeypatch
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["review_fingerprint"] = "stale"
    newer = path.parent / "room.zzzzzzzzzzzz.candidate_quality.json"
    newer.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(CandidateQualityError, match="stale"):
        reopen_saved_candidate_review(service, "STORY-LOC-001", 7)


def test_saved_review_refuses_partial_or_modified_evaluation(tmp_path, monkeypatch):
    service, _refs, _prep, _image, _original, path, _provider = _saved_semantic_scenario(
        tmp_path, monkeypatch
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["semantic"]["violations"] = ["unverified replacement evidence"]
    payload["semantic"]["overall_score"] = 88
    # Tampering should not be trusted if the decision or reconstruction conflicts.
    payload["decision"] = "APPROVED"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(CandidateQualityError, match="invalid"):
        reopen_saved_candidate_review(service, "STORY-LOC-001", 7)


def test_technical_only_report_cannot_be_opened_as_saved_semantic(tmp_path, monkeypatch):
    service, _refs, prep, _image, _manifest = _scenario(tmp_path)
    snapshot = _snapshot(service, prep, monkeypatch)
    service.save(service.evaluate(snapshot))
    with pytest.raises(CandidateQualityError, match="semantic"):
        reopen_saved_candidate_review(service, "STORY-LOC-001", 7)


def test_open_saved_review_ui_does_not_run_new_evaluation(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog, QWidget

    from vscs.presentation.widgets import cap_visual_candidate_quality as ui

    service, refs, prep, _image, original, path, provider = _saved_semantic_scenario(
        tmp_path, monkeypatch
    )
    service.evaluate = Mock(side_effect=AssertionError("No new evaluation allowed"))
    service.save = Mock(side_effect=AssertionError("No new report allowed"))
    monkeypatch.setattr(ui, "CandidateQualityReviewService", lambda _refs: service)
    recorded = []

    class SavedDialog:
        def __init__(self, result, relative_path, *_args):
            recorded.append((result, relative_path))

        def exec(self):
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(ui, "CandidateQualityReportDialog", SavedDialog)
    host = QWidget()
    qtbot.addWidget(host)
    host.reference_gallery = SimpleNamespace(selected_reference=lambda: refs.get.return_value)
    host.profile = SimpleNamespace(asset_id=prep.asset_id)
    host.reference_service = refs
    ui._reopen_saved_candidate_review(host)
    assert len(recorded) == 1
    assert recorded[0][0].as_dict() == original.as_dict()
    assert recorded[0][1] == str(path.relative_to(tmp_path))
    assert provider.evaluate.call_count == 1
    service.evaluate.assert_not_called()
    service.save.assert_not_called()
    refs.approve.assert_not_called()
    refs.archive.assert_not_called()
    refs.set_primary.assert_not_called()


def test_local_candidate_controls_follow_source_scope_and_lifecycle(qtbot, tmp_path):
    from PySide6.QtWidgets import QPushButton

    from vscs.presentation.widgets.cap_visual_candidate_quality import _update_button

    _service, refs, prep, image, manifest = _scenario(tmp_path)
    selected = refs.get.return_value
    dialog = SimpleNamespace(
        profile=refs.caps.get(prep.asset_id),
        project_directory=tmp_path,
        reference_gallery=SimpleNamespace(selected_reference=lambda: selected),
    )
    attributes = (
        "candidate_quality_button",
        "candidate_saved_review_button",
        "candidate_correction_button",
        "candidate_human_correction_button",
        "candidate_requalification_button",
    )
    buttons = []
    for attribute in attributes:
        button = QPushButton()
        qtbot.addWidget(button)
        setattr(dialog, attribute, button)
        buttons.append(button)

    _update_button(dialog)
    assert all(button.isEnabled() for button in buttons)

    # Same filename and lifecycle, but shot-driven lineage is not B.5.26.
    derived = image.parent.parent / "Derived" / image.name
    derived.parent.mkdir()
    derived.write_bytes(image.read_bytes())
    selected.file_path = derived.relative_to(tmp_path)
    _update_button(dialog)
    assert not any(button.isEnabled() for button in buttons)

    selected.file_path = image.relative_to(tmp_path)
    selected.locked = True
    selected.status = CanonicalReferenceStatus.APPROVED
    _update_button(dialog)
    assert not any(button.isEnabled() for button in buttons)

    selected.locked = False
    selected.status = CanonicalReferenceStatus.CANDIDATE
    _update_button(dialog)
    assert all(button.isEnabled() for button in buttons)
    manifest.unlink()
    _update_button(dialog)
    assert not any(button.isEnabled() for button in buttons)
