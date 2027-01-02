"""Mocked candidate generation and immutable attempt boundaries; no paid API."""

import base64
import stat
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from vscs.application.caps.openai_master_candidates import (
    ImageConsent,
    ImageInput,
    ImageOutput,
    ImageSettings,
    MasterCandidateService,
    MasterImageRequest,
    _release_attempt_lock,
    image_format,
)
from vscs.application.caps.openai_master_preparation import MasterPreparation
from vscs.application.caps.openai_master_review import (
    FieldFinding,
    MasterCandidateReviewService,
)
from vscs.infrastructure.ai.openai_master_image import OpenAIMasterImageProvider
from vscs.infrastructure.configuration import AIProvider, ConfigurationService


def png():
    stream = BytesIO()
    Image.new("RGB", (16, 16)).save(stream, format="PNG")
    return stream.getvalue()


def request(tmp_path):
    plan = MasterPreparation(
        "STORY-001",
        "CAP-PRP-001",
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
    return MasterImageRequest(
        str(tmp_path.resolve()), plan, ImageSettings("gpt-image-2", "medium", 2), "1024x1024"
    )


def service(tmp_path, prepared):
    worker = MasterCandidateService(
        SimpleNamespace(projects=SimpleNamespace(project_directory=tmp_path))
    )
    worker.prepare = Mock(return_value=prepared)
    worker._inputs = Mock(return_value=())
    return worker


def test_image_settings_separate_and_disabled_by_default(tmp_path):
    config = ConfigurationService(tmp_path / "settings.yaml")
    config.load()
    with pytest.raises(ValueError):
        ImageSettings.resolve(config)
    config.settings.ai.provider = AIProvider.OPENAI
    config.settings.ai.openai_image_model = "image-model"
    assert ImageSettings.resolve(config).model == "image-model"
    assert config.settings.ai.openai_model != "image-model"


def test_single_attempt_and_offline_reopen(tmp_path):
    prepared = request(tmp_path)
    worker = service(tmp_path, prepared)
    consent = ImageConsent.confirmed(prepared, "Reviewer")
    provider = Mock()
    provider.generate.return_value = ImageOutput(png(), "request-1")
    path = worker.generate(prepared, consent, provider)
    assert worker.inspect_candidate(prepared, consent.attempt_id) == png()
    with pytest.raises(FileExistsError):
        worker.generate(prepared, consent, provider)
    provider.generate.assert_called_once_with(prepared, ())
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="integrity"):
        worker.inspect_candidate(prepared, consent.attempt_id)


def test_stale_request_prevents_provider(tmp_path):
    prepared = request(tmp_path)
    worker = service(tmp_path, replace(prepared, size="1536x1024"))
    provider = Mock()
    with pytest.raises(ValueError, match="changed"):
        worker.generate(prepared, ImageConsent.confirmed(prepared, "Reviewer"), provider)
    provider.generate.assert_not_called()


def test_bad_image_failure_preserves_attempt_and_limit(tmp_path):
    prepared = request(tmp_path)
    prepared = replace(prepared, settings=replace(prepared.settings, max_attempts=1))
    worker = service(tmp_path, prepared)
    provider = Mock()
    provider.generate.return_value = ImageOutput(b"not an image")
    consent = ImageConsent.confirmed(prepared, "Reviewer")
    with pytest.raises(ValueError):
        worker.generate(prepared, consent, provider)
    attempt = worker._directory(prepared) / consent.attempt_id
    assert (attempt / "failure.json").exists()
    assert not (attempt / "candidate.png").exists()
    with pytest.raises(ValueError, match="limit"):
        worker.generate(prepared, ImageConsent.confirmed(prepared, "Reviewer"), provider)
    provider.generate.assert_called_once()


def test_adapter_exact_model_one_call(tmp_path):
    client = Mock()
    client.images.generate.return_value = SimpleNamespace(
        data=[SimpleNamespace(b64_json=base64.b64encode(png()), revised_prompt="")],
        usage=None,
    )
    prepared = request(tmp_path)
    output = OpenAIMasterImageProvider(client).generate(prepared, ())
    assert image_format(output.content) == "PNG"
    assert client.images.generate.call_args.kwargs["model"] == prepared.settings.model
    assert client.images.generate.call_args.kwargs["n"] == 1
    client.images.edit.assert_not_called()


