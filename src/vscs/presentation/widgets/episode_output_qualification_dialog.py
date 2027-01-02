"""Guided AP2 Episode qualification, separated from GPU and draft experimentation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.episode_output_qualification import (
    EpisodeOutputQualificationService,
    EpisodeQualification,
)


class EpisodeOutputQualificationDialog(QDialog):
    """Select no media manually: inspect authority and separately authorize each write."""

    def __init__(
        self,
        service: EpisodeOutputQualificationService,
        episode_id: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.episode_id = episode_id
        self.proposal: EpisodeQualification | None = None
        self.output: Path | None = None
        self.setWindowTitle(f"AP2-EP-01 — Episode Qualification — {episode_id}")
        self.setObjectName("episodeOutputQualificationDialog")
        self.resize(980, 820)
        layout = QVBoxLayout(self)
        guidance = QLabel(
            "Full planned Shot set • current completed tasks • exact selected approved video. "
            "Silent 1280x720 / 24 fps full-shot qualification only. No GPU jobs or media changes.",
            self,
        )
        guidance.setWordWrap(True)
        layout.addWidget(guidance)
        self.status = QLabel("Refresh to inspect persisted Episode authority.", self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.refresh_button = QPushButton("Verify Episode Readiness (Read Only)", self)
        self.refresh_button.clicked.connect(self.refresh_readiness)
        layout.addWidget(self.refresh_button)
        self.details = QPlainTextEdit(self)
        self.details.setObjectName("episodeQualificationEvidence")
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)
        self.shot_selector = QComboBox(self)
        layout.addWidget(self.shot_selector)
        self.open_source_button = QPushButton("Open Verified Selected Shot", self)
        self.open_source_button.clicked.connect(self.open_source)
        layout.addWidget(self.open_source_button)
        form = QFormLayout()
        self.operator = QLineEdit(self)
        self.continuity = QPlainTextEdit(self)
        self.continuity.setMaximumHeight(80)
        self.continuity.setPlaceholderText(
            "Review shot order, source ranges, continuity and boundaries."
        )
        form.addRow("Timeline reviewer", self.operator)
        form.addRow("Continuity review notes", self.continuity)
        self.reviewed = QCheckBox(
            "I reviewed every selected full clip and all adjacent boundaries (if any).", self
        )
        form.addRow(self.reviewed)
        self.publish_button = QPushButton(
            "Publish Immutable Timeline & Declare Shots Complete…", self
        )
        self.publish_button.clicked.connect(self.publish)
        form.addRow(self.publish_button)
        self.assemble_button = QPushButton("Assemble Verified Episode (CPU Only)…", self)
        self.assemble_button.clicked.connect(self.assemble)
        form.addRow(self.assemble_button)
        self.open_output_button = QPushButton("Open Exact Episode Candidate", self)
        self.open_output_button.clicked.connect(self.open_output)
        form.addRow(self.open_output_button)
        self.final_reviewer = QLineEdit(self)
        self.final_notes = QPlainTextEdit(self)
        self.final_notes.setMaximumHeight(80)
        self.final_notes.setPlaceholderText(
            "Record full-output visual QC, including continuity and intended silence."
        )
        self.watched = QCheckBox("I watched the complete identified output.", self)
        self.decision = QComboBox(self)
        self.decision.addItems(["Not reviewed", "Pass", "Fail"])
        self.final_button = QPushButton("Record Explicit Final Output QC Decision…", self)
        self.final_button.clicked.connect(self.record_qc)
        form.addRow("Final reviewer", self.final_reviewer)
        form.addRow("Final QC notes", self.final_notes)
        form.addRow(self.watched)
        form.addRow("Decision", self.decision)
        form.addRow(self.final_button)
        layout.addLayout(form)
        close = QPushButton("Close", self)
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self._reset_actions()

    def _reset_actions(self) -> None:
        self.proposal = None
        self.output = None
        self.shot_selector.clear()
        self.reviewed.setChecked(False)
        self.watched.setChecked(False)
        self.decision.setCurrentIndex(0)
        for button in (
            self.open_source_button,
            self.publish_button,
            self.assemble_button,
            self.open_output_button,
            self.final_button,
        ):
            button.setEnabled(False)

    def _run(self, action: Any) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            action()
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
            self.status.setText(f"BLOCKED: {exc}")
        finally:
            QApplication.restoreOverrideCursor()

    def refresh_readiness(self) -> None:
        self._reset_actions()
        self.details.clear()
        self._run(self._refresh)

    def _refresh(self) -> None:
        proposal = self.service.prepare(self.episode_id)
        self.proposal = proposal
        lines = [
            f"Episode: {proposal.authority.episode_id}",
            f"Production: {proposal.snapshot.production_id}",
            f"Qualification fingerprint: {proposal.fingerprint}",
            f"Timeline: {proposal.timeline.assembly_id} / {proposal.timeline.revision_id}",
            f"Full coverage: {len(proposal.shots)} Shots; {proposal.timeline.total_frames} frames "
            f"({float(proposal.timeline.duration_seconds):.2f} seconds).",
            "",
        ]
        offset = 0
        for shot in proposal.shots:
            self.shot_selector.addItem(shot.shot_id, shot.relative_path)
            lines += [
                f"{shot.shot_id} — COMPLETED / APPROVED / AUTHORITATIVELY SELECTED",
                f"Task: {shot.task_id}",
                f"Authority: {shot.authority_fingerprint}",
                f"Selection: {shot.selection_id} | Media: {shot.media_id} rev {shot.media_revision}",
                f"SHA-256: {shot.sha256}",
                f"Source [0, {shot.frames}) → timeline [{offset}, {offset + shot.frames})",
                f"Continuity in: {shot.continuity_in}",
                f"Continuity out: {shot.continuity_out}",
                "",
            ]
            offset += shot.frames
        if len(proposal.shots) == 1:
            lines.append("Single-Shot Episode: no inter-Shot boundaries.")
        self.details.setPlainText("\n".join(lines))
        self.open_source_button.setEnabled(True)
        directory = self.service.output_directory(proposal)
        if not (directory / "timeline_review.json").exists():
            self.publish_button.setEnabled(True)
            self.status.setText(
                "READINESS PASS — review exact sources and continuity before publishing."
            )
            return
        review = self.service.inspect_published(proposal)
        self.operator.setText(review["operator"])
        self.continuity.setPlainText(review["continuity_notes"])
        if not (directory / "episode.mp4").exists() and not (directory / "technical.json").exists():
            self.assemble_button.setEnabled(True)
            self.status.setText(
                "Timeline published and complete Shot set declared. CPU assembly awaits authorization."
            )
            return
        self.output = self.service.verify_output(proposal)
        self.open_output_button.setEnabled(True)
        final = self.service.inspect_final_qc(proposal)
        self.final_button.setEnabled(final is None)
        self.status.setText(
            f"Technical qualification PASS — {self.output}. Final human QC pending."
            if final is None
            else f"Final qualification {final['decision'].upper()} — {self.output}."
        )

    def open_source(self) -> None:
        if self.proposal is not None:
            row = self.shot_selector.currentIndex()
            if 0 <= row < len(self.proposal.shots):
                self._run(
                    lambda: QDesktopServices.openUrl(
                        QUrl.fromLocalFile(str(self.service.verified_source(self.proposal, row)))
                    )
                )

    def publish(self) -> None:
        if self.proposal is None or not self.reviewed.isChecked():
            self.status.setText("Confirm full source and continuity review before publication.")
            return
        if (
            QMessageBox.question(
                self,
                "Publish complete timeline?",
                "Publish the exact immutable timeline and declare this complete Shot set? "
                "No sources, task states or approvals are changed.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        proposal = self.proposal

        def write() -> None:
            self.service.publish(proposal, self.operator.text(), self.continuity.toPlainText())
            self.refresh_readiness()

        self._run(write)

    def assemble(self) -> None:
        if self.proposal is None:
            return
        if (
            QMessageBox.question(
                self,
                "Authorize CPU assembly?",
                "Create one verified episode candidate from the published timeline? "
                "No GPU or provider execution; final QC remains separate.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        proposal = self.proposal

        def write() -> None:
            self.service.assemble(proposal)
            self.refresh_readiness()

        self._run(write)

    def open_output(self) -> None:
        if self.proposal is not None:
            self._run(
                lambda: QDesktopServices.openUrl(
                    QUrl.fromLocalFile(str(self.service.verify_output(self.proposal)))
                )
            )

    def record_qc(self) -> None:
        if (
            self.proposal is None
            or not self.watched.isChecked()
            or self.decision.currentIndex() == 0
        ):
            self.status.setText("Watch the whole output and explicitly choose Pass or Fail.")
            return
        proposal = self.proposal
        if (
            QMessageBox.question(
                self,
                "Confirm final QC decision?",
                "Record this immutable final visual qualification decision against the exact output bytes?",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return

        def write() -> None:
            self.service.record_final_qc(
                proposal,
                self.final_reviewer.text(),
                self.final_notes.toPlainText(),
                self.decision.currentIndex() == 1,
            )
            self.refresh_readiness()

        self._run(write)
