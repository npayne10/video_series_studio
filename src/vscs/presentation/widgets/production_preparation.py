"""Operator-facing production preparation, separate from production authorization."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.correction_prioritisation import CorrectionWorkItem, WorkAction
from vscs.application.caps.hybrid_criticality import ReviewProposal
from vscs.application.caps.production_criticality import CriticalityReview
from vscs.application.caps.production_preparation import (
    CacheOnlyProvider,
    PreparationAssessment,
    ProductionPreparationService,
    parse_planning_reviews,
)
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicReview,
    Criterion,
    Finding,
    VisualObservation,
)
from vscs.application.caps.shot_reference_requirements import ApprovedCoverage, ViewRequest
from vscs.application.ciee.evaluator import CanonicalImageEvaluationEngine
from vscs.domain.caps import CanonicalReferenceView
from vscs.infrastructure.ai.credentials import AICredentialStore
from vscs.infrastructure.ai.criticality_provider import OpenAICriticalityProvider


class CinematicObservationDialog(QDialog):
    """Inspect actual image bytes and capture explicit per-criterion observations."""

    def __init__(
        self,
        service: ProductionPreparationService,
        assessment: PreparationAssessment,
        item: CorrectionWorkItem,
        reference: ApprovedCoverage,
        reviewer: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.reference = reference
        self.reviewer = reviewer
        self.setWindowTitle(f"Cinematic review — {item.asset_id} / {item.view}")
        self.setObjectName("productionCinematicObservation")
        self.resize(980, 850)
        root = QVBoxLayout(self)
        raw = service.image_bytes(assessment, reference)
        pixmap = QPixmap()
        if not pixmap.loadFromData(raw):
            raise ValueError("Unable to decode approved reference; investigate the image")
        self.image = QLabel(self)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setPixmap(
            pixmap.scaled(
                850,
                360,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        scroll = QScrollArea(self)
        scroll.setWidget(self.image)
        scroll.setWidgetResizable(True)
        root.addWidget(scroll, 1)
        full = QPushButton("Toggle full-size image", self)
        full.setCheckable(True)
        full.toggled.connect(
            lambda checked: self.image.setPixmap(
                pixmap
                if checked
                else pixmap.scaled(
                    850,
                    360,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        )
        root.addWidget(full)
        category = service.bindings.resolver.assets.get(item.asset_id).category
        with TemporaryDirectory(prefix="vscs-preparation-image-") as directory:
            path = Path(directory) / "reference.png"
            path.write_bytes(raw)
            technical = CanonicalImageEvaluationEngine().evaluate(
                path, asset_id=item.asset_id, category=category
            )
        tech = QLabel(
            f"Local technical evidence: {technical.width} x {technical.height}; "
            f"{technical.decision.value}. "
            + "; ".join(technical.warnings)
            + " (advisory, not an automatic visual pass)",
            self,
        )
        tech.setWordWrap(True)
        root.addWidget(tech)
        context = QPlainTextEdit(self)
        context.setReadOnly(True)
        context.setMaximumHeight(110)
        context.setPlainText(
            "\n".join(
                f"{field}: {value}"
                for field, value in dict(assessment.snapshot.shot_context).get(item.shot_id, ())
            )
        )
        root.addWidget(context)
        root.addWidget(QLabel("Review the actual image against the shot. Unknown is the default."))
        self.findings: dict[Criterion, tuple[QComboBox, QLineEdit]] = {}
        prior = next(
            (
                review
                for review in assessment.visual_reviews.reviews
                if (
                    review.asset_id,
                    review.shot_id,
                    review.view,
                    review.orientation,
                    review.reference_id,
                )
                == (
                    item.asset_id,
                    item.shot_id,
                    item.view,
                    item.orientation,
                    reference.reference_id,
                )
            ),
            None,
        )
        previous = {obs.criterion: obs for obs in prior.observations} if prior else {}
        form = QFormLayout()
        for criterion in Criterion:
            choice = QComboBox(self)
            for label in (
                "Unknown",
                "Pass",
                "Minor — no shot, continuity or requirement impact",
                "Material — shot impact",
                "Material — continuity impact",
                "Material — explicit requirement violation",
                "Not applicable",
            ):
                choice.addItem(label)
            note = QLineEdit(self)
            note.setPlaceholderText("Specific observation (at least 12 characters)")
            row = QHBoxLayout()
            row.addWidget(choice)
            row.addWidget(note, 1)
            form.addRow(criterion.value.title(), row)
            self.findings[criterion] = choice, note
            observation = previous.get(criterion)
            if observation is not None:
                index = {
                    Finding.UNKNOWN: 0,
                    Finding.PASS: 1,
                    Finding.MINOR: 2,
                    Finding.MATERIAL: 3,
                    Finding.NOT_APPLICABLE: 6,
                }[observation.finding]
                if observation.violates_explicit_requirement:
                    index = 5
                elif observation.affects_continuity:
                    index = 4
                elif observation.affects_shot:
                    index = 3
                choice.setCurrentIndex(index)
                note.setText(observation.explanation)
        root.addLayout(form)
        self.confirm = QCheckBox("I inspected this reference and confirm these observations.", self)
        root.addWidget(self.confirm)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel, self
        )
        save = buttons.button(QDialogButtonBox.StandardButton.Save)
        save.setEnabled(False)
        self.confirm.toggled.connect(save.setEnabled)
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _validate(self) -> None:
        try:
            self.review()
        except ValueError as exc:
            QMessageBox.warning(self, "Cinematic review", str(exc))
            return
        self.accept()

    def review(self) -> CinematicReview:
        if not self.confirm.isChecked():
            raise ValueError("Confirm actual image inspection first")
        observations = []
        for criterion, (choice, note) in self.findings.items():
            index = choice.currentIndex()
            if index == 0:
                continue
            finding = (
                Finding.PASS
                if index == 1
                else Finding.MINOR
                if index == 2
                else Finding.NOT_APPLICABLE
                if index == 6
                else Finding.MATERIAL
            )
            explanation = note.text().strip()
            if len(explanation) < 12:
                raise ValueError(f"Provide a specific {criterion.value} observation")
            observations.append(
                VisualObservation(
                    criterion=criterion,
                    finding=finding,
                    explanation=explanation,
                    affects_shot=index == 3,
                    affects_continuity=index == 4,
                    violates_explicit_requirement=index == 5,
                )
            )
        if not observations:
            raise ValueError("At least one actual observation is required")
        return CinematicReview(
            asset_id=self.item.asset_id,
            shot_id=self.item.shot_id,
            view=self.item.view,
            orientation=self.item.orientation,
            reference_id=self.reference.reference_id,
            image_sha256=self.reference.sha256,
            reference_version=self.reference.version,
            reviewer=self.reviewer,
            observations=tuple(observations),
        )


class ProductionPreparationDialog(QDialog):
    def __init__(
        self,
        service: ProductionPreparationService,
        story_id: str,
        episode_id: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.story_id = story_id
        self.episode_id = episode_id
        self.current: PreparationAssessment | None = None
        self.proposals: dict[tuple[str, str], ReviewProposal] = {}
        self.setObjectName("productionPreparationDialog")
        self.setWindowTitle(f"Production Preparation — {episode_id}")
        self.resize(1240, 820)
        root = QVBoxLayout(self)
        self.status = QLabel("Assess current production evidence. Advisory only.", self)
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        settings = QHBoxLayout()
        self.reviewer = QLineEdit(self)
        self.reviewer.setPlaceholderText("Reviewer name")
        self.model = QLineEdit(self)
        self.model.setPlaceholderText("Optional approved OpenAI model ID")
        settings.addWidget(QLabel("Reviewer"))
        settings.addWidget(self.reviewer)
        settings.addWidget(QLabel("Semantic model"))
        settings.addWidget(self.model)
        root.addLayout(settings)
        toolbar = QHBoxLayout()
        self.refresh_button = QPushButton("Assess / Refresh", self)
        self.import_button = QPushButton("Import reviewed planning…", self)
        self.cache_button = QPushButton("Read cached proposals", self)
        self.semantic_button = QPushButton("Request semantic proposals…", self)
        for button in (
            self.refresh_button,
            self.import_button,
            self.cache_button,
            self.semantic_button,
        ):
            toolbar.addWidget(button)
        root.addLayout(toolbar)
        self.table = QTableWidget(0, 7, self)
        self.table.setObjectName("productionPreparationWorklist")
        self.table.setHorizontalHeaderLabels(
            ["Priority", "Asset", "Shot", "Class", "View", "Action", "Next step"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.table, 2)
        actions = QHBoxLayout()
        self.classify_button = QPushButton("Review classification…", self)
        self.view_button = QPushButton("Review viewpoint…", self)
        self.visual_button = QPushButton("Inspect / review image…", self)
        self.cap_button = QPushButton("Open CAP preparation…", self)
        for button in (self.classify_button, self.view_button, self.visual_button, self.cap_button):
            actions.addWidget(button)
        root.addLayout(actions)
        self.detail = QPlainTextEdit(self)
        self.detail.setReadOnly(True)
        root.addWidget(self.detail, 1)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        root.addWidget(close)
        self.refresh_button.clicked.connect(self.refresh)
        self.import_button.clicked.connect(self._import)
        self.cache_button.clicked.connect(lambda: self._semantic(False))
        self.semantic_button.clicked.connect(lambda: self._semantic(True))
        self.classify_button.clicked.connect(self._classify)
        self.view_button.clicked.connect(self._view)
        self.visual_button.clicked.connect(self._visual)
        self.cap_button.clicked.connect(self._open_cap)
        self.table.itemSelectionChanged.connect(self._selection)
        self.refresh()

    def _error(self, exc: Exception) -> None:
        self.current = None
        self.table.setRowCount(0)
        self.detail.clear()
        self.status.setText(f"Assessment unavailable: {exc}. Refresh after resolving the issue.")
        self._selection()

    def refresh(self) -> None:
        try:
            previous = self.current
            current = self.service.assess(self.story_id, self.episode_id)
            if previous is None or previous.snapshot.fingerprint != current.snapshot.fingerprint:
                self.proposals.clear()
            self._render(current)
        except Exception as exc:
            self._error(exc)

    def _render(self, current: PreparationAssessment) -> None:
        self.current = current
        items = current.priorities.items
        self.table.setRowCount(len(items))
        names = {item[1]: item[2] for item in current.snapshot.binding_context}
        for row, item in enumerate(items):
            for col, value in enumerate(
                (
                    item.priority.value,
                    f"{item.asset_id} — {names.get(item.asset_id, '')}",
                    item.shot_id,
                    item.classification.value if item.classification else "?",
                    item.orientation or (item.view.value if item.view else "—"),
                    item.action.value.replace("_", " "),
                    item.next_step,
                )
            ):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self.status.setText(
            f"{len(items)} requirements | {len(current.unresolved_pairs)} unresolved classifications | "
            f"{len(current.planning.decisions)} saved classification reviews | "
            f"{len(current.visual_reviews.reviews)} saved visual reviews. "
            "Advisory only; existing readiness gates remain mandatory."
        )
        if items:
            self.table.selectRow(0)
        self._selection()

    def _selected(self) -> CorrectionWorkItem | None:
        row = self.table.currentRow()
        if self.current is None or not 0 <= row < len(self.current.priorities.items):
            return None
        return self.current.priorities.items[row]

    def _selection(self) -> None:
        item = self._selected()
        current = self.current
        self.classify_button.setEnabled(
            bool(
                current
                and item
                and (item.asset_id, item.shot_id) in current.snapshot.unresolved_pairs
                and (item.asset_id, item.shot_id) in current.snapshot.reviewable_pairs
            )
        )
        self.view_button.setEnabled(
            bool(
                current
                and item
                and item.classification
                and item.classification.value != "E"
                and item.view is None
                and item.action is WorkAction.REVIEW
            )
        )
        self.visual_button.setEnabled(
            bool(
                current
                and item
                and item.view is not None
                and item.classification
                and item.action
                in {WorkAction.REVIEW, WorkAction.CORRECT, WorkAction.REUSE, WorkAction.DEFER}
                and any(ref.asset_id == item.asset_id for ref in current.references.coverage)
            )
        )
        self.cap_button.setEnabled(
            bool(item and item.action in {WorkAction.PREPARE, WorkAction.CORRECT})
        )
        self.import_button.setEnabled(current is not None)
        self.cache_button.setEnabled(bool(current and current.unresolved_pairs))
        self.semantic_button.setEnabled(bool(current and current.unresolved_pairs))
        if current is None:
            return
        lines = list(current.snapshot.warnings + current.references.warnings)
        if item:
            lines.extend(item.reasons)
            lines.extend(item.deferred_minor_findings)
            lines.append("Existing references: " + ", ".join(item.alternative_reference_ids))
            proposal = self.proposals.get((item.asset_id, item.shot_id))
            if proposal:
                lines.append(
                    f"Semantic proposal {proposal.classification.value}: "
                    f"{proposal.proposal.rationale}\n{proposal.proposal.excerpt}"
                )
            lines.extend(
                f"{field}: {value}"
                for field, value in dict(current.snapshot.shot_context).get(item.shot_id, ())
            )
        self.detail.setPlainText("\n".join(lines))

    def _reviewer(self) -> str:
        name = self.reviewer.text().strip()
        if not name:
            raise ValueError("Enter the reviewer's name")
        return name

    def _import(self) -> None:
        current = self.current
        if current is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import planning reviews", "", "JSON (*.json)")
        if not path:
            return
        try:
            planning = parse_planning_reviews(Path(path).read_text(encoding="utf-8-sig"))
            if (
                QMessageBox.question(
                    self,
                    "Import reviewed planning",
                    "Save these existing reviewed decisions for this evidence revision?",
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
            self._render(self.service.save_planning(current, planning))
        except Exception as exc:
            self._error(exc)

    def _semantic(self, live: bool) -> None:
        current = self.current
        model = self.model.text().strip()
        if current is None or not model:
            QMessageBox.warning(self, "Semantic proposals", "Enter an approved API model ID.")
            return
        try:
            provider = CacheOnlyProvider(model)
            if live:
                if (
                    QMessageBox.question(
                        self,
                        "Paid semantic request",
                        "Allow at most one paid request if no matching cache exists? No images are sent.",
                    )
                    != QMessageBox.StandardButton.Yes
                ):
                    return
                result = self.service.semantic(current, provider)
                if result.proposals and not result.warnings:
                    self.proposals = {(p.asset_id, p.shot_id): p for p in result.proposals}
                    self._selection()
                    self.status.setText(
                        f"Cached proposals: {len(result.proposals)}; no API requests."
                    )
                    return
                live_provider = OpenAICriticalityProvider(
                    api_key=AICredentialStore().get_openai_api_key(), model=model
                )
                result = self.service.semantic(current, live_provider, allow_one_request=True)
            else:
                result = self.service.semantic(current, provider)
            self.proposals = {(p.asset_id, p.shot_id): p for p in result.proposals}
            self._selection()
            self.status.setText(
                f"Proposals: {len(result.proposals)} | requests: {result.requests} | "
                f"cache hits: {result.cache_hits}. Review required. " + "; ".join(result.warnings)
            )
        except Exception as exc:
            self._error(exc)

    def _classify(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None:
            return
        try:
            reviewer = self._reviewer()
            proposal = self.proposals.get((item.asset_id, item.shot_id))
            labels = ["B — Primary", "C — Supporting", "D — Background", "A — Hero"]
            initial = 0
            if proposal:
                initial = {"B": 0, "C": 1, "D": 2, "A": 3}[proposal.classification.value]
            label, ok = QInputDialog.getItem(
                self, "Review classification", "Confirm visible shot role:", labels, initial, False
            )
            if not ok:
                return
            reason, ok = QInputDialog.getMultiLineText(
                self,
                "Classification evidence",
                "Explain the reviewed role:",
                proposal.proposal.rationale + "\n" + proposal.proposal.excerpt if proposal else "",
            )
            if not ok:
                return
            usage = {
                labels[0]: AssetUsage.PRIMARY,
                labels[1]: AssetUsage.SECONDARY,
                labels[2]: AssetUsage.INCIDENTAL,
                labels[3]: AssetUsage.PRIMARY,
            }[label]
            review = CriticalityReview(
                item.asset_id,
                item.shot_id,
                reviewer,
                reason.strip(),
                usage,
                True,
                story_critical_visual_identity=label == labels[3],
            )
            self._render(self.service.save_classification(current, review))
        except Exception as exc:
            self._error(exc)

    def _view(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None:
            return
        try:
            reviewer = self._reviewer()
            fields = dict(current.snapshot.shot_context).get(item.shot_id, ())
            excerpts = [f"{field}: {value}" for field, value in fields]
            selected, ok = QInputDialog.getItem(
                self, "Viewpoint evidence", "Select current shot evidence:", excerpts, 0, False
            )
            if not ok:
                return
            field, excerpt = fields[excerpts.index(selected)]
            choices = ["No dedicated viewpoint required"] + [
                view.value
                for view in CanonicalReferenceView
                if view is not CanonicalReferenceView.MASTER
            ]
            selected, ok = QInputDialog.getItem(
                self, "Viewpoint requirement", "Attribute to selected asset:", choices, 0, False
            )
            if not ok:
                return
            view = None if selected == choices[0] else CanonicalReferenceView(selected)
            orientation = ""
            if view is not None:
                orientation, ok = QInputDialog.getText(
                    self, "Orientation", "Specific orientation, e.g. front-left (if required):"
                )
                if not ok:
                    return
            reason, ok = QInputDialog.getMultiLineText(
                self, "Viewpoint review", "Explain the shot-specific decision:"
            )
            if ok:
                self._render(
                    self.service.save_view(
                        current,
                        ViewRequest(
                            item.asset_id,
                            item.shot_id,
                            view,
                            field,
                            excerpt,
                            reviewer,
                            reason.strip(),
                            orientation.strip(),
                        ),
                    )
                )
        except Exception as exc:
            self._error(exc)

    def _visual(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None:
            return
        try:
            reviewer = self._reviewer()
            refs = [
                ref
                for ref in current.references.coverage
                if ref.asset_id == item.asset_id
                and (
                    item.view is not CanonicalReferenceView.MASTER
                    or ref.view is CanonicalReferenceView.MASTER
                )
            ]
            names = [f"{ref.reference_id} — {ref.view.value}" for ref in refs]
            choice, ok = QInputDialog.getItem(
                self, "Inspect approved reference", "Reference:", names, 0, False
            )
            if not ok:
                return
            dialog = CinematicObservationDialog(
                self.service, current, item, refs[names.index(choice)], reviewer, self
            )
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self._render(self.service.save_visual(current, dialog.review()))
        except Exception as exc:
            self._error(exc)

    def _open_cap(self) -> None:
        current, item = self.current, self._selected()
        if (
            current is None
            or item is None
            or item.action not in {WorkAction.PREPARE, WorkAction.CORRECT}
        ):
            return
        try:
            self.service.assert_current(current)
            from vscs.presentation.widgets.cap_manager import CAPManagerWidget

            manager = next(
                (widget for widget in self.window().findChildren(CAPManagerWidget)),
                None,
            )
            # A modal resolver may not own the main CAP manager; walk ancestors.
            parent = self.parentWidget()
            while manager is None and parent is not None:
                manager = parent.findChild(CAPManagerWidget)
                parent = parent.parentWidget()
            if manager is None:
                QMessageBox.information(
                    self,
                    "CAP preparation",
                    f"Open {item.asset_id} in the CAP Manager using the existing governed workflow. "
                    "No correction or generation has been authorized.",
                )
                return
            if not manager.open_profile(item.asset_id):
                QMessageBox.information(
                    self, "CAP preparation", "CAP not found; prepare it in CAP Manager."
                )
            self.refresh()
        except Exception as exc:
            self._error(exc)
