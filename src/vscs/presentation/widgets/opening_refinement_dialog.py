"""Select local repair regions on the verified original before paid consent."""

from __future__ import annotations

from pathlib import Path
from typing import override

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.application.production_execution.opening_refinement import (
    Box,
    Refinement,
    verified_parent,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningRequest,
    digest,
)


def marked_preview(raw: bytes, boxes: tuple[Box, ...]) -> QPixmap:
    pix = QPixmap()
    if not pix.loadFromData(raw):
        raise ValueError("Cannot preview source candidate.")
    painter = QPainter(pix)
    try:
        painter.setPen(QPen(QColor("#ffbd38"), 2))
        for x, y, right, bottom in boxes:
            painter.drawRect(x, y, right - x - 1, bottom - y - 1)
    finally:
        painter.end()
    return pix


class _Canvas(QLabel):
    def __init__(self, raw: bytes) -> None:
        super().__init__()
        self.raw = raw
        self.boxes: list[Box] = []
        self.origin: QPoint | None = None
        self.setFixedSize(896, 504)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.redraw()

    def redraw(self, extra: Box | None = None) -> None:
        boxes = tuple(self.boxes) + ((extra,) if extra else ())
        self.setPixmap(
            marked_preview(self.raw, boxes).scaledToWidth(
                self.width(), Qt.TransformationMode.SmoothTransformation
            )
        )

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.position().toPoint()

    def _area(self, event: QMouseEvent) -> Box | None:
        if self.origin is None:
            return None
        area = QRect(self.origin, event.position().toPoint()).normalized().intersected(self.rect())
        if area.width() < 3 or area.height() < 3:
            return None
        scale = 1280 / self.width()
        return (
            round(area.left() * scale),
            round(area.top() * scale),
            round((area.right() + 1) * scale),
            round((area.bottom() + 1) * scale),
        )

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.origin is not None:
            self.redraw(self._area(event))

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        area = self._area(event)
        self.origin = None
        if area:
            self.boxes.append(area)
        self.redraw()

    def undo(self) -> None:
        if self.boxes:
            self.boxes.pop()
            self.redraw()


class OpeningRefinementDialog(QDialog):
    def __init__(
        self, request: ShotOpeningRequest, source: Path, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Refine OpenAI opening — select correction areas")
        self.source = source
        self.edit: Refinement | None = None
        layout = QVBoxLayout(self)
        self.notice = QLabel(
            "Drag one or more tight rectangles over defects. Only pixels inside the boxes can change. Check seams after editing."
        )
        layout.addWidget(self.notice)
        self.canvas = _Canvas(verified_parent(request, source))
        layout.addWidget(self.canvas)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText(
            "Describe the local repair and identify the approved reference details to preserve."
        )
        self.notes.setFixedHeight(65)
        layout.addWidget(self.notes)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        undo = QPushButton("Undo last box")
        undo.clicked.connect(self.canvas.undo)
        actions.addButton(undo, QDialogButtonBox.ButtonRole.ActionRole)
        self.review = QPushButton("Review OpenAI request…")
        actions.addButton(self.review, QDialogButtonBox.ButtonRole.ActionRole)
        self.review.clicked.connect(self._review)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)

    def _review(self) -> None:
        if not self.canvas.boxes or not self.notes.toPlainText().strip():
            self.notice.setText("Draw a box and enter correction instructions before continuing.")
            return
        self.edit = Refinement(
            self.source,
            digest(self.canvas.raw),
            tuple(self.canvas.boxes),
            self.notes.toPlainText().strip(),
        )
        self.accept()