def test_adapter_reference_edit_error_no_fallback(tmp_path):
    client = Mock()
    client.images.edit.side_effect = RuntimeError("sensitive payload")
    with pytest.raises(ValueError, match="No automatic retry") as error:
        OpenAIMasterImageProvider(client).generate(
            request(tmp_path), (ImageInput("ref.png", png()),)
        )
    assert "sensitive payload" not in str(error.value)
    client.images.edit.assert_called_once()
    client.images.generate.assert_not_called()


def test_review_persistence_and_no_overwrite(tmp_path):
    prepared = request(tmp_path)
    worker = service(tmp_path, prepared)
    provider = Mock()
    provider.generate.return_value = ImageOutput(png())
    consent = ImageConsent.confirmed(prepared, "Reviewer")
    worker.generate(prepared, consent, provider)
    reviews = MasterCandidateReviewService(worker)
    findings = (FieldFinding("geometry", "accept", "Housing matches"),)
    review = reviews.record(prepared, consent.attempt_id, "Reviewer", findings)
    assert review.all_accepted
    assert reviews.reopen(prepared, consent.attempt_id) == review
    with pytest.raises(FileExistsError):
        reviews.record(prepared, consent.attempt_id, "Reviewer", findings)
    provider.generate.assert_called_once()


def test_review_rejection_and_missing_evidence(tmp_path):
    prepared = request(tmp_path)
    worker = service(tmp_path, prepared)
    provider = Mock()
    provider.generate.return_value = ImageOutput(png())
    consent = ImageConsent.confirmed(prepared, "Reviewer")
    path = worker.generate(prepared, consent, provider)
    reviews = MasterCandidateReviewService(worker)
    with pytest.raises(ValueError, match="every accepted"):
        reviews.record(prepared, consent.attempt_id, "Reviewer", ())
    with pytest.raises(ValueError, match="evidence"):
        reviews.record(
            prepared, consent.attempt_id, "Reviewer", (FieldFinding("geometry", "accept", ""),)
        )
    review = reviews.record(
        prepared,
        consent.attempt_id,
        "Reviewer",
        (FieldFinding("geometry", "reject", "Housing differs"),),
    )
    assert not review.all_accepted
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="integrity"):
        reviews.reopen(prepared, consent.attempt_id)
    provider.generate.assert_called_once()


def test_regeneration_requires_rejected_review_and_fresh_consent(tmp_path):
    prepared = request(tmp_path)
    worker = service(tmp_path, prepared)
    provider = Mock()
    provider.generate.return_value = ImageOutput(png())
    first = ImageConsent.confirmed(prepared, "Reviewer")
    original = worker.generate(prepared, first, provider)
    second = ImageConsent.confirmed(prepared, "Reviewer", parent_attempt_id=first.attempt_id)
    with pytest.raises(FileNotFoundError):
        worker.generate(prepared, second, provider)
    reviews = MasterCandidateReviewService(worker)
    review = reviews.record(
        prepared,
        first.attempt_id,
        "Reviewer",
        (FieldFinding("geometry", "reject", "Wrong housing"),),
    )
    assert not review.all_accepted
    second_path = worker.generate(prepared, second, provider)
    assert second_path != original
    assert original.read_bytes() == second_path.read_bytes() == png()
    assert reviews.reopen(prepared, first.attempt_id) == review
    assert provider.generate.call_count == 2


def test_readonly_attempt_lock_cleanup_is_limited_to_the_empty_lock():
    lock = Mock()
    lock.is_symlink.return_value = False
    lock.is_junction.return_value = False
    lock.is_dir.return_value = True
    lock.iterdir.return_value = iter(())
    lock.stat.return_value = SimpleNamespace(st_file_attributes=stat.FILE_ATTRIBUTE_READONLY)
    lock.rmdir.side_effect = [PermissionError("read-only lock"), None]

    _release_attempt_lock(lock)

    lock.chmod.assert_called_once_with(stat.S_IREAD | stat.S_IWRITE)
    assert lock.rmdir.call_count == 2


def test_attempt_lock_cleanup_preserves_nonempty_directory(tmp_path):
    lock = tmp_path / ".active-attempt"
    lock.mkdir()
    evidence = lock / "unexpected.txt"
    evidence.write_text("preserve", encoding="utf-8")

    with pytest.raises(ValueError, match="empty ordinary directory"):
        _release_attempt_lock(lock)

    assert evidence.read_text(encoding="utf-8") == "preserve"


