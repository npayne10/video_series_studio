"""CAP gallery integration for semantic image evaluation."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any, override

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from vscs.application.siee import SemanticImageEvaluationEngine, SIEEError
from vscs.domain.caps import (
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    CanonicalReferenceType,
)
from vscs.infrastructure.ai import AICredentialStore
from vscs.infrastructure.ai.openai_semantic_evaluator import OpenAISemanticImageEvaluator
from vscs.infrastructure.configuration import ConfigurationService
from vscs.presentation.widgets import cap_manager
from vscs.presentation.widgets.cap_reference_evaluation_context import (
    locked_master_context,
    preserve_previous_report,
)


def _absolute(dialog: Any, path: Path) -> Path:
    return path if path.is_absolute() else Path(dialog.project_directory) / path


def _approved_primary(dialog: Any, selected_id: int) -> Path | None:
    if dialog.profile is None or dialog.reference_service is None:
        return None
    for reference in dialog.reference_service.list_for_cap(dialog.profile.asset_id):
        if (
            reference.id != selected_id
            and reference.reference_type is CanonicalReferenceType.IMAGE
            and reference.role is CanonicalReferenceRole.PRIMARY
            and reference.status is CanonicalReferenceStatus.APPROVED
        ):
            path = _absolute(dialog, reference.file_path)
            return path if path.is_file() else None
    return None


def _format_report(report: Any, report_path: Path) -> str:
    metrics = "\n".join(
        f"• {metric.name}: {metric.score}/100{' [BLOCKING]' if metric.blocking else ''}\n  {metric.summary}"
        + ("\n  Evidence: " + "; ".join(metric.evidence) if metric.evidence else "")
        for metric in report.metrics
    )
    features = "\n".join(f"• {item}" for item in report.detected_features) or "• None listed"
    violations = "\n".join(f"• {item}" for item in report.violations) or "• None"
    recommendations = "\n".join(f"• {item}" for item in report.recommendations) or "• None"
    unverified = "\n".join(f"• {item}" for item in report.unverified_features) or "• None"
    comparison = (
        "Not applicable — selected image is the approved locked MASTER"
        if report.locked_master
        else ("Yes" if report.primary_reference_path else "No")
    )
    context = (
        "Approved locked MASTER — provider advice is advisory, not authority to change it.\n"
        if report.locked_master
        else "Candidate / reference evaluation.\n"
    )
    return (
        context + f"Decision: {report.decision.value.upper()}\n"
        f"Overall semantic score: {report.overall_score}/100\n"
        f"Provider: {report.provider}\nModel: {report.model}\n"
        f"Primary reference comparison: {comparison}\n\n"
        f"Semantic metrics\n{metrics}\n\nDetected features\n{features}\n\n"
        f"Visible violations reported by provider\n{violations}\n\n"
        f"Unverified features (not confirmed violations)\n{unverified}\n\n"
        f"Recommendations\n{recommendations}\n\n"
        f"Summary\n{report.summary}\n\nReport saved to:\n{report_path}"
    )


class SemanticEvaluationProgressDialog(QDialog):
    """Non-dismissable, genuinely indeterminate progress during external SIEE work."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.setObjectName("semanticEvaluationProgressDialog")
        self.setWindowTitle("Semantic Image Evaluation — In Progress")
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setMinimumWidth(420)
        self.status_label = QLabel("Preparing semantic evaluation…")
        self.status_label.setObjectName("semanticEvaluationProgressStatus")
        self.status_label.setWordWrap(True)
        self.elapsed_label = QLabel("Elapsed: 0 seconds")
        self.elapsed_label.setObjectName("semanticEvaluationElapsedTime")
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("semanticEvaluationProgressBar")
        self.progress_bar.setRange(0, 0)
        self._seconds = 0
        self._running = True
        self.outcome: tuple[Any, Exception | None] = (None, None)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        layout = QVBoxLayout(self)
        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.elapsed_label)
        layout.addWidget(QLabel("Please wait. This evaluation may use a paid API request."))

    def _tick(self) -> None:
        self._seconds += 1
        self.elapsed_label.setText(f"Elapsed: {self._seconds} seconds")

    def finish(self) -> None:
        self._running = False
        self._timer.stop()
        self.accept()

    @Slot(object, object)
    def complete(self, result: Any, error: Exception | None) -> None:
        self.outcome = (result, error)
        self.finish()

    def reject(self) -> None:
        if not self._running:
            super().reject()

    @override
    def closeEvent(self, event: Any) -> None:
        if self._running:
            event.ignore()
        else:
            super().closeEvent(event)


class _SemanticWorker(QObject):
    status = Signal(str)
    completed = Signal(object, object)

    def __init__(self, operation: Any) -> None:
        super().__init__()
        self.operation = operation

    @Slot()
    def run(self) -> None:
        try:
            self.status.emit("Submitting evaluation and waiting for the provider response…")
            result = self.operation(self.status.emit)
            self.completed.emit(result, None)
        except Exception as exc:
            self.completed.emit(None, exc)


def run_semantic_with_progress(parent: Any, operation: Any) -> tuple[Any, Exception | None]:
    """Keep the Qt GUI responsive; wait in a nested event loop, not the GUI thread."""
    progress = SemanticEvaluationProgressDialog(parent)
    thread = QThread(progress)
    worker = _SemanticWorker(operation)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.status.connect(progress.status_label.setText)
    worker.completed.connect(progress.complete)
    worker.completed.connect(thread.quit, Qt.ConnectionType.DirectConnection)
    thread.finished.connect(worker.deleteLater)
    thread.start()
    progress.exec()
    thread.quit()
    thread.wait()
    return progress.outcome


