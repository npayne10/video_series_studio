"""CAP gallery integration for combined Production Readiness Evaluation."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.application.pre import ProductionReadinessEngine
from vscs.domain.caps import CanonicalReferenceType
from vscs.presentation.widgets import cap_manager
from vscs.presentation.widgets.cap_reference_evaluation_context import locked_master_context


class ProductionReadinessReportDialog(QDialog):
    """Resizable, copyable PRE report with all evaluation evidence visible."""

    def __init__(
        self,
        reference_title: str,
        decision: str,
        score: int,
        canon_risk: str,
        readiness_state: str,
        details: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("productionReadinessReportDialog")
        self.setWindowTitle("Production Readiness Evaluation")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setMinimumSize(560, 400)
        self.setSizeGripEnabled(True)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(min(900, available.width()), min(650, available.height()))
        else:
            self.resize(900, 650)

        summary = QLabel(
            f"{reference_title}: {decision.upper()} ({score}/100 production readiness)"
        )
        summary.setObjectName("productionReadinessReportSummary")
        summary.setWordWrap(True)
        risk = QLabel(f"Canon risk: {canon_risk.upper()} · State: {readiness_state}")
        risk.setWordWrap(True)
        self.report_text = QPlainTextEdit()
        self.report_text.setObjectName("productionReadinessReportText")
        self.report_text.setReadOnly(True)
        self.report_text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.report_text.setPlainText(details)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.copy_button = buttons.addButton("Copy Report", QDialogButtonBox.ButtonRole.ActionRole)
        self.copy_button.setObjectName("copyProductionReadinessReport")
        self.copy_button.clicked.connect(self.copy_report)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(summary)
        layout.addWidget(risk)
        layout.addWidget(self.report_text, 1)
        layout.addWidget(buttons)

    def copy_report(self) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.report_text.toPlainText())


def _evaluate_production_readiness(dialog: Any) -> None:
    gallery = getattr(dialog, "reference_gallery", None)
    reference = None if gallery is None else gallery.selected_reference()
    if reference is None:
        QMessageBox.information(dialog, "Production Readiness", "Select an image reference first.")
        return
    if reference.reference_type is not CanonicalReferenceType.IMAGE:
        QMessageBox.warning(dialog, "Production Readiness", "PRE evaluates image references only.")
        return
    if dialog.profile is None or dialog.project_directory is None:
        return

    project_root = Path(dialog.project_directory)
    image_path = (
        reference.file_path
        if reference.file_path.is_absolute()
        else project_root / reference.file_path
    )
    report_root = (
        project_root
        / "Canonical Assets"
        / dialog.profile.asset_id.upper()
        / ".metadata"
        / "evaluation"
    )
    ciee_path = report_root / f"{image_path.stem}.ciee.json"
    siee_path = report_root / f"{image_path.stem}.siee.json"

    missing = [path.name for path in (ciee_path, siee_path) if not path.is_file()]
    if missing:
        QMessageBox.warning(
            dialog,
            "Production Readiness",
            "PRE requires both technical and semantic evaluations. Run CIEE and SIEE first.\n\n"
            + "Missing: "
            + ", ".join(missing),
        )
        return

    try:
        locked_master = locked_master_context(dialog, reference, image_path)
        report = ProductionReadinessEngine().evaluate(
            image_path=image_path,
            asset_id=dialog.profile.asset_id,
            reference_id=reference.id,
            technical_report_path=ciee_path,
            semantic_report_path=siee_path,
            locked=reference.locked,
            locked_master=locked_master,
        )
        report_root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(UTC)
        latest_path = report_root / f"{image_path.stem}.pre.json"
        history_path = (
            report_root / f"{image_path.stem}.{timestamp.strftime('%Y%m%dT%H%M%S%fZ')}.pre.json"
        )
        payload = report.as_dict()
        payload.update(
            {
                "reference_title": reference.title,
                "evaluated_at": timestamp.isoformat(),
            }
        )
        encoded = json.dumps(payload, indent=2, sort_keys=True)
        latest_path.write_text(encoded, encoding="utf-8")
        history_path.write_text(encoded, encoding="utf-8")
    except (RuntimeError, OSError, ValueError) as exc:
        QMessageBox.critical(dialog, "Production Readiness", str(exc))
        return

    recommendations = "\n".join(f"• {item}" for item in report.recommendations) or "• None"
    blockers = "\n".join(f"• {item}" for item in report.blocking_reasons) or "• None"
    contextual = "\n".join(f"• {item}" for item in report.contextual_warnings) or "• None"
    unverified = "\n".join(f"• {item}" for item in report.unverified_features) or "• None"
    advisories = "\n".join(f"• {item}" for item in report.provider_advisories) or "• None"
    authority = (
        "Approved locked MASTER — canonical authority unchanged; not shot approval.\n"
        if report.locked_master
        else "Candidate / reference evaluation.\n"
    )
    details = (
        authority + f"Decision: {report.decision.value.upper()}\n"
        f"Production readiness: {report.overall_score}/100\n"
        f"Technical: {report.technical_score}/100\n"
        f"Semantic: {report.semantic_score}/100\n"
        f"Canon consistency: {report.canon_score}/100\n"
        f"Canon risk: {report.canon_risk.value.upper()}\n"
        f"Readiness state: {report.readiness_state.value.replace('_', ' ').title()}\n\n"
        f"Blocking reasons\n{blockers}\n\n"
        f"Recommendations\n{recommendations}\n\n"
        f"Contextual observations (scores retained)\n{contextual}\n\n"
        f"Unverified features (not confirmed violations)\n{unverified}\n\n"
        f"Provider advice (advisory only; not permission to change MASTER)\n{advisories}\n\n"
        f"Latest report\n{latest_path.relative_to(project_root)}\n\n"
        f"History report\n{history_path.relative_to(project_root)}"
    )

    ProductionReadinessReportDialog(
        reference_title=reference.title,
        decision=report.decision.value,
        score=report.overall_score,
        canon_risk=report.canon_risk.value,
        readiness_state=report.readiness_state.value.replace("_", " ").title(),
        details=details,
        parent=dialog,
    ).exec()


def _update_button(dialog: Any) -> None:
    button = getattr(dialog, "production_readiness_button", None)
    gallery = getattr(dialog, "reference_gallery", None)
    reference = None if gallery is None else gallery.selected_reference()
    if button is not None:
        button.setEnabled(
            reference is not None and reference.reference_type is CanonicalReferenceType.IMAGE
        )


def install_production_readiness_evaluation() -> None:
    """Install PRE controls into the enhanced CAP editor."""
    if getattr(cap_manager.CAPEditorDialog, "_pre_installed", False):
        return

    original_init = cap_manager.CAPEditorDialog.__init__
    original_refresh = cap_manager.CAPEditorDialog._refresh_references

    def pre_init(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        self.production_readiness_button = QPushButton("Production Readiness…")
        self.production_readiness_button.setObjectName("productionReadinessButton")
        self.production_readiness_button.setToolTip(
            "Combine the latest CIEE and SIEE reports into a production-readiness decision."
        )
        self.production_readiness_button.clicked.connect(
            lambda: _evaluate_production_readiness(self)
        )
        self.layout().insertWidget(2, self.production_readiness_button)
        gallery = getattr(self, "reference_gallery", None)
        if gallery is not None:
            gallery.gallery.currentItemChanged.connect(lambda *_: _update_button(self))
        _update_button(self)

    def pre_refresh(self: Any) -> None:
        original_refresh(self)
        _update_button(self)

    cap_manager.CAPEditorDialog.__init__ = pre_init
    cap_manager.CAPEditorDialog._refresh_references = pre_refresh
    cap_manager.CAPEditorDialog._pre_installed = True
