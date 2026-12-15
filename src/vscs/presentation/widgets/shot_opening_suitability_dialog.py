"""AP2-OPEN-02: operator-controlled candidate generation within suitability review."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vscs.application.acpp.reference_roles import ReferenceRole
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConsent,
    ShotOpeningCandidateService,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningPreparationService,
)
from vscs.application.production_package import ProductionPackage, ProductionPackageService
from vscs.infrastructure.production_execution.qwen_shot_opening_provider import (
    QwenShotOpeningProvider,
)

from .automation_progress import AutomationProgressRunner
from .governed_reference_suitability_guided_dialog import GovernedReferenceSuitabilityGuidedDialog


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
            "consent-bound local still-image action. Saving or approving suitability never submits "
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
        self.opening_preflight_button.clicked.connect(self._verify_opening)
        self.generate_opening_button.clicked.connect(self._generate_opening)

    def _provider(self, seed: int = 1) -> QwenShotOpeningProvider:
        endpoint = self.authoring.projects.configuration.settings.environment.comfyui_url
        return QwenShotOpeningProvider(endpoint, seed=seed)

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
        QMessageBox.information(
            self,
            "Opening readiness — inventory passed",
            f"{request.width} x {request.height}; {len(request.references)} governed opening "
            f"references; {config.workflow_id}.\n\nNo image generation occurred. "
            "This verifies the local schema/model inventory, not GPU fit or visual quality.",
        )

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
                "Continue only if these match current approved Shot intent."
            )
            details.setDetailedText(
                f"{request.prompt}\n\nRequest: {request.fingerprint}\n"
                f"Model: {config.model}\nWorkflow: {config.workflow_id}\n"
                f"Workflow checksum: {config.workflow_sha256}\n"
                f"Settings: {config.settings_json}\n\n"
                + "\n".join(
                    f"{ref.reference_id}: {ref.relative_path} ({ref.sha256})"
                    for ref in request.references
                )
            )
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
