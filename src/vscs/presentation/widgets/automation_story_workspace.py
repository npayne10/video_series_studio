"""Typed Story Workspace extension for governed Phase 19.5 planning proposals."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from vscs.application.automation import (
    ActionPerformanceProposalAutomationService,
    AutomationProposal,
    AutomationProposalService,
    CameraLightingProposalAutomationService,
    CanonicalEntityAssetResolutionAutomationService,
    ContinuityProposalAutomationService,
    EnvironmentProposalAutomationService,
    EpisodeSceneProposalAutomationService,
    ProposalAcceptanceService,
    ProposalAutoCompilationOrchestrator,
    ProposalReviewGapDetectionService,
    SceneShotProposalAutomationService,
    SemanticStoryInterpretationService,
)
from vscs.application.automation.canonical_review_state import reviewed_local_scope
from vscs.application.automation.contracts import AutomationProposalStatus
from vscs.application.story import StoryRecord
from vscs.application.story_analysis import (
    AssetServiceStoryEntityCatalog,
    StoryAnalysisCacheState,
    StorySourceReader,
    StorySourceReadError,
)
from vscs.application.story_analysis.cache import StoryAnalysisCacheError
from vscs.application.story_analysis.stages import (
    AI_ENTITY_RESOLUTION_ARTIFACT,
    ANALYSIS_RESULT_ARTIFACT,
)
from vscs.domain.story_analysis import AnalysisResult, EntityResolutionResult
from vscs.infrastructure.ai import AIProviderError
from vscs.presentation.dialogs.automation_proposal_review_dialog import (
    AutomationProposalReviewDialog,
)

from .automation_progress import AutomationOperationError, AutomationProgressRunner
from .browseable_story_workspace import BrowseableStoryWorkspaceWidget


class AutomationStoryWorkspaceWidget(BrowseableStoryWorkspaceWidget):
    semantic_interpretation_service: SemanticStoryInterpretationService | None = None
    episode_scene_automation_service: EpisodeSceneProposalAutomationService | None = None
    scene_shot_automation_service: SceneShotProposalAutomationService | None = None
    canonical_entity_asset_automation_service: (
        CanonicalEntityAssetResolutionAutomationService | None
    ) = None
    action_performance_automation_service: ActionPerformanceProposalAutomationService | None = None
    environment_automation_service: EnvironmentProposalAutomationService | None = None
    camera_lighting_automation_service: CameraLightingProposalAutomationService | None = None
    continuity_automation_service: ContinuityProposalAutomationService | None = None
    proposal_acceptance_service: ProposalAcceptanceService | None = None
    auto_compilation_orchestrator: ProposalAutoCompilationOrchestrator | None = None
    review_gap_detection_service: ProposalReviewGapDetectionService | None = None

    def _install_story_panel(self) -> None:
        super()._install_story_panel()
        panel = self.story_new_button.parentWidget()
        panel_layout = panel.layout() if panel is not None else None
        toolbar_item = panel_layout.itemAt(1) if isinstance(panel_layout, QVBoxLayout) else None
        toolbar = toolbar_item.layout() if toolbar_item is not None else None
        if not isinstance(toolbar, QHBoxLayout):
            raise RuntimeError("Story Workspace toolbar is unavailable.")
        actions = (
            ("Planning Proposals…", "generatePlanningProposals", self._generate_planning_proposals),
            ("Shot Proposals…", "generateShotProposals", self._generate_shot_proposals),
            ("Resolve Assets…", "resolveCanonicalAssets", self._resolve_assets),
            (
                "Performance Proposals…",
                "generatePerformanceProposals",
                self._generate_performance_proposals,
            ),
            (
                "Environment Proposals…",
                "generateEnvironmentProposals",
                self._generate_environment_proposals,
            ),
            (
                "Camera & Lighting Proposals…",
                "generateCameraLightingProposals",
                self._generate_camera_lighting_proposals,
            ),
            (
                "Continuity Proposals…",
                "generateContinuityProposals",
                self._generate_continuity_proposals,
            ),
            ("Review Proposals…", "reviewAutomationProposals", self._review_proposals),
            ("Review Gaps…", "reviewAutomationGaps", self._review_gaps),
        )
        buttons: list[QPushButton] = []
        for offset, (label, name, callback) in enumerate(actions, start=4):
            button = QPushButton(label, panel)
            button.setObjectName(name)
            button.clicked.connect(callback)
            toolbar.insertWidget(offset, button)
            buttons.append(button)
        (
            self.planning_proposals_button,
            self.shot_proposals_button,
            self.resolve_assets_button,
            self.performance_proposals_button,
            self.environment_proposals_button,
            self.camera_lighting_proposals_button,
            self.continuity_proposals_button,
            self.review_proposals_button,
            self.review_gaps_button,
        ) = buttons

    def _set_story_actions(self, story: StoryRecord | None) -> None:
        super()._set_story_actions(story)
        enabled = story is not None and not story.archived
        for button in (
            self.planning_proposals_button,
            self.shot_proposals_button,
            self.resolve_assets_button,
            self.performance_proposals_button,
            self.environment_proposals_button,
            self.camera_lighting_proposals_button,
            self.continuity_proposals_button,
            self.review_proposals_button,
            self.review_gaps_button,
        ):
            button.setEnabled(enabled)

    def _current_analysis(self, story: StoryRecord) -> tuple[str, str, AnalysisResult] | None:
        if self.analysis_cache is None:
            self._error("Story Analysis Cache is not registered.")
            return None
        try:
            source_text = StorySourceReader().read(story)
            status = self.analysis_cache.status(story, source_text)
            if status.state is StoryAnalysisCacheState.MISSING:
                self._error("Analyse Story before generating automation proposals.")
                return None
            if status.state is StoryAnalysisCacheState.STALE:
                self._error("Story Analysis is out of date. Reanalyse Story first.")
                return None
            report = self.analysis_cache.load(story, source_text, allow_stale=False)
        except (StoryAnalysisCacheError, StorySourceReadError) as exc:
            self._error(str(exc))
            return None
        baseline = report.artifacts.get(ANALYSIS_RESULT_ARTIFACT)
        if not isinstance(baseline, AnalysisResult):
            self._error("Cached Story Analysis does not contain the structured Story model.")
            return None
        return source_text, status.current_revision, baseline

    def _current_entity_resolution(
        self, story: StoryRecord, source_text: str
    ) -> EntityResolutionResult | None:
        if self.analysis_cache is None:
            self._error("Story Analysis Cache is not registered.")
            return None
        try:
            report = self.analysis_cache.load(story, source_text, allow_stale=False)
        except StoryAnalysisCacheError as exc:
            self._error(str(exc))
            return None
        resolution = report.artifacts.get(AI_ENTITY_RESOLUTION_ARTIFACT)
        if not isinstance(resolution, EntityResolutionResult):
            self._error("Cached Story Analysis does not contain semantic entity resolution.")
            return None
        return resolution

    def _run_proposal_operation(
        self,
        title: str,
        story_id: str,
        operation: Callable[[], tuple[AutomationProposal, ...]],
    ) -> tuple[AutomationProposal, ...]:
        """Reuse one non-cancellable operation progress surface for Story automation."""
        runner = getattr(self, "_proposal_progress_runner", None)
        if runner is None:
            runner = AutomationProgressRunner(self)
            self._proposal_progress_runner = runner
        return runner.run(title, story_id, operation)

    def _generate_planning_proposals(self) -> None:
        story = self._selected_story()
        if (
            story is None
            or self.semantic_interpretation_service is None
            or self.episode_scene_automation_service is None
        ):
            self._error("Planning automation services are not registered.")
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, baseline = current
        resolution = self._current_entity_resolution(story, source_text)
        if resolution is None:
            return
        interpretation_service = self.semantic_interpretation_service
        planning_service = self.episode_scene_automation_service

        def generate() -> tuple[AutomationProposal, ...]:
            semantic = interpretation_service.interpret(
                story_id=story.story_id,
                source_text=source_text,
                source_revision=revision,
                baseline=baseline,
                entity_resolution=resolution,
            )
            return planning_service.generate(
                story_id=story.story_id,
                source_text=source_text,
                source_revision=revision,
                baseline=baseline,
                semantic=semantic,
            )

        try:
            proposals = self._run_proposal_operation("Planning Proposals", story.story_id, generate)
        except (AutomationOperationError, AIProviderError, ValueError) as exc:
            self._error(str(exc))
            return
        episodes = sum(item.proposal_type.value == "episode" for item in proposals)
        scenes = sum(item.proposal_type.value == "scene" for item in proposals)
        QMessageBox.information(
            self,
            "Planning Proposals Generated",
            f"Generated {episodes} Episode proposal(s) and {scenes} Scene proposal(s).\n\nNo governed planning authority was created.",
        )

    def _generate_shot_proposals(self) -> None:
        story = self._selected_story()
        if story is None or self.scene_shot_automation_service is None:
            self._error("Scene/Shot automation service is not registered.")
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, baseline = current
        shot_service = self.scene_shot_automation_service
        try:
            proposals = self._run_proposal_operation(
                "Shot Proposals",
                story.story_id,
                lambda: shot_service.generate(
                    story_id=story.story_id,
                    source_text=source_text,
                    source_revision=revision,
                    baseline=baseline,
                ),
            )
        except (AutomationOperationError, AIProviderError, ValueError) as exc:
            self._error(str(exc))
            return
        scenes = len({item.payload.get("scene_id", "") for item in proposals})
        QMessageBox.information(
            self,
            "Shot Proposals Generated",
            f"Generated {len(proposals)} Shot proposal(s) across {scenes} Scene proposal(s).\n\nNo governed Shot Plan was created.",
        )

    def _resolve_assets(self) -> None:
        story = self._selected_story()
        if story is None:
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, _baseline = current
        resolution = self._current_entity_resolution(story, source_text)
        if resolution is None:
            return
        service = self.canonical_entity_asset_automation_service
        if service is None:
            service = CanonicalEntityAssetResolutionAutomationService(
                self.asset_browser.resolver,
                AutomationProposalService(self.stories.projects),
                AssetServiceStoryEntityCatalog(self.asset_browser.assets),
            )
            self.canonical_entity_asset_automation_service = service
        try:
            proposals = service.generate(
                story_id=story.story_id, source_revision=revision, entity_resolution=resolution
            )
        except ValueError as exc:
            self._error(str(exc))
            return
        active = tuple(
            item for item in proposals if item.status is not AutomationProposalStatus.REJECTED
        )
        rejected = len(proposals) - len(active)
        existing = sum(
            item.payload.get("resolution_kind") == "existing_canonical_asset" for item in active
        )
        ready = sum(item.payload.get("canonical_status") == "resolved" for item in active)
        local = sum(reviewed_local_scope(item) for item in active)
        deferred = sum(item.payload.get("canonical_status") == "deferred" for item in active)
        unresolved = len(active) - existing - local - deferred
        QMessageBox.information(
            self,
            "Canonical Entity & Asset Resolution",
            f"Refreshed {len(proposals)} Story entity proposal(s).\n\n"
            f"Existing XPD identity decisions: {existing}\n"
            f"Fully canonical-ready: {ready}\n"
            f"Existing identities requiring authority review: {existing - ready}\n"
            f"Reviewed local scope (no XPD asset required): {local}\n"
            f"New/ambiguous entities requiring review: {unresolved}\n"
            f"Deferred: {deferred}\nRejected proposals preserved: {rejected}\n\n"
            "No canonical authority was created.",
        )

    def _generate_performance_proposals(self) -> None:
        story = self._selected_story()
        if story is None or self.action_performance_automation_service is None:
            self._error("Action/Performance automation service is not registered.")
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, _baseline = current
        service = self.action_performance_automation_service
        try:
            proposals = self._run_proposal_operation(
                "Performance Proposals",
                story.story_id,
                lambda: service.generate(
                    story_id=story.story_id, source_text=source_text, source_revision=revision
                ),
            )
        except (AutomationOperationError, AIProviderError, ValueError) as exc:
            self._error(str(exc))
            return
        dialogue = sum(
            bool(str(item.payload.get("spoken_content", "")).strip()) for item in proposals
        )
        QMessageBox.information(
            self,
            "Action, Dialogue & Performance Proposals Generated",
            f"Generated {len(proposals)} performance proposal(s).\nProposals containing supported spoken content: {dialogue}.\n\nThese are reviewable proposals only. No Phase 19.4.2 Action & Performance Draft was created, marked Ready, compiled, or approved.",
        )

    def _generate_environment_proposals(self) -> None:
        story = self._selected_story()
        if story is None or self.environment_automation_service is None:
            self._error("Environment automation service is not registered.")
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, _baseline = current
        service = self.environment_automation_service
        try:
            proposals = self._run_proposal_operation(
                "Environment Proposals",
                story.story_id,
                lambda: service.generate(
                    story_id=story.story_id, source_text=source_text, source_revision=revision
                ),
            )
        except (AutomationOperationError, AIProviderError, ValueError) as exc:
            self._error(str(exc))
            return
        unknown_physics = sum(
            item.payload.get("gravity_m_s2") is None
            and item.payload.get("pressure_kpa") is None
            and item.payload.get("temperature_c") is None
            for item in proposals
        )
        QMessageBox.information(
            self,
            "Environment Production Proposals Generated",
            f"Generated {len(proposals)} Environment proposal(s).\nProposals preserving unspecified core physical values as unknown: {unknown_physics}.\n\nThese are reviewable proposals only. No governed Environment Plan was created, marked Ready, or approved.",
        )

    def _generate_camera_lighting_proposals(self) -> None:
        story = self._selected_story()
        if story is None or self.camera_lighting_automation_service is None:
            self._error("Camera & Lighting automation service is not registered.")
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, _baseline = current
        service = self.camera_lighting_automation_service
        try:
            proposals = self._run_proposal_operation(
                "Camera & Lighting Proposals",
                story.story_id,
                lambda: service.generate(
                    story_id=story.story_id, source_text=source_text, source_revision=revision
                ),
            )
        except (AutomationOperationError, AIProviderError, ValueError) as exc:
            self._error(str(exc))
            return
        cameras = sum(item.proposal_type.value == "camera" for item in proposals)
        lighting = sum(item.proposal_type.value == "lighting" for item in proposals)
        QMessageBox.information(
            self,
            "Camera & Lighting Production Proposals Generated",
            f"Generated {cameras} Camera proposal(s) and {lighting} Lighting proposal(s).\n\nThese are reviewable proposals only. No governed Camera Plan or Lighting Plan was created, marked Ready, or approved.",
        )

    def _generate_continuity_proposals(self) -> None:
        story = self._selected_story()
        if story is None:
            return
        current = self._current_analysis(story)
        if current is None:
            return
        source_text, revision, _baseline = current
        service = self.continuity_automation_service
        if service is None:
            service = ContinuityProposalAutomationService(
                AutomationProposalService(self.stories.projects)
            )
            self.continuity_automation_service = service
        try:
            proposals = self._run_proposal_operation(
                "Continuity Proposals",
                story.story_id,
                lambda: service.generate(
                    story_id=story.story_id, source_text=source_text, source_revision=revision
                ),
            )
        except (AutomationOperationError, ValueError) as exc:
            self._error(str(exc))
            return
        conflicts = sum(bool(item.payload.get("continuity_conflicts")) for item in proposals)
        inherited = sum(
            item.payload.get("opening_resolution")
            in {"preserve-previous-directive", "inherited-previous-closing-state"}
            for item in proposals
        )
        QMessageBox.information(
            self,
            "Continuity-Aware Proposals Generated",
            f"Generated {len(proposals)} Continuity proposal(s).\nShots inheriting previous state: {inherited}.\nShots requiring human conflict review: {conflicts}.\n\nThese are deterministic reviewable proposals only. No governed Continuity compilation was created, marked Ready, compiled, or approved.",
        )

    def _review_proposals(self) -> None:
        story = self._selected_story()
        if story is None:
            return
        current = self._current_analysis(story)
        if current is None:
            return
        _source_text, revision, _baseline = current
        proposal_service = AutomationProposalService(self.stories.projects)
        proposals = tuple(
            proposal
            for proposal in proposal_service.list_proposals()
            if proposal.provenance.source_story_id == story.story_id.strip().upper()
            and proposal.provenance.source_revision == revision
        )
        if not proposals:
            QMessageBox.information(
                self,
                "No Automation Proposals",
                "No automation proposals exist for the current Story revision.",
            )
            return
        AutomationProposalReviewDialog(
            proposal_service,
            story_id=story.story_id,
            source_revision=revision,
            acceptance=self.proposal_acceptance_service,
            orchestrator=self.auto_compilation_orchestrator,
            parent=self,
        ).exec()

    def _review_gaps(self) -> None:
        story = self._selected_story()
        if story is None:
            return
        current = self._current_analysis(story)
        if current is None:
            return
        _source_text, revision, _baseline = current
        service = self.review_gap_detection_service or ProposalReviewGapDetectionService(
            AutomationProposalService(self.stories.projects)
        )
        report = service.review(story_id=story.story_id, source_revision=revision)
        dialog = QDialog(self)
        dialog.setWindowTitle("AI Review, Gap Detection & Repair Suggestions")
        dialog.resize(1050, 720)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit(dialog)
        text.setReadOnly(True)
        lines = [
            f"Story: {report.story_id}",
            f"Revision: {report.source_revision}",
            f"Proposals reviewed: {report.proposal_count}",
            f"Blockers: {report.blocker_count}",
            f"Warnings: {report.warning_count}",
            "",
            "Review is advisory only. No proposal or governed authority was changed.",
            "",
        ]
        for gap in report.gaps:
            lines.extend(
                [
                    f"[{gap.severity.value.upper()}] {gap.category} — {gap.target_id}",
                    gap.summary,
                    f"Evidence: {gap.evidence}",
                    f"Repair suggestion: {gap.repair_suggestion}",
                    "",
                ]
            )
        if not report.gaps:
            lines.append("No deterministic proposal-chain gaps were detected.")
        text.setPlainText("\n".join(lines))
        layout.addWidget(text)
        close_button = QPushButton("Close", dialog)
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        dialog.exec()