def _evaluate_selected(dialog: Any) -> None:
    if getattr(dialog, "_semantic_evaluation_running", False):
        return
    gallery = getattr(dialog, "reference_gallery", None)
    reference = None if gallery is None else gallery.selected_reference()
    if reference is None or reference.reference_type is not CanonicalReferenceType.IMAGE:
        QMessageBox.information(
            dialog, "Semantic Image Evaluation", "Select an image reference first."
        )
        return
    if dialog.profile is None or dialog.project_directory is None:
        return

    try:
        configuration = ConfigurationService()
        configuration.load()
        api_key = AICredentialStore().get_openai_api_key()
        if not api_key:
            raise SIEEError(
                "Configure an OpenAI API key in VSCS Settings before running semantic evaluation."
            )
        model = configuration.settings.ai.openai_model
        asset = dialog.caps.assets.get(dialog.profile.asset_id)
        image_path = _absolute(dialog, reference.file_path)
        locked_master = locked_master_context(dialog, reference, image_path)
        primary_path = None if locked_master else _approved_primary(dialog, reference.id)
        checksum = sha256(image_path.read_bytes()).hexdigest()
        description = dialog.profile.canonical_description
        visual_identity = dialog.profile.visual_identity
        production_notes = dialog.profile.production_notes
        generation_prompt = reference.description
        report_root = (
            Path(dialog.project_directory)
            / "Canonical Assets"
            / dialog.profile.asset_id.upper()
            / ".metadata"
            / "evaluation"
        )
        report_path = report_root / f"{image_path.stem}.siee.json"
    except (SIEEError, OSError, ValueError, RuntimeError) as exc:
        QMessageBox.critical(dialog, "Semantic Image Evaluation", str(exc))
        return

    def evaluate_and_save(status: Any) -> Any:
        provider = OpenAISemanticImageEvaluator(api_key=api_key, model=model)
        report = SemanticImageEvaluationEngine(provider).evaluate(
            image_path,
            asset_id=asset.asset_id,
            asset_name=asset.name,
            category=asset.category,
            canonical_description=description,
            visual_identity=visual_identity,
            production_notes=production_notes,
            generation_prompt=generation_prompt,
            primary_reference_path=primary_path,
            locked_master=locked_master,
        )
        status("Saving the semantic evaluation report…")
        report_root.mkdir(parents=True, exist_ok=True)
        if sha256(image_path.read_bytes()).hexdigest() != checksum:
            raise SIEEError("Image changed during semantic evaluation; report was not saved.")
        payload = report.as_dict()
        payload.update(
            {
                "reference_id": reference.id,
                "reference_title": reference.title,
                "image_sha256": checksum,
                "evaluated_at": datetime.now(UTC).isoformat(),
            }
        )
        if locked_master:
            preserve_previous_report(report_path)
        report_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return report

    dialog._semantic_evaluation_running = True
    _update_button(dialog)
    try:
        report, error = run_semantic_with_progress(dialog, evaluate_and_save)
    finally:
        dialog._semantic_evaluation_running = False
        _update_button(dialog)
    if error is not None:
        QMessageBox.critical(dialog, "Semantic Image Evaluation", str(error))
        return

    from vscs.presentation.widgets.cap_evaluation_report_dialog import EvaluationReportDialog

    EvaluationReportDialog(
        "Semantic Image Evaluation",
        f"{reference.title}: {report.decision.value.upper()} ({report.overall_score}/100 semantic)",
        report.summary,
        _format_report(report, report_path.relative_to(dialog.project_directory)),
        dialog,
    ).exec()


def _update_button(dialog: Any) -> None:
    button = getattr(dialog, "semantic_evaluate_button", None)
    gallery = getattr(dialog, "reference_gallery", None)
    reference = None if gallery is None else gallery.selected_reference()
    if button is not None:
        button.setEnabled(
            not getattr(dialog, "_semantic_evaluation_running", False)
            and reference is not None
            and reference.reference_type is CanonicalReferenceType.IMAGE
        )


def install_semantic_image_evaluation() -> None:
    """Install SIEE controls into the enhanced CAP editor."""
    if getattr(cap_manager.CAPEditorDialog, "_siee_installed", False):
        return
    original_init = cap_manager.CAPEditorDialog.__init__
    original_refresh = cap_manager.CAPEditorDialog._refresh_references

    def siee_init(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        self.semantic_evaluate_button = QPushButton("Semantic Evaluate Selected…")
        self.semantic_evaluate_button.setObjectName("semanticEvaluateCanonicalImageButton")
        self.semantic_evaluate_button.setToolTip(
            "Use a configured vision-capable OpenAI model to evaluate prompt adherence, category, text, canon, engineering and cinematic quality."
        )
        self.semantic_evaluate_button.clicked.connect(lambda: _evaluate_selected(self))
        self.layout().insertWidget(3, self.semantic_evaluate_button)
        gallery = getattr(self, "reference_gallery", None)
        if gallery is not None:
            gallery.gallery.currentItemChanged.connect(lambda *_: _update_button(self))
        _update_button(self)

    def siee_refresh(self: Any) -> None:
        original_refresh(self)
        _update_button(self)

    cap_manager.CAPEditorDialog.__init__ = siee_init
    cap_manager.CAPEditorDialog._refresh_references = siee_refresh
    cap_manager.CAPEditorDialog._siee_installed = True
