"""Inspect the actual review-only H3 guide proposal; never submit to ComfyUI."""

from __future__ import annotations

import json

from PySide6.QtCore import QElapsedTimer, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap, QPolygon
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
    QSlider,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.production_execution.h3_adaptive_tracking import (
    ADAPTIVE,
    LEGACY_ADAPTIVE,
    legacy_offset,
    projected_offset,
)
from vscs.infrastructure.production_execution.h3_trajectory_review import (
    H3TrajectoryProposal,
    H3TrajectoryReviewService,
)


class TrackPreview(QWidget):
    """Real-time projected blocking diagram. Never synthesise intermediate provider images."""

    def __init__(
        self, hull: list[int], disc: list[int], travel: int, *, legacy: bool = False
    ) -> None:
        super().__init__()
        self.legacy = legacy
        self.hull, self.disc, self.travel = hull, disc, travel
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Timing diagram · estimated silhouettes only. Check the actual PNG guides separately."
            )
        )
        self.diagram = QLabel()
        self.diagram.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.diagram)
        self.caption = QLabel()
        layout.addWidget(self.caption)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 359)
        layout.addWidget(self.slider)
        self.play = QPushButton("Play 15-second path")
        layout.addWidget(self.play)
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.play.clicked.connect(self.start)
        self.slider.sliderPressed.connect(self.timer.stop)
        self.slider.valueChanged.connect(self.draw)
        self.draw(0)

    def start(self) -> None:
        self.slider.setValue(0)
        self.clock.start()
        self.timer.start(20)

    def tick(self) -> None:
        frame = min(359, self.clock.elapsed() * 24 // 1000)
        self.slider.setValue(frame)
        if frame == 359:
            self.timer.stop()

    def draw(self, frame: int) -> None:
        x = (
            legacy_offset(frame, self.travel)
            if self.legacy
            else projected_offset(frame, self.travel)
        )
        phase = (
            "closing hold"
            if self.legacy and frame >= 288
            else "continuous approach"
            if not self.legacy and frame > 192
            else "parallel tracking"
        )
        left, t, r, b = self.hull
        a, c, d, e = self.disc
        canvas = QPixmap(608, 352)
        canvas.fill(QColor("#081221"))
        painter = QPainter(canvas)
        painter.setPen(QColor("#72c6ef"))
        painter.setBrush(QColor("#185278"))
        painter.drawEllipse(a, c, d - a, e - c)
        painter.setBrush(QColor("#bccbd9"))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(float(x), 0.0)
        painter.drawPolygon(
            QPolygon(
                [
                    QPoint(left, t),
                    QPoint(r - 46, t),
                    QPoint(r, (t + b) // 2),
                    QPoint(r - 52, b),
                    QPoint(left, b),
                ]
            )
        )
        painter.end()
        self.diagram.setPixmap(canvas)
        self.caption.setText(
            f"Frame {frame} · {frame / 24:.2f} s · projected travel {x:.2f}/{self.travel} native px · {phase}"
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
        continuous = authority["policy"] == ADAPTIVE
        adaptive = authority["policy"] in (ADAPTIVE, LEGACY_ADAPTIVE)
        if adaptive:
            self.setWindowTitle("AP3-AUTO-24 — Adaptive tracking review (No Generation)")
            heading.setText(
                "Inspect the exact guides and play the timing diagram. The hull moves relative to a parallel camera. The distant planet remains fixed. Inspect faint edges, star trails, separation and the closing hold."
            )
        if continuous:
            self.setWindowTitle("AP3-AUTO-24B — Continuous tracking review (No Generation)")
            heading.setText(
                "Hold the wide composition as the carrier continues rightward through frame 359. Check the hull, stars and planet clearance in the PNGs. Scrub the final three seconds in Play trajectory."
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
                separation = (
                    f"estimated silhouette clearance ≥{metrics['clearance_floor_px']} px"
                    if adaptive
                    else f"gap {metrics['gap_px']} px"
                )
                label.setText(
                    f"Frame {anchor.frame} · {anchor.frame / 24:.2f}s · +{metrics['advance_px']} px · {separation}"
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
            if adaptive:
                first = tracking[0]
                tabs.addTab(
                    TrackPreview(
                        first["hull_box"],
                        first["planet_box"],
                        first["travel_px"],
                        legacy=not continuous,
                    ),
                    "Play trajectory",
                )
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
        if continuous:
            self.reviewed.setText(
                "I inspected all five guides for identity, heading, scale, clearance and continuous closing motion."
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
