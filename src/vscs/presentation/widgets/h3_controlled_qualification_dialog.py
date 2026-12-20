"""Explicit one-use H3 GPU execution authorization, separate from readiness."""

from __future__ import annotations

import time
from typing import override

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.production_execution.h3_controlled_qualification import (
    H3ControlledQualificationService,
    H3QualificationPreparation,
)


class _QualificationWorker(QObject):
    finished = Signal(str)
    phase_changed = Signal(str)

    def __init__(
        self,
        service: H3ControlledQualificationService,
        prepared: H3QualificationPreparation,
        phrase: str,
    ) -> None:
        super().__init__()
        self.service = service
        self.prepared = prepared
        self.phrase = phrase

    @Slot()
    def run(self) -> None:
        try:
            result = self.service.execute(
                self.prepared, self.phrase, on_phase=self.phase_changed.emit
            )
            message = (
                f"H3 technical qualification completed — GENERATED, pending visual QC.\n"
                f"Media: {result.media_id}\nFile: {result.final_path}\n"
                f"Evidence: {result.evidence_path}\n"
                f"Elapsed: {result.elapsed_seconds:.1f} seconds; hardware samples: {result.sample_count}.\n"
                "No media approved, selected or task completed."
            )
        except Exception as exc:
            message = (
                f"H3 qualification stopped: {exc}\n"
                "Do not retry an attempted or ambiguous launch. Inspect durable evidence and "
                "the ComfyUI queue/history before taking any further action."
            )
        self.finished.emit(message)


class H3ControlledQualificationDialog(QDialog):
    def __init__(
        self,
        service: H3ControlledQualificationService,
        prepared: H3QualificationPreparation,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.prepared = prepared
        self.result_message = "H3 qualification review cancelled — no provider job submitted."
        self._running = False
        self._attempted = False
        self._thread: QThread | None = None
        self._worker: _QualificationWorker | None = None
        self._start_time: float | None = None
        self._phase = ""
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(1000)
        self._progress_timer.timeout.connect(self._update_progress)
        self.setWindowTitle(
            "AP2-MOTION-04 — Multi-Anchor H3 Execution Qualification"
            if prepared.multi_anchor
            else "AP2-MOTION-02 — Corrective H3 Execution Qualification"
            if prepared.predecessor
            else "AP2-EXEC-01 — Controlled H3 Video Execution Qualification"
        )
        self.resize(920, 620)
        layout = QVBoxLayout(self)
        details = QTextEdit(self)
        details.setReadOnly(True)
        details.setPlainText(prepared.label())
        layout.addWidget(details)
        layout.addWidget(
            QLabel(
                "To authorize one actual GPU attempt, enter the exact one-use phrase below. Cancel to perform review only."
            )
        )
        self.phrase_display = QLineEdit(prepared.phrase, self)
        self.phrase_display.setReadOnly(True)
        layout.addWidget(self.phrase_display)
        self.phrase_input = QLineEdit(self)
        self.phrase_input.setObjectName("h3_execution_authorization")
        self.phrase_input.setPlaceholderText("Enter authorization phrase")
        layout.addWidget(self.phrase_input)
        self.status = QLabel("No generation has occurred.", self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.progress = QProgressBar(self)
        self.progress.setObjectName("h3ExecutionActivity")
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        row = QHBoxLayout()
        self.run_button = QPushButton(
            "Authorize and Run ONE Multi-Anchor H3 GPU Qualification"
            if prepared.multi_anchor
            else "Authorize and Run ONE Corrective H3 GPU Qualification"
            if prepared.predecessor
            else "Authorize and Run ONE H3 GPU Qualification",
            self,
        )
        self.run_button.setObjectName("h3_authorize_one_gpu_run")
        self.run_button.setEnabled(False)
        self.run_button.setAutoDefault(False)
        self.cancel_button = QPushButton("Cancel (No Generation)", self)
        self.cancel_button.setDefault(True)
        row.addStretch()
        row.addWidget(self.run_button)
        row.addWidget(self.cancel_button)
        layout.addLayout(row)
        self.phrase_input.textChanged.connect(self._update_authorization)
        self.run_button.clicked.connect(self._launch)
        self.cancel_button.clicked.connect(self.reject)

    @Slot()
    def _update_authorization(self) -> None:
        self.run_button.setEnabled(
            not self._attempted and self.phrase_input.text() == self.prepared.phrase
        )

    @Slot()
    def _launch(self) -> None:
        if self._attempted or self.phrase_input.text() != self.prepared.phrase:
            return
        self._attempted = self._running = True
        self.run_button.setEnabled(False)
        self.phrase_input.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self._start_time = time.monotonic()
        self._phase = "Revalidating governed authority"
        self.progress.show()
        self._update_progress()
        self._progress_timer.start()
        thread = QThread(self)
        worker = _QualificationWorker(self.service, self.prepared, self.phrase_input.text())
        self._thread, self._worker = thread, worker
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.phase_changed.connect(self._show_phase)
        worker.finished.connect(self._store_result)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._finish)
        thread.start()

    @Slot(str)
    def _show_phase(self, phase: str) -> None:
        if self._running:
            self._phase = phase
            self._update_progress()

    @Slot()
    def _update_progress(self) -> None:
        if self._start_time is None or not self._running:
            return
        seconds = int(time.monotonic() - self._start_time)
        self.status.setText(
            f"{self._phase} — elapsed {seconds // 60}m {seconds % 60:02d}s.\n"
            "Activity indicator only; total percentage and ETA unknown. "
            "Keep VSCS and ComfyUI open. Optional live ComfyUI feedback in Settings."
        )

    @Slot(str)
    def _store_result(self, result: str) -> None:
        self.result_message = result

    @Slot()
    def _finish(self) -> None:
        self._running = False
        self._progress_timer.stop()
        self.progress.hide()
        self.status.setText(self.result_message)
        self.cancel_button.setText("Close")
        self.cancel_button.setEnabled(True)

    def reject(self) -> None:
        if not self._running:
            super().reject()

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        if self._running:
            event.ignore()
        else:
            super().closeEvent(event)
