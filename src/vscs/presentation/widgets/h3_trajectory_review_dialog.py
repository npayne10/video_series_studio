"""Inspect the actual review-only H3 guide proposal; never submit to ComfyUI."""

from __future__ import annotations

import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.production_execution.h3_trajectory_review import (
    H3TrajectoryProposal,
    H3TrajectoryReviewService,
)


class H3TrajectoryReviewDialog(QDialog):
    def __init__(
        self,
        service: H3TrajectoryReviewService,
        proposal: H3TrajectoryProposal,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service, self.proposal = service, proposal
        self.result_message = "Trajectory review closed; no decision or provider job submitted."
        self.setWindowTitle("AP2-MOTION-03 — Governed H3 Trajectory Review (No Generation)")
        self.resize(980, 880)
        layout = QVBoxLayout(self)
        heading = QLabel(
            "Review composition proxies against the approved opening pose, fixed front-side "
            "viewpoint, required occlusion and complete coverage. These stills constrain selected "
            "frames only; they are not a true 3D camera path. No GPU execution is authorized."
        )
        authority = json.loads(proposal.authority_json)
        tracking = authority.get("tracking")
        if tracking:
            self.setWindowTitle("AP3-AUTO-23 — Orbital tracking review (No Generation)")
            heading.setText(
                "Inspect the whole hull, rightward heading, planet limb and closing hold. These 2D guides shift the left portion of the opening. Check stars and seams. Estimated gaps exclude faint pixels. Physical travel and between-guide continuity require visual QC."
            )
        heading.setWordWrap(True)
        layout.addWidget(heading)
        tabs = QTabWidget(self)
        layout.addWidget(tabs, 1)
        previews = QWidget(tabs)
        grid = QGridLayout(previews)
        for i, anchor in enumerate(proposal.anchors):
            cell = QWidget(previews)
            column = QVBoxLayout(cell)
            label = QLabel(
                f"Frame {anchor.frame}   |   {anchor.frame / 24:.2f}s   |   "
                f"{anchor.scale_permille / 10:.1f}% projection"
                + (" (opening preview only)" if anchor.frame == 0 else "")
            )
            if tracking:
                metrics = tracking[i]
                label.setText(
                    f"Frame {anchor.frame} · {anchor.frame / 24:.2f}s · +{metrics['advance_px']} px · gap {metrics['gap_px']} px"
                )
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(label)
            pixmap = QPixmap()
            if not pixmap.loadFromData(anchor.png):
                raise ValueError("Cannot display exact proposed H3 guide PNG")
            image = QLabel(cell)
            image.setPixmap(
                pixmap.scaled(
                    440,
                    255,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(image)
            grid.addWidget(cell, i // 2, i % 2)
        if tracking:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(previews)
            tabs.addTab(scroll, "Tracking guides")
        else:
            tabs.addTab(previews, "Frame composition proposals")
        references = QWidget(tabs)
        reference_grid = QGridLayout(references)
        for i, ref in enumerate(authority["direct_references"]):
            cell = QWidget(references)
            column = QVBoxLayout(cell)
            label = QLabel(f"{ref['picture_tag']} — {ref['reference_id']}")
            label.setWordWrap(True)
            column.addWidget(label)
            image = QLabel(cell)
            pixmap = QPixmap(str(ref["source_path"]))
            if pixmap.isNull():
                image.setText("Reference preview unavailable; inspect exact governed source path.")
                image.setWordWrap(True)
            else:
                image.setPixmap(
                    pixmap.scaled(
                        320,
                        225,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            column.addWidget(image)
            reference_grid.addWidget(cell, i // 3, i % 3)
        tabs.addTab(references, "Unchanged direct references")
        details = QTextEdit(tabs)
        details.setReadOnly(True)
        details.setPlainText(
            proposal.label()
            + "\n\nExact proposed Add Guide bindings:\n"
            + json.dumps(authority["additional_guide_bindings"], indent=2)
            + "\n\nActual sampler-bound review-only workflow:\n"
            + json.dumps(json.loads(proposal.workflow_json), indent=2, ensure_ascii=False)
        )
        tabs.addTab(details, "Exact conditioning and evidence")
        form = QFormLayout()
        self.reviewer = QLineEdit(self)
        form.addRow("Human reviewer", self.reviewer)
        self.decision = QComboBox(self)
        self.decision.addItems(
            ["Not reviewed", "Accept composition proposal only", "Reject composition proposal"]
        )
        form.addRow("Review decision", self.decision)
        layout.addLayout(form)
        self.reviewed = QCheckBox(
            "I inspected every guide and confirm stationary single-prop composition, viewpoint, identity, coverage and occlusion.",
            self,
        )
        if tracking:
            self.reviewed.setText(
                "I inspected all five frames for identity, heading, separation, margins, scale and the closing hold."
            )
        layout.addWidget(self.reviewed)
        self.notes = QTextEdit(self)
        self.notes.setPlaceholderText(
            "Describe guide margins, viewpoint, identity and any conflicting reference views."
        )
        self.notes.setMaximumHeight(100)
        layout.addWidget(self.notes)
        self.status = QLabel("No provider execution, media approval or task completion.", self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        save = QPushButton("Record Explicit Composition Review (No Generation)", self)
        save.clicked.connect(self._save)
        layout.addWidget(save)
        close = QPushButton("Cancel / Close", self)
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def _save(self) -> None:
        if self.decision.currentIndex() == 0:
            self.status.setText("Choose the explicit composition review decision.")
            return
        try:
            path = self.service.record_review(
                self.proposal,
                reviewer=self.reviewer.text(),
                notes=self.notes.toPlainText(),
                reviewed_all_anchors=self.reviewed.isChecked(),
                accepted_composition=self.decision.currentIndex() == 1,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            self.status.setText(f"Trajectory review blocked: {exc}")
            return
        self.result_message = (
            f"H3 composition review recorded: {path}. "
            "No generation or media approval; live feasibility and visual qualification pending."
        )
        self.accept()
