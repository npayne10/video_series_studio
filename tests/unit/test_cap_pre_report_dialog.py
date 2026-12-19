"""W2.5.3.4: readable PRE reports preserve scores and complete detail text."""

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QPlainTextEdit

from vscs.presentation.widgets.cap_reference_production_readiness import (
    ProductionReadinessReportDialog,
)


def test_pre_report_dialog_is_resizable_and_wraps_long_report(qtbot) -> None:
    detail = (
        "Decision: PASS\nProduction readiness: 88/100\n"
        "Canon consistency: 92/100\nCanon risk: LOW\n"
        + "A long unbroken canonical requirement "
        * 30
    )
    dialog = ProductionReadinessReportDialog(
        "Maintenance workstation — human-approved local MASTER",
        "pass",
        88,
        "low",
        "canon_locked",
        detail,
    )
    qtbot.addWidget(dialog)

    assert dialog.minimumWidth() >= 560
    assert dialog.minimumHeight() >= 400
    assert dialog.isSizeGripEnabled()
    dialog.resize(1000, 750)
    assert dialog.width() == 1000 and dialog.height() == 750
    assert dialog.report_text.isReadOnly()
    assert dialog.report_text.lineWrapMode() is QPlainTextEdit.LineWrapMode.WidgetWidth
    assert dialog.report_text.toPlainText() == detail
    summary = dialog.findChild(QLabel, "productionReadinessReportSummary")
    assert summary is not None and "88/100" in summary.text()


def test_pre_report_copy_button_copies_all_text(qtbot) -> None:
    details = "Decision: REVIEW\nTechnical: 79/100\nRemaining concerns..."
    dialog = ProductionReadinessReportDialog(
        "Maintenance workstation", "review", 87, "medium", "Canon Locked", details
    )
    qtbot.addWidget(dialog)
    dialog.copy_button.click()
    assert QGuiApplication.clipboard().text() == details
