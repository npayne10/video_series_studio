"""Operator-facing production preparation, separate from production authorization."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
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
from vscs.application.caps.derived_reference_generation import (
    DerivedReferenceRequest,
    GeneratedDerivedReference,
)
from vscs.application.caps.hybrid_criticality import ReviewProposal
from vscs.application.caps.offline_classification import suggest_role
from vscs.application.caps.offline_viewpoint import suggest_viewpoint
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
from vscs.application.caps.visual_evidence_reuse import inspection_draft
from vscs.application.caps.visual_proposals import (
    CacheOnlyVisualProvider,
    VisualProposalResult,
    VisualProvider,
)
from vscs.application.ciee.evaluator import CanonicalImageEvaluationEngine
from vscs.domain.caps import CanonicalReferenceView
from vscs.infrastructure.ai.comfyui_derived_reference_provider import (
    ComfyUIDerivedReferenceProvider,
)
from vscs.infrastructure.ai.configured_openai import ConfiguredOpenAI
from vscs.infrastructure.ai.criticality_provider import OpenAICriticalityProvider
from vscs.infrastructure.ai.visual_provider import OpenAIVisualProvider
from vscs.presentation.widgets.automation_progress import AutomationProgressRunner


class _ShotViewProvider:
    """Run only provider I/O off the UI thread; keep governance on the caller thread."""

    def __init__(self, parent: QWidget) -> None:
        self.provider = ComfyUIDerivedReferenceProvider()
        self.runner = AutomationProgressRunner(parent)

    @property
    def name(self) -> str:
        return self.provider.name

    @property
    def production_capable(self) -> bool:
        return self.provider.production_capable

    def generate(self, request: DerivedReferenceRequest) -> GeneratedDerivedReference:
        return self.runner.run(
            "Local ComfyUI shot reference",
            request.asset_id,
            lambda: self.provider.generate(request),
        )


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
        *,
        configured: ConfiguredOpenAI | None = None,
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.reference = reference
        self.reviewer = reviewer
        self.service = service
        self.assessment = assessment
        self.configured = configured
        self.model = configured.model if configured else ""
        self.proposal_fingerprint = ""
        self.proposal_provider = ""
        self.source_observations: dict[Criterion, VisualObservation] = {}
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
        self.technical_summary = tech.text()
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
        root.addWidget(
            QLabel(
                "Reference scope: visible asset appearance and applicable asset-relative viewpoint. "
                "Scene composition, motion, audio and cross-shot continuity are evaluated later."
            )
        )
        proposal_actions = QHBoxLayout()
        self.cached_button = QPushButton("Load cached AI assessment", self)
        self.ai_button = QPushButton("Propose assessment with AI…", self)
        for button in (self.cached_button, self.ai_button):
            button.setEnabled(bool(self.model))
            proposal_actions.addWidget(button)
        self.cached_button.clicked.connect(lambda: self._propose(False))
        self.ai_button.clicked.connect(lambda: self._propose(True))
        root.addLayout(proposal_actions)
        self.proposal_status = QLabel(
            "AI suggestions fill unknown criteria only. Review and confirm all findings before saving."
            if self.model
            else "Enable OpenAI and configure its model in VSCS Settings to use AI proposals.",
            self,
        )
        self.proposal_status.setWordWrap(True)
        root.addWidget(self.proposal_status)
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
        if prior:
            self.proposal_fingerprint = prior.proposal_fingerprint
            self.proposal_provider = prior.proposal_provider
        measurements = (
            f"{technical.width} x {technical.height}. "
            + " ".join(
                metric.summary for metric in technical.metrics if metric.name != "Resolution"
            )
        )[:1200].strip()
        self.draft = inspection_draft(
            assessment, item, reference, measurements, existing=prior is not None
        )
        context.setPlainText(self.draft.context + "\n" + context.toPlainText())
        self.edited: set[Criterion] = set()
        self.typed_unknown: set[Criterion] = set()
        self.notes_by_choice: dict[tuple[Criterion, int], str] = {}
        self.active_index: dict[Criterion, int] = {}
        suggestions = {obs.criterion: obs for obs in self.draft.observations}
        guidance = QLabel(
            "Editable drafts only. Select Pass after inspection to suggest wording. Check all text before confirming.",
            self,
        )
        guidance.setWordWrap(True)
        root.addWidget(guidance)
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
            observation = previous.get(criterion) or suggestions.get(criterion)
            if observation is not None:
                self._populate(observation)
            elif criterion is Criterion.TECHNICAL:
                note.setText(measurements)
            note.setCursorPosition(0)
            note.setToolTip(note.text())
            self.active_index[criterion] = choice.currentIndex()
            choice.currentIndexChanged.connect(
                lambda index, c=criterion: self._change_finding(c, index)
            )
            note.textChanged.connect(lambda text, c=criterion: self._edit_note(c, text))
        root.addLayout(form)
        self.completion = QLabel(self)
        root.addWidget(self.completion)
        self._update_count()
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

    @staticmethod
    def _finding_index(observation: VisualObservation) -> int:
        if observation.violates_explicit_requirement:
            return 5
        if observation.affects_continuity:
            return 4
        if observation.affects_shot:
            return 3
        return {
            Finding.UNKNOWN: 0,
            Finding.PASS: 1,
            Finding.MINOR: 2,
            Finding.MATERIAL: 3,
            Finding.NOT_APPLICABLE: 6,
        }[observation.finding]

    def _populate(self, observation: VisualObservation) -> None:
        choice, note = self.findings[observation.criterion]
        self.source_observations[observation.criterion] = observation
        choice.setCurrentIndex(self._finding_index(observation))
        note.setText(observation.explanation)

    def _edit_note(self, criterion: Criterion, text: str) -> None:
        self.findings[criterion][1].setToolTip(text)
        if self.active_index[criterion] == 0:
            self.typed_unknown.add(criterion)
        self.edited.add(criterion)
        self.confirm.setChecked(False)

    def _change_finding(self, criterion: Criterion, index: int) -> None:
        self.confirm.setChecked(False)
        _, note = self.findings[criterion]
        old = self.active_index[criterion]
        self.notes_by_choice[criterion, old] = note.text()
        self.active_index[criterion] = index
        default = self.draft.pass_notes[criterion] if index == 1 else ""
        if old == 0 and criterion in self.typed_unknown and note.text().strip():
            default = note.text()
        note.blockSignals(True)
        note.setText(self.notes_by_choice.get((criterion, index), default))
        note.blockSignals(False)
        note.setToolTip(note.text())
        note.setCursorPosition(0)
        self.edited.add(criterion)
        self._update_count()

    def _update_count(self) -> None:
        if not hasattr(self, "completion"):
            return
        count = sum(choice.currentIndex() != 0 for choice, _ in self.findings.values())
        self.completion.setText(
            f"{count}/{len(Criterion)} criteria assessed. Partial reviews remain unresolved."
        )

    def _propose(self, live: bool) -> None:
        try:
            configured = ConfiguredOpenAI.resolve(self.service.bindings.projects.configuration)
            if configured != self.configured:
                raise ValueError(
                    "AI Settings changed; reopen the review to use the configured model"
                )
            provider = CacheOnlyVisualProvider(configured.model)

            def request(provider: VisualProvider, *, live: bool = False) -> VisualProposalResult:
                return self.service.propose_visual(
                    self.assessment,
                    self.reference,
                    asset_id=self.item.asset_id,
                    shot_id=self.item.shot_id,
                    view=self.item.view,
                    orientation=self.item.orientation,
                    technical_summary=self.technical_summary,
                    provider=provider,
                    allow_one_request=live,
                )

            result = request(provider)
            if result.proposal is None and live:
                if (
                    QMessageBox.question(
                        self,
                        "AI visual assessment",
                        f"Send this approved image and shot context to OpenAI ({configured.model}) for one paid request? "
                        "The result is advisory and requires your review.",
                    )
                    != QMessageBox.StandardButton.Yes
                ):
                    return
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                try:
                    result = request(
                        OpenAIVisualProvider.from_configuration(configured),
                        live=True,
                    )
                finally:
                    QApplication.restoreOverrideCursor()
            if result.proposal is None:
                self.proposal_status.setText("No current cached proposal. No API request was made.")
                return
            count = 0
            for observation in result.proposal.proposal.observations:
                choice, _ = self.findings[observation.criterion]
                if choice.currentIndex() == 0 and observation.criterion not in self.edited:
                    self._populate(observation)
                    count += 1
            if count:
                self.proposal_fingerprint = result.proposal.fingerprint
                self.proposal_provider = result.proposal.provider
                self.confirm.setChecked(False)
            unresolved = [
                criterion.value
                for criterion, (choice, _) in self.findings.items()
                if choice.currentIndex() == 0
            ]
            pending = " Manual review needed: " + ", ".join(unresolved) + "." if unresolved else ""
            self.proposal_status.setText(
                f"AI draft: {count} draft criteria loaded; {result.requests} requests, "
                f"{result.cache_hits} cache hits. Check evidence and edit before confirming."
                + pending
            )
            self._update_count()
        except Exception as exc:
            QMessageBox.warning(self, "Visual proposal unavailable", str(exc))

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
            original = self.source_observations.get(criterion)
            if original is not None and index == self._finding_index(original):
                observations.append(original.model_copy(update={"explanation": explanation}))
                continue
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
            proposal_fingerprint=self.proposal_fingerprint,
            proposal_provider=self.proposal_provider,
        )


class ClassificationDialog(QDialog):
    """Keep the recommendation advisory and edits scoped to one role."""

    def __init__(
        self,
        current: PreparationAssessment,
        item: CorrectionWorkItem,
        reviewer: str,
        proposal: ReviewProposal | None,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Review classification")
        self.resize(640, 420)
        self.pair = (item.asset_id, item.shot_id)
        self.reviewer = reviewer
        self.drafts: dict[str, str] = {}
        self.previous = ""
        layout = QVBoxLayout(self)
        name = next((b[2] for b in current.snapshot.binding_context if b[1] == item.asset_id), "")
        heading = QLabel(f"{item.asset_id} — {name}\n{item.shot_id}  •  {reviewer}")
        heading.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(heading)
        saved = next(
            (d for d in current.planning.decisions if (d.asset_id, d.shot_id) == self.pair), None
        )
        suggested = suggest_role(current.snapshot, *self.pair)
        role = ""
        source = "No unambiguous suggestion. Choose a role and give the supporting evidence."
        if saved:
            role = (
                "A"
                if saved.story_critical_visual_identity
                else {
                    AssetUsage.PRIMARY: "B",
                    AssetUsage.SECONDARY: "C",
                    AssetUsage.INCIDENTAL: "D",
                }.get(saved.usage, "")
            )
            if role:
                self.drafts[role] = saved.reason
                source = f"Saved review by {saved.reviewer}. Keep or revise the existing evidence."
        elif proposal:
            role = proposal.classification.value
            detail = proposal.proposal
            source = f"Semantic suggestion {role} • {detail.field} — {detail.excerpt}"
            self.drafts[role] = f"{detail.rationale}\n{detail.field} — {detail.excerpt}"
        elif suggested:
            role = suggested.role.value
            source = f"Offline suggestion {role} • {suggested.source}"
            self.drafts[role] = f"{suggested.reason}\n{suggested.source}"
        self.source = QPlainTextEdit()
        self.source.setReadOnly(True)
        fields = dict(current.snapshot.shot_context).get(item.shot_id, ())
        self.source.setPlainText(source + "\n\n" + "\n".join(f"{k} — {v}" for k, v in fields if v))
        layout.addWidget(self.source)
        layout.addWidget(QLabel("Visible role for this shot"))
        self.role = QComboBox()
        self.role.addItem("Choose the visible role…", "")
        for label in ("A — Hero", "B — Primary", "C — Supporting", "D — Background"):
            self.role.addItem(label, label[0])
        layout.addWidget(self.role)
        layout.addWidget(QLabel("Classification evidence (editable)"))
        self.reason = QPlainTextEdit()
        self.reason.setPlaceholderText("Explain any exception using current Shot evidence.")
        layout.addWidget(self.reason)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setText("Confirm and save")
        self.save_button.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.role.setCurrentIndex(self.role.findData(role))
        self.role.currentIndexChanged.connect(self._change_role)
        self.reason.textChanged.connect(self._validate)
        self._change_role()

    def _change_role(self) -> None:
        if self.previous:
            self.drafts[self.previous] = self.reason.toPlainText()
        self.previous = str(self.role.currentData())
        self.reason.setEnabled(bool(self.previous))
        self.reason.setPlainText(self.drafts.get(self.previous, ""))
        self._validate()

    def _validate(self) -> None:
        self.save_button.setEnabled(bool(self.previous and self.reason.toPlainText().strip()))

    def review(self) -> CriticalityReview:
        role = str(self.role.currentData())
        usage = {
            "A": AssetUsage.PRIMARY,
            "B": AssetUsage.PRIMARY,
            "C": AssetUsage.SECONDARY,
            "D": AssetUsage.INCIDENTAL,
        }[role]
        return CriticalityReview(
            *self.pair,
            self.reviewer,
            self.reason.toPlainText().strip(),
            usage,
            True,
            story_critical_visual_identity=role == "A",
        )


class ViewpointDialog(QDialog):
    """One explicit decision for a single asset and Shot."""

    def __init__(
        self,
        current: PreparationAssessment,
        item: CorrectionWorkItem,
        reviewer: str,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Review viewpoint")
        self.resize(670, 510)
        self.pair = (item.asset_id, item.shot_id)
        self.reviewer = reviewer
        self.coverage = tuple(r for r in current.references.coverage if r.asset_id == item.asset_id)
        self.fields = [
            (k, v)
            for k, v in dict(current.snapshot.shot_context).get(item.shot_id, ())
            if v.strip()
        ]
        self.drafts: dict[tuple[int, int, str], str] = {}
        self.orientations: dict[tuple[int, int], str] = {}
        self.previous: tuple[int, int, str] | None = None
        suggestion = suggest_viewpoint(current.snapshot, *self.pair)
        layout = QVBoxLayout(self)
        name = next((b[2] for b in current.snapshot.binding_context if b[1] == item.asset_id), "")
        heading = QLabel(f"{item.asset_id} — {name}\n{item.shot_id}  •  {reviewer}")
        heading.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(heading)
        self.evidence = QComboBox()
        self.evidence.addItem("Choose current Shot evidence…")
        for index, (field, excerpt) in enumerate(self.fields, 1):
            preview = excerpt if len(excerpt) <= 54 else excerpt[:54].rsplit(" ", 1)[0] + "…"
            self.evidence.addItem(f"{index}. {field} — {preview}")
        layout.addWidget(self.evidence)
        self.source = QPlainTextEdit()
        self.source.setReadOnly(True)
        layout.addWidget(self.source)
        self.choice = QComboBox()
        self.choice.addItem("Choose a viewpoint decision…")
        self.choice.addItem("No dedicated viewpoint required")
        for view in CanonicalReferenceView:
            if view is not CanonicalReferenceView.MASTER:
                self.choice.addItem(view.value.replace("_", " ").capitalize(), view.value)
        self.orientation = QLineEdit()
        self.orientation.setPlaceholderText("Specific orientation if required, e.g. front-left")
        form = QFormLayout()
        form.addRow("Viewpoint", self.choice)
        form.addRow("Orientation", self.orientation)
        layout.addLayout(form)
        self.references = QLabel()
        self.references.setTextFormat(Qt.TextFormat.PlainText)
        self.references.setWordWrap(True)
        layout.addWidget(self.references)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.reason = QPlainTextEdit()
        self.reason.setPlaceholderText("Explain the decision using the selected evidence.")
        layout.addWidget(self.reason)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setText("Confirm and save")
        self.save_button.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.suggested_key = None
        if suggestion:
            self.evidence.setCurrentIndex(
                1 + self.fields.index((suggestion.field, suggestion.excerpt))
            )
            self.choice.setCurrentIndex(
                self.choice.findData(suggestion.view.value) if suggestion.view else 1
            )
            key = (self.evidence.currentIndex(), self.choice.currentIndex())
            self.orientations[key] = suggestion.orientation
            self.suggested_key = (*key, suggestion.orientation)
            self.drafts[self.suggested_key] = suggestion.reason
        self.evidence.currentIndexChanged.connect(self._change)
        self.choice.currentIndexChanged.connect(self._change)
        self.orientation.textChanged.connect(self._change)
        self.reason.textChanged.connect(self._validate)
        self._change()

    def _change(self) -> None:
        pair = (self.evidence.currentIndex(), self.choice.currentIndex())
        if self.previous is not None:
            self.drafts[self.previous] = self.reason.toPlainText()
        if self.previous is None or pair != self.previous[:2]:
            self.orientation.blockSignals(True)
            self.orientation.setText(self.orientations.get(pair, ""))
            self.orientation.blockSignals(False)
            self.source.setPlainText(
                self.fields[pair[0] - 1][1]
                if pair[0]
                else "\n\n".join(f"{k} — {v}" for k, v in self.fields)
            )
        self.orientation.setEnabled(pair[1] > 1)
        orientation = self.orientation.text().strip()
        self.orientations[pair] = orientation
        self.previous = (*pair, orientation)
        self.reason.setEnabled(all(pair))
        self.reason.setPlainText(self.drafts.get(self.previous, ""))
        self.hint.setText(
            "Offline suggestion • Confirm as shown or edit the reason."
            if self.previous == self.suggested_key
            else "Manual review • Select the evidence and decision, then explain your choice."
        )
        selected = self.choice.currentData()
        master = [r.reference_id for r in self.coverage if r.view is CanonicalReferenceView.MASTER]
        lines = ["Approved MASTER — " + (", ".join(master) or "No verified coverage")]
        if selected:
            ids = [r.reference_id for r in self.coverage if r.view.value == selected]
            lines.append("Matching view candidates — " + (", ".join(ids) or "None verified"))
            if orientation:
                lines.append(
                    "Check the exact orientation visually. A view label alone cannot confirm it."
                )
        self.references.setText("\n".join(lines))
        self._validate()

    def _validate(self) -> None:
        self.save_button.setEnabled(
            self.reason.isEnabled() and bool(self.reason.toPlainText().strip())
        )

    def request(self) -> ViewRequest:
        if not self.save_button.isEnabled():
            raise ValueError("Select the evidence, viewpoint decision and reason before saving.")
        field, excerpt = self.fields[self.evidence.currentIndex() - 1]
        value = self.choice.currentData()
        return ViewRequest(
            *self.pair,
            CanonicalReferenceView(value) if value else None,
            field,
            excerpt,
            self.reviewer,
            self.reason.toPlainText().strip(),
            self.orientation.text().strip(),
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
        self.settings = QSettings("VSCS", "ProductionPreparation")
        self.reviewer.setText(str(self.settings.value("reviewer", "")))
        self.reviewer.editingFinished.connect(self._remember_reviewer)
        self.model = QLineEdit(self)
        self.model.setReadOnly(True)
        self.model.setObjectName("configuredPreparationModel")
        self.model.setToolTip("Authoritative model from VSCS Settings; change it there.")
        self.configured: ConfiguredOpenAI | None = None
        self._refresh_model()
        settings.addWidget(QLabel("Reviewer"))
        settings.addWidget(self.reviewer)
        settings.addWidget(QLabel("Configured OpenAI model"))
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
        self.shot_view_button = QPushButton("Generate required shot view…", self)
        self.shot_view_button.setObjectName("generateRequiredShotView")
        self.shot_view_button.setToolTip(
            "One reviewed orientation from the locked MASTER; no batch."
        )
        for button in (
            self.classify_button,
            self.view_button,
            self.visual_button,
            self.shot_view_button,
            self.cap_button,
        ):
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
        self.shot_view_button.clicked.connect(self._generate_shot_view)
        self.table.itemSelectionChanged.connect(self._selection)
        self.refresh()

    def _error(self, exc: Exception) -> None:
        self.current = None
        self.table.setRowCount(0)
        self.detail.clear()
        self.status.setText(f"Assessment unavailable: {exc}. Refresh after resolving the issue.")
        self._selection()

    def _refresh_model(self) -> None:
        try:
            configured = ConfiguredOpenAI.resolve(self.service.bindings.projects.configuration)
        except ValueError:
            configured = None
        if configured != self.configured:
            self.proposals.clear()
        self.configured = configured
        self.model.setText(
            configured.model if configured else "OpenAI disabled — configure in Settings"
        )

    def refresh(self) -> None:
        self._refresh_model()
        try:
            previous = self.current
            current = self.service.assess(self.story_id, self.episode_id)
            if previous is None or previous.snapshot.fingerprint != current.snapshot.fingerprint:
                self.proposals.clear()
            self._render(current)
        except Exception as exc:
            self._error(exc)

    def _render(self, current: PreparationAssessment) -> None:
        selected = self._selected()
        selected_key = (
            (selected.asset_id, selected.shot_id, selected.view, selected.orientation)
            if selected
            else None
        )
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
            row = next(
                (
                    index
                    for index, item in enumerate(items)
                    if (item.asset_id, item.shot_id, item.view, item.orientation) == selected_key
                ),
                0,
            )
            self.table.selectRow(row)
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
        self.shot_view_button.setEnabled(
            bool(
                current
                and item
                and item.classification
                and item.classification.value != "E"
                and item.view is CanonicalReferenceView.PRIMARY_THREE_QUARTER
                and item.orientation in {"front-left", "front-right", "rear-left", "rear-right"}
                and item.action in {WorkAction.PREPARE, WorkAction.REVIEW, WorkAction.CORRECT}
                and any(
                    ref.asset_id == item.asset_id and ref.view is CanonicalReferenceView.MASTER
                    for ref in current.references.coverage
                )
            )
        )
        self.cap_button.setEnabled(
            bool(item and item.action in {WorkAction.PREPARE, WorkAction.CORRECT})
        )
        self.import_button.setEnabled(current is not None)
        enabled = bool(current and current.unresolved_pairs and self.configured)
        self.cache_button.setEnabled(enabled)
        self.semantic_button.setEnabled(enabled)
        if current is None:
            return
        lines = ["Current reference coverage warnings:", *current.references.warnings]
        if not current.references.warnings:
            lines.append("None")
        lines.extend(
            [
                "Original deterministic evidence warnings (before operator review):",
                *current.snapshot.warnings,
            ]
        )
        lines.append("Current unresolved classifications: " + str(len(current.unresolved_pairs)))
        if item:
            lines.extend(
                message
                for key, message in current.visual_review_notices
                if key == (item.asset_id, item.shot_id, item.view, item.orientation)
            )
            if item.classification and item.classification.value == "E":
                lines.append(
                    "Context only for this Shot. Story identity and CAP maintenance are reviewed separately in AI Review & Gap Detection."
                )
            lines.extend(item.reasons)
            lines.extend(item.deferred_minor_findings)
            lines.append("Existing references: " + ", ".join(item.alternative_reference_ids))
            proposal = self.proposals.get((item.asset_id, item.shot_id))
            if proposal:
                lines.append(
                    f"Semantic proposal {proposal.classification.value}: "
                    f"{proposal.proposal.rationale}\n{proposal.proposal.excerpt}"
                )
            elif item.classification is None:
                suggestion = suggest_role(current.snapshot, item.asset_id, item.shot_id)
                if suggestion:
                    lines.append(
                        f"Offline suggestion {suggestion.role.value} — {suggestion.reason}\n{suggestion.source}"
                    )
            lines.extend(
                f"{field}: {value}"
                for field, value in dict(current.snapshot.shot_context).get(item.shot_id, ())
            )
        self.detail.setPlainText("\n".join(lines))

    def _remember_reviewer(self) -> None:
        name = self.reviewer.text().strip()
        if name:
            self.settings.setValue("reviewer", name)

    def _action_error(self, exc: Exception) -> None:
        QMessageBox.warning(self, "Production preparation", str(exc))
        # Retain valid worklist on input errors; recompute if evidence changed.
        self.refresh()

    def _reviewer(self) -> str:
        name = self.reviewer.text().strip()
        if not name:
            raise ValueError("Enter the reviewer's name")
        self._remember_reviewer()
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
            self._action_error(exc)

    def _semantic(self, live: bool) -> None:
        current = self.current
        if current is None:
            return
        try:
            self._refresh_model()
            configured = ConfiguredOpenAI.resolve(self.service.bindings.projects.configuration)
            provider = CacheOnlyProvider(configured.model)
            result = self.service.semantic(current, provider)
            if live and any("request budget reached" in warning for warning in result.warnings):
                if (
                    QMessageBox.question(
                        self,
                        "Paid semantic request",
                        f"Use the configured model {configured.model} for at most one paid request? "
                        "No images are sent.",
                    )
                    != QMessageBox.StandardButton.Yes
                ):
                    return
                live_provider = OpenAICriticalityProvider.from_configuration(configured)
                result = self.service.semantic(current, live_provider, allow_one_request=True)
            self.proposals = {(p.asset_id, p.shot_id): p for p in result.proposals}
            self._selection()
            self.status.setText(
                f"Proposals: {len(result.proposals)} | requests: {result.requests} | "
                f"cache hits: {result.cache_hits}. Review required. " + "; ".join(result.warnings)
            )
        except Exception as exc:
            self._action_error(exc)

    def _classify(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None:
            return
        try:
            reviewer = self._reviewer()
            proposal = self.proposals.get((item.asset_id, item.shot_id))
            dialog = ClassificationDialog(current, item, reviewer, proposal, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self._render(self.service.save_classification(current, dialog.review()))
        except Exception as exc:
            self._action_error(exc)

    def _view(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None:
            return
        try:
            reviewer = self._reviewer()
            dialog = ViewpointDialog(current, item, reviewer, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self._render(self.service.save_view(current, dialog.request()))
        except Exception as exc:
            self._action_error(exc)

    def _visual(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None:
            return
        try:
            reviewer = self._reviewer()
            self._refresh_model()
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
                self.service,
                current,
                item,
                refs[names.index(choice)],
                reviewer,
                self,
                configured=self.configured,
            )
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self._render(self.service.save_visual(current, dialog.review()))
        except Exception as exc:
            self._action_error(exc)

    def _generate_shot_view(self) -> None:
        current, item = self.current, self._selected()
        if current is None or item is None or not self.shot_view_button.isEnabled():
            return
        try:
            reviewer = self._reviewer()
            self.service.assert_current(current)
            master = next(
                ref
                for ref in current.references.coverage
                if ref.asset_id == item.asset_id and ref.view is CanonicalReferenceView.MASTER
            )
            answer = QMessageBox.question(
                self,
                "Authorize ONE local shot-reference generation",
                f"Asset: {item.asset_id} | Shot: {item.shot_id}\n"
                f"Reviewed orientation: {item.orientation}\n"
                f"Locked MASTER: {master.reference_id}\nSHA-256: {master.sha256}\n"
                "Provider: local ComfyUI — Qwen Derived Reference v2.1; seed 0.\n"
                "Confirm that existing approved images do not satisfy this orientation. "
                "This submits one prompt-guided GPU job, not a verified 3D camera transform. "
                "The output is a Candidate only. No automatic retry or MASTER modification.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.shot_view_button.setEnabled(False)
            try:
                ids = self.service.generate_shot_view(
                    current, item, _ShotViewProvider(self), reviewer
                )
            finally:
                self.refresh()
            QMessageBox.information(
                self,
                "Shot Reference Candidate",
                f"Created {len(ids)} Candidate reference(s). Open Canonical Profiles to compare "
                "against the MASTER and reviewed design. Do not approve unverified geometry. "
                "Return here for independent shot-view review after reference approval.",
            )
        except Exception as exc:
            self._action_error(exc)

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
            self._action_error(exc)