def test_attempt_lock_cleanup_does_not_bypass_unrelated_access_error():
    lock = Mock()
    lock.is_symlink.return_value = False
    lock.is_junction.return_value = False
    lock.is_dir.return_value = True
    lock.iterdir.return_value = iter(())
    lock.stat.return_value = SimpleNamespace(st_file_attributes=0)
    lock.rmdir.side_effect = PermissionError("unrelated access denial")

    with pytest.raises(PermissionError, match="unrelated access denial"):
        _release_attempt_lock(lock)

    lock.chmod.assert_not_called()
    lock.rmdir.assert_called_once()


def test_review_ui_labels_fields_and_preserves_multiline_evidence(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QComboBox, QDialog, QGroupBox, QPlainTextEdit, QWidget

    from vscs.presentation.widgets.openai_master_candidate_dialog import OpenAIMasterCandidateDialog

    prepared = request(tmp_path)
    fields = (
        ("components", "Three buttons"),
        ("geometry", "Reviewed housing"),
        ("materials", "Dark polymer"),
        ("scale", "220 mm high"),
    )
    prepared = replace(prepared, preparation=replace(prepared.preparation, accepted_fields=fields))
    worker = service(tmp_path, prepared)
    provider = Mock()
    provider.generate.return_value = ImageOutput(png())
    consent = ImageConsent.confirmed(prepared, "Reviewer")
    worker.generate(prepared, consent, provider)
    parent = QWidget()
    qtbot.addWidget(parent)
    dialog = OpenAIMasterCandidateDialog(worker, prepared, parent)
    qtbot.addWidget(dialog)
    dialog.operator.setText("Reviewer")

    def review_dialog(review):
        groups = review.findChildren(QGroupBox)
        assert [group.title() for group in groups] == [
            "Components",
            "Geometry",
            "Materials",
            "Scale",
        ]
        for group in groups:
            decision = group.findChild(QComboBox)
            evidence = group.findChild(QPlainTextEdit)
            assert decision.accessibleName() == f"{group.title()} decision"
            assert evidence.accessibleName() == f"{group.title()} visual evidence"
            assert decision.currentText() == "defer"
            decision.setCurrentText("accept")
            evidence.setPlainText("First observation\nSecond observation")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", review_dialog)
    dialog._review()
    saved = dialog.reviews.reopen(prepared, consent.attempt_id)
    assert saved.all_accepted
    assert all(item.evidence == "First observation\nSecond observation" for item in saved.findings)
    assert dialog.approve_button.isEnabled()
    provider.generate.assert_called_once()


@pytest.fixture
def rejected_orbit(tmp_path):
    prepared = request(tmp_path)
    fields = (("atmosphere", "Thin rim"), ("geography", "Coastlines"), ("illumination", "Day"))
    prepared = replace(prepared, preparation=replace(prepared.preparation, accepted_fields=fields))
    worker = service(tmp_path, prepared)
    provider = Mock()
    provider.generate.return_value = ImageOutput(png())
    consent = ImageConsent.confirmed(prepared, "Operator")
    path = worker.generate(prepared, consent, provider)
    reviews = MasterCandidateReviewService(worker)
    original = reviews.record(
        prepared,
        consent.attempt_id,
        "Operator",
        (
            FieldFinding("atmosphere", "accept", "Thin rim"),
            FieldFinding("geography", "reject", "Southern rings"),
            FieldFinding("illumination", "accept", "Day"),
        ),
    )
    updated = (
        original.findings[0],
        FieldFinding("geography", "accept", "Intentional ruins"),
        original.findings[2],
    )
    return worker, prepared, provider, path, reviews, original, updated


def test_revise_legacy_review_preserves_candidate_and_attempt(rejected_orbit):
    import json

    worker, req, provider, image, reviews, first, updated = rejected_orbit
    original = image.with_name("human_review.json")
    data = json.loads(original.read_bytes())
    for key in ("revision", "previous_sha256", "correction_reason"):
        data.pop(key, None)
    original.write_text(json.dumps(data), encoding="utf-8")
    before = original.read_bytes()
    assert reviews.reopen(req, first.attempt_id) == first
    second = reviews.revise(req, first, "Reviewer", updated, "Confirmed ruins")
    assert second.all_accepted and second.revision == 1 and second.reviewer == "Reviewer"
    assert MasterCandidateReviewService(worker).reopen(req, first.attempt_id) == second
    with pytest.raises(ValueError, match="Review changed"):
        reviews.revise(req, first, "Other", updated, "Stale")
    consent = ImageConsent.confirmed(req, "Reviewer", parent_attempt_id=first.attempt_id)
    with pytest.raises(ValueError, match="Regeneration"):
        worker.generate(req, consent, provider)
    third = reviews.revise(
        req, second, "Other", (replace(updated[0], decision="defer"), *updated[1:]), "Check rim"
    )
    assert third.revision == 2 and not reviews.reopen(req, first.attempt_id).all_accepted
    assert original.read_bytes() == before and image.read_bytes() == png()
    provider.generate.assert_called_once()
    middle = image.with_name(second.filename)
    raw = middle.read_bytes()
    middle.write_bytes(raw.replace(b"Confirmed", b"Changed"))
    with pytest.raises(ValueError, match="checksum"):
        reviews.reopen(req, first.attempt_id)
    middle.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="history"):
        reviews.reopen(req, first.attempt_id)
    middle.unlink()
    with pytest.raises(ValueError, match="history"):
        reviews.reopen(req, first.attempt_id)


