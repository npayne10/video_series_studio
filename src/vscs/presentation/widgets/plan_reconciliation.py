"""Shared Camera and Lighting proposal comparison and source history."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vscs.application.automation.camera_reference import FrameChoiceRequiredError
from vscs.application.automation.contracts import AutomationProposal
from vscs.application.automation.plan_reconciliation import (
    Plan,
    Planner,
    Review,
    apply_review,
    editable,
    history,
    preview,
    source_for_shot,
)
from vscs.application.story.camera_planning import GovernedCameraPlanningService
from vscs.domain.camera_height import CameraHeightFrame


def display(value: Any) -> str:
    if value is None:
        return "Unknown"
    if isinstance(value, CameraHeightFrame):
        return value.label
    if isinstance(value, tuple):
        return "\n".join(value) or "—"
    return str(value) if value != "" else "—"


def label(value: str, parent: QWidget) -> QLabel:
    widget = QLabel(parent)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setText(value)
    return widget


class ProposalComparison(QDialog):
    def __init__(self, service: Planner, review: Review, parent: QWidget) -> None:
        super().__init__(parent)
        self.service = service
        self.review = review
        proposal = review.proposal
        assert proposal
        self.setWindowTitle(f"Compare accepted proposal — {review.candidate.shot_id}")
        self.resize(960, 680)
        layout = QVBoxLayout(self)
        layout.addWidget(
            label(
                f"{proposal.proposal_id}  •  {proposal.provenance.model}  •  Accepted by {proposal.accepted_by}",
                self,
            )
        )
        old = review.current
        ready = old is not None and old.status.value == "ready"
        fields = editable(review.candidate)
        self.rows: dict[str, QTableWidgetItem] = {}
        if ready:
            summary = "Read only. Return the plan to Draft before applying changes."
        elif old:
            summary = f"{len(review.changes)} of {len(fields)} fields differ. Tick fields for a partial update or leave all unticked to apply the full proposal."
        else:
            summary = "Review all proposed values before creating a Draft."
        if old and review.changes:
            impacts = {
                "Physical conditions": {
                    "environment_context",
                    "time_context",
                    "atmosphere_state",
                    "weather_state",
                    "surface_state",
                    "environmental_motion",
                    "hazard_notes",
                    "gravity_m_s2",
                    "pressure_kpa",
                    "temperature_c",
                    "visibility_m",
                    "environment_constraints",
                },
                "Framing and scale": {
                    "shot_size",
                    "angle",
                    "lens_family",
                    "focal_length_mm",
                    "camera_height_frame",
                    "camera_height_m",
                    "composition",
                },
                "Motion and continuity": {
                    "movement",
                    "movement_notes",
                    "screen_direction",
                    "continuity_notes",
                },
                "Focus and readability": {
                    "focus_strategy",
                    "subject_readability",
                    "separation_strategy",
                },
                "Light and shadow": {
                    "lighting_intent",
                    "key_direction",
                    "key_quality",
                    "source_strategy",
                    "shadow_strategy",
                },
                "Colour and exposure": {
                    "color_temperature_k",
                    "fill_level_percent",
                    "exposure_intent",
                },
                "Reference or constraints": {
                    "camera_profile_asset_id",
                    "lighting_profile_asset_id",
                    "camera_constraints",
                    "lighting_constraints",
                },
            }
            summary += (
                "\nReview changes affecting "
                + ", ".join(
                    title.lower()
                    for title, keys in impacts.items()
                    if keys.intersection(review.changes)
                )
                + "."
            )
        if review.camera_reference:
            summary += (
                "\nHeight reference • "
                + review.camera_reference.frame.label
                + " • "
                + review.camera_reference.reason
            )
        elif review.resolved_states:
            summary += "\nDerived from the environment context • " + ", ".join(
                f"{key.replace('_', ' ')} {change['original'] or 'unknown'} → {change['resolved']}"
                for key, change in review.resolved_states.items()
            )
        layout.addWidget(label(summary, self))
        table = QTableWidget(len(fields), 3, self)
        self.table = table
        table.setHorizontalHeaderLabels(["Field", "Current plan", "Accepted proposal"])
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(table)
        for row, key in enumerate(fields):
            units = {
                "gravity_m_s2": "Gravity (m/s²)",
                "temperature_c": "Temperature (°C)",
                "pressure_kpa": "Pressure (kPa)",
                "visibility_m": "Visibility (m)",
            }
            name = QTableWidgetItem(units.get(key, key.replace("_", " ").capitalize()))
            if old and key in review.changes:
                font = name.font()
                font.setBold(True)
                name.setFont(font)
                if not ready:
                    name.setCheckState(Qt.CheckState.Unchecked)
                    self.rows[key] = name
            table.setItem(row, 0, name)
            for column, plan in enumerate((old, review.candidate), 1):
                cell = QTableWidgetItem(display(getattr(plan, key)) if plan else "—")
                cell.setToolTip(cell.text())
                table.setItem(row, column, cell)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(
            label(
                "Space exteriors require vacuum and no weather. Unspecified measurements remain unknown. Saving leaves the plan in Draft."
                if "environment_context" in fields
                else "Saving leaves the plan in Draft. Review linked plans after changes. Check height with its reference frame and lens with focal length."
                if "camera_height_m" in fields
                else "Saving leaves the plan in Draft. Check the lighting against the current Camera Plan.",
                self,
            )
        )
        actions = QHBoxLayout()
        layout.addLayout(actions)
        actions.addStretch()
        self.partial = QPushButton("Apply Selected Changes", self)
        self.partial.setEnabled(False)
        self.partial.setVisible(bool(self.rows))
        table.itemChanged.connect(self._selection)
        self.partial.clicked.connect(lambda: self._save(self._checked()))
        actions.addWidget(self.partial)
        self.full = QPushButton(
            "Apply Accepted Proposal" if old else "Create from Accepted Proposal", self
        )
        self.full.setEnabled(not ready and bool(review.changes))
        self.full.clicked.connect(lambda: self._save(None))
        actions.addWidget(self.full)
        cancel = QPushButton("Cancel", self)
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)

    def _checked(self) -> set[str]:
        return {k for k, item in self.rows.items() if item.checkState() == Qt.CheckState.Checked}

    def _selection(self) -> None:
        self.partial.setEnabled(bool(self._checked()))
        self.full.setEnabled(not self._checked())

    def _save(self, selected: set[str] | None) -> None:
        if self.review.current:
            changes = self.review.changes if selected is None else sorted(selected)
            text = ", ".join(k.replace("_", " ") for k in changes)
            if (
                QMessageBox.question(
                    self,
                    "Confirm Draft changes",
                    f"Replace these saved values?\n\n{text}\n\nThe plan will remain in Draft.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
        try:
            apply_review(self.service, self.review, selected)
        except (ValueError, RuntimeError, OSError) as exc:
            QMessageBox.warning(self, "Proposal unavailable", str(exc))
            return
        self.accept()


class ProposalBar(QWidget):
    def __init__(
        self, service: Planner, shot_id: str, refresh: Callable[[], None], parent: QWidget
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.shot_id = shot_id
        self.reload = refresh
        self.review: Review | None = None
        self.events: list[dict[str, Any]] = []
        self.blocked: AutomationProposal | None = None
        self.clarify = QPushButton("Choose Height Reference…", self)
        self.clarify.clicked.connect(self._choose_frame)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.message = label("", self)
        layout.addWidget(self.message)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.compare = QPushButton(self)
        self.compare.clicked.connect(self._compare)
        row.addWidget(self.compare)
        self.source = QPushButton("View Proposal Source", self)
        self.source.clicked.connect(self._source)
        row.addWidget(self.source)
        row.addWidget(self.clarify)
        row.addStretch()

    def refresh(self, enabled: bool, plan: Plan | None) -> bool:
        self.review = None
        self.events = []
        self.blocked = None
        self.clarify.hide()
        self.compare.setText(
            "Compare Accepted Proposal" if plan else "Create from Accepted Proposal"
        )
        defaults = False
        try:
            self.events = history(self.service.planning_file).get(self.shot_id, [])
            if enabled:
                self.review = preview(self.service, self.shot_id)
                p = self.review.proposal
                defaults = p is None
                msg = (
                    f"Available • {p.proposal_id}"
                    if p
                    else "No matching accepted proposal. Default Draft uses planner settings."
                )
                if p and not self.service.assets.shot_ready(self.shot_id):
                    msg += " • Resolve Shot assets before comparison."
            else:
                msg = "Review upstream readiness before comparing proposals."
        except (ValueError, RuntimeError, OSError) as exc:
            msg = f"Proposal unavailable • {exc}"
            if isinstance(self.service, GovernedCameraPlanningService) and enabled:
                try:
                    self.blocked = source_for_shot(self.service, self.shot_id)
                except (RuntimeError, ValueError, OSError):
                    self.blocked = None
                if (
                    isinstance(exc, FrameChoiceRequiredError)
                    and self.blocked
                    and (not plan or plan.status.value == "draft")
                ):
                    self.clarify.show()
        if plan:
            latest = self.events[-1] if self.events else {}
            origin = next(
                (e["proposal_id"] for e in reversed(self.events) if e.get("proposal_id")), ""
            )
            msg = f"Saved source • {latest.get('source', 'Legacy plan, source unrecorded')} {origin}\n{msg}"
        self.message.setText(msg)
        available = bool(self.review and self.review.proposal)
        self.compare.setEnabled(available and self.service.assets.shot_ready(self.shot_id))
        self.source.setEnabled(available or bool(self.events) or self.blocked is not None)
        return defaults

    def _choose_frame(self) -> None:
        choices = [CameraHeightFrame.SHIP_RELATIVE, CameraHeightFrame.ENVIRONMENT_RELATIVE]
        selected, ok = QInputDialog.getItem(
            self,
            "Choose height reference",
            "Check the Shot and proposal source. Select the local zero for this comparison.",
            ["Choose a reference", *(x.label for x in choices)],
            0,
            False,
        )
        if not ok or selected not in [x.label for x in choices]:
            return
        frame = next(x for x in choices if x.label == selected)
        try:
            review = preview(self.service, self.shot_id, frame_choice=frame)
            if review.proposal != self.blocked:
                raise ValueError("Source changed. Reopen the comparison.")
            ProposalComparison(self.service, review, self).exec()
        except (ValueError, RuntimeError, OSError) as exc:
            QMessageBox.warning(self, "Proposal unavailable", str(exc))
        self.reload()

    def _compare(self) -> None:
        if self.review and self.review.proposal:
            ProposalComparison(self.service, self.review, self).exec()
            self.reload()

    def _source(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Proposal source and saved field history")
        dialog.resize(760, 520)
        layout = QVBoxLayout(dialog)
        body = QPlainTextEdit(dialog)
        body.setReadOnly(True)
        p = self.review.proposal if self.review else self.blocked
        if p:
            v = p.provenance
            body.appendPlainText(
                f"Source • {p.proposal_id} v{v.proposal_version}\n{p.target_id} → {self.shot_id}\n{v.source_story_id} • {v.source_revision}\n{v.provider} • {v.model}\nReviewed by {p.reviewed_by} • Accepted by {p.accepted_by}\n{v.source_scope}\n{v.inference_note}\n"
            )
            if self.blocked:
                body.appendPlainText(self.message.text())
            if self.review and self.review.camera_reference:
                body.appendPlainText(self.review.camera_reference.reason)
            body.appendPlainText(
                json.dumps(
                    {"original_proposal": p.payload, "metadata": p.metadata},
                    indent=2,
                    ensure_ascii=False,
                )
            )
        for e in reversed(self.events):
            body.appendPlainText(
                f"Saved • {e.get('source')} • {e.get('time')}\n"
                + json.dumps(e, indent=2, ensure_ascii=False)
            )
        body.verticalScrollBar().setValue(0)
        layout.addWidget(body)
        close = QPushButton("Close", dialog)
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()
