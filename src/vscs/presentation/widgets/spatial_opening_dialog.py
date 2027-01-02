"""Operator review of an orbital layout. Editing invalidates the preview."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningRequest,
    digest,
)
from vscs.application.production_execution.spatial_opening import (
    Placement,
    SpatialOpeningProvider,
    check_heading,
    layout_context,
    render_layout,
)


@dataclass
class _Row:
    reference: QComboBox
    x: QDoubleSpinBox
    y: QDoubleSpinBox
    size: QDoubleSpinBox
    bow: QComboBox
    source: QLabel


class SpatialOpeningDialog(QDialog):
    def __init__(
        self,
        request: ShotOpeningRequest,
        parent: QWidget | None = None,
        *,
        target_only: bool = False,
    ) -> None:
        super().__init__(parent)
        self.target_only = target_only
        self.target_layers: tuple[Placement, ...] = ()
        self.request = request
        self.setWindowTitle(
            "OpenAI opening — target layout only"
            if target_only
            else "Orbital spatial composition — CPU preview"
        )
        self.rows: dict[str, _Row] = {}
        self.provider: SpatialOpeningProvider | None = None
        self._preview: tuple[Placement, ...] = ()
        self._checksum = ""
        kinds, direction = layout_context(request)
        camera = json.loads(request.authority_json)["intent"]["camera"]
        layout = QVBoxLayout(self)
        description = QLabel(
            f"{request.shot_id}  •  {request.width} x {request.height}  •  Screen direction: {camera.get('screen_direction', 'unknown')}\n{camera.get('composition', '')}"
        )
        description.setWordWrap(True)
        description.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(description)
        layout.addWidget(
            QLabel(
                "Set the desired bow for the new view. X and Y measure centre from top left. Size is ship width or planet height."
                if target_only
                else "X and Y measure the centre from top left. Size is ship width or planet height. Record the actual source bow. No flips."
            )
        )
        grid = QGridLayout()
        layout.addLayout(grid)
        for col, name in enumerate(
            (
                "Asset",
                "Reviewed source",
                "View",
                "X %",
                "Y %",
                "Size %",
                "Target bow" if target_only else "Source bow",
            )
        ):
            grid.addWidget(QLabel(name), 0, col)
        ships = 0
        for index, asset in enumerate(request.opening_asset_ids, 1):
            planet = kinds[asset] == "planet"
            ref = QComboBox()
            ref.setFixedWidth(215)
            for item in request.references:
                if item.asset_id == asset:
                    ref.addItem(item.reference_id, item.reference_id)
            if ref.count() == 0:
                raise ValueError(f"No governed source for {asset}")
            bow = QComboBox()
            bow.addItem("—" if planet else "Unreviewed", "")
            if not planet:
                bow.addItem("Left", "left")
                bow.addItem("Right", "right")
            bow.setEnabled(not planet)
            x = 78 if planet else 32
            y = 40 if planet else 55
            size = 30 if planet else 50
            if not planet and len(kinds) > 2:
                size = 30
                y = round(100 * (ships + 1) / len(kinds))
            if not planet:
                ships += 1
            if direction == "left":
                x = 100 - x
            controls = []
            for default in (x, y, size):
                spin = QDoubleSpinBox()
                spin.setRange(0.1, 99.9)
                spin.setDecimals(1)
                spin.setValue(default)
                spin.valueChanged.connect(self._invalidate)
                controls.append(spin)
            thumb = QLabel()
            thumb.setFixedSize(100, 50)
            row = _Row(ref, controls[0], controls[1], controls[2], bow, thumb)
            self.rows[asset] = row
            ref.currentIndexChanged.connect(self._sources_changed)
            bow.currentIndexChanged.connect(self._invalidate)
            for col, widget in enumerate((QLabel(asset), ref, thumb, *controls, bow)):
                grid.addWidget(widget, index, col)
        self.image = QLabel("Select Preview layout to inspect the complete frame.")
        self.image.setFixedSize(736, 350)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.image, 0, Qt.AlignmentFlag.AlignHCenter)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.notice)
        self.confirm = QCheckBox(
            "I checked source viewpoints, heading, complete outlines, lighting, scale and sparse starfield against the shot."
        )
        layout.addWidget(self.confirm)
        self.actor = QLineEdit()
        self.actor.setPlaceholderText("Reviewer name required to continue")
        layout.addWidget(self.actor)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.preview_button = QPushButton("Preview layout")
        actions.addButton(self.preview_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.next_button = QPushButton("Continue to consent")
        actions.addButton(self.next_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.preview_button.clicked.connect(self._render)
        self.next_button.clicked.connect(self._continue)
        actions.rejected.connect(self.reject)
        self.actor.textChanged.connect(self._ready)
        self.confirm.toggled.connect(self._ready)
        layout.addWidget(actions)
        if target_only:
            self.confirm.hide()
            self.actor.hide()
            self.preview_button.hide()
            self.next_button.setText("Review OpenAI request…")
            self.image.setFixedHeight(270)
        self._sources_changed()

    def _sources_changed(self) -> None:
        self._invalidate()
        for row in self.rows.values():
            if self.target_only and row.bow.isEnabled():
                row.bow.setCurrentIndex(max(0, row.bow.findData(layout_context(self.request)[1])))
            else:
                row.bow.setCurrentIndex(0)
            ref = next(
                item
                for item in self.request.references
                if item.reference_id == row.reference.currentData()
            )
            image = QPixmap()
            try:
                image.loadFromData(ref.read_verified(Path(self.request.project)))
            except (ValueError, OSError) as exc:
                row.source.clear()
                self.notice.setText(str(exc))
                continue
            row.source.setPixmap(
                image.scaled(
                    row.source.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            row.reference.setToolTip(f"{ref.reference_id}\n{ref.relative_path}")

    def _invalidate(self) -> None:
        self._preview = ()
        self._checksum = ""
        self._guide()
        self.notice.setText(
            "Preview the exact layout. Review any isolated edges before continuing."
        )
        self.confirm.setChecked(False)
        self.confirm.setEnabled(False)
        self.next_button.setEnabled(self.target_only)
        if self.target_only:
            self.notice.setText(
                "Guide only. All governed opening references will be listed for external review. No upload yet."
            )

    def _guide(self) -> None:
        # A labelled diagram remains inspectable even when source coverage fails.
        canvas = QPixmap(self.request.width, self.request.height)
        canvas.fill(QColor("#081421"))
        painter = QPainter(canvas)
        try:
            painter.setPen(QColor("#c1d4e8"))
            painter.drawText(16, 26, "LAYOUT GUIDE   /   centre and size only   /   no candidate")
            for layer in self._layers():
                x, y = round(layer.x * canvas.width()), round(layer.y * canvas.height())
                if self.rows[layer.asset_id].bow.isEnabled():
                    span = round(layer.size * canvas.width() / 2)
                    painter.setPen(QColor("#ffca70"))
                    painter.drawLine(x - span, y, x + span, y)
                    for edge in (x - span, x + span):
                        painter.drawLine(edge, y - 10, edge, y + 10)
                else:
                    span = round(layer.size * canvas.height() / 2)
                    painter.setPen(QColor("#77dacd"))
                    painter.drawEllipse(x - span, y - span, 2 * span, 2 * span)
                painter.drawText(x - 48, y - 14, layer.asset_id)
                painter.drawLine(x, y - 6, x, y + 6)
                painter.drawLine(x - 6, y, x + 6, y)
        finally:
            painter.end()
        self.image.setPixmap(
            canvas.scaled(
                self.image.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _ready(self) -> None:
        self.next_button.setEnabled(
            bool(self._checksum and self.confirm.isChecked() and self.actor.text().strip())
        )

    def _layers(self) -> tuple[Placement, ...]:
        return tuple(
            Placement(
                asset,
                row.reference.currentData(),
                row.x.value() / 100,
                row.y.value() / 100,
                row.size.value() / 100,
                row.bow.currentData(),
            )
            for asset, row in self.rows.items()
        )

    def _render(self) -> None:
        self._invalidate()
        layers = self._layers()
        try:
            raw = render_layout(self.request, layers)
            pix = QPixmap()
            if not pix.loadFromData(raw):
                raise ValueError("Preview unavailable")
            self.image.setPixmap(
                pix.scaled(
                    self.image.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            check_heading(self.request, layers)
        except (OSError, ValueError) as exc:
            self.notice.setText(f"Save blocked. {exc}")
            return
        self._preview = layers
        self._checksum = digest(raw)
        self.confirm.setEnabled(True)
        self.notice.setText(
            "Preview only. Reject clipped edges, visible background patches or a wrong view. Close to correct source evidence."
        )

    def _continue(self) -> None:
        if self.target_only:
            try:
                check_heading(self.request, self._layers())
            except ValueError as exc:
                self.notice.setText(str(exc))
                return
            self.target_layers = self._layers()
            self.accept()
            return
        if self.next_button.isEnabled() and self._layers() == self._preview:
            self.provider = SpatialOpeningProvider(
                self._preview, self.actor.text().strip(), self._checksum
            )
            self.accept()