def test_review_correction_guards(rejected_orbit):
    worker, req, provider, image, reviews, first, updated = rejected_orbit
    for actor, findings, reason in (
        (" ", updated, "Reason"),
        ("Reviewer", updated, " "),
        ("Reviewer", first.findings, "No change"),
        ("Reviewer", updated[1:], "Missing"),
        ("Reviewer", (*updated, updated[0]), "Duplicate"),
        ("Reviewer", (replace(updated[0], evidence=" "), *updated[1:]), "Blank evidence"),
    ):
        with pytest.raises(ValueError):
            reviews.revise(req, first, actor, findings, reason)
    journal = image.with_name("approval_intent.json")
    journal.touch()
    with pytest.raises(ValueError, match="approval has started"):
        reviews.revise(req, first, "Reviewer", updated, "Reason")
    journal.unlink()
    worker.prepare.return_value = replace(req, size="other")
    with pytest.raises(ValueError, match="source changed"):
        reviews.revise(req, first, "Reviewer", updated, "Reason")
    worker.prepare.return_value = req
    image.write_bytes(b"changed")
    with pytest.raises(ValueError):
        reviews.revise(req, first, "Reviewer", updated, "Reason")
    assert not list(image.parent.glob("human_review.*.json"))
    provider.generate.assert_called_once()


def test_correction_dialog_prefills_and_requires_separate_lock(qtbot, monkeypatch, rejected_orbit):
    from PySide6.QtWidgets import (
        QComboBox,
        QDialog,
        QGroupBox,
        QPlainTextEdit,
        QPushButton,
        QWidget,
    )

    from vscs.presentation.widgets.openai_master_candidate_dialog import OpenAIMasterCandidateDialog

    worker, req, provider, image, reviews, first, updated = rejected_orbit
    parent = QWidget()
    qtbot.addWidget(parent)
    dialog = OpenAIMasterCandidateDialog(worker, req, parent)
    qtbot.addWidget(dialog)
    dialog.operator.setText("Reviewer")
    assert "geography: reject" in dialog.state.text()
    assert dialog.review_button.isEnabled() and not dialog.approve_button.isEnabled()

    def edit(form):
        groups = form.findChildren(QGroupBox)
        assert len(groups) == 3
        for group, item in zip(groups, first.findings, strict=True):
            assert group.findChild(QComboBox).currentText() == item.decision
            assert group.findChild(QPlainTextEdit).toPlainText() == item.evidence
        save = next(b for b in form.findChildren(QPushButton) if b.text().startswith("Save"))
        groups[1].findChild(QComboBox).setCurrentText("accept")
        groups[1].findChild(QPlainTextEdit).setPlainText("Intentional ruins")
        assert not save.isEnabled()
        form.findChild(QPlainTextEdit, "masterReviewCorrectionReason").setPlainText(
            "Story confirmed"
        )
        assert save.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", lambda form: QDialog.DialogCode.Rejected)
    dialog._review()
    assert reviews.reopen(req, first.attempt_id) == first
    monkeypatch.setattr(QDialog, "exec", edit)
    dialog._review()
    assert dialog.approve_button.isEnabled() and not dialog.regenerate_button.isEnabled()
    assert reviews.reopen(req, first.attempt_id).findings == updated
    assert not image.with_name("approval_intent.json").exists()
    provider.generate.assert_called_once()
