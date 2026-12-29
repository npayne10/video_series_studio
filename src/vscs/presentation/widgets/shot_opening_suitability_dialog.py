"""AP2-OPEN-02: operator-controlled candidate generation within suitability review."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.application.acpp.reference_roles import ReferenceRole
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
)
from vscs.application.production_execution.reference_anchored_opening import (
    ReferenceAnchoredOpeningProvider,
    eligible_references,
    governed_height_range,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    OpeningImageConsent,
    ShotOpeningCandidateService,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningPreparationService,
    ShotOpeningRequest,
)
from vscs.application.production_package import ProductionPackage, ProductionPackageService
from vscs.infrastructure.production_execution.qwen_shot_opening_provider import (
    QwenShotOpeningProvider,
)

from .automation_progress import AutomationProgressRunner
from .governed_reference_suitability_guided_dialog import GovernedReferenceSuitabilityGuidedDialog
from .openai_opening_dialog import OpenAIOpeningDialog
from .spatial_opening_dialog import SpatialOpeningDialog


class ShotOpeningSuitabilityDialog(GovernedReferenceSuitabilityGuidedDialog):
    """Prepare, inspect readiness, and explicitly generate/reuse unapproved candidates."""

    def __init__(
        self,
        authoring: GovernedReferenceSuitabilityAuthoringService,
        package: ProductionPackage,
        packages: ProductionPackageService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(authoring, package, parent)
        self.notice.setText(
            "Review provider suitability explicitly. Opening candidate generation is a separate, "
            "consent-bound still-image action. OpenAI is external and paid. Saving or approving suitability never submits "
            "an image or video job."
        )
        self.preparation = ShotOpeningPreparationService(
            packages, authoring.suitability.store, authoring
        )
        self.candidates = ShotOpeningCandidateService(self.preparation)
        self.progress = AutomationProgressRunner(self)
        panel = self.table.parentWidget()
        layout = panel.layout() if panel is not None else None
        if not isinstance(layout, QVBoxLayout):
            raise RuntimeError("Opening candidate actions require the reference list layout")
        actions = QHBoxLayout()
        self.opening_preflight_button = QPushButton(
            "Verify Opening Readiness (No Generation)", panel
        )
        self.generate_opening_button = QPushButton("Generate / Review Opening Candidate…", panel)
        actions.addWidget(self.opening_preflight_button)
        actions.addWidget(self.generate_opening_button)
        layout.addLayout(actions)
        self.anchored_opening_button = QPushButton(
            "Compose / Review Reference-Anchored Opening (CPU)…", panel
        )
        cpu_actions = QHBoxLayout()
        cpu_actions.addWidget(self.anchored_opening_button)
        self.spatial_button = QPushButton("Compose Orbital Layout (CPU)…", panel)
        cpu_actions.addWidget(self.spatial_button)
        self.spatial_button.clicked.connect(self._compose_spatial)
        layout.addLayout(cpu_actions)
        self.openai_opening_button = QPushButton("OpenAI Opening Frame…", panel)
        self.openai_opening_button.clicked.connect(self._openai_opening)
        external = QHBoxLayout()
        external.addWidget(self.openai_opening_button)
        self.refine_button = QPushButton("Refine OpenAI Opening…", panel)
        self.refine_button.clicked.connect(lambda: self._openai_opening(refine=True))
        external.addWidget(self.refine_button)
        layout.addLayout(external)
        self.anchored_opening_button.clicked.connect(self._compose_anchored_opening)
        self.opening_preflight_button.clicked.connect(self._verify_opening)
        self.generate_opening_button.clicked.connect(self._generate_opening)

    def _provider(self, seed: int = 1) -> QwenShotOpeningProvider:
        endpoint = self.authoring.projects.configuration.settings.environment.comfyui_url
        return QwenShotOpeningProvider(endpoint, seed=seed)

    @staticmethod
    def _request_details(request: ShotOpeningRequest, config: OpeningImageConfiguration) -> str:
        return (
            f"{request.prompt}\n\nRequest: {request.fingerprint}\n"
            f"Model: {config.model}\nWorkflow: {config.workflow_id}\n"
            f"Workflow checksum: {config.workflow_sha256}\n"
            f"Settings: {config.settings_json}\n\n"
            + "\n".join(
                f"{ref.reference_id}: {ref.relative_path} ({ref.sha256})"
                for ref in request.references
            )
        )

    def _verify_opening(self) -> None:
        try:
            request = self.preparation.prepare(self.package.shot_id, self._target())
            provider = self._provider()
            config = self.progress.run(
                "Check opening-frame node/model inventory",
                request.shot_id,
                lambda: provider.preflight(request),
                may_charge=False,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Opening readiness blocked", str(exc))
            return
        details = QMessageBox(self)
        details.setWindowTitle("Opening readiness — inventory passed")
        details.setIcon(QMessageBox.Icon.Information)
        details.setText(
            f"{request.width} x {request.height}; {len(request.references)} governed opening "
            f"references; {config.workflow_id}.\n\nNo image generation occurred. "
            "This verifies the local schema/model inventory, not GPU fit or visual quality."
        )
        details.setInformativeText(
            "Inspect Show Details for the governed opening state, camera viewpoint and "
            "reference order. If physical orientation is ambiguous or conflicts with the "
            "intended composition, correct the governed Shot authority before generation."
        )
        details.setDetailedText(self._request_details(request, config))
        details.setStandardButtons(QMessageBox.StandardButton.Ok)
        details.exec()

    def _generate_opening(self) -> None:
        try:
            request = self.preparation.prepare(self.package.shot_id, self._target())
            seed, accepted = QInputDialog.getInt(
                self,
                "Opening composition seed",
                "Seed (change only for an explicit new variation)",
                1,
                0,
                2147483647,
            )
            if not accepted:
                return
            provider = self._provider(seed)
            config = provider.configuration_for(request)
            cached = self.candidates.current_candidates(request, config)
            if cached:
                labels = [f"Review existing candidate: {item.attempt_id}" for item in cached]
                labels.append("Generate a new candidate (requires consent)")
                selected, accepted = QInputDialog.getItem(
                    self,
                    "Current opening candidates",
                    "Reuse verified candidate or generate:",
                    labels,
                    0,
                    False,
                )
                if not accepted:
                    return
                if selected != labels[-1]:
                    candidate = cached[labels.index(selected)]
                    self._show_candidate(candidate.image_path.as_posix())
                    return
            if any(
                state.included and state.role is ReferenceRole.START_FRAME_REFERENCE
                for state in self._states
            ):
                raise ValueError(
                    "An opening reference is already selected. Remove or unselect it before "
                    "creating another candidate; no approved history is deleted."
                )
            details = QMessageBox(self)
            details.setWindowTitle("Consent — generate one opening candidate")
            details.setText(
                f"Generate one local Qwen still image for {request.shot_id}?\n"
                f"Exact canvas: {request.width} x {request.height}; seed: {seed}; "
                f"{len(request.references)} canonical inputs.\n"
                "This may use the GPU. It is not an approval or a video generation. "
                "The workflow is awaiting live qualification. No automatic retries."
            )
            details.setInformativeText(
                "Review the exact prompt, inputs, workflow and settings in Show Details. "
                "Check physical orientation and camera viewpoint separately. If ambiguous, "
                "cancel and correct the governed Shot authority. Continue only if the "
                "request matches current approved Shot intent."
            )
            details.setDetailedText(self._request_details(request, config))
            details.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
            )
            details.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if details.exec() != QMessageBox.StandardButton.Yes:
                return
            actor, accepted = QInputDialog.getText(
                self, "Named generation consent", "Operator name authorizing this exact request"
            )
            if not accepted or not actor.strip():
                return
            consent = OpeningImageConsent.confirmed(request, config, actor)
            candidate = self.progress.run(
                "Generate single opening still candidate",
                request.shot_id,
                lambda: self.candidates.generate(request, consent, provider),
            )
            self._show_candidate(str(candidate.image_path))
        except Exception as exc:
            QMessageBox.warning(self, "Opening candidate blocked", str(exc))

    def _openai_opening(self, *, refine: bool = False) -> None:
        from vscs.application.caps.openai_master_candidates import ImageSettings
        from vscs.infrastructure.ai.openai_opening_image import OpenAIOpeningProvider

        try:
            if any(
                s.included and s.role is ReferenceRole.START_FRAME_REFERENCE for s in self._states
            ):
                raise ValueError(
                    "Clear Use on the previous start frame first. Its history is retained."
                )
            configuration = self.authoring.projects.configuration
            settings = ImageSettings.resolve(configuration)
            request = self.preparation.prepare(self.package.shot_id, self._target())
            if refine:
                from .opening_refinement_dialog import OpeningRefinementDialog

                if (
                    not 0 <= self._current_row < len(self._states)
                    or self._states[self._current_row].role
                    is not ReferenceRole.START_FRAME_REFERENCE
                ):
                    raise ValueError("Select the guided candidate row with Use cleared.")
                source = Path(self._states[self._current_row].source_path)
                selector = OpeningRefinementDialog(request, source, self)
                if selector.exec() != QDialog.DialogCode.Accepted or selector.edit is None:
                    return
                dialog = OpenAIOpeningDialog(
                    request, (), settings.model, settings.quality, self, edit=selector.edit
                )
            else:
                layout = SpatialOpeningDialog(request, self, target_only=True)
                if layout.exec() != QDialog.DialogCode.Accepted or not layout.target_layers:
                    return
                dialog = OpenAIOpeningDialog(
                    request, layout.target_layers, settings.model, settings.quality, self
                )
            if dialog.exec() != QDialog.DialogCode.Accepted or dialog.config is None:
                return
            config = dialog.config
            consent = dialog.consent
            if consent is None:
                cached = self.candidates.current_candidates(request, config)
                if not cached:
                    QMessageBox.information(
                        self,
                        "OpenAI opening",
                        "No matching saved candidate. Nothing was submitted.",
                    )
                    return
                labels = [item.attempt_id for item in cached]
                chosen, ok = QInputDialog.getItem(
                    self, "Saved OpenAI openings", "Review attempt", labels, 0, False
                )
                if ok:
                    self._show_candidate(str(cached[labels.index(chosen)].image_path))
                return
            if settings != ImageSettings.resolve(configuration):
                raise ValueError("OpenAI settings changed. Review the request again.")
            provider = OpenAIOpeningProvider(config)
            candidate = self.progress.run(
                "One paid OpenAI opening edit",
                request.shot_id,
                lambda: self.candidates.generate(request, consent, provider),
                may_charge=True,
            )
            self._show_candidate(str(candidate.image_path))
        except Exception as exc:
            QMessageBox.warning(self, "OpenAI opening blocked", str(exc))

    def _compose_spatial(self) -> None:
        try:
            if any(
                s.included and s.role is ReferenceRole.START_FRAME_REFERENCE for s in self._states
            ):
                raise ValueError(
                    "Clear Use on the previous opening frame first. Its history will be retained."
                )
            request = self.preparation.prepare(self.package.shot_id, self._target())
            dialog = SpatialOpeningDialog(request, self)
            if dialog.exec() != QDialog.DialogCode.Accepted or dialog.provider is None:
                return
            provider = dialog.provider
            config = provider.configuration_for(request)
            cached = self.candidates.current_candidates(request, config)
            if cached:
                self._show_candidate(str(cached[0].image_path))
                return
            if (
                QMessageBox.question(
                    self,
                    "Consent — orbital opening candidate",
                    f"Save one unapproved CPU composition for {request.shot_id} from the exact reviewed preview? No GPU, external API or video job.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
            consent = OpeningImageConsent.confirmed(request, config, provider.reviewed_by)
            candidate = self.progress.run(
                "Compose orbital opening",
                request.shot_id,
                lambda: self.candidates.generate(request, consent, provider),
                may_charge=False,
            )
            self._show_candidate(str(candidate.image_path))
        except Exception as exc:
            QMessageBox.warning(self, "Orbital composition blocked", str(exc))

    def _compose_anchored_opening(self) -> None:
        try:
            request = self.preparation.prepare(self.package.shot_id, self._target())
            refs = eligible_references(request)
            if len(refs) == 1:
                ref = refs[0]
            else:
                labels = [f"{ref.reference_id} — {ref.relative_path}" for ref in refs]
                selection, accepted = QInputDialog.getItem(
                    self,
                    "Select reviewed viewpoint",
                    "Select exact governed viewpoint:",
                    labels,
                    0,
                    False,
                )
                if not accepted:
                    return
                ref = refs[labels.index(selection)]
            lo, hi = governed_height_range(request)
            height, accepted = QInputDialog.getDouble(
                self,
                "Governed opening subject height",
                "Confirm subject height (% of canvas) against the current Camera Plan",
                (lo + hi) / 2,
                lo,
                hi,
                1,
            )
            if not accepted:
                return
            actor, accepted = QInputDialog.getText(
                self, "Named composition review", "Operator reviewing the source and placement"
            )
            if not accepted or not actor.strip():
                return
            provider = ReferenceAnchoredOpeningProvider(ref.reference_id, height, actor)
            config = provider.configuration_for(request)
            settings = json.loads(config.settings_json)
            # The preview is transient. Nothing is written or submitted until
            # explicit consent. The source rectangle is drawn on a UI copy only.
            source = QPixmap()
            if not source.loadFromData(ref.read_verified(Path(request.project))):
                raise ValueError("Cannot display approved viewpoint")
            x0, y0, x1, y1 = settings["subject_bounds"]
            painter = QPainter(source)
            painter.setPen(QPen(QColor("orange"), 5))
            painter.drawRect(x0, y0, x1 - x0, y1 - y0)
            painter.end()
            preview = QPixmap()
            if not preview.loadFromData(provider.preview(request)):
                raise ValueError("Cannot display composition preview")
            dialog = QDialog(self)
            dialog.setWindowTitle("Review reference-anchored composition — no GPU")
            layout = QVBoxLayout(dialog)
            notice = QLabel(
                "Confirm the approved source matches the exact governed viewpoint, pose, "
                "occlusion, lighting and neutral setting. Verify the orange proposed subject "
                "bounds encompass the complete subject. Review the preview at the "
                "specified height. Cancel if any mismatch or unsuitable background."
            )
            notice.setWordWrap(True)
            layout.addWidget(notice)
            camera = json.loads(request.authority_json)["intent"]["camera"]
            camera_label = QLabel(str(camera.get("composition", "")))
            camera_label.setWordWrap(True)
            layout.addWidget(camera_label)
            images = QHBoxLayout()
            for label, pixmap in (
                ("Approved source / proposed bounds", source),
                (f"CPU preview — {height:g}% subject height", preview),
            ):
                column = QVBoxLayout()
                column.addWidget(QLabel(label))
                image = QLabel()
                image.setPixmap(
                    pixmap.scaled(
                        480,
                        420,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                column.addWidget(image)
                images.addLayout(column)
            layout.addLayout(images)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
            ok.setText("Confirm source and placement")
            buttons.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            cached = self.candidates.current_candidates(request, config)
            if cached:
                self._show_candidate(str(cached[0].image_path))
                return
            if any(
                state.included and state.role is ReferenceRole.START_FRAME_REFERENCE
                for state in self._states
            ):
                raise ValueError(
                    "An opening reference is already selected. Remove or unselect it first; "
                    "previous candidate history is retained."
                )
            details = QMessageBox(self)
            details.setWindowTitle("Consent — save one CPU-composed opening candidate")
            details.setText(
                f"Create one unapproved opening candidate for {request.shot_id} from "
                f"{ref.reference_id}? No image model, GPU or video job will be invoked."
            )
            details.setDetailedText(self._request_details(request, config))
            details.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
            )
            details.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if details.exec() != QMessageBox.StandardButton.Yes:
                return
            consent = OpeningImageConsent.confirmed(request, config, actor)
            candidate = self.progress.run(
                "Compose single reference-anchored opening candidate",
                request.shot_id,
                lambda: self.candidates.generate(request, consent, provider),
                may_charge=False,
            )
            self._show_candidate(str(candidate.image_path))
        except Exception as exc:
            QMessageBox.warning(self, "Reference-anchored opening blocked", str(exc))

    def _show_candidate(self, source_path: str) -> None:
        self._add_custom_reference_path(ReferenceRole.START_FRAME_REFERENCE, source_path)
        QMessageBox.information(
            self,
            "Opening candidate requires visual review",
            "Technical checks passed. Inspect the image against canonical asset identity "
            "and governed frame-zero composition, lighting and physical state. "
            "Enter the visible required asset IDs, review framing/coverage, record notes, "
            "and explicitly approve as provider-ready only if correct. "
            "Automated visual evaluation has not run. No video has been generated.",
        )
