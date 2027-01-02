"""Practical, explicitly consented OpenAI MASTER candidate and review workflow."""

from __future__ import annotations

from typing import Literal, cast

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from vscs.application.caps.openai_master_approval import MasterApprovalService
from vscs.application.caps.openai_master_candidates import (
    ImageConsent,
    ImageInput,
    ImageOutput,
    MasterCandidateService,
    MasterImageRequest,
)
from vscs.application.caps.openai_master_preparation import IndependentMasterPreparation
from vscs.application.caps.openai_master_review import (
    CandidateReview,
    FieldFinding,
    MasterCandidateReviewService,
)
from vscs.infrastructure.ai.openai_master_image import OpenAIMasterImageProvider
from vscs.presentation.widgets.automation_progress import AutomationProgressRunner


class _ProgressProvider:
    """Keep database work on the UI thread; only the API call runs in the worker."""

    def __init__(self, parent: QWidget, request: MasterImageRequest) -> None:
        self.runner = AutomationProgressRunner(parent)
        self.provider = OpenAIMasterImageProvider.from_request(request)

    def generate(self, request: MasterImageRequest, images: tuple[ImageInput, ...]) -> ImageOutput:
        return self.runner.run(
            "OpenAI MASTER Candidate",
            request.preparation.asset_id,
            lambda: self.provider.generate(request, images),
        )


