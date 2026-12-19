"""Shared, resizable result viewer for CAP technical and semantic evaluations."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)


class EvaluationReportDialog(QDialog):
    """Show complete evaluation evidence without constraining the details pane."""

    def __init__(
        self,
        title: str,
        summary: str,
        explanation: str,
        report: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("canonicalEvaluationReportDialog")
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setMinimumSize(560, 400)
        self.setSizeGripEnabled(True)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(min(900, available.width()), min(650, available.height()))
        else:
            self.resize(900, 650)

        summary_label = QLabel(summary)
        summary_label.setObjectName("canonicalEvaluationReportSummary")
        summary_label.setWordWrap(True)
        explanation_label = QLabel(explanation)
        explanation_label.setWordWrap(True)
        self.report_text = QPlainTextEdit()
        self.report_text.setObjectName("canonicalEvaluationReportText")
        self.report_text.setReadOnly(True)
        self.report_text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.report_text.setPlainText(report)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.copy_button = buttons.addButton("Copy Report", QDialogButtonBox.ButtonRole.ActionRole)
        self.copy_button.setObjectName("copyCanonicalEvaluationReport")
        self.copy_button.clicked.connect(self.copy_report)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(summary_label)
        layout.addWidget(explanation_label)
        layout.addWidget(self.report_text, 1)
        layout.addWidget(buttons)

    def copy_report(self) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.report_text.toPlainText())
