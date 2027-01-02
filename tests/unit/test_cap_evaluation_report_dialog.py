"""CIEE and SIEE report viewer layout and copy behavior."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from vscs.presentation.widgets.cap_evaluation_report_dialog import EvaluationReportDialog


@pytest.mark.parametrize("title", ["Canonical Image Evaluation", "Semantic Image Evaluation"])
def test_evaluation_report_is_resizable_and_complete(qtbot, title: str) -> None:
    content = "Decision: REVIEW\n" + "• Inspection finding\n" * 75
    dialog = EvaluationReportDialog(
        title, "Front: REVIEW (73/100)", "Human review required", content
    )
    qtbot.addWidget(dialog)
    assert dialog.windowTitle() == title
    assert dialog.minimumWidth() >= 560
    assert dialog.minimumHeight() >= 400
    assert dialog.windowFlags() & Qt.WindowType.WindowMaximizeButtonHint
    assert dialog.report_text.isReadOnly()
    assert dialog.report_text.toPlainText() == content
    dialog.resize(1100, 780)
    assert dialog.width() == 1100
    assert dialog.height() == 780


def test_evaluation_report_copy_and_close(qtbot) -> None:
    dialog = EvaluationReportDialog("Semantic Image Evaluation", "PASS", "Good", "Full report")
    qtbot.addWidget(dialog)
    dialog.copy_button.click()
    clipboard = QGuiApplication.clipboard()
    assert clipboard is not None
    assert clipboard.text() == "Full report"