class OpenAIMasterCandidateDialog(QDialog):
    def __init__(
        self,
        candidates: MasterCandidateService,
        request: MasterImageRequest,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self.candidates = candidates
        self.request = request
        self.reviews = MasterCandidateReviewService(candidates)
        self.setWindowTitle("OpenAI MASTER Candidate — Review and Approve")
        self.resize(900, 740)
        layout = QVBoxLayout(self)
        plan = request.preparation
        summary = QPlainTextEdit()
        summary.setReadOnly(True)
        inherited = "".join(
            f"Locked input {ref.asset_id} / {ref.reference_id} v{ref.version} — SHA256 {ref.sha256}\n"
            for ref in plan.related
        )
        scope = (
            "Independent asset"
            if isinstance(plan, IndependentMasterPreparation)
            else "Production Shot"
        )
        summary.setPlainText(
            f"{scope} | {plan.asset_id} | {plan.story_id or 'No Story'}\n"
            f"OpenAI Images API | {request.settings.model} | {request.settings.quality}\n"
            f"Size: {request.size} | Attempt limit: {request.settings.max_attempts}\n"
            "Cost unknown; separate API billing applies. Each attempt requires consent.\n\n"
            f"{inherited}{plan.provider_prompt}"
        )
        layout.addWidget(summary)
        self.operator = QLineEdit()
        self.operator.setPlaceholderText("Named reviewer / operator")
        layout.addWidget(self.operator)
        self.attempt = QComboBox()
        self.attempt.currentIndexChanged.connect(self._show_candidate)
        layout.addWidget(self.attempt)
        self.preview = QLabel("No candidate selected")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.preview, 1)
        self.state = QLabel()
        self.state.setWordWrap(True)
        self.state.setTextFormat(Qt.TextFormat.PlainText)
        self.current_review: CandidateReview | None = None
        layout.addWidget(self.state)
        self.generate_button = QPushButton("Generate One MASTER Candidate")
        self.generate_button.clicked.connect(self._generate)
        layout.addWidget(self.generate_button)
        self.review_button = QPushButton("Review Selected Candidate")
        self.review_button.clicked.connect(self._review)
        layout.addWidget(self.review_button)
        self.regenerate_button = QPushButton("Regenerate Rejected / Deferred Candidate")
        self.regenerate_button.clicked.connect(self._regenerate)
        layout.addWidget(self.regenerate_button)
        self.approve_button = QPushButton("Approve & Lock MASTER")
        self.approve_button.clicked.connect(self._approve)
        layout.addWidget(self.approve_button)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self._refresh()

    def _refresh(self, selected: str = "") -> None:
        self.attempt.blockSignals(True)
        self.attempt.clear()
        directory = self.candidates._directory(self.request)
        if directory.exists():
            for attempt in sorted(directory.iterdir()):
                try:
                    self.candidates.inspect_candidate(self.request, attempt.name)
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                self.attempt.addItem(attempt.name)
        if selected:
            self.attempt.setCurrentText(selected)
        self.attempt.blockSignals(False)
        self._show_candidate()

    def _show_candidate(self) -> None:
        attempt = self.attempt.currentText()
        self.preview.clear()
        self.current_review = None
        self.review_button.setText("Review Selected Candidate")
        self.review_button.setEnabled(False)
        self.regenerate_button.setEnabled(False)
        self.approve_button.setEnabled(False)
        if not attempt:
            self.state.setText("No current saved candidate. Generate only after consent.")
            return
        try:
            raw = self.candidates.inspect_candidate(self.request, attempt)
            pixmap = QPixmap()
            if not pixmap.loadFromData(raw):
                raise ValueError("Cannot display candidate")
            self.preview.setPixmap(
                pixmap.scaled(
                    600,
                    360,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            try:
                review = self.reviews.reopen(self.request, attempt)
            except FileNotFoundError:
                self.review_button.setEnabled(True)
                self.state.setText("Candidate only — human review required.")
                return
            self.current_review = review
            self.review_button.setText("Revise Human Review…")
            self.review_button.setEnabled(True)
            pending = [
                f"{item.field_id}: {item.decision}"
                for item in review.findings
                if item.decision != "accept"
            ]
            status = (
                "Approval blocked by "
                + ", ".join(pending)
                + ". Revise the review to correct a mistake."
                if pending
                else "All fields accepted. Awaiting explicit MASTER approval."
            )
            self.state.setText(
                f"Human review saved (revision {review.revision}, {review.reviewer}). " + status
            )
            self.regenerate_button.setEnabled(not review.all_accepted)
            self.approve_button.setEnabled(review.all_accepted)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            self.state.setText(f"Candidate blocked: {exc}")

    def _generate(self) -> None:
        self._run_generation("")

    def _regenerate(self) -> None:
        self._run_generation(self.attempt.currentText())

    def _run_generation(self, parent_attempt: str) -> None:
        actor = self.operator.text().strip()
        if not actor:
            QMessageBox.warning(self, "MASTER Candidate", "Enter a named operator first.")
            return
        try:
            MasterApprovalService(self.candidates).ensure_available(self.request)
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "MASTER Candidate", str(exc))
            return
        action = "Regenerate" if parent_attempt else "Generate"
        answer = QMessageBox.question(
            self,
            f"{action} ONE paid API candidate?",
            f"Model: {self.request.settings.model}\n"
            f"Quality: {self.request.settings.quality}; size: {self.request.size}\n"
            f"Parent attempt: {parent_attempt or 'None'}\n"
            "Use the displayed prompt and reviewed references? Cost unknown; "
            "OpenAI API billing is separate from ChatGPT. No automatic retry. "
            "This does not approve the candidate or launch video generation.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            consent = ImageConsent.confirmed(self.request, actor, parent_attempt_id=parent_attempt)
            provider = _ProgressProvider(self, self.request)
            self.candidates.generate(self.request, consent, provider)
            self._refresh(consent.attempt_id)
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "MASTER Candidate", str(exc))
            self._refresh()

    def _review(self) -> None:
        actor = self.operator.text().strip()
        attempt = self.attempt.currentText()
        if not actor or not attempt:
            QMessageBox.warning(self, "MASTER Review", "Select a candidate and enter a reviewer.")
            return
        previous = self.current_review
        saved = {item.field_id: item for item in previous.findings} if previous else {}
        dialog = QDialog(self)
        dialog.setWindowTitle(
            "Revise Human Review" if previous else "Compare candidate against accepted CAP fields"
        )
        dialog.resize(800, 740)
        outer = QVBoxLayout(dialog)
        preview = QLabel()
        pixmap = self.preview.pixmap()
        if pixmap is not None:
            preview.setPixmap(pixmap)
        outer.addWidget(preview)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        fields = QVBoxLayout(body)
        controls: list[tuple[str, QComboBox, QPlainTextEdit]] = []
        for field_id, expected in self.request.preparation.accepted_fields:
            group = QGroupBox(field_id.replace("_", " ").title())
            form = QFormLayout(group)
            label = QLabel(expected)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            form.addRow("Reviewed specification", label)
            decision = QComboBox()
            decision.addItems(["defer", "accept", "reject"])
            decision.setAccessibleName(f"{group.title()} decision")
            form.addRow("Decision", decision)
            evidence = QPlainTextEdit()
            evidence.setPlaceholderText("Specific visible evidence")
            evidence.setAccessibleName(f"{group.title()} visual evidence")
            evidence.setMinimumHeight(80)
            if field_id in saved:
                decision.setCurrentText(saved[field_id].decision)
                evidence.setPlainText(saved[field_id].evidence)
            form.addRow("Evidence / reason", evidence)
            fields.addWidget(group)
            controls.append((field_id, decision, evidence))
        fields.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        reason = QPlainTextEdit()
        if previous:
            prior = QLabel(
                f"Revision {previous.revision} by {previous.reviewer} • {previous.reviewed_at}"
            )
            prior.setTextFormat(Qt.TextFormat.PlainText)
            prior.setWordWrap(True)
            if previous.correction_reason:
                prior.setText(prior.text() + "\nPrevious reason: " + previous.correction_reason)
            outer.addWidget(prior)
            outer.addWidget(
                QLabel("Correction reason (required). The previous review will be retained.")
            )
            reason.setObjectName("masterReviewCorrectionReason")
            reason.setAccessibleName("Correction reason")
            reason.setMaximumHeight(72)
            outer.addWidget(reason)
        save = QPushButton(
            "Save Review Correction (no generation or approval)"
            if previous
            else "Save Human Review (not MASTER approval)"
        )

        def validate_form() -> None:
            complete = all(note.toPlainText().strip() for _, _, note in controls)
            if previous:
                complete = (
                    complete
                    and bool(reason.toPlainText().strip())
                    and any(
                        saved[key].decision != choice.currentText()
                        or saved[key].evidence != note.toPlainText()
                        for key, choice, note in controls
                    )
                )
            save.setEnabled(complete)

        for _, choice, note in controls:
            choice.currentTextChanged.connect(validate_form)
            note.textChanged.connect(validate_form)
        reason.textChanged.connect(validate_form)
        validate_form()
        save.clicked.connect(dialog.accept)
        outer.addWidget(save)
        if not dialog.exec():
            return
        findings = tuple(
            FieldFinding(
                key,
                cast(Literal["accept", "reject", "defer"], decision.currentText()),
                evidence.toPlainText(),
            )
            for key, decision, evidence in controls
        )
        try:
            if previous:
                self.reviews.revise(self.request, previous, actor, findings, reason.toPlainText())
            else:
                self.reviews.record(self.request, attempt, actor, findings)
            self._show_candidate()
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "MASTER Review", str(exc))
            self._show_candidate()

    def _approve(self) -> None:
        actor = self.operator.text().strip()
        attempt = self.attempt.currentText()
        if not actor or not attempt:
            QMessageBox.warning(
                self, "MASTER Approval", "Select a candidate and enter your name before approval."
            )
            return
        expected = self.current_review
        if not expected or not expected.all_accepted or expected.attempt_id != attempt:
            QMessageBox.warning(
                self, "MASTER Approval", "Accept all fields in a saved human review first."
            )
            return
        answer = QMessageBox.question(
            self,
            "Approve & Lock MASTER",
            f"Explicitly approve this exact reviewed OpenAI API image for "
            f"{self.request.preparation.asset_id}? It becomes the canonical MASTER; "
            "CAP Canon and Production approval remain separate.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            entry = MasterApprovalService(self.candidates).approve_and_lock(
                self.request, attempt, actor, expected_review=expected
            )
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "MASTER Approval", str(exc))
            self._show_candidate()
            return
        QMessageBox.information(
            self, "MASTER Locked", f"{entry.reference_id} locked. Review shot-required views next."
        )
        self.accept()
