"""Compare a proposed introduction against the exact normalized join."""

from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from vscs.infrastructure.production_execution.h3_progressive import (
    Formation,
    FormationStage,
    compose,
    suggest,
)

from .operator_identity import operator_name


def review(workspace: Any, stage: FormationStage) -> None:
    from vscs.infrastructure.production_execution import h3_span_spatial as spatial

    sign = spatial.direction(stage.compiled)
    failure = ""
    try:
        report = stage.screening()
    except ValueError as exc:
        failure = report = str(exc)
    dialog = QDialog(workspace)
    dialog.setWindowTitle("Review H3 formation introduction")
    layout = QVBoxLayout(dialog)
    r = stage.requirement
    layout.addWidget(
        QLabel(
            f"{stage.compiled.shot_id} · {r.introduced_asset_ids[0]} · reveal {r.target_global_frame_index}-{stage.end} · continue through {r.target_through_frame}"
        )
    )
    if sign:
        layout.addWidget(QLabel(report))
    before = Image.open(stage.boundary).convert("RGB")
    master = Image.open(stage.master).convert("RGBA")
    continuity = stage.compiled.production_authority.get("continuity") or {}
    proposal = suggest(before, continuity.get("screen_direction") != "right_to_left")
    if sign:
        ship, disc = (None, None) if failure else spatial.boxes(spatial.native(before), sign)
        if ship and disc:
            # Place the staggered group above or below the planet.
            proposal = Formation(
                x=81 if sign > 0 else 19, y=76 if disc[1] + disc[3] < 88 else 24, spacing=6
            )
    views = QHBoxLayout()
    layout.addLayout(views)

    def panel(title: str) -> QLabel:
        box = QVBoxLayout()
        views.addLayout(box)
        box.addWidget(QLabel(title))
        label = QLabel()
        box.addWidget(label)
        return label

    def show(label: QLabel, image: Image.Image) -> None:
        data = BytesIO()
        image.save(data, format="PNG")
        pixmap = QPixmap()
        if not pixmap.loadFromData(data.getvalue()):
            raise ValueError("Image preview unavailable.")
        label.setPixmap(pixmap.scaledToWidth(480, Qt.TransformationMode.SmoothTransformation))

    prior = panel(f"Actual frame {r.source_global_frame_index}")
    zoom = QPushButton("Inspect formation at full scale")
    zoom.setCheckable(True)
    zoom.setAutoDefault(False)
    layout.addWidget(zoom)
    after = panel(f"Proposed frame {r.target_global_frame_index}")
    controls = QHBoxLayout()
    layout.addLayout(controls)
    fields = []
    for title, low, high, value in (
        ("Ships", 2, 7, proposal.count),
        ("Width %", 2, 9, proposal.width),
        ("X %", 0, 100, proposal.x),
        ("Y %", 0, 100, proposal.y),
        ("Spacing %", 3, 20, proposal.spacing),
        ("Visibility %", 20, 100, proposal.opacity),
    ):
        controls.addWidget(QLabel(title))
        field = QSpinBox()
        field.setRange(low, high)
        field.setValue(value)
        fields.append(field)
        controls.addWidget(field)
    message = QLabel()
    layout.addWidget(message)
    profile = SimpleNamespace(projects=stage.backend.authority_packages.projects)
    reviewer = QLineEdit(operator_name(profile))
    reviewer.setPlaceholderText("Reviewer name")
    layout.addWidget(reviewer)
    actions = QHBoxLayout()
    layout.addLayout(actions)
    cancel = QPushButton("Reject / keep first span")
    approve = QPushButton("Approve Introduction Keyframe")
    for button in (cancel, approve):
        button.setAutoDefault(False)
        actions.addWidget(button)
    cancel.clicked.connect(dialog.reject)
    if sign:
        cancel.setText("Close / keep opening")
        reject = QPushButton("Reject opening / prepare retry")
        reject.setAutoDefault(False)
        actions.addWidget(reject)

        def reject_opening() -> None:
            actor = reviewer.text().strip()
            saved = operator_name(profile)
            if not actor or (saved and actor != saved):
                message.setText("Confirm the current operator before rejecting.")
                return
            reason, ok = QInputDialog.getText(
                dialog,
                "Reject this opening",
                "Reason for rejection. The original files will be preserved. No GPU job will start.",
                text=failure,
            )
            if not ok or not reason.strip():
                return
            try:
                stage.reject_opening(actor, reason)
            except Exception as exc:
                message.setText(str(exc))
                return
            workspace._provider_execution_readiness = None
            workspace.summary.setText(
                "Opening rejected and preserved. Reopen Prepare / Review H3 Formation for a new one-use authorisation."
            )
            dialog.reject()

        reject.clicked.connect(reject_opening)
    candidate: Image.Image | None = None

    def update() -> None:
        nonlocal candidate
        approve.setEnabled(False)
        if failure:
            show(prior, before)
            message.setText("Introduction blocked. Inspect the opening before rejecting it.")
            return
        try:
            candidate = compose(before, master, Formation(*(f.value() for f in fields)))
            if sign:
                spatial.clearance(before, candidate, sign)
            if zoom.isChecked():
                w, h = before.size
                x = max(0, min(w - 480, round(w * fields[2].value() / 100) - 215))
                y = max(0, min(h - 270, round(h * fields[3].value() / 100) - 135))
                box = (x, y, x + 480, y + 270)
                show(prior, before.crop(box))
                show(after, candidate.crop(box))
            else:
                show(prior, before)
                show(after, candidate)
        except ValueError as exc:
            show(prior, before)
            candidate = None
            after.clear()
            message.setText(str(exc))
            return
        message.setText(
            "Check vessel identity, scale, spacing, orientation and lighting. Approval does not launch video."
        )
        approve.setEnabled(bool(reviewer.text().strip()))

    for field in fields:
        field.valueChanged.connect(update)
    zoom.toggled.connect(update)
    reviewer.textChanged.connect(update)
    approve.clicked.connect(dialog.accept)
    update()
    if dialog.exec() != QDialog.DialogCode.Accepted or candidate is None:
        return
    actor = reviewer.text().strip()
    if operator_name(profile) and actor != operator_name(profile):
        raise ValueError("Use the saved operator or change Set Operator in Universal Description.")
    stage.verify()
    if sign:
        stage.screening()
        spatial.clearance(before, candidate, sign)
    target = stage.root / f"candidate-{uuid4().hex}.png"
    candidate.save(target)
    stage.backend.approve_introduction_keyframe_for_profile(
        stage.task,
        profile="production",
        requirement_id=r.requirement_id,
        image_path=target,
        source_boundary_image_path=stage.boundary,
        approved_by=actor,
        approved_at=datetime.now(UTC).isoformat(),
    )
    workspace._provider_execution_readiness = None
    workspace._refresh_timed_span_status()
    workspace.summary.setText(
        "Introduction approved. Validate Provider Readiness again. The verified first span will be reused."
    )
