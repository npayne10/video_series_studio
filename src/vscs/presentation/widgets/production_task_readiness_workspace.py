"""Synchronize persisted ProductionTask state into the Phase 19.6.11 UI."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.application.generated_media import (
    GeneratedMediaPersistenceService,
    ProductionTaskCompletionReconciliationService,
)
from vscs.application.production_tasks import (
    ProductionTask,
    ProductionTaskLifecycleService,
    ProductionTaskPriority,
    ProductionTaskState,
)
from vscs.application.production_tasks.current_authority import HISTORICAL_TASK_STATES
from vscs.infrastructure.generated_media import (
    JsonGeneratedMediaRepository,
    JsonGeneratedMediaSelectionRepository,
)
from vscs.infrastructure.production.task_repository import JsonProductionTaskRepository
from vscs.infrastructure.production_execution import (
    AcceptedProviderProductionReconciliationService,
    MiniMaxH3AutomatedExecutionError,
    MiniMaxH3AutomatedExecutionService,
)


def install_production_task_readiness_workspace(workspace_class: type[Any]) -> None:
    """Expose authoritative persisted task state and graph-derived readiness in the UI."""
    if getattr(workspace_class, "_production_task_readiness_workspace_installed", False):
        return

    workspace_type: Any = workspace_class
    original_init = workspace_type.__init__
    original_refresh_tasks = workspace_type._refresh_production_tasks
    original_compile_tasks = workspace_type._compile_production_tasks
    original_task_context = workspace_type._production_task_context
    original_task_blocker = workspace_type._production_task_blocker

    def readiness_init(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        group = self.production_task_table.parentWidget()
        layout = group.layout()
        actions_layout = getattr(self, "production_task_actions_layout", None)
        if not isinstance(layout, QVBoxLayout) or actions_layout is None:
            return

        self.production_task_readiness_status = QLabel("", group)
        self.production_task_readiness_status.setObjectName("production_task_readiness_status")
        self.production_task_readiness_status.setWordWrap(True)
        self.production_task_refresh_readiness_button = QPushButton("Refresh Task Readiness", group)
        self.production_task_refresh_readiness_button.setObjectName(
            "production_task_refresh_readiness_button"
        )
        self.production_task_reconcile_completion_button = QPushButton(
            "Reconcile Task Completion",
            group,
        )
        self.production_task_reconcile_completion_button.setObjectName(
            "production_task_reconcile_completion_button"
        )
        self.production_task_reconcile_completion_button.setToolTip(
            "Complete the selected READY/RUNNING ProductionTask only when its governed "
            "authoritative Generated Media selection, technical validation, human approval "
            "and production-authority fingerprint all pass Phase 20.13 reconciliation."
        )
        self.production_task_reconcile_accepted_provider_button = QPushButton(
            "Reconcile Accepted Provider Production",
            group,
        )
        self.production_task_reconcile_accepted_provider_button.setObjectName(
            "production_task_reconcile_accepted_provider_button"
        )
        self.production_task_reconcile_accepted_provider_button.setToolTip(
            "Backfill exact passed provider functional-acceptance evidence into Generated "
            "Media authority without rerendering or replacing an existing selection."
        )
        self.h3_verify_readiness_button = QPushButton("Verify H3 Readiness (No Generation)", group)
        self.h3_verify_readiness_button.setObjectName("h3_verify_readiness_button")
        self.h3_verify_readiness_button.setToolTip(
            "Read-only H3 preflight: reload persisted authority, verify current references "
            "and provider policy, then query live hardware and dependencies. "
            "Never submit a provider job or approve media."
        )
        self.h3_motion_review_button = QPushButton("Review H3 Motion (No Generation)", group)
        self.h3_motion_review_button.setObjectName("h3_motion_review_button")
        self.h3_motion_review_button.setEnabled(False)
        self.h3_motion_review_button.setToolTip(
            "Inspect exact compiled H3 conditioning, reference order, opening guide and workload. No generation."
        )
        self.h3_qualify_execution_button = QPushButton("Review Controlled H3 Execution…", group)
        self.h3_qualify_execution_button.setObjectName("h3_qualify_execution_button")
        self.h3_qualify_execution_button.setEnabled(False)
        self.h3_corrective_execution_button = QPushButton("Review Corrective H3 Execution…", group)
        self.h3_corrective_execution_button.setObjectName("h3_corrective_execution_button")
        self.h3_corrective_execution_button.setEnabled(False)
        self.h3_temporal_qc_button = QPushButton("Review H3 Temporal Visual QC…", group)
        self.h3_temporal_qc_button.setObjectName("h3_temporal_qc_button")
        self.h3_temporal_qc_button.setEnabled(False)
        self.h3_trajectory_review_button = QPushButton(
            "Review H3 Trajectory (No Generation)", group
        )
        self.h3_trajectory_review_button.setObjectName("h3_trajectory_review_button")
        self.h3_trajectory_review_button.setEnabled(False)
        self.h3_trajectory_review_button.setToolTip(
            "Review chained timeline composition guides after both earlier candidates were rejected. No execution."
        )
        self.h3_multi_anchor_execution_button = QPushButton(
            "Review Multi-Anchor H3 Execution…", group
        )
        self.h3_multi_anchor_execution_button.setObjectName("h3_multi_anchor_execution_button")
        self.h3_multi_anchor_execution_button.setEnabled(False)
        self.h3_multi_anchor_execution_button.setToolTip(
            "Review accepted trajectory, distinct live payload and hardware; separate one-use authorization required."
        )
        self.h3_multi_anchor_qc_button = QPushButton("Review Multi-Anchor Temporal QC…", group)
        self.h3_multi_anchor_qc_button.setObjectName("h3_multi_anchor_qc_button")
        self.h3_multi_anchor_qc_button.setEnabled(False)
        self.h3_multi_anchor_qc_button.setToolTip(
            "Inspect the exact generated multi-anchor candidate; no generation or media approval."
        )
        self.production_task_supersede_button = QPushButton("Supersede Obsolete Task", group)
        self.production_task_supersede_button.setObjectName("production_task_supersede_button")
        self.episode_shots_complete_button = QPushButton("Episode / Video Shots Complete…", group)
        self.episode_shots_complete_button.setObjectName("open_episode_shots_complete_dialog")
        self.episode_shots_complete_button.setToolTip(
            "Open the independent Episode qualification: verify completed tasks and selected "
            "media, review continuity, publish an immutable timeline, then separately "
            "authorize CPU assembly and final QC. No GPU or media approval."
        )
        self.production_task_supersede_button.setToolTip(
            "Select an obsolete ProductionTask row. VSCS will preserve it as durable provenance "
            "and supersede it only when a governed replacement compiled from current READY UPD "
            "authority exists."
        )

        self.production_task_priority_label = QLabel("Scheduling Priority", group)
        self.production_task_priority_combo = QComboBox(group)
        self.production_task_priority_combo.setObjectName("production_task_priority_combo")
        for priority in ProductionTaskPriority:
            self.production_task_priority_combo.addItem(
                priority.name.title(),
                int(priority),
            )
        self.production_task_priority_apply_button = QPushButton(
            "Apply Scheduling Priority",
            group,
        )
        self.production_task_priority_apply_button.setObjectName(
            "production_task_priority_apply_button"
        )
        self.production_task_priority_apply_button.setToolTip(
            "Persist operator scheduling priority for the selected ProductionTask. "
            "Existing schedule revisions remain immutable; create and approve a new "
            "schedule revision after changing priority."
        )
        # Keep the compiler's original control and every existing signal/eligibility
        # binding, but replace the flat toolbar with purpose-specific action pages.
        # The task table and readiness status remain common to all three pages.
        while actions_layout.count():
            actions_layout.takeAt(0)
        action_tabs = QTabWidget(group)
        action_tabs.setObjectName("production_task_action_tabs")
        self.production_task_action_tabs = action_tabs

        def action_page(name: str, title: str, guidance: str) -> QGridLayout:
            page = QWidget(action_tabs)
            page.setObjectName(name)
            grid = QGridLayout(page)
            instructions = QLabel(guidance, page)
            instructions.setWordWrap(True)
            grid.addWidget(instructions, 0, 0, 1, 4)
            grid.setColumnStretch(3, 1)
            action_tabs.addTab(page, title)
            return grid

        def action_row(
            grid: QGridLayout, row: int, label: QLabel | str, *controls: QWidget
        ) -> None:
            heading = QLabel(label) if isinstance(label, str) else label
            heading.setWordWrap(True)
            grid.addWidget(heading, row, 0)
            for column, control in enumerate(controls, start=1):
                grid.addWidget(control, row, column)

        workflow = action_page(
            "production_task_workflow_actions",
            "Task workflow",
            "Compile or refresh tasks, then select a task row below. Completion requires approved and selected media.",
        )
        action_row(
            workflow,
            1,
            "Prepare tasks",
            self.compile_production_tasks_button,
            self.production_task_refresh_readiness_button,
        )
        action_row(
            workflow,
            2,
            self.production_task_priority_label,
            self.production_task_priority_combo,
            self.production_task_priority_apply_button,
        )
        action_row(workflow, 3, "Selected task", self.production_task_reconcile_completion_button)
        action_row(workflow, 4, "Episode / video", self.episode_shots_complete_button)
        workflow.setRowStretch(5, 1)

        h3 = action_page(
            "production_task_h3_actions",
            "H3 qualification",
            "For a current READY video task only. Execution requires separate authorization; "
            "record temporal QC after each candidate. Corrective and multi-anchor attempts require prior evidence.",
        )
        action_row(
            h3,
            1,
            "Read-only preparation",
            self.h3_verify_readiness_button,
            self.h3_motion_review_button,
        )
        action_row(
            h3,
            2,
            "Initial execution",
            self.h3_qualify_execution_button,
            self.h3_temporal_qc_button,
        )
        corrective_guidance = QLabel("After corrective execution, use the same temporal QC above.")
        corrective_guidance.setWordWrap(True)
        action_row(
            h3,
            3,
            "Corrective execution",
            self.h3_corrective_execution_button,
            corrective_guidance,
        )
        action_row(h3, 4, "Multi-anchor preparation", self.h3_trajectory_review_button)
        action_row(
            h3,
            5,
            "Multi-anchor qualification",
            self.h3_multi_anchor_execution_button,
            self.h3_multi_anchor_qc_button,
        )
        h3.setRowStretch(6, 1)

        recovery = action_page(
            "production_task_recovery_actions",
            "Recovery and exceptions",
            "Use these only for the identified obsolete-authority or legacy provider-evidence gap. "
            "Normal media completion stays in Task workflow.",
        )
        action_row(recovery, 1, "Obsolete authority", self.production_task_supersede_button)
        action_row(
            recovery,
            2,
            "Legacy provider evidence",
            self.production_task_reconcile_accepted_provider_button,
        )
        recovery.setRowStretch(3, 1)

        action_tabs.setCurrentIndex(0)
        actions_layout.addWidget(action_tabs)
        table_index = layout.indexOf(self.production_task_table)
        layout.insertWidget(table_index, self.production_task_readiness_status)
        self.production_task_refresh_readiness_button.clicked.connect(
            self._production_task_refresh_readiness
        )
        self.production_task_reconcile_completion_button.clicked.connect(
            self._production_task_reconcile_completion
        )
        self.production_task_reconcile_accepted_provider_button.clicked.connect(
            self._production_task_reconcile_accepted_provider
        )
        self.h3_verify_readiness_button.clicked.connect(self._verify_h3_operator_readiness)
        self.h3_motion_review_button.clicked.connect(
            lambda: self._verify_h3_operator_readiness(inspect_motion=True)
        )
        self.h3_qualify_execution_button.clicked.connect(self._open_h3_controlled_qualification)
        self.h3_corrective_execution_button.clicked.connect(
            lambda: self._open_h3_controlled_qualification(corrective=True)
        )
        self.h3_trajectory_review_button.clicked.connect(
            lambda: self._open_h3_controlled_qualification(trajectory=True)
        )
        self.h3_multi_anchor_execution_button.clicked.connect(
            lambda: self._open_h3_controlled_qualification(multi_anchor=True)
        )
        self.h3_multi_anchor_qc_button.clicked.connect(
            lambda: self._open_h3_controlled_qualification(multi_anchor=True, temporal_qc=True)
        )
        self.h3_temporal_qc_button.clicked.connect(
            lambda: self._open_h3_controlled_qualification(corrective=True, temporal_qc=True)
        )
        self.production_task_supersede_button.clicked.connect(
            self._production_task_supersede_obsolete
        )
        self.episode_shots_complete_button.clicked.connect(self._open_episode_shots_complete_dialog)
        self.production_task_priority_apply_button.clicked.connect(
            self._production_task_apply_priority
        )
        self.production_task_table.itemSelectionChanged.connect(
            self._refresh_production_task_completion_eligibility
        )
        self.production_task_table.itemSelectionChanged.connect(
            self._refresh_accepted_provider_reconciliation_eligibility
        )
        self.production_task_table.itemSelectionChanged.connect(
            self._refresh_production_task_supersession_eligibility
        )
        self.production_task_table.itemSelectionChanged.connect(
            self._refresh_h3_operator_readiness_eligibility
        )
        self.production_task_table.itemSelectionChanged.connect(
            self._refresh_production_task_priority_control
        )
        self._refresh_production_tasks()

    def _open_episode_shots_complete_dialog(self: Any) -> None:
        from vscs.infrastructure.episode_output_qualification import (
            EpisodeOutputQualificationService,
        )
        from vscs.presentation.widgets.episode_output_qualification_dialog import (
            EpisodeOutputQualificationDialog,
        )

        project_directory = self.projects.project_directory
        if project_directory is None:
            QMessageBox.information(
                self, "Episode / Video Shots Complete", "Open a VSCS project first."
            )
            return
        episode_id = self.production_task_episode_id.text().strip()
        if not episode_id:
            QMessageBox.information(
                self, "Episode / Video Shots Complete", "Select a governed Shot first."
            )
            return
        reviews = self.packages.planning.reviews
        shots = reviews.shots
        scenes = shots.scenes
        service = EpisodeOutputQualificationService(
            project_directory,
            (scenes.episodes, scenes, shots, reviews),
            self.packages.current_package,
        )
        dialog = EpisodeOutputQualificationDialog(service, episode_id, self)
        dialog.exec()

    def _production_task_previous_shot_id(self: Any) -> str:
        shot_id = self._production_task_shot_id()
        if not shot_id:
            return ""
        package = self.packages.current_package(shot_id)
        if package is None:
            return ""
        continuity = getattr(package, "continuity", None)
        if not isinstance(continuity, dict):
            return ""

        # ContinuityCompilerService persists canonical continuity as
        # {"governed": {...}, "production": {...}}. ProductionTask dependency
        # authority must consume that compiled shape rather than the draft shape.
        for section_name in ("production", "governed"):
            section = continuity.get(section_name)
            if not isinstance(section, dict):
                continue
            previous = str(section.get("previous_shot_id") or "").strip().upper()
            if previous:
                return previous

        # Backward-compatible fallback for legacy flat continuity payloads.
        return str(continuity.get("previous_shot_id") or "").strip().upper()

    def _production_task_dependencies(self: Any) -> tuple[tuple[str, ...], str]:
        previous_shot_id = self._production_task_previous_shot_id()
        if not previous_shot_id:
            return (), ""
        production_id = self.production_task_production_id.text().strip()
        if not production_id:
            return (), "Production ID is required before resolving previous-Shot dependency."
        if not hasattr(self, "production_scheduling"):
            return (), "Production scheduling service is unavailable for dependency resolution."
        try:
            dependencies = self.production_scheduling.resolve_previous_shot_dependency(
                production_id,
                previous_shot_id,
            )
        except (ValueError, RuntimeError) as exc:
            return (), str(exc)
        return dependencies, ""

    def readiness_task_context(self: Any) -> Any:
        context = original_task_context(self)
        dependencies, blocker = self._production_task_dependencies()
        if blocker:
            raise ValueError(blocker)
        return replace(context, dependencies=dependencies)

    def readiness_task_blocker(self: Any) -> str:
        blocker = str(original_task_blocker(self) or "")
        if blocker:
            return blocker
        _dependencies, dependency_blocker = self._production_task_dependencies()
        return str(dependency_blocker or "")

    def _persisted_tasks_for_selected_shot(
        self: Any,
        production_id: str | None = None,
    ) -> tuple[ProductionTask, ...]:
        if not hasattr(self, "production_scheduling"):
            return ()
        editor = getattr(self, "production_task_production_id", None)
        normalized_production_id = (
            production_id.strip()
            if production_id is not None
            else str(editor.text() if editor is not None else "").strip()
        )
        shot_id = self._production_task_shot_id()
        if not normalized_production_id or not shot_id or not self.projects.is_project_open:
            return ()
        tasks = cast(
            tuple[ProductionTask, ...],
            self.production_scheduling.tasks(normalized_production_id),
        )
        filtered: tuple[ProductionTask, ...] = tuple(
            task for task in tasks if task.shot_id == shot_id
        )
        return filtered

    def _refresh_persisted_production_tasks(
        self: Any,
        production_id: str | None = None,
    ) -> tuple[ProductionTask, ...]:
        persisted = cast(
            tuple[ProductionTask, ...],
            self._persisted_tasks_for_selected_shot(production_id),
        )
        shot_id = self._production_task_shot_id()
        if shot_id:
            if persisted:
                authoritative_production_id = persisted[0].production_id
                self.production_task_production_id.setText(authoritative_production_id)
            self._compiled_production_tasks[shot_id] = persisted
            self._render_production_tasks(persisted)
        return persisted

    def _selected_persisted_production_task(self: Any) -> ProductionTask | None:
        row = self.production_task_table.currentRow()
        if row < 0:
            return None
        item = self.production_task_table.item(row, 0)
        if item is None:
            return None
        task_id = item.text().strip()
        return next(
            (task for task in self._persisted_tasks_for_selected_shot() if task.task_id == task_id),
            None,
        )

    def _production_task_completion_service(
        self: Any,
    ) -> ProductionTaskCompletionReconciliationService:
        project_directory = self.projects.project_directory
        if project_directory is None:
            raise RuntimeError("Open a VSCS project before reconciling ProductionTask completion.")
        task_repository = JsonProductionTaskRepository(
            project_directory / "production" / "scheduling" / "tasks"
        )
        media = GeneratedMediaPersistenceService(
            JsonGeneratedMediaRepository(project_directory / ".vscs" / "generated_media")
        )
        selections = JsonGeneratedMediaSelectionRepository(
            project_directory / ".vscs" / "generated_media_selections"
        )
        return ProductionTaskCompletionReconciliationService(
            ProductionTaskLifecycleService(task_repository),
            media,
            selections,
        )

    def _accepted_provider_reconciliation_service(
        self: Any,
    ) -> AcceptedProviderProductionReconciliationService:
        project_directory = self.projects.project_directory
        if project_directory is None:
            raise RuntimeError(
                "Open a VSCS project before reconciling accepted provider production."
            )
        task_repository = JsonProductionTaskRepository(
            project_directory / "production" / "scheduling" / "tasks"
        )
        media = GeneratedMediaPersistenceService(
            JsonGeneratedMediaRepository(project_directory / ".vscs" / "generated_media")
        )
        selections = JsonGeneratedMediaSelectionRepository(
            project_directory / ".vscs" / "generated_media_selections"
        )
        return AcceptedProviderProductionReconciliationService(
            project_directory,
            task_repository,
            media,
            selections,
        )

    def _accepted_provider_reconciliation_context(
        self: Any,
    ) -> tuple[ProductionTask | None, str]:
        selected = self._selected_persisted_production_task()
        if selected is None:
            return None, "Select a persisted READY/RUNNING ProductionTask first."
        if selected.state not in {ProductionTaskState.READY, ProductionTaskState.RUNNING}:
            return (
                selected,
                "Accepted-provider reconciliation requires READY or RUNNING state; "
                f"selected task is {selected.state.value}.",
            )
        try:
            completion = self._production_task_completion_service().assess(selected.task_id)
        except (RuntimeError, ValueError) as exc:
            return selected, str(exc)
        blocking_codes = {finding.code for finding in completion.findings}
        if blocking_codes != {"missing-authoritative-selection"}:
            if not blocking_codes:
                return (
                    selected,
                    "Normal ProductionTask completion evidence is already sufficient; "
                    "use Reconcile Task Completion.",
                )
            return (
                selected,
                "Accepted-provider reconciliation is available only for the legacy missing "
                "Generated Media selection gap. Current completion finding(s): "
                + ", ".join(sorted(blocking_codes)),
            )
        try:
            assessment = self._accepted_provider_reconciliation_service().assess(selected.task_id)
        except (RuntimeError, ValueError) as exc:
            return selected, str(exc)
        if assessment.already_reconciled:
            return (
                selected,
                "Accepted provider production is already reconciled; use "
                "Reconcile Task Completion.",
            )
        if not assessment.eligible:
            detail = "; ".join(
                f"{finding.code}: {finding.message}" for finding in assessment.findings
            )
            return selected, detail or "Accepted provider production is not eligible."
        return selected, ""

    def _refresh_accepted_provider_reconciliation_eligibility(self: Any, *_args: Any) -> None:
        button = getattr(
            self,
            "production_task_reconcile_accepted_provider_button",
            None,
        )
        if button is None:
            return
        _selected, blocker = self._accepted_provider_reconciliation_context()
        button.setEnabled(not blocker)
        button.setToolTip(
            blocker
            or (
                "Exact passed provider functional-acceptance evidence exists for this "
                "current ProductionTask. Reconcile it into managed Generated Media, "
                "human approval, authoritative selection and provider-adoption audit "
                "without rerendering."
            )
        )

    def _production_task_reconcile_accepted_provider(self: Any) -> None:
        selected, blocker = self._accepted_provider_reconciliation_context()
        if selected is None or blocker:
            self.production_task_readiness_status.setText(blocker)
            QMessageBox.information(
                self,
                "Accepted Provider Production Reconciliation",
                blocker,
            )
            return
        answer = QMessageBox.question(
            self,
            "Reconcile Accepted Provider Production",
            "Reconcile already-passed provider production for\n\n"
            f"{selected.task_id}\n\n"
            "into managed Generated Media authority?\n\n"
            "VSCS will not rerender the Shot and will not replace an existing "
            "authoritative media selection.",
        )
        if answer is not QMessageBox.StandardButton.Yes:
            return
        try:
            result = self._accepted_provider_reconciliation_service().reconcile(selected.task_id)
        except (RuntimeError, ValueError) as exc:
            self.production_task_readiness_status.setText(str(exc))
            QMessageBox.warning(
                self,
                "Accepted Provider Production Reconciliation",
                str(exc),
            )
            return

        self.production_task_readiness_status.setText(
            "Accepted provider production reconciled: "
            f"Generated Media {result.media.media_id}; "
            f"selection {result.selection.selection_id}; "
            f"provider adoption {result.adoption.state}. "
            "Use Reconcile Task Completion to advance the ProductionTask through "
            "the normal completion lifecycle."
        )
        QMessageBox.information(
            self,
            "Accepted Provider Production Reconciliation",
            "Accepted provider production was reconciled without rerendering.\n\n"
            f"Generated Media: {result.media.media_id}\n"
            f"Selection: {result.selection.selection_id}\n"
            f"Provider adoption: {result.adoption.state}\n\n"
            "Now use Reconcile Task Completion.",
        )
        self._refresh_persisted_production_tasks(result.task.production_id)
        self._refresh_production_task_completion_eligibility()
        self._refresh_accepted_provider_reconciliation_eligibility()
        self._refresh_production_task_priority_control()
        self._refresh_production_task_supersession_eligibility()

    def _refresh_production_task_completion_eligibility(self: Any, *_args: Any) -> None:
        button = getattr(self, "production_task_reconcile_completion_button", None)
        if button is None:
            return
        selected = self._selected_persisted_production_task()
        if selected is None:
            button.setEnabled(False)
            button.setToolTip(
                "Select a persisted READY or RUNNING ProductionTask before reconciling completion."
            )
            return
        eligible = selected.state in {
            ProductionTaskState.READY,
            ProductionTaskState.RUNNING,
            ProductionTaskState.COMPLETED,
        }
        button.setEnabled(eligible)
        if selected.state is ProductionTaskState.COMPLETED:
            button.setToolTip(
                "The selected ProductionTask is already COMPLETED; reconciliation is idempotent."
            )
        elif eligible:
            button.setToolTip(
                "Use governed Generated Media selection and approval evidence to reconcile "
                "the selected ProductionTask to COMPLETED."
            )
        else:
            button.setToolTip(
                "Completion reconciliation requires READY or RUNNING state; "
                f"selected task is {selected.state.value}."
            )

    def _production_task_reconcile_completion(self: Any) -> None:
        selected = self._selected_persisted_production_task()
        if selected is None:
            self.production_task_readiness_status.setText(
                "Select a persisted ProductionTask before reconciling completion."
            )
            return
        try:
            from vscs.infrastructure.production_execution.h3_media_authority_recovery import (
                recover_selected_h3_authority,
            )

            completion = self._production_task_completion_service()
            project = self.projects.project_directory
            recovered = recover_selected_h3_authority(project, completion, selected.task_id)
            result = completion.reconcile(selected.task_id)
        except (RuntimeError, ValueError) as exc:
            self.production_task_readiness_status.setText(str(exc))
            QMessageBox.warning(self, "ProductionTask Completion", str(exc))
            return

        if result.completed:
            transition_count = len(result.transitions)
            suffix = (
                "already completed"
                if result.already_completed
                else f"completed with {transition_count} governed lifecycle transition(s)"
            )
            self.production_task_readiness_status.setText(
                (
                    "AP2-MEDIA-01 original H3 authority binding recovered and verified. "
                    if recovered
                    else ""
                )
                + f"ProductionTask {result.task.task_id} {suffix}. "
                "Refresh Task Readiness to release eligible dependent tasks."
            )
        else:
            findings = (
                "; ".join(
                    f"{finding.code}: {finding.message}" for finding in result.assessment.findings
                )
                or "Completion evidence is incomplete."
            )
            self.production_task_readiness_status.setText(
                f"ProductionTask completion not reconciled: {findings}"
            )
            QMessageBox.information(
                self,
                "ProductionTask Completion",
                "Completion was not changed because governed evidence is incomplete.\n\n"
                + findings,
            )

        self._refresh_persisted_production_tasks(result.task.production_id)
        self._refresh_production_task_completion_eligibility()
        self._refresh_accepted_provider_reconciliation_eligibility()
        self._refresh_production_task_priority_control()
        self._refresh_production_task_supersession_eligibility()
        self._refresh_h3_operator_readiness_eligibility()
        self._refresh_production_scheduling()

    def _refresh_production_task_priority_control(self: Any, *_args: Any) -> None:
        if not hasattr(self, "production_task_priority_combo"):
            return
        selected = self._selected_persisted_production_task()
        if selected is None:
            self.production_task_priority_combo.setEnabled(False)
            self.production_task_priority_apply_button.setEnabled(False)
            self.production_task_priority_combo.setToolTip(
                "Select a persisted ProductionTask row to inspect scheduling priority."
            )
            return

        index = self.production_task_priority_combo.findData(int(selected.priority))
        if index >= 0:
            self.production_task_priority_combo.setCurrentIndex(index)

        editable = selected.state in {
            ProductionTaskState.PLANNED,
            ProductionTaskState.READY,
            ProductionTaskState.BLOCKED,
            ProductionTaskState.FAILED,
        }
        self.production_task_priority_combo.setEnabled(editable)
        self.production_task_priority_apply_button.setEnabled(editable)
        if editable:
            self.production_task_priority_combo.setToolTip(
                "Priority controls deterministic scheduling order. Higher-priority READY "
                "tasks are considered before older lower-priority tasks."
            )
        else:
            self.production_task_priority_combo.setToolTip(
                f"Priority cannot be changed while the task is {selected.state.value}."
            )

    def _production_task_apply_priority(self: Any) -> None:
        selected = self._selected_persisted_production_task()
        if selected is None:
            self.production_task_readiness_status.setText(
                "Select a persisted ProductionTask row before changing scheduling priority."
            )
            return

        raw_priority = self.production_task_priority_combo.currentData()
        try:
            priority = ProductionTaskPriority(int(raw_priority))
        except (TypeError, ValueError):
            self.production_task_readiness_status.setText(
                "Select a valid ProductionTask scheduling priority."
            )
            return

        previous = selected.priority
        try:
            updated = self.production_scheduling.update_task_priority(
                selected.task_id,
                priority,
            )
        except (ValueError, RuntimeError) as exc:
            self.production_task_readiness_status.setText(str(exc))
            QMessageBox.warning(self, "ProductionTask Scheduling Priority", str(exc))
            return

        self._refresh_persisted_production_tasks(updated.production_id)
        if previous is updated.priority:
            message = f"Scheduling priority for {updated.task_id} remains {updated.priority.name}."
        else:
            message = (
                f"Scheduling priority updated for {updated.task_id}: "
                f"{previous.name} -> {updated.priority.name}. "
                "Existing schedule revisions remain unchanged. Refresh Task Readiness, "
                "then create and approve a new schedule revision before compiling a queue."
            )
        self.production_task_readiness_status.setText(message)
        self._refresh_production_task_priority_control()
        self._refresh_production_task_supersession_eligibility()
        self._refresh_h3_operator_readiness_eligibility()
        self._refresh_production_scheduling()

    def _current_replacement_production_task(self: Any) -> ProductionTask | None:
        shot_id = self._production_task_shot_id()
        if not shot_id:
            return None
        try:
            current = self.production_task_compiler.compile_shot(
                shot_id,
                self._production_task_context(),
            )
        except (ValueError, RuntimeError):
            return None
        if not current:
            return None
        current_task = current[0]
        return next(
            (
                task
                for task in self._persisted_tasks_for_selected_shot()
                if task.task_id == current_task.task_id
                and task.authority.fingerprint == current_task.authority.fingerprint
            ),
            None,
        )

    def _production_task_supersession_context(
        self: Any,
    ) -> tuple[ProductionTask | None, ProductionTask | None, str]:
        selected = self._selected_persisted_production_task()
        if selected is None:
            return None, None, "Select an obsolete ProductionTask row to supersede."
        if selected.state is ProductionTaskState.SUPERSEDED:
            return selected, None, "Selected ProductionTask is already Superseded."
        if selected.state in {ProductionTaskState.CANCELLED, ProductionTaskState.COMPLETED}:
            return (
                selected,
                None,
                f"Selected ProductionTask is terminal ({selected.state.value}) and cannot be superseded.",
            )
        replacement = self._current_replacement_production_task()
        if replacement is None:
            return (
                selected,
                None,
                "Compile and persist the replacement ProductionTask from the current READY UPD first.",
            )
        if selected.task_id == replacement.task_id:
            return selected, replacement, "Selected ProductionTask is the current UPD authority."
        if (
            selected.authority.fingerprint == replacement.authority.fingerprint
            and selected.dependencies == replacement.dependencies
        ):
            return (
                selected,
                replacement,
                "Selected ProductionTask is not obsolete against current governed "
                "UPD/dependency authority.",
            )
        return selected, replacement, ""

    def _refresh_production_task_supersession_eligibility(self: Any, *_args: Any) -> None:
        if not hasattr(self, "production_task_supersede_button"):
            return
        _selected, _replacement, blocker = self._production_task_supersession_context()
        self.production_task_supersede_button.setEnabled(not blocker)
        if blocker:
            self.production_task_supersede_button.setToolTip(blocker)
        else:
            self.production_task_supersede_button.setToolTip(
                "Mark the selected obsolete task Superseded while preserving it as durable provenance."
            )

    def _production_task_supersede_obsolete(self: Any) -> None:
        selected, replacement, blocker = self._production_task_supersession_context()
        if blocker or selected is None or replacement is None:
            self.production_task_readiness_status.setText(blocker)
            QMessageBox.information(self, "ProductionTask Supersession", blocker)
            return
        answer = QMessageBox.question(
            self,
            "Supersede Obsolete ProductionTask",
            "Supersede obsolete task\n\n"
            f"{selected.task_id}\n\n"
            "with current governed replacement\n\n"
            f"{replacement.task_id}?\n\n"
            "The obsolete task will be preserved as durable provenance and will no longer be "
            "eligible for scheduling.",
        )
        if answer is not QMessageBox.StandardButton.Yes:
            return
        reason = (
            "Replaced by current READY UPD authority via Production Tasks UI; "
            f"replacement={replacement.task_id}"
        )
        try:
            updated = self.production_scheduling.supersede_task(
                selected.task_id,
                replacement_task_id=replacement.task_id,
                reason=reason,
            )
        except (ValueError, RuntimeError) as exc:
            self.production_task_readiness_status.setText(str(exc))
            QMessageBox.warning(self, "ProductionTask Supersession", str(exc))
            return
        self._refresh_persisted_production_tasks(updated.production_id)
        self.production_task_readiness_status.setText(
            f"Superseded {updated.task_id}. Current replacement: {replacement.task_id}. "
            "Refresh Task Readiness before creating a new schedule revision."
        )
        self._refresh_production_task_supersession_eligibility()
        self._refresh_h3_operator_readiness_eligibility()
        self._refresh_production_scheduling()

    def _refresh_h3_operator_readiness_eligibility(self: Any) -> None:
        button = getattr(self, "h3_verify_readiness_button", None)
        if button is None:
            return
        task = self._selected_persisted_production_task()
        blocker = self.production_scheduling.task_authority_blocker(task) if task else ""
        button.setToolTip(
            blocker
            or "H3 preflight: verify current persisted authority and live inventory; no generation."
        )
        button.setEnabled(
            bool(
                task is not None
                and task.state is ProductionTaskState.READY
                and not blocker
                and task.shot_id
                and task.task_type.value == "video_generation"
                and self.projects.project_directory is not None
            )
        )

        motion = getattr(self, "h3_motion_review_button", None)
        if motion is not None:
            motion.setEnabled(button.isEnabled())
        qualify = getattr(self, "h3_qualify_execution_button", None)
        if qualify is not None:
            qualify.setEnabled(button.isEnabled())
            qualify.setToolTip(
                blocker
                or "Review exact one-span H3 authority; separate one-use confirmation is required before any GPU submission."
            )

        for name in (
            "h3_corrective_execution_button",
            "h3_temporal_qc_button",
            "h3_trajectory_review_button",
            "h3_multi_anchor_execution_button",
            "h3_multi_anchor_qc_button",
        ):
            control = getattr(self, name, None)
            if control is not None:
                control.setEnabled(button.isEnabled())

    def _open_h3_controlled_qualification(
        self: Any,
        *,
        corrective: bool = False,
        temporal_qc: bool = False,
        trajectory: bool = False,
        multi_anchor: bool = False,
    ) -> None:
        from vscs.infrastructure.production_execution.h3_controlled_qualification import (
            H3ControlledQualificationService,
        )
        from vscs.infrastructure.production_execution.h3_corrective_qualification import (
            H3CorrectiveQualificationService,
        )
        from vscs.infrastructure.production_execution.h3_multi_anchor_qualification import (
            H3MultiAnchorQualificationService,
        )
        from vscs.infrastructure.production_execution.h3_trajectory_review import (
            H3TrajectoryReviewService,
        )
        from vscs.infrastructure.production_execution.ltx25_keyframe_backend import (
            LocalComfyUIProductionExecutionBackend,
        )
        from vscs.presentation.widgets.h3_controlled_qualification_dialog import (
            H3ControlledQualificationDialog,
        )
        from vscs.presentation.widgets.h3_temporal_qc_dialog import H3TemporalQCDialog
        from vscs.presentation.widgets.h3_trajectory_review_dialog import H3TrajectoryReviewDialog

        task = self._selected_persisted_production_task()
        if task is None or self.production_scheduling.task_authority_blocker(task):
            self.production_task_readiness_status.setText("Select a current READY video task.")
            return
        endpoint = os.environ.get("VSCS_H3_COMFYUI_ENDPOINT", "").strip()
        input_directory = os.environ.get("VSCS_H3_COMFYUI_INPUT_DIR", "").strip()
        output_directory = os.environ.get("VSCS_H3_COMFYUI_OUTPUT_DIR", "").strip()
        if not all((endpoint, input_directory, output_directory)):
            self.production_task_readiness_status.setText(
                "H3 qualification BLOCKED: configure the existing H3 endpoint, input and output directories."
            )
            return
        try:
            service = MiniMaxH3AutomatedExecutionService.from_project_services(
                self.projects,
                self.packages.planning,
                endpoint=endpoint,
                comfyui_input_directory=Path(input_directory),
                comfyui_output_directory=Path(output_directory),
            )
            backend = LocalComfyUIProductionExecutionBackend(
                service.project_directory,
                endpoint=service.endpoint,
                comfyui_output_directory=service.comfyui_output_directory,
                managed_media_directory=self.projects.configuration.settings.workspace.media_output_directory,
            )
            if trajectory:
                trajectory_service = H3TrajectoryReviewService(service, backend)
                trajectory_proposal = trajectory_service.prepare(task.task_id)
                trajectory_dialog = H3TrajectoryReviewDialog(
                    trajectory_service, trajectory_proposal, self
                )
                trajectory_dialog.exec()
                self.production_task_readiness_status.setText(trajectory_dialog.result_message)
                return
            qualification = (
                H3MultiAnchorQualificationService(service, backend, task.task_id)
                if multi_anchor
                else H3CorrectiveQualificationService(service, backend)
                if corrective or temporal_qc
                else H3ControlledQualificationService(service, backend)
            )
            if temporal_qc:
                assert isinstance(qualification, H3CorrectiveQualificationService)
                qc = H3TemporalQCDialog(qualification, task.task_id, self)
                qc.exec()
                self.production_task_readiness_status.setText(qc.result_message)
                return
            prepared = qualification.prepare(task.task_id)
        except (OSError, ValueError, RuntimeError) as exc:
            self.production_task_readiness_status.setText(
                f"H3 qualification review BLOCKED: {exc}. No provider job submitted."
            )
            return
        dialog = H3ControlledQualificationDialog(qualification, prepared, self)
        dialog.exec()
        self.production_task_readiness_status.setText(dialog.result_message)

    def _verify_h3_operator_readiness(self: Any, *, inspect_motion: bool = False) -> None:
        """Operator-only read-only preflight. No execute() or provider submission."""
        task = self._selected_persisted_production_task()
        if task is None or task.task_type.value != "video_generation":
            self.production_task_readiness_status.setText(
                "Select a persisted VIDEO_GENERATION task to verify H3 readiness."
            )
            return
        endpoint = os.environ.get("VSCS_H3_COMFYUI_ENDPOINT", "").strip()
        input_directory = os.environ.get("VSCS_H3_COMFYUI_INPUT_DIR", "").strip()
        output_directory = os.environ.get("VSCS_H3_COMFYUI_OUTPUT_DIR", "").strip()
        if not all((endpoint, input_directory, output_directory)):
            self.production_task_readiness_status.setText(
                "H3 preflight BLOCKED: configure VSCS_H3_COMFYUI_ENDPOINT, "
                "VSCS_H3_COMFYUI_INPUT_DIR and VSCS_H3_COMFYUI_OUTPUT_DIR. "
                "No provider request was sent."
            )
            return
        try:
            planning = self.packages.planning
            service = MiniMaxH3AutomatedExecutionService.from_project_services(
                self.projects,
                planning,
                endpoint=endpoint,
                comfyui_input_directory=Path(input_directory),
                comfyui_output_directory=Path(output_directory),
            )
            preflight = service.preflight(task.task_id)
        except (MiniMaxH3AutomatedExecutionError, OSError, ValueError, RuntimeError) as exc:
            self.production_task_readiness_status.setText(
                f"H3 preflight BLOCKED: {exc}. No provider request was sent."
            )
            return
        if inspect_motion:
            if not preflight.motion_review:
                self.production_task_readiness_status.setText(
                    "AP2-MOTION-01 applies only to a full-shot single-span governed push-in. "
                    "No provider job submitted."
                )
                return
            dialog = QDialog(self)
            dialog.setWindowTitle("AP2-MOTION-01 — Governed H3 Motion Review (No Generation)")
            dialog.resize(960, 720)
            layout = QVBoxLayout(dialog)
            details = QTextEdit(dialog)
            details.setObjectName("h3_motion_review_details")
            details.setReadOnly(True)
            details.setPlainText(preflight.motion_review)
            layout.addWidget(details)
            close = QPushButton("Close (No Generation)", dialog)
            close.clicked.connect(dialog.accept)
            layout.addWidget(close)
            dialog.exec()
            self.production_task_readiness_status.setText(
                "H3 governed motion conditioning displayed; no provider job submitted or visual approval recorded."
            )
            return
        resolution = preflight.resolution
        frame_pairs = ", ".join(
            f"{governed}/{native}"
            for governed, native in zip(
                preflight.governed_frame_counts, preflight.native_frame_counts, strict=True
            )
        )
        summary = (
            f"H3 authority READY: {preflight.span_count} governed span(s); "
            f"policy {preflight.provider_profile_id}. "
            f"Expected native {resolution.native_width}x{resolution.native_height}; "
            f"governed output {resolution.target_width}x{resolution.target_height}; "
            f"fit {resolution.fit_width}x{resolution.target_height}, "
            f"{resolution.pad_left}px side padding each. Native size unverified. "
            f"Governed/native frames per span: {frame_pairs}. "
        )
        try:
            hardware = service.hardware_readiness()
        except (MiniMaxH3AutomatedExecutionError, OSError, ValueError, RuntimeError) as exc:
            self.production_task_readiness_status.setText(
                f"{summary}\nH3 hardware BLOCKED: {exc}. "
                "No provider job submitted or media approved."
            )
            return
        self.production_task_readiness_status.setText(
            f"{summary}\n{hardware.label()} "
            "Readiness only — no provider job submitted or media approved."
        )

    def readiness_refresh_tasks(self: Any) -> None:
        editor = getattr(self, "production_task_production_id", None)
        requested_production_id = str(editor.text() if editor is not None else "").strip()
        original_refresh_tasks(self)

        if (
            not hasattr(self, "production_task_table")
            or not hasattr(self, "production_task_production_id")
            or not hasattr(self, "production_scheduling")
        ):
            return

        persisted = cast(
            tuple[ProductionTask, ...],
            self._refresh_persisted_production_tasks(requested_production_id or None),
        )
        if not hasattr(self, "production_task_readiness_status"):
            return
        if persisted:
            states = ", ".join(sorted({task.state.value for task in persisted}))
            blockers = [
                blocker
                for task in persisted
                if task.state not in HISTORICAL_TASK_STATES
                and (blocker := self.production_scheduling.task_authority_blocker(task))
            ]
            self.production_task_readiness_status.setText(
                f"Authoritative persisted ProductionTask state: {states}. "
                + (
                    " ".join(blockers)
                    if blockers
                    else "Readiness is derived from the dependency graph, not set manually."
                )
            )
        else:
            self.production_task_readiness_status.setText(
                "No persisted ProductionTask exists for the selected Shot. Compile the task first."
            )
        enabled = bool(
            persisted
            and self.production_task_production_id.text().strip()
            and self.projects.is_project_open
        )
        self.production_task_refresh_readiness_button.setEnabled(enabled)
        self._refresh_production_task_completion_eligibility()
        self._refresh_accepted_provider_reconciliation_eligibility()
        self._refresh_production_task_priority_control()
        self._refresh_production_task_supersession_eligibility()
        self._refresh_h3_operator_readiness_eligibility()

    def readiness_compile_tasks(self: Any) -> None:
        original_compile_tasks(self)
        self._refresh_production_tasks()

    def _production_task_refresh_readiness(self: Any) -> None:
        production_id = self.production_task_production_id.text().strip()
        if not production_id:
            return
        try:
            result = self.production_scheduling.refresh_readiness(production_id)
        except (ValueError, RuntimeError) as exc:
            self.production_task_readiness_status.setText(str(exc))
            return
        persisted = cast(
            tuple[ProductionTask, ...],
            self._refresh_persisted_production_tasks(production_id),
        )
        states = ", ".join(sorted({task.state.value for task in persisted})) or "none"
        self.production_task_readiness_status.setText(
            f"Readiness refreshed: {len(result.transitions)} transition(s). "
            f"Current authoritative state: {states}."
        )
        self._refresh_production_task_completion_eligibility()
        self._refresh_accepted_provider_reconciliation_eligibility()
        self._refresh_production_task_priority_control()
        self._refresh_production_task_supersession_eligibility()
        self._refresh_h3_operator_readiness_eligibility()
        self._refresh_production_scheduling()

    workspace_type.__init__ = readiness_init
    workspace_type._open_episode_shots_complete_dialog = _open_episode_shots_complete_dialog
    workspace_type._production_task_previous_shot_id = _production_task_previous_shot_id
    workspace_type._production_task_dependencies = _production_task_dependencies
    workspace_type._production_task_context = readiness_task_context
    workspace_type._production_task_blocker = readiness_task_blocker
    workspace_type._persisted_tasks_for_selected_shot = _persisted_tasks_for_selected_shot
    workspace_type._refresh_persisted_production_tasks = _refresh_persisted_production_tasks
    workspace_type._selected_persisted_production_task = _selected_persisted_production_task
    workspace_type._production_task_completion_service = _production_task_completion_service
    workspace_type._accepted_provider_reconciliation_service = (
        _accepted_provider_reconciliation_service
    )
    workspace_type._accepted_provider_reconciliation_context = (
        _accepted_provider_reconciliation_context
    )
    workspace_type._refresh_accepted_provider_reconciliation_eligibility = (
        _refresh_accepted_provider_reconciliation_eligibility
    )
    workspace_type._production_task_reconcile_accepted_provider = (
        _production_task_reconcile_accepted_provider
    )
    workspace_type._refresh_production_task_completion_eligibility = (
        _refresh_production_task_completion_eligibility
    )
    workspace_type._production_task_reconcile_completion = _production_task_reconcile_completion
    workspace_type._refresh_production_task_priority_control = (
        _refresh_production_task_priority_control
    )
    workspace_type._production_task_apply_priority = _production_task_apply_priority
    workspace_type._current_replacement_production_task = _current_replacement_production_task
    workspace_type._production_task_supersession_context = _production_task_supersession_context
    workspace_type._refresh_production_task_supersession_eligibility = (
        _refresh_production_task_supersession_eligibility
    )
    workspace_type._production_task_supersede_obsolete = _production_task_supersede_obsolete
    workspace_type._refresh_production_tasks = readiness_refresh_tasks
    workspace_type._compile_production_tasks = readiness_compile_tasks
    workspace_type._refresh_h3_operator_readiness_eligibility = (
        _refresh_h3_operator_readiness_eligibility
    )
    workspace_type._open_h3_controlled_qualification = _open_h3_controlled_qualification
    workspace_type._verify_h3_operator_readiness = _verify_h3_operator_readiness
    workspace_type._production_task_refresh_readiness = _production_task_refresh_readiness
    workspace_type._production_task_readiness_workspace_installed = True
