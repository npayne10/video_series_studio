"""Offline disclosure and one-attempt consent for an OpenAI opening."""

from __future__ import annotations

import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.application.production_execution.openai_opening import (
    BILLING,
    MODELS,
    QUALITIES,
    build_opening_config,
    checked_layout_guide,
)
from vscs.application.production_execution.opening_refinement import (
    Refinement,
    build_refinement,
    refinement_inputs,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    OpeningImageConsent,
)
from vscs.application.production_execution.shot_opening_preparation import ShotOpeningRequest
from vscs.application.production_execution.spatial_opening import Placement

from .opening_refinement_dialog import marked_preview


class OpenAIOpeningDialog(QDialog):
    def __init__(
        self,
        request: ShotOpeningRequest,
        layers: tuple[Placement, ...],
        model: str,
        quality: str,
        parent: QWidget | None = None,
        *,
        edit: Refinement | None = None,
    ) -> None:
        super().__init__(parent)
        self.edit = edit
        self.request = request
        self.layers = layers
        self.consent: OpeningImageConsent | None = None
        self.config: OpeningImageConfiguration | None = None
        self.setWindowTitle("OpenAI opening — review external submission")
        self.resize(850, 705)
        layout = QVBoxLayout(self)
        summary = QLabel(
            f"{request.shot_id}  •  1280 x 720 PNG  •  One candidate  •  No automatic retry\n"
            "OpenAI receives the exact prompt and every image listed below, including embedded image metadata. "
            "File paths and checksums are local review information."
        )
        summary.setWordWrap(True)
        summary.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(summary)
        options = QFormLayout()
        self.model = QComboBox()
        self.model.addItems(list(MODELS))
        if model not in MODELS:
            self.model.insertItem(0, "Choose supported model")
            self.model.setCurrentIndex(0)
        else:
            self.model.setCurrentText(model)
        self.quality = QComboBox()
        self.quality.addItems(list(QUALITIES))
        self.quality.setCurrentText(quality)
        options.addRow("Image model for this request", self.model)
        options.addRow("Quality", self.quality)
        layout.addLayout(options)
        self.guide = QLabel()
        self.guide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.guide)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)
        price = QLabel(BILLING)
        price.setWordWrap(True)
        layout.addWidget(price)
        self.actor = QLineEdit()
        self.actor.setPlaceholderText("Operator authorising this external submission")
        layout.addWidget(self.actor)
        self.check = QCheckBox(
            "I reviewed the prompt and inputs and authorise sending them to OpenAI for one paid edit."
        )
        layout.addWidget(self.check)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.cached = QPushButton("Review saved candidate (no charge)")
        self.submit = QPushButton("Send one paid request")
        for button in (self.cached, self.submit):
            actions.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
            button.setAutoDefault(False)
        actions.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
        actions.rejected.connect(self.reject)
        self.cached.clicked.connect(self.accept)
        self.submit.clicked.connect(self._submit)
        layout.addWidget(actions)
        self.model.currentIndexChanged.connect(self._refresh)
        self.quality.currentIndexChanged.connect(self._refresh)
        self.actor.textChanged.connect(self._reset)
        self.check.toggled.connect(self._ready)
        self._refresh()

    def _refresh(self) -> None:
        self.config = None
        self.guide.clear()
        try:
            model, quality = self.model.currentText(), self.quality.currentText()
            if self.edit:
                self.config = build_refinement(self.request, self.edit, model, quality)
            else:
                self.config = build_opening_config(self.request, self.layers, model, quality)
            settings = json.loads(self.config.settings_json)
            paths = "\n".join(
                f"Image {i}: {ref.asset_id} | {ref.relative_path} | {ref.width} x {ref.height} | SHA-256 {ref.sha256}"
                for i, ref in enumerate(self.request.references, 2 if self.edit else 1)
            )
            if self.edit:
                raw, _ = refinement_inputs(self.request, self.config)
                preview = marked_preview(raw, self.edit.boxes)
                paths = (
                    f"Image 1: opening.png | {self.edit.source} | 1280 x 720 | SHA-256 {self.edit.checksum}\n"
                    f"{paths}\nMask: mask.png | 1280 x 720 | SHA-256 {settings['mask_sha256']}\n"
                    f"Editable areas (left, top, right exclusive, bottom exclusive): {self.edit.boxes}\n"
                    "The full opening and references are sent. Amber outlines are local only. Outside pixels are restored locally."
                )
            else:
                guide = settings["layout_guide"]
                preview = QPixmap()
                if not preview.loadFromData(checked_layout_guide(self.config)):
                    raise ValueError("Cannot preview the layout guide.")
                paths += (
                    f"\nImage {guide['index']}: {guide['filename']} | Layout only | 1280 x 720 | "
                    f"SHA-256 {guide['sha256']} | Additional billable image input"
                )
            self.guide.setPixmap(
                preview.scaledToWidth(
                    448 if self.edit else 320, Qt.TransformationMode.SmoothTransformation
                )
            )
            self.details.setPlainText(
                f"{settings['endpoint']}\n{paths}\n\nExact prompt\n{settings['prompt']}"
            )
        except (ValueError, OSError) as exc:
            self.config = None
            self.details.setPlainText(str(exc))
        self.cached.setEnabled(self.config is not None)
        self._reset()

    def _reset(self) -> None:
        self.check.setChecked(False)
        self._ready()

    def _ready(self) -> None:
        self.submit.setEnabled(
            self.config is not None and bool(self.actor.text().strip()) and self.check.isChecked()
        )

    def _submit(self) -> None:
        if self.config and self.submit.isEnabled():
            try:
                self.consent = OpeningImageConsent.confirmed(
                    self.request, self.config, self.actor.text()
                )
            except (ValueError, OSError):
                self._refresh()
                return
            self.accept()
