"""Non-blocking, advisory evidence for the existing human review."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.production_execution.h3_temporal_analysis import (
    FPS,
    SIZE,
    Report,
    ReviewInputs,
    inspect,
)


class _Events(QObject):
    finished = Signal(object)


class _Scan(QRunnable):
    def __init__(self, inputs: ReviewInputs) -> None:
        super().__init__()
        self.inputs = inputs
        self.events = _Events()

    def run(self) -> None:
        try:
            report = inspect(self.inputs)
        except Exception as exc:
            self.events.finished.emit(str(exc))
        else:
            self.events.finished.emit(report)


class Inspector(QWidget):
    draft = Signal(str)

    def __init__(self, inputs: ReviewInputs, parent: QWidget) -> None:
        super().__init__(parent)
        self.report: Report | None = None
        layout = QVBoxLayout(self)
        self.info = QLabel("Scanning the managed delivery and native output…", self)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.views = [QLabel(self) for _ in range(3)]
        row = QHBoxLayout()
        for view in self.views:
            row.addWidget(view)
        layout.addLayout(row)
        self.slider = QSlider(Qt.Orientation.Horizontal, self)
        self.slider.setEnabled(False)
        self.slider.valueChanged.connect(self.show_frame)
        layout.addWidget(self.slider)
        controls = QHBoxLayout()
        self.events = QComboBox(self)
        self.events.currentIndexChanged.connect(self.jump)
        controls.addWidget(self.events, 1)
        self.add = QPushButton("Append findings to notes", self)
        self.add.setEnabled(False)
        self.add.clicked.connect(self.append)
        controls.addWidget(self.add)
        layout.addLayout(controls)
        self.worker = _Scan(inputs)
        self.worker.events.finished.connect(self.ready)
        QThreadPool.globalInstance().start(self.worker)

    @Slot(object)
    def ready(self, result: object) -> None:
        if not isinstance(result, Report):
            self.info.setText(f"Screening unavailable. Review manually. {result}")
            return
        self.report = result
        self.slider.setRange(0, len(result.final.frames) - 1)
        self.slider.setEnabled(True)
        self.add.setEnabled(True)
        self.events.addItem("Opening", 0)
        for f in result.final.findings:
            self.events.addItem(f.describe(), f.frame)
        if result.native:
            for i in result.native.cuts:
                if i < len(result.final.frames) and i not in result.final.cuts:
                    self.events.addItem(f"Native only • frame {i}", i)
        self.events.addItem("Closing", len(result.final.frames) - 1)
        if result.final.cuts or result.final.findings:
            self.events.setCurrentIndex(
                self.events.findData(
                    result.final.cuts[0] if result.final.cuts else result.final.findings[0].frame
                )
            )
        self.show_frame(self.slider.value())

    @Slot(int)
    def jump(self, index: int) -> None:
        if index >= 0:
            self.slider.setValue(int(self.events.itemData(index)))

    @Slot()
    def append(self) -> None:
        if self.report:
            self.draft.emit(self.report.draft())
            self.add.setEnabled(False)

    @Slot(int)
    def show_frame(self, index: int) -> None:
        if not self.report:
            return
        report = self.report
        previous = max(0, index - 1)
        self.info.setText(
            f"Delivery {previous} | Delivery {index} ({index / FPS:.3f}s) | "
            + (f"Native {index}" if report.native else "Delivery opening")
            + f" • {len(report.final.cuts)} possible cuts. {report.comparison}"
        )
        for label, pixels in zip(
            self.views,
            (
                report.final.frames[previous],
                report.final.frames[index],
                report.native.frames[index] if report.native else report.final.frames[0],
            ),
            strict=True,
        ):
            image = QImage(pixels, SIZE[0], SIZE[1], SIZE[0] * 3, QImage.Format.Format_RGB888)
            label.setPixmap(QPixmap.fromImage(image))
