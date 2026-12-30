"""Explicit, per-criterion human temporal QC; no generation or implicit approval."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.production_execution.h3_corrective_qualification import (
    H3CorrectiveQualificationService,
)


class H3TemporalQCDialog(QDialog):
    def __init__(
        self, service: H3CorrectiveQualificationService, task_id: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.service, self.task_id = service, task_id
        self.media, self.path, corrective = service.review_target(task_id)
        self.result_message = "Temporal QC cancelled; no decision saved."
        self.setWindowTitle(f"{service.qualification_stage} — Human Temporal Visual QC")
        self.resize(940, 850)
        outer = QVBoxLayout(self)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        details = QLabel(
            f"{'Multi-anchor candidate' if service.qualification_stage == 'AP2-MOTION-04' else 'Corrective candidate' if corrective else 'First candidate — record visual failure before correction'}\n"
            f"Media: {self.media.media_id}\nSHA-256: {self.media.file.checksum_sha256}\n{self.path}\n"
            "Watch the entire clip; scrub opening, approximately 4s, 8s, 11.7-12s, closing and any other suspect interval. "
            "Assess every criterion over the complete shot against the governed opening and camera authority."
            + (
                " Compare approved anchors at 0.00s, 0.50s, 7.50s and 14.96s and every interval between them."
                if service.qualification_stage == "AP2-MOTION-04"
                else ""
            )
        )
        details.setWordWrap(True)
        layout.addWidget(details)
        play = QPushButton("Open exact managed video in default player", self)
        play.clicked.connect(self._play)
        layout.addWidget(play)
        form = QFormLayout()
        self.criteria: dict[str, QComboBox] = {}
        for key, description in service.temporal_criteria:
            combo = QComboBox(self)
            combo.addItems(["Not reviewed", "Pass", "Fail"])
            self.criteria[key] = combo
            label = QLabel(description, self)
            label.setWordWrap(True)
            form.addRow(label, combo)
        self.reviewer = QComboBox(self)
        self.reviewer.setEditable(True)
        self.reviewer.addItem("")
        self.reviewer.setPlaceholderText("Confirm reviewer or enter name")
        form.addRow("Human reviewer", self.reviewer)
        layout.addLayout(form)
        self.watched = QCheckBox(
            "I watched the entire identified clip and inspected relevant frames.", self
        )
        layout.addWidget(self.watched)
        self.notes = QTextEdit(self)
        self.notes.setPlaceholderText(
            "Record observed results, failure timestamps and any relevant comparison."
        )
        layout.addWidget(self.notes)
        from vscs.presentation.widgets.h3_temporal_inspector import Inspector

        try:
            inputs = service.screening_inputs(
                task_id, self.media.media_id, self.media.file.checksum_sha256 or ""
            )
        except (RuntimeError, ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
            layout.insertWidget(2, QLabel(f"Advisory scan unavailable — {exc}", self))
        else:
            if inputs.reviewer:
                self.reviewer.addItem(inputs.reviewer)
            self.inspector = Inspector(inputs, self)
            self.inspector.draft.connect(self.notes.append)
            layout.insertWidget(2, self.inspector)
        self.status = QLabel("No media approval or provider execution will occur.", self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        save = QPushButton("Record Explicit Temporal QC Decision", self)
        save.clicked.connect(self._save)
        outer.addWidget(save)
        close = QPushButton("Cancel / Close", self)
        close.clicked.connect(self.reject)
        outer.addWidget(close)

    def _play(self) -> None:
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path))):
            self.status.setText(
                "Could not open video in default player. Open the displayed exact path manually."
            )

    def _save(self) -> None:
        if any(combo.currentIndex() == 0 for combo in self.criteria.values()):
            self.status.setText("Review every criterion before recording a decision.")
            return
        try:
            passed = self.service.record_visual_qc(
                self.task_id,
                media_id=self.media.media_id,
                checksum=self.media.file.checksum_sha256 or "",
                reviewer=self.reviewer.currentText(),
                checks={key: combo.currentIndex() == 1 for key, combo in self.criteria.items()},
                notes=self.notes.toPlainText(),
                watched_full_clip=self.watched.isChecked(),
            )
        except (RuntimeError, ValueError, OSError) as exc:
            self.status.setText(f"Temporal QC blocked: {exc}")
            return
        self.result_message = (
            "Temporal visual QC PASS — separate Generated Media review/approval is still required."
            if passed
            else "Temporal visual QC FAIL — candidate rejected; original media and evidence retained."
        )
        self.accept()
