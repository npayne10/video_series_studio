"""Operator workspace for scheduled live production execution."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.application.production_execution import (
    GovernedRetryOverrideStatus,
    IntroductionIdentityCandidateStatus,
    IntroductionInjectionCandidateStatus,
    ProductionDeviceTelemetry,
    ProductionExecutionCandidate,
    ProductionExecutionResult,
    ProductionExecutionUiService,
    ProductionPackageStatus,
    ProductionTelemetrySnapshot,
    ProviderExecutionReadiness,
    ProviderPolicyProfile,
    ShotBoundaryAuthorityStatus,
    TimedSpanAcceptanceState,
    TimedSpanAcceptanceStatus,
)
from vscs.infrastructure.production_execution.minimax_h3_automated_execution import (
    MiniMaxH3AutomatedExecutionError,
)


class _AutomatedSpanWorker(QObject):
    """Run long provider orchestration without blocking the desktop UI."""

    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, operation: Callable[[], TimedSpanAcceptanceStatus]) -> None:
        super().__init__()
        self.operation = operation

    @Slot()
    def run(self) -> None:
        try:
            status = self.operation()
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(status)
        finally:
            self.finished.emit()


class TimedSpanQcDialog(QDialog):
    """Collect explicit human visual QC for one internal introduction boundary."""

    def __init__(self, requirement_id: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Timed Span Visual QC")
        self.requirement_id = requirement_id

        layout = QVBoxLayout(self)
        guidance = QLabel(
            "Confirm each visual criterion against the assembled Shot. Acceptance is "
            "recorded only when every criterion is explicitly checked."
        )
        guidance.setWordWrap(True)
        layout.addWidget(guidance)

        form = QFormLayout()
        self.actor = QLineEdit()
        self.actor.setPlaceholderText("Human reviewer")
        form.addRow("Reviewed by", self.actor)

        self.absent_before = QCheckBox("Introduced asset is absent before the governed boundary")
        self.present_from = QCheckBox("Introduced asset is present from the target frame")
        self.continuity = QCheckBox("Source visual continuity is preserved across the boundary")
        self.no_unapproved = QCheckBox("No unapproved asset appears at the transition")
        form.addRow(self.absent_before)
        form.addRow(self.present_from)
        form.addRow(self.continuity)
        form.addRow(self.no_unapproved)

        self.notes = QTextEdit()
        self.notes.setMaximumHeight(90)
        form.addRow("Notes", self.notes)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[bool, bool, bool, bool, str, str]:
        return (
            self.absent_before.isChecked(),
            self.present_from.isChecked(),
            self.continuity.isChecked(),
            self.no_unapproved.isChecked(),
            self.actor.text().strip(),
            self.notes.toPlainText().strip(),
        )


class ProductionExecutionWorkspace(QWidget):
    """Compile, start and monitor approved scheduled production through VSCS authority."""

    POLL_INTERVAL_MS = 2000

    def __init__(
        self,
        service_provider: Callable[[], ProductionExecutionUiService | None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service_provider = service_provider
        self._candidates: dict[str, ProductionExecutionCandidate] = {}
        self._selected_task_id: str | None = None
        self._historical_boundary_evidence: dict[str, object] | None = None
        self._execution_active = False
        self._package_status: ProductionPackageStatus | None = None
        self._retry_status: GovernedRetryOverrideStatus | None = None
        self._boundary_status: ShotBoundaryAuthorityStatus | None = None
        self._timed_span_status: TimedSpanAcceptanceStatus | None = None
        self._identity_candidate: IntroductionIdentityCandidateStatus | None = None
        self._injection_candidate: IntroductionInjectionCandidateStatus | None = None
        self._provider_policy_profile: ProviderPolicyProfile | None = None
        self._provider_execution_readiness: ProviderExecutionReadiness | None = None
        self._automated_span_thread: QThread | None = None
        self._automated_span_worker: _AutomatedSpanWorker | None = None
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(self.POLL_INTERVAL_MS)
        self._poll_timer.timeout.connect(self._poll_live_status)

        guidance = QLabel(
            "Production Planning ends when an approved schedule is ready. This workspace "
            "compiles the governed Production Package from the selected task's approved "
            "production authority, validates its ComfyUI input contract, and starts the "
            "scheduled task through VSCS queue/lease/provider authority. Preview, Production "
            "and Master each have independent execution-attempt authority. Provider outputs "
            "are copied into the project media output folder and ingested as Generated Media."
        )
        guidance.setWordWrap(True)

        package_row = QHBoxLayout()
        self.profile = QComboBox()
        self.profile.addItems(("production", "preview", "master"))
        self.profile.currentTextChanged.connect(self._profile_changed)
        self.package_state = QLabel("Select a scheduled task.")
        self.package_state.setWordWrap(True)
        self.compile_package_button = QPushButton("Prepare Execution Package")
        self.compile_package_button.setEnabled(False)
        self.compile_package_button.clicked.connect(self._compile_package)
        package_row.addWidget(QLabel("Profile"))
        package_row.addWidget(self.profile)
        package_row.addWidget(QLabel("Production Package"))
        package_row.addWidget(self.package_state, 1)
        package_row.addWidget(self.compile_package_button)

        boundary_row = QHBoxLayout()
        self.opening_boundary_state = QLabel("Opening Boundary: -")
        self.opening_boundary_state.setWordWrap(True)
        self.closing_boundary_state = QLabel("Closing Boundary: -")
        self.closing_boundary_state.setWordWrap(True)
        self.publish_boundary_button = QPushButton("Publish Closing Boundary")
        self.publish_boundary_button.setEnabled(False)
        self.publish_boundary_button.clicked.connect(self._publish_closing_boundary)
        boundary_row.addWidget(self.opening_boundary_state, 1)
        boundary_row.addWidget(self.closing_boundary_state, 1)
        boundary_row.addWidget(self.publish_boundary_button)

        self.timed_span_group = QGroupBox("Timed Asset / Automated Span Orchestration")
        timed_span_layout = QGridLayout(self.timed_span_group)
        self.timed_span_state = QLabel("Timed Span Acceptance: -")
        self.timed_span_state.setWordWrap(True)
        self.timed_span_detail = QLabel(
            "Compile a dynamic Shot to inspect internal spans and Introduction Keyframes."
        )
        self.timed_span_detail.setWordWrap(True)
        self.provider_policy = QComboBox()
        self.provider_policy.setEnabled(False)
        self.provider_policy.setToolTip(
            "Select the governed provider policy profile used for automated span execution."
        )
        self.provider_policy.currentIndexChanged.connect(self._provider_policy_changed)
        self.provider_readiness_state = QLabel("Provider Readiness: not validated")
        self.provider_readiness_state.setWordWrap(True)
        self.validate_provider_readiness_button = QPushButton("Validate Provider Readiness")
        self.validate_provider_readiness_button.setEnabled(False)
        self.validate_provider_readiness_button.clicked.connect(self._validate_provider_readiness)
        self.run_automated_spans_button = QPushButton("Run Automated Span Orchestration")
        self.run_automated_spans_button.setToolTip(
            "Automatically render each governed span, extract exact boundary frames, synthesize "
            "new-asset Introduction Keyframes from canonical references, and assemble the Shot. "
            "Manual controls below remain available for governed recovery."
        )
        self.injection_candidate_state = QLabel("Injected Boundary QC: -")
        self.injection_candidate_state.setWordWrap(True)
        self.view_injection_candidate_button = QPushButton("View Injected Candidate")
        self.approve_injection_candidate_button = QPushButton("Approve Injection")
        self.reject_injection_candidate_button = QPushButton("Reject & Regenerate")
        self.identity_candidate_state = QLabel("Introduction Identity QC: -")
        self.identity_candidate_state.setWordWrap(True)
        self.view_identity_candidate_button = QPushButton("View Identity Candidate")
        self.approve_identity_candidate_button = QPushButton("Approve Identity")
        self.reject_identity_candidate_button = QPushButton("Reject & Regenerate")
        self.build_span_packages_button = QPushButton("Build Span Packages — Manual Recovery")
        self.approve_introduction_keyframe_button = QPushButton(
            "Approve Introduction Keyframe — Manual Recovery"
        )
        self.assemble_span_outputs_button = QPushButton(
            "Verify & Assemble Span Outputs — Manual Recovery"
        )
        self.record_span_qc_button = QPushButton("Record Visual QC")
        for button in (
            self.run_automated_spans_button,
            self.view_injection_candidate_button,
            self.approve_injection_candidate_button,
            self.reject_injection_candidate_button,
            self.view_identity_candidate_button,
            self.approve_identity_candidate_button,
            self.reject_identity_candidate_button,
            self.build_span_packages_button,
            self.approve_introduction_keyframe_button,
            self.assemble_span_outputs_button,
            self.record_span_qc_button,
        ):
            button.setEnabled(False)
        self.run_automated_spans_button.clicked.connect(self._run_automated_span_orchestration)
        self.view_injection_candidate_button.clicked.connect(self._view_injection_candidate)
        self.approve_injection_candidate_button.clicked.connect(self._approve_injection_candidate)
        self.reject_injection_candidate_button.clicked.connect(self._reject_injection_candidate)
        self.view_identity_candidate_button.clicked.connect(self._view_identity_candidate)
        self.approve_identity_candidate_button.clicked.connect(self._approve_identity_candidate)
        self.reject_identity_candidate_button.clicked.connect(self._reject_identity_candidate)
        self.build_span_packages_button.clicked.connect(self._build_span_packages)
        self.approve_introduction_keyframe_button.clicked.connect(
            self._approve_introduction_keyframe
        )
        self.assemble_span_outputs_button.clicked.connect(self._assemble_span_outputs)
        self.record_span_qc_button.clicked.connect(self._record_span_qc)
        self.stage_formation_button = QPushButton("Prepare / Review H3 Formation…")
        self.stage_formation_button.hide()
        self.stage_formation_button.clicked.connect(self._prepare_formation)
        timed_span_layout.addWidget(self.stage_formation_button, 2, 0, 1, 3)
        timed_span_layout.addWidget(self.timed_span_state, 0, 0, 1, 3)
        timed_span_layout.addWidget(self.timed_span_detail, 1, 0, 1, 3)
        timed_span_layout.addWidget(self.injection_candidate_state, 4, 0, 1, 3)
        timed_span_layout.addWidget(self.view_injection_candidate_button, 5, 0)
        timed_span_layout.addWidget(self.approve_injection_candidate_button, 5, 1)
        timed_span_layout.addWidget(self.reject_injection_candidate_button, 5, 2)
        timed_span_layout.addWidget(self.identity_candidate_state, 6, 0, 1, 3)
        timed_span_layout.addWidget(self.view_identity_candidate_button, 7, 0)
        timed_span_layout.addWidget(self.approve_identity_candidate_button, 7, 1)
        timed_span_layout.addWidget(self.reject_identity_candidate_button, 7, 2)
        timed_span_layout.addWidget(self.record_span_qc_button, 9, 1)

        self.historical_boundary_group = QGroupBox("Historical Approved Media — Closing Boundary")
        historical_layout = QVBoxLayout(self.historical_boundary_group)
        historical_layout.addWidget(
            QLabel(
                "For COMPLETED video-generation tasks only. This does not change scheduling, "
                "queue state, production attempts, or approved source media."
            )
        )
        historical_row = QHBoxLayout()
        self.historical_choices: tuple[tuple[str, str, str], ...] = ()
        self.historical_search = QLineEdit()
        self.historical_search.setPlaceholderText(
            "Filter by production, episode, scene, shot or revision"
        )
        self.historical_search.setClearButtonEnabled(True)
        self.historical_search.textChanged.connect(self._filter_history)
        historical_layout.addWidget(self.historical_search)
        self.historical_media = QComboBox()
        self.historical_media.setAccessibleName("Approved and selected historical media")
        self.historical_media.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.historical_media.setPlaceholderText("Choose approved media")
        self.historical_media.currentIndexChanged.connect(self._inspect_historical_boundary)
        self.historical_refresh = QPushButton("Refresh Historical Media")
        self.historical_refresh.clicked.connect(self._refresh_history)
        self.historical_exclusions = QLabel()
        self.historical_exclusions.setWordWrap(True)
        historical_layout.addWidget(self.historical_exclusions)
        self.historical_publish_button = QPushButton("Publish Historical Closing Boundary")
        self.historical_publish_button.setEnabled(False)
        self.historical_publish_button.clicked.connect(self._publish_historical_boundary)
        historical_row.addWidget(self.historical_media, 1)
        historical_row.addWidget(self.historical_refresh)
        historical_row.addWidget(self.historical_publish_button)
        historical_layout.addLayout(historical_row)
        self.historical_boundary_status = QLabel("Inspect a completed task before publication.")
        self.historical_boundary_status.setWordWrap(True)
        historical_layout.addWidget(self.historical_boundary_status)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ("Production", "Episode", "Scene", "Shot", "Task", "Resource", "State")
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._selection_changed)

        self.refresh_button = QPushButton("Refresh Scheduled Work")
        self.start_button = QPushButton("Start Production")
        self.status_button = QPushButton("Refresh Execution Status")
        self.retry_button = QPushButton("Authorize Additional Retry")
        self.retry_state = QLabel("Retry Override: -")
        self.retry_state.setWordWrap(True)
        self.start_button.setEnabled(False)
        self.status_button.setEnabled(False)
        self.retry_button.setEnabled(False)
        self.refresh_button.clicked.connect(self.refresh)
        self.start_button.clicked.connect(self._start)
        self.status_button.clicked.connect(self._reconcile)
        self.retry_button.clicked.connect(self._authorize_retry)

        self.monitor_group = QGroupBox("Live Production Monitor")
        monitor = QGridLayout(self.monitor_group)
        self.monitor_state = QLabel("No execution selected.")
        self.monitor_state.setWordWrap(True)
        self.overall_progress = QProgressBar()
        self.overall_progress.setRange(0, 100)
        self.overall_progress.setValue(0)
        self.overall_progress.setFormat("No active execution")
        self.step_progress = QProgressBar()
        self.step_progress.setRange(0, 100)
        self.step_progress.setValue(0)
        self.step_progress.setFormat("Detailed step progress unavailable")
        self.monitor_stage = QLabel("-")
        self.monitor_queue = QLabel("-")
        self.monitor_elapsed = QLabel("-")
        self.monitor_eta = QLabel("-")
        self.monitor_provider = QLabel("-")
        self.monitor_prompt = QLabel("-")
        self.monitor_health = QLabel("-")
        self.monitor_device = QLabel("-")
        self.monitor_note = QLabel("")
        self.monitor_note.setWordWrap(True)
        monitor.addWidget(self.monitor_state, 0, 0, 1, 4)
        monitor.addWidget(QLabel("Overall progress"), 1, 0)
        monitor.addWidget(self.overall_progress, 1, 1, 1, 3)
        monitor.addWidget(QLabel("Current operation"), 2, 0)
        monitor.addWidget(self.monitor_stage, 2, 1)
        monitor.addWidget(QLabel("Queue"), 2, 2)
        monitor.addWidget(self.monitor_queue, 2, 3)
        monitor.addWidget(QLabel("Current step"), 3, 0)
        monitor.addWidget(self.step_progress, 3, 1, 1, 3)
        monitor.addWidget(QLabel("Elapsed"), 4, 0)
        monitor.addWidget(self.monitor_elapsed, 4, 1)
        monitor.addWidget(QLabel("Estimated remaining"), 4, 2)
        monitor.addWidget(self.monitor_eta, 4, 3)
        monitor.addWidget(QLabel("Provider"), 5, 0)
        monitor.addWidget(self.monitor_provider, 5, 1)
        monitor.addWidget(QLabel("ComfyUI Prompt"), 5, 2)
        monitor.addWidget(self.monitor_prompt, 5, 3)
        monitor.addWidget(QLabel("ComfyUI Health"), 6, 0)
        monitor.addWidget(self.monitor_health, 6, 1)
        monitor.addWidget(QLabel("Device / VRAM"), 6, 2)
        monitor.addWidget(self.monitor_device, 6, 3)
        monitor.addWidget(self.monitor_note, 7, 0, 1, 4)

        self.summary = QLabel("Open a project to inspect scheduled production work.")
        self.summary.setWordWrap(True)
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setMinimumHeight(170)

        self.execution_tabs = QTabWidget()
        self.execution_tabs.setObjectName("production_execution_tabs")

        def page(title: str) -> QVBoxLayout:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            body = QWidget()
            box = QVBoxLayout(body)
            scroll.setWidget(body)
            self.execution_tabs.addTab(scroll, title)
            return box

        prep = page("Execution Preparation")
        checks = page("Readiness && Preview")
        run = page("Generate && Monitor")
        quality = page("Quality && Continuity")
        recovery = page("Recovery && Exceptions")
        prep.addWidget(guidance)

        prep.addWidget(QLabel("Video provider"))
        prep.addWidget(self.provider_policy)
        self.h3_guidance = QLabel()
        self.h3_guidance.setWordWrap(True)
        prep.addWidget(self.h3_guidance)
        prep.addLayout(package_row)
        checks.addWidget(self.validate_provider_readiness_button)
        checks.addWidget(self.provider_readiness_state)
        checks.addWidget(self.details, 1)
        run.addWidget(self.start_button)
        run.addWidget(self.run_automated_spans_button)
        run.addWidget(self.status_button)
        run.addWidget(self.monitor_group)
        quality.addLayout(boundary_row)
        quality.addWidget(self.timed_span_group)
        recovery.addWidget(self.retry_button)
        recovery.addWidget(self.retry_state)
        self.recovery_task_id: str | None = None
        self.recovery_project: Path | None = None
        self.recover_provider_button = QPushButton("Reconcile Accepted Provider Production")
        self.recover_provider_button.setEnabled(False)
        recovery.addWidget(self.recover_provider_button)
        recovery.addWidget(self.historical_boundary_group)
        recovery.addWidget(self.build_span_packages_button)
        recovery.addWidget(self.approve_introduction_keyframe_button)
        recovery.addWidget(self.assemble_span_outputs_button)
        self.h3_verify_readiness_button = QPushButton("Verify H3 Readiness (No Generation)", self)
        self.h3_verify_readiness_button.setObjectName("h3_verify_readiness_button")
        self.h3_verify_readiness_button.setToolTip(
            "Read-only H3 preflight: reload persisted authority, verify current references "
            "and provider policy, then query live hardware and dependencies. "
            "Never submit a provider job or approve media."
        )
        self.h3_motion_review_button = QPushButton("Review H3 Motion (No Generation)", self)
        self.h3_motion_review_button.setObjectName("h3_motion_review_button")
        self.h3_motion_review_button.setEnabled(False)
        self.h3_motion_review_button.setToolTip(
            "Inspect exact compiled H3 conditioning, reference order, opening guide and workload. No generation."
        )
        self.h3_qualify_execution_button = QPushButton("Review Controlled H3 Execution…", self)
        self.h3_qualify_execution_button.setObjectName("h3_qualify_execution_button")
        self.h3_qualify_execution_button.setEnabled(False)
        self.h3_corrective_execution_button = QPushButton("Review Corrective H3 Execution…", self)
        self.h3_corrective_execution_button.setObjectName("h3_corrective_execution_button")
        self.h3_corrective_execution_button.setEnabled(False)
        self.h3_temporal_qc_button = QPushButton("Review H3 Temporal Visual QC…", self)
        self.h3_temporal_qc_button.setObjectName("h3_temporal_qc_button")
        self.h3_temporal_qc_button.setEnabled(False)
        self.h3_trajectory_review_button = QPushButton("Review H3 Trajectory (No Generation)", self)
        self.h3_trajectory_review_button.setObjectName("h3_trajectory_review_button")
        self.h3_trajectory_review_button.setEnabled(False)
        self.h3_trajectory_review_button.setToolTip(
            "Review chained timeline composition guides after both earlier candidates were rejected. No execution."
        )
        self.h3_multi_anchor_execution_button = QPushButton(
            "Review Multi-Anchor H3 Execution…", self
        )
        self.h3_multi_anchor_execution_button.setObjectName("h3_multi_anchor_execution_button")
        self.h3_multi_anchor_execution_button.setEnabled(False)
        self.h3_multi_anchor_execution_button.setToolTip(
            "Review accepted trajectory, distinct live payload and hardware; separate one-use authorization required."
        )
        self.h3_multi_anchor_qc_button = QPushButton("Review Multi-Anchor Temporal QC…", self)
        self.h3_multi_anchor_qc_button.setObjectName("h3_multi_anchor_qc_button")
        self.h3_multi_anchor_qc_button.setEnabled(False)
        self.h3_multi_anchor_qc_button.setToolTip(
            "Inspect the exact generated multi-anchor candidate; no generation or media approval."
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
        checks.addWidget(self.h3_verify_readiness_button)
        checks.addWidget(self.h3_motion_review_button)
        run.addWidget(self.h3_qualify_execution_button)
        recovery.addWidget(self.h3_corrective_execution_button)
        quality.addWidget(self.h3_temporal_qc_button)
        recovery.addWidget(self.h3_trajectory_review_button)
        recovery.addWidget(self.h3_multi_anchor_execution_button)
        quality.addWidget(self.h3_multi_anchor_qc_button)

        self.h3_adaptive_review = QPushButton("Preview Adaptive Tracking (No Generation)", self)
        self.h3_adaptive_launch = QPushButton("Review Adaptive H3 Execution…", self)
        self.h3_adaptive_qc = QPushButton("Review Adaptive Temporal QC…", self)
        for button in (self.h3_adaptive_review, self.h3_adaptive_launch, self.h3_adaptive_qc):
            button.setEnabled(False)
        recovery.addWidget(self.h3_adaptive_review)
        recovery.addWidget(self.h3_adaptive_launch)
        quality.addWidget(self.h3_adaptive_qc)
        self.h3_adaptive_review.clicked.connect(
            lambda: self._open_h3_controlled_qualification(trajectory=True, adaptive=True)
        )
        self.h3_adaptive_launch.clicked.connect(
            lambda: self._open_h3_controlled_qualification(multi_anchor=True, adaptive=True)
        )
        self.h3_adaptive_qc.clicked.connect(
            lambda: self._open_h3_controlled_qualification(
                multi_anchor=True, temporal_qc=True, adaptive=True
            )
        )
        self.h3_controls = (
            self.h3_adaptive_review,
            self.h3_adaptive_launch,
            self.h3_adaptive_qc,
            self.h3_verify_readiness_button,
            self.h3_motion_review_button,
            self.h3_qualify_execution_button,
            self.h3_corrective_execution_button,
            self.h3_temporal_qc_button,
            self.h3_trajectory_review_button,
            self.h3_multi_anchor_execution_button,
            self.h3_multi_anchor_qc_button,
        )
        for box in (prep, run, quality, recovery):
            box.addStretch()
        layout = QVBoxLayout(self)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.summary)
        layout.addWidget(self.execution_tabs, 3)
        self.execution_tabs.currentChanged.connect(self._history_tab_changed)
        self._update_start_enabled()

    def select_task(self, task_id: str, *, recovery: bool = False) -> None:
        if self._automated_span_thread is not None or self._execution_active:
            self.summary.setText("Finish monitoring the active task before switching tasks.")
            return
        self.refresh()
        self.execution_tabs.setCurrentIndex(4 if recovery else 0)
        if recovery:
            self.recovery_task_id = task_id
            self.recover_provider_button.setText(
                f"Reconcile Accepted Provider Production — {task_id}"
            )
            self.recover_provider_button.setEnabled(True)
            self.summary.setText(f"Legacy evidence recovery only for {task_id}. No generation.")
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 4)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == task_id:
                self.table.selectRow(row)
                return
        self.summary.setText(
            f"{task_id} unavailable. Check task readiness and approve its schedule in Production Planning."
        )

    def _scheduled_h3(self: Any) -> Any:
        ui = self._service_provider()
        if (
            ui is None
            or not self._selected_task_id
            or self._execution_active
            or self._automated_span_thread is not None
        ):
            raise RuntimeError("Select an idle scheduled video task.")
        backend = ui.backend
        return backend.scheduled_h3_service(
            self._selected_task_id, self.profile.currentText()
        ), backend

    def _open_h3_controlled_qualification(
        self: Any,
        *,
        corrective: bool = False,
        temporal_qc: bool = False,
        trajectory: bool = False,
        multi_anchor: bool = False,
        adaptive: bool = False,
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
        from vscs.presentation.widgets.h3_controlled_qualification_dialog import (
            H3ControlledQualificationDialog,
        )
        from vscs.presentation.widgets.h3_temporal_qc_dialog import H3TemporalQCDialog
        from vscs.presentation.widgets.h3_trajectory_review_dialog import H3TrajectoryReviewDialog

        task_id = self._selected_task_id
        try:
            service, backend = self._scheduled_h3()
            if trajectory:
                trajectory_service = (
                    H3TrajectoryReviewService(service, backend, adaptive=True)
                    if adaptive
                    else H3TrajectoryReviewService(service, backend)
                )
                trajectory_proposal = trajectory_service.prepare(task_id)
                trajectory_dialog = H3TrajectoryReviewDialog(
                    trajectory_service, trajectory_proposal, self
                )
                trajectory_dialog.exec()
                self.summary.setText(trajectory_dialog.result_message)
                return
            qualification = (
                H3MultiAnchorQualificationService(service, backend, task_id, adaptive=True)
                if adaptive
                else H3MultiAnchorQualificationService(service, backend, task_id)
                if multi_anchor
                else H3CorrectiveQualificationService(service, backend)
                if corrective or temporal_qc
                else H3ControlledQualificationService(service, backend)
            )
            if temporal_qc:
                assert isinstance(qualification, H3CorrectiveQualificationService)
                qc = H3TemporalQCDialog(qualification, task_id, self)
                qc.exec()
                self._refresh_timed_span_status()
                self.summary.setText(qc.result_message)
                return
            prepared = qualification.prepare(task_id)
        except (OSError, ValueError, RuntimeError) as exc:
            self.summary.setText(
                f"H3 qualification review BLOCKED: {exc}. No provider job submitted."
            )
            return
        dialog = H3ControlledQualificationDialog(qualification, prepared, self)
        dialog.exec()
        self._refresh_timed_span_status()
        self.summary.setText(dialog.result_message)

    def _verify_h3_operator_readiness(self: Any, *, inspect_motion: bool = False) -> None:
        """Operator-only read-only preflight. No execute() or provider submission."""
        task_id = self._selected_task_id
        try:
            service, _backend = self._scheduled_h3()
            preflight = service.preflight(task_id)
        except (MiniMaxH3AutomatedExecutionError, OSError, ValueError, RuntimeError) as exc:
            self.summary.setText(f"H3 preflight BLOCKED: {exc}. No provider request was sent.")
            return
        if inspect_motion:
            if not preflight.motion_review:
                self.summary.setText(
                    "Exact H3 conditioning is unavailable for this plan. Check span and workflow authority. "
                    "No provider job submitted."
                )
                return
            dialog = QDialog(self)
            dialog.setWindowTitle("Governed H3 Motion Review (No Generation)")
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
            self.summary.setText(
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
            self.summary.setText(
                f"{summary}\nH3 hardware BLOCKED: {exc}. "
                "No provider job submitted or media approved."
            )
            return
        self.summary.setText(
            f"{summary}\n{hardware.label()} "
            "Readiness only — no provider job submitted or media approved."
        )

    def refresh(self) -> None:
        self._history_tab_changed(self.execution_tabs.currentIndex())
        self.recovery_task_id = None
        self.recover_provider_button.setEnabled(False)
        self.recover_provider_button.setText("Reconcile Accepted Provider Production")
        self._poll_timer.stop()
        service = self._service_provider()
        self._candidates.clear()
        self._selected_task_id = None
        self._execution_active = False
        self._package_status = None
        self._retry_status = None
        self._boundary_status = None
        self._timed_span_status = None
        self._identity_candidate = None
        self._injection_candidate = None
        self._provider_policy_profile = None
        self._provider_execution_readiness = None
        self._update_start_enabled()
        self.provider_readiness_state.setText("Provider Readiness: not validated")
        self.validate_provider_readiness_button.setEnabled(False)
        self.provider_policy.blockSignals(True)
        self.provider_policy.clear()
        self.provider_policy.blockSignals(False)
        self.provider_policy.setEnabled(False)
        self.table.setRowCount(0)
        self.start_button.setEnabled(False)
        self.status_button.setEnabled(False)
        self.retry_button.setEnabled(False)
        self.retry_state.setText("Retry Override: -")
        self.opening_boundary_state.setText("Opening Boundary: -")
        self.closing_boundary_state.setText("Closing Boundary: -")
        self.publish_boundary_button.setEnabled(False)
        self._reset_timed_span_status()
        self.compile_package_button.setEnabled(False)
        self.package_state.setText("Select a scheduled task.")
        self.details.clear()
        self._reset_monitor()
        if service is None:
            self.summary.setText("Open a project to inspect scheduled production work.")
            return
        try:
            candidates = service.candidates()
        except Exception as exc:
            QMessageBox.warning(self, "Production Execution", str(exc))
            self.summary.setText("Unable to read executable scheduled work.")
            return
        for candidate in candidates:
            self._candidates[candidate.task_id] = candidate
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = (
                candidate.production_id,
                candidate.episode_id,
                candidate.scene_id or "-",
                candidate.shot_id or "-",
                candidate.label,
                candidate.resource_id,
                candidate.task_state.value,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 4:
                    item.setData(Qt.ItemDataRole.UserRole, candidate.task_id)
                    item.setToolTip(candidate.task_id)
                self.table.setItem(row, column, item)
        if candidates:
            self.summary.setText(
                f"{len(candidates)} approved scheduled task(s) ready for Production Execution."
            )
        else:
            self.summary.setText(
                "No executable scheduled tasks are available. In Production Planning, ensure "
                "the ProductionTask is READY, a schedule revision exists, and the schedule is approved."
            )

    def _selection_changed(self) -> None:
        self._poll_timer.stop()
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            self._selected_task_id = None
            self._execution_active = False
            self._package_status = None
            self._retry_status = None
            self._boundary_status = None
            self._timed_span_status = None
            self._identity_candidate = None
            self._injection_candidate = None
            self._provider_policy_profile = None
            self._provider_execution_readiness = None
            self.provider_readiness_state.setText("Provider Readiness: not validated")
            self.validate_provider_readiness_button.setEnabled(False)
            self.provider_policy.blockSignals(True)
            self.provider_policy.clear()
            self.provider_policy.blockSignals(False)
            self.provider_policy.setEnabled(False)
            self.compile_package_button.setEnabled(False)
            self.retry_button.setEnabled(False)
            self.retry_state.setText("Retry Override: -")
            self.opening_boundary_state.setText("Opening Boundary: -")
            self.closing_boundary_state.setText("Closing Boundary: -")
            self.publish_boundary_button.setEnabled(False)
            self._reset_timed_span_status()
            self.package_state.setText("Select a scheduled task.")
            self._update_start_enabled()
            self.status_button.setEnabled(False)
            self._reset_monitor()
            return
        task_item = self.table.item(rows[0].row(), 4)
        if task_item is None:
            return
        raw = task_item.data(Qt.ItemDataRole.UserRole)
        task_id = str(raw or "").strip()
        if not task_id:
            return
        self._selected_task_id = task_id
        self._execution_active = False
        self.compile_package_button.setEnabled(True)
        self._refresh_provider_policy_selection()
        self._refresh_package_status()
        self._refresh_execution_availability()
        self._refresh_retry_override_status()
        self._refresh_boundary_status()
        self._refresh_timed_span_status()
        candidate = self._candidates[task_id]
        self._render_candidate(candidate)

    def _profile_changed(self, _profile: str) -> None:
        if self._selected_task_id is None:
            return
        self._poll_timer.stop()
        self._execution_active = False
        self._refresh_provider_policy_selection()
        self._refresh_package_status()
        self._refresh_execution_availability()
        self._refresh_retry_override_status()
        self._refresh_boundary_status()
        self._refresh_timed_span_status()
        candidate = self._candidates.get(self._selected_task_id)
        if candidate is not None:
            self._render_candidate(candidate)

    def _refresh_provider_policy_selection(self) -> None:
        self._provider_policy_profile = None
        self._provider_execution_readiness = None
        self.provider_readiness_state.setText("Provider Readiness: not validated")
        self.validate_provider_readiness_button.setEnabled(False)
        self.provider_policy.blockSignals(True)
        self.provider_policy.clear()
        self.provider_policy.setEnabled(False)
        if self._selected_task_id is None:
            self.provider_policy.blockSignals(False)
            return
        service = self._service_provider()
        if service is None:
            self.provider_policy.blockSignals(False)
            return
        try:
            profiles = service.provider_policy_profiles()
            selected = service.provider_policy_profile(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self.provider_policy.addItem(f"Unavailable — {exc}", None)
            self.provider_policy.blockSignals(False)
            return
        selected_index = -1
        for index, provider_profile in enumerate(profiles):
            label = f"{provider_profile.model_family} — {provider_profile.provider_id}"
            self.provider_policy.addItem(label, provider_profile.profile_id)
            if provider_profile.profile_id == selected.profile_id:
                selected_index = index
        if selected_index >= 0:
            self.provider_policy.setCurrentIndex(selected_index)
            self._provider_policy_profile = selected
            self.provider_policy.setEnabled(True)
            self.validate_provider_readiness_button.setEnabled(True)
            if selected.execution_adapter_id == "minimax_h3_automated_execution":
                self.run_automated_spans_button.setToolTip(
                    "MiniMax H3 executes governed isolated spans after every required "
                    "Introduction Keyframe has been approved. It does not synthesize the "
                    "Introduction Keyframe inside the H3 provider job."
                )
            else:
                self.run_automated_spans_button.setToolTip(
                    "LTX-2.5 automatically renders governed spans and may synthesize "
                    "Introduction Keyframes from canonical authority before final assembly."
                )
        self.provider_policy.blockSignals(False)

    def _provider_policy_changed(self, index: int) -> None:
        if index < 0 or self._selected_task_id is None:
            return
        profile_id = self.provider_policy.itemData(index)
        if not isinstance(profile_id, str) or not profile_id.strip():
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            selected = service.select_provider_policy_profile(
                self._selected_task_id,
                profile_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Select Span Provider", str(exc))
            self._refresh_provider_policy_selection()
            return
        self._provider_policy_profile = selected
        self._provider_execution_readiness = None
        self.provider_readiness_state.setText("Provider Readiness: not validated")
        self.validate_provider_readiness_button.setEnabled(True)
        self.summary.setText(
            "Span provider selected: "
            f"{selected.model_family} / {selected.provider_id} "
            f"({selected.profile_id})."
        )
        self._refresh_timed_span_status()

    def _validate_provider_readiness(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        self.validate_provider_readiness_button.setEnabled(False)
        try:
            readiness = service.provider_execution_readiness(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self._provider_execution_readiness = None
            self.provider_readiness_state.setText(f"Provider Readiness: unavailable — {exc}")
            self.validate_provider_readiness_button.setEnabled(True)
            self.run_automated_spans_button.setEnabled(False)
            return
        self._provider_execution_readiness = readiness
        detail = (
            "; ".join(readiness.blockers)
            if readiness.blockers
            else (f"{readiness.provider_profile_id} • plan {readiness.provider_plan_id or '-'}")
        )
        self.provider_readiness_state.setText(
            f"Provider Readiness: {readiness.state.value.upper()} — {detail}"
        )
        self.validate_provider_readiness_button.setEnabled(True)
        if self._timed_span_status is not None:
            self._render_timed_span_status(self._timed_span_status)

    def _refresh_execution_availability(self) -> None:
        if self._selected_task_id is None:
            self.status_button.setEnabled(False)
            self._reset_monitor()
            return
        service = self._service_provider()
        if service is None:
            self.status_button.setEnabled(False)
            self._reset_monitor()
            return
        try:
            available = service.has_execution(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception:
            available = False
        self.status_button.setEnabled(available)
        if available:
            self._refresh_telemetry()
        else:
            self._reset_monitor()

    def _refresh_retry_override_status(self) -> None:
        if self._selected_task_id is None:
            self._retry_status = None
            self.retry_button.setEnabled(False)
            self.retry_state.setText("Retry Override: -")
            return
        service = self._service_provider()
        if service is None:
            return
        profile = self.profile.currentText()
        try:
            status = service.retry_override_status(
                self._selected_task_id,
                profile=profile,
            )
        except Exception as exc:
            self._retry_status = None
            self.retry_button.setEnabled(False)
            self.retry_state.setText(f"{profile.title()} Retry: unavailable — {exc}")
            return
        self._retry_status = status
        self.retry_button.setEnabled(status.eligible)
        self.retry_state.setText(
            f"{profile.title()} Retry: {status.state.value.upper()} — profile attempts "
            f"{status.attempts_recorded}/{status.effective_maximum_attempts}. {status.message}"
        )

    def _refresh_boundary_status(self) -> None:
        if self._selected_task_id is None:
            self._boundary_status = None
            self.opening_boundary_state.setText("Opening Boundary: -")
            self.closing_boundary_state.setText("Closing Boundary: -")
            self.publish_boundary_button.setEnabled(False)
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.shot_boundary_status(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self._boundary_status = None
            self.opening_boundary_state.setText(f"Opening Boundary: unavailable — {exc}")
            self.closing_boundary_state.setText("Closing Boundary: unavailable")
            self.publish_boundary_button.setEnabled(False)
            return
        self._boundary_status = status
        source = (
            f" from {status.opening_source_shot_id} / {status.opening_boundary_id}"
            if status.opening_source_shot_id
            else ""
        )
        self.opening_boundary_state.setText(
            f"Opening Boundary: {status.opening_mode.value.upper()} — "
            f"{status.opening_state.upper()}{source}"
        )
        if status.closing_state == "published":
            frame = (
                f" frame {status.closing_frame_index}/{status.closing_frame_count}"
                if status.closing_frame_index is not None and status.closing_frame_count is not None
                else ""
            )
            self.closing_boundary_state.setText(
                f"Closing Boundary: PUBLISHED — {status.closing_boundary_id or '-'}{frame}"
            )
        else:
            suffix = f" — {status.message}" if status.message else ""
            self.closing_boundary_state.setText(
                f"Closing Boundary: {status.closing_state.upper()}{suffix}"
            )
        self.publish_boundary_button.setEnabled(status.closing_state != "published")

    def _history_tab_changed(self, index: int) -> None:
        if index == 4:
            self._refresh_history()
        else:
            self.historical_choices = ()
            self.historical_media.clear()
            self._historical_boundary_reset()

    def _refresh_history(self) -> None:
        self._historical_boundary_reset()
        self.historical_choices = ()
        self.historical_media.clear()
        self.historical_search.clear()
        self.historical_exclusions.clear()
        try:
            service = self._service_provider()
            if service is None:
                self.historical_boundary_status.setText("Open a VSCS project first.")
                return
            self.historical_choices, reason = service.historical_media_choices()
            self.historical_exclusions.setText(reason)
        except Exception as exc:
            self.historical_boundary_status.setText(f"Discovery blocked — {exc}")
            return
        self._filter_history("")

    def _filter_history(self, query: str) -> None:
        self._historical_boundary_reset()
        combo = self.historical_media
        combo.blockSignals(True)
        try:
            combo.clear()
            for label, task_id, media_id in self.historical_choices:
                if all(word in label.casefold() for word in query.casefold().split()):
                    combo.addItem(label, (task_id, media_id))
            combo.setCurrentIndex(-1)
        finally:
            combo.blockSignals(False)
        if combo.count() == 1:
            combo.setCurrentIndex(0)
        elif not combo.count():
            self.historical_boundary_status.setText(
                "No matches. Clear the filter."
                if query.strip()
                else "No approved, selected historical videos available."
            )

    def _historical_boundary_reset(self) -> None:
        self._historical_boundary_evidence = None
        self.historical_publish_button.setEnabled(False)
        self.historical_boundary_status.setText("Choose a video to inspect its closing boundary.")

    def _inspect_historical_boundary(self) -> None:
        self._historical_boundary_reset()
        choice = self.historical_media.currentData()
        if not choice:
            return
        task_id, media_id = choice
        service = self._service_provider()
        if service is None:
            self.historical_boundary_status.setText("Open a VSCS project first.")
            return
        try:
            evidence = service.inspect_selected_history(task_id)
            if evidence["task_id"] != task_id or evidence["media_id"] != media_id:
                raise ValueError("Selection changed. Refresh historical media.")
        except Exception as exc:
            self.historical_boundary_status.setText(f"BLOCKED — {exc}")
            return
        if evidence.get("published_id"):
            self.historical_boundary_status.setText(
                f"PUBLISHED — {evidence['published_id']} · {evidence['media_id']} · "
                f"frame {evidence['frame_index']}/{evidence['frame_count']} · SHA-256 {evidence['checksum_sha256']}"
            )
            return
        self._historical_boundary_evidence = evidence
        self.historical_boundary_status.setText(
            f"ELIGIBLE — Shot {evidence['shot_id']}; approved media {evidence['media_id']}; "
            f"final frame {evidence['frame_index']}/{evidence['frame_count']}; "
            f"fps {evidence['frame_rate']}; SHA-256 {evidence['checksum_sha256']}."
        )
        self.historical_publish_button.setEnabled(True)

    def _publish_historical_boundary(self) -> None:
        evidence = self._historical_boundary_evidence
        if evidence is None:
            return
        service = self._service_provider()
        if service is None:
            return
        task_id = str(evidence["task_id"])
        try:
            current = service.inspect_selected_history(task_id)
            if current != evidence:
                raise ValueError("Historical source evidence changed. Inspect again.")
        except Exception as exc:
            self._historical_boundary_reset()
            self.historical_boundary_status.setText(f"BLOCKED — {exc}")
            return
        actor, accepted = QInputDialog.getText(
            self,
            "Publish Historical Closing Boundary",
            f"Confirm publication from approved media {evidence['media_id']} "
            f"for {evidence['shot_id']}.\nPublished by (human operator):",
        )
        if not accepted or not actor.strip():
            return
        answer = QMessageBox.question(
            self,
            "Confirm Governed Boundary Publication",
            f"Publish frame {evidence['frame_index']} of {evidence['frame_count']} "
            f"from {evidence['media_id']}?\nThis publishes continuity authority, "
            "but does not modify the approved video or re-run production.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if (
                self._service_provider() is not service
                or self.historical_media.currentData() != (task_id, evidence["media_id"])
                or self._historical_boundary_evidence != evidence
                or service.inspect_selected_history(task_id) != evidence
            ):
                raise ValueError(
                    "Project, selection or evidence changed. Refresh historical media."
                )
            boundary = service.publish_closing_boundary(
                task_id, published_by=actor.strip(), profile="production"
            )
        except Exception as exc:
            self.historical_boundary_status.setText(f"BLOCKED — {exc}")
            self._historical_boundary_evidence = None
            self.historical_publish_button.setEnabled(False)
            return
        self.historical_boundary_status.setText(
            f"PUBLISHED — {boundary.boundary_id}; source {boundary.source_media_id}; "
            f"frame {boundary.frame_index}/{boundary.frame_count}; "
            f"source SHA-256 {boundary.source_media_sha256}."
        )
        self._historical_boundary_evidence = None
        self.historical_publish_button.setEnabled(False)
        self._refresh_boundary_status()

    def _publish_closing_boundary(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        published_by, accepted = QInputDialog.getText(
            self,
            "Publish Closing Shot Boundary",
            "Published by (human operator):",
        )
        if not accepted:
            return
        actor = published_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Publish Closing Shot Boundary",
                "Publishing identity is required.",
            )
            return
        try:
            boundary = service.publish_closing_boundary(
                self._selected_task_id,
                published_by=actor,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Publish Closing Shot Boundary", str(exc))
            self._refresh_boundary_status()
            return
        self.summary.setText(
            f"Published {boundary.boundary_id} from exact governed frame "
            f"{boundary.frame_index}/{boundary.frame_count}."
        )
        self._refresh_boundary_status()
        self._refresh_package_status()
        self._refresh_timed_span_status()

    def _authorize_retry(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        profile = self.profile.currentText()
        authorized_by, accepted = QInputDialog.getText(
            self,
            f"Authorize Additional {profile.title()} Retry",
            "Authorized by (human operator):",
        )
        if not accepted:
            return
        actor = authorized_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Authorize Additional Retry",
                "Authorizing identity is required.",
            )
            return
        reason, accepted = QInputDialog.getMultiLineText(
            self,
            f"Authorize Additional {profile.title()} Retry",
            f"Reason for exceeding the configured {profile} retry limit:",
        )
        if not accepted:
            return
        justification = reason.strip()
        if not justification:
            QMessageBox.warning(self, "Authorize Additional Retry", "A retry reason is required.")
            return
        try:
            status = service.authorize_retry(
                self._selected_task_id,
                authorized_by=actor,
                reason=justification,
                profile=profile,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Authorize Additional Retry", str(exc))
            self._refresh_retry_override_status()
            return
        self._retry_status = status
        self.summary.setText(status.message)
        self._refresh_retry_override_status()
        self._refresh_execution_availability()
        self._refresh_provider_policy_selection()
        self._refresh_package_status()

    def _refresh_timed_span_status(self) -> None:
        self.stage_formation_button.hide()
        if self._selected_task_id is None:
            self._timed_span_status = None
            self._reset_timed_span_status()
            self._update_start_enabled()
            return
        service = self._service_provider()
        if service is None:
            self._timed_span_status = None
            self._reset_timed_span_status()
            self._update_start_enabled()
            return
        try:
            status = service.timed_span_acceptance_status(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self._timed_span_status = None
            self.timed_span_state.setText(f"Timed Span Acceptance: unavailable — {exc}")
            self.timed_span_detail.setText(
                "This backend does not expose Phase 20.18.2.3.6 timed-span orchestration."
            )
            self.run_automated_spans_button.setEnabled(False)
            self.build_span_packages_button.setEnabled(False)
            self.approve_introduction_keyframe_button.setEnabled(False)
            self.assemble_span_outputs_button.setEnabled(False)
            self.record_span_qc_button.setEnabled(False)
            self._update_start_enabled()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self._refresh_injection_candidate()
        self._refresh_identity_candidate()
        self._apply_identity_gate_controls()
        self._update_start_enabled()

    def _render_timed_span_status(self, status: TimedSpanAcceptanceStatus) -> None:
        self.timed_span_state.setText(
            f"Timed Span Acceptance: {status.state.value.upper()} — {status.message}"
        )
        final_frames = (
            str(status.final_frame_count) if status.final_frame_count is not None else "-"
        )
        boundaries = (
            " • ".join(status.boundary_summaries)
            if status.boundary_summaries
            else "no internal introduction boundary"
        )
        final_path = status.final_path or "-"
        self.timed_span_detail.setText(
            f"Spans {status.span_count} • Boundaries {status.boundary_count} • "
            f"Introduction Keyframes {status.approved_keyframe_count}/{status.requirement_count} • "
            f"Visual QC {status.qc_passed_count}/{status.requirement_count} • "
            f"Assembly {'verified' if status.assembly_present else 'pending'} • "
            f"Final frames {final_frames}\n"
            f"Transitions: {boundaries}\n"
            f"Assembled Shot: {final_path}"
        )
        h3_selected = (
            self._provider_policy_profile is not None
            and self._provider_policy_profile.execution_adapter_id
            == "minimax_h3_automated_execution"
        )
        if (
            h3_selected
            and self._selected_task_id
            and status.state is TimedSpanAcceptanceState.PACKAGE_REQUIRED
            and self.profile.currentText() == "production"
        ):
            from vscs.infrastructure.production_execution.h3_corrective_qualification import (
                H3CorrectiveQualificationService,
            )

            self.timed_span_state.setText(
                "Multi-span package required only for span orchestration. Single-span H3 uses separate qualification."
            )
            self.timed_span_detail.setText(
                "Use Review H3 Temporal Visual QC for an eligible single-span candidate."
            )
            try:
                service, backend = self._scheduled_h3()
                summary = H3CorrectiveQualificationService(service, backend).candidate_summary(
                    self._selected_task_id
                )
            except (RuntimeError, ValueError, OSError, AttributeError, KeyError, TypeError) as exc:
                self.timed_span_detail.setText(f"Single-span H3 status unavailable — {exc}")
            else:
                self.timed_span_detail.setText(summary)
        h3_requires_approved_keyframes = h3_selected and bool(
            status.pending_keyframe_requirement_ids
        )
        self.stage_formation_button.setVisible(
            bool(
                h3_requires_approved_keyframes
                and status.span_count == 2
                and status.requirement_count == 1
                and self.profile.currentText() == "production"
            )
        )
        h3_waiting_for_visual_qc = (
            h3_selected and status.assembly_present and bool(status.pending_qc_requirement_ids)
        )
        monolithic_h3 = (
            h3_selected
            and status.state is TimedSpanAcceptanceState.NOT_APPLICABLE
            and status.span_count == 1
            and status.boundary_count == 0
            and status.requirement_count == 0
        )
        automation_ready = (
            (status.applicable or monolithic_h3)
            and (
                monolithic_h3
                or status.state
                in {
                    TimedSpanAcceptanceState.KEYFRAME_REQUIRED,
                    TimedSpanAcceptanceState.OUTPUTS_REQUIRED,
                }
                or (
                    status.state is TimedSpanAcceptanceState.QC_REQUIRED
                    and bool(status.pending_qc_requirement_ids)
                )
            )
            and not h3_requires_approved_keyframes
            and not h3_waiting_for_visual_qc
            and self._automated_span_thread is None
        )
        readiness_ready = (
            self._provider_execution_readiness is not None
            and self._provider_execution_readiness.ready_to_execute
        )
        self.run_automated_spans_button.setEnabled(
            automation_ready and readiness_ready and not monolithic_h3
        )
        self.build_span_packages_button.setEnabled(
            status.applicable
            and status.state is not TimedSpanAcceptanceState.PACKAGE_REQUIRED
            and not status.pending_keyframe_requirement_ids
            and self._automated_span_thread is None
        )
        self.approve_introduction_keyframe_button.setEnabled(
            bool(status.pending_keyframe_requirement_ids) and self._automated_span_thread is None
        )
        self.assemble_span_outputs_button.setEnabled(
            status.applicable
            and status.state is not TimedSpanAcceptanceState.PACKAGE_REQUIRED
            and not status.pending_keyframe_requirement_ids
            and self._automated_span_thread is None
        )
        self.record_span_qc_button.setEnabled(
            status.assembly_present
            and bool(status.pending_qc_requirement_ids)
            and self._automated_span_thread is None
        )

    def _reset_timed_span_status(self) -> None:
        self.stage_formation_button.hide()
        self.timed_span_state.setText("Timed Span Acceptance: -")
        self.timed_span_detail.setText(
            "Compile a dynamic Shot to inspect internal spans and Introduction Keyframes."
        )
        self._identity_candidate = None
        self._injection_candidate = None
        self.injection_candidate_state.setText("Injected Boundary QC: -")
        self.identity_candidate_state.setText("Introduction Identity QC: -")
        self.run_automated_spans_button.setEnabled(False)
        self.view_injection_candidate_button.setEnabled(False)
        self.approve_injection_candidate_button.setEnabled(False)
        self.reject_injection_candidate_button.setEnabled(False)
        self.view_identity_candidate_button.setEnabled(False)
        self.approve_identity_candidate_button.setEnabled(False)
        self.reject_identity_candidate_button.setEnabled(False)
        self.build_span_packages_button.setEnabled(False)
        self.approve_introduction_keyframe_button.setEnabled(False)
        self.assemble_span_outputs_button.setEnabled(False)
        self.record_span_qc_button.setEnabled(False)

    def _apply_identity_gate_controls(self) -> None:
        if self._selected_task_id is None or self._automated_span_thread is not None:
            return
        if (
            self._provider_policy_profile is not None
            and self._provider_policy_profile.execution_adapter_id
            == "minimax_h3_automated_execution"
        ):
            return
        service = self._service_provider()
        if service is None:
            return
        injection_supported = getattr(
            service,
            "introduction_injection_review_supported",
            None,
        )
        if callable(injection_supported) and injection_supported():
            self.approve_introduction_keyframe_button.setEnabled(False)
            return
        try:
            identity_gate_required = service.introduction_identity_gate_required(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception:
            identity_gate_required = False
        if identity_gate_required:
            self.approve_introduction_keyframe_button.setEnabled(False)

    def _refresh_injection_candidate(self) -> None:
        self._injection_candidate = None
        self.injection_candidate_state.setText("Injected Boundary QC: no candidate")
        self.view_injection_candidate_button.setEnabled(False)
        self.approve_injection_candidate_button.setEnabled(False)
        self.reject_injection_candidate_button.setEnabled(False)
        if self._selected_task_id is None or self._automated_span_thread is not None:
            return
        if (
            self._provider_policy_profile is not None
            and self._provider_policy_profile.execution_adapter_id
            == "minimax_h3_automated_execution"
        ):
            self.injection_candidate_state.setText(
                "Injected Boundary QC: not used by selected MiniMax H3 profile"
            )
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            candidate = service.introduction_injection_candidate(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self.injection_candidate_state.setText(f"Injected Boundary QC: unavailable — {exc}")
            return
        self._injection_candidate = candidate
        if candidate is None:
            return
        decision = (
            "REVIEW_REQUIRED"
            if candidate.pending
            else candidate.decision.value.upper()
            if candidate.decision is not None
            else "UNKNOWN"
        )
        asset = candidate.canonical_asset
        region = candidate.injection_region
        references = ", ".join(asset.reference_ids) or "-"
        reference_paths = ", ".join(asset.reference_paths) or "-"
        reference_hashes = ", ".join(asset.reference_sha256) or "-"
        self.injection_candidate_state.setText(
            f"Injected Boundary QC: {decision} • Frame "
            f"{candidate.target_global_frame_index} • Attempt {candidate.attempt_number}\n"
            f"Canonical Asset: {asset.asset_id} ({asset.asset_kind}) • "
            f"Authority: {asset.authority_id}\n"
            f"Canonical Reference(s): {references}\n"
            f"Reference Path(s): {reference_paths}\n"
            f"Reference SHA256: {reference_hashes}\n"
            f"Injection Region: {region.side.value.upper()} • "
            f"{region.normalized_box} • Region Authority: {region.region_id}\n"
            f"Partial first visibility: "
            f"{'required' if region.partial_visibility_required else 'not required'} • "
            f"Max subject scale: {region.max_subject_scale_ratio:.2f}\n"
            f"Source Boundary: {candidate.source_boundary_image_path}\n"
            f"Source SHA256: {candidate.source_boundary_image_sha256}\n"
            f"Request Authority: {candidate.request_id}\n"
            f"Candidate: {candidate.image_path}\n"
            f"Candidate SHA256: {candidate.image_sha256}"
        )
        self.view_injection_candidate_button.setEnabled(True)
        if candidate.pending:
            self.approve_injection_candidate_button.setEnabled(True)
            self.reject_injection_candidate_button.setEnabled(True)
            self.run_automated_spans_button.setEnabled(False)
            self.approve_introduction_keyframe_button.setEnabled(False)

    def _view_injection_candidate(self) -> None:
        candidate = self._injection_candidate
        if candidate is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(candidate.image_path))

    def _approve_injection_candidate(self) -> None:
        if self._selected_task_id is None or self._injection_candidate is None:
            return
        candidate = self._injection_candidate
        if not candidate.pending:
            return
        approved_by, accepted = QInputDialog.getText(
            self,
            "Approve Injected Boundary",
            "Approved by (human operator):",
        )
        if not accepted:
            return
        actor = approved_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Approve Injected Boundary",
                "Human reviewer identity is required.",
            )
            return
        notes, accepted = QInputDialog.getMultiLineText(
            self,
            "Approve Injected Boundary",
            (
                "Review identity, exactly one introduced asset, governed edge placement, "
                "partial first visibility, scale, and scene preservation. Notes (optional):"
            ),
        )
        if not accepted:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.approve_introduction_injection(
                self._selected_task_id,
                requirement_id=candidate.requirement_id,
                approved_by=actor,
                notes=notes.strip(),
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Approve Injected Boundary", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self._refresh_injection_candidate()
        self.summary.setText(
            "Injected boundary approved. Continuing automated target-span rendering."
        )
        if self.run_automated_spans_button.isEnabled():
            self._run_automated_span_orchestration()

    def _reject_injection_candidate(self) -> None:
        if self._selected_task_id is None or self._injection_candidate is None:
            return
        candidate = self._injection_candidate
        if not candidate.pending:
            return
        rejected_by, accepted = QInputDialog.getText(
            self,
            "Reject Injected Boundary",
            "Rejected by (human operator):",
        )
        if not accepted:
            return
        actor = rejected_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Reject Injected Boundary",
                "Human reviewer identity is required.",
            )
            return
        notes, accepted = QInputDialog.getMultiLineText(
            self,
            "Reject Injected Boundary",
            "Reason for rejection:",
        )
        if not accepted:
            return
        reason = notes.strip()
        if not reason:
            QMessageBox.warning(
                self,
                "Reject Injected Boundary",
                "A rejection reason is required.",
            )
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.reject_introduction_injection(
                self._selected_task_id,
                requirement_id=candidate.requirement_id,
                rejected_by=actor,
                notes=reason,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Reject Injected Boundary", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self._refresh_injection_candidate()
        self.summary.setText(
            "Injected boundary rejected. Regenerating a new immutable injection attempt."
        )
        if self.run_automated_spans_button.isEnabled():
            self._run_automated_span_orchestration()

    def _refresh_identity_candidate(self) -> None:
        self._identity_candidate = None
        self.identity_candidate_state.setText("Introduction Identity QC: no candidate")
        self.view_identity_candidate_button.setEnabled(False)
        self.approve_identity_candidate_button.setEnabled(False)
        self.reject_identity_candidate_button.setEnabled(False)
        if self._selected_task_id is None or self._automated_span_thread is not None:
            return
        if (
            self._provider_policy_profile is not None
            and self._provider_policy_profile.execution_adapter_id
            == "minimax_h3_automated_execution"
        ):
            self.identity_candidate_state.setText(
                "Introduction Identity QC: governed Introduction Keyframe approval is required "
                "before MiniMax H3 execution"
            )
            return
        service = self._service_provider()
        if service is None:
            return
        injection_supported = getattr(
            service,
            "introduction_injection_review_supported",
            None,
        )
        if callable(injection_supported) and injection_supported():
            self.identity_candidate_state.setText(
                "Introduction Identity QC: superseded by identity-locked injection authority"
            )
            return
        try:
            candidate = service.introduction_identity_candidate(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self.identity_candidate_state.setText(f"Introduction Identity QC: unavailable — {exc}")
            return
        self._identity_candidate = candidate
        if candidate is None or self._injection_candidate is not None:
            return
        decision = (
            "REVIEW_REQUIRED"
            if candidate.pending
            else candidate.decision.value.upper()
            if candidate.decision is not None
            else "UNKNOWN"
        )
        references = ", ".join(candidate.introduced_reference_ids) or "-"
        reference_paths = ", ".join(candidate.introduced_reference_paths) or "-"
        reference_hashes = ", ".join(candidate.introduced_reference_sha256) or "-"
        self.identity_candidate_state.setText(
            f"Introduction Identity QC: {decision} • Frame "
            f"{candidate.target_global_frame_index} • Attempt {candidate.attempt_number}\n"
            f"Introduced Asset(s): {', '.join(candidate.introduced_asset_ids)} • "
            f"Canonical Reference(s): {references}\n"
            f"Reference Path(s): {reference_paths}\n"
            f"Reference SHA256: {reference_hashes}\n"
            f"Candidate: {candidate.image_path}\n"
            f"Candidate SHA256: {candidate.image_sha256}"
        )
        self.view_identity_candidate_button.setEnabled(True)
        if candidate.pending:
            self.approve_identity_candidate_button.setEnabled(True)
            self.reject_identity_candidate_button.setEnabled(True)
            self.run_automated_spans_button.setEnabled(False)
            self.approve_introduction_keyframe_button.setEnabled(False)

    def _view_identity_candidate(self) -> None:
        candidate = self._identity_candidate
        if candidate is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(candidate.image_path))

    def _approve_identity_candidate(self) -> None:
        if self._selected_task_id is None or self._identity_candidate is None:
            return
        candidate = self._identity_candidate
        if not candidate.pending:
            return
        approved_by, accepted = QInputDialog.getText(
            self,
            "Approve Introduction Identity",
            "Approved by (human operator):",
        )
        if not accepted:
            return
        actor = approved_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Approve Introduction Identity",
                "Human reviewer identity is required.",
            )
            return
        notes, accepted = QInputDialog.getMultiLineText(
            self,
            "Approve Introduction Identity",
            "Identity review notes (optional):",
        )
        if not accepted:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.approve_introduction_identity(
                self._selected_task_id,
                requirement_id=candidate.requirement_id,
                approved_by=actor,
                notes=notes.strip(),
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Approve Introduction Identity", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self._refresh_identity_candidate()
        self.summary.setText(
            "Introduction identity approved. Continuing automated target-span rendering."
        )
        if self.run_automated_spans_button.isEnabled():
            self._run_automated_span_orchestration()

    def _reject_identity_candidate(self) -> None:
        if self._selected_task_id is None or self._identity_candidate is None:
            return
        candidate = self._identity_candidate
        if not candidate.pending:
            return
        rejected_by, accepted = QInputDialog.getText(
            self,
            "Reject Introduction Identity",
            "Rejected by (human operator):",
        )
        if not accepted:
            return
        actor = rejected_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Reject Introduction Identity",
                "Human reviewer identity is required.",
            )
            return
        notes, accepted = QInputDialog.getMultiLineText(
            self,
            "Reject Introduction Identity",
            "Reason for rejection:",
        )
        if not accepted:
            return
        reason = notes.strip()
        if not reason:
            QMessageBox.warning(
                self,
                "Reject Introduction Identity",
                "A rejection reason is required.",
            )
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.reject_introduction_identity(
                self._selected_task_id,
                requirement_id=candidate.requirement_id,
                rejected_by=actor,
                notes=reason,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Reject Introduction Identity", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self._refresh_identity_candidate()
        self.summary.setText(
            "Introduction identity rejected. Regenerating a new governed candidate."
        )
        if self.run_automated_spans_button.isEnabled():
            self._run_automated_span_orchestration()

    def _select_timed_requirement(
        self,
        requirement_ids: tuple[str, ...],
        title: str,
    ) -> str | None:
        if not requirement_ids:
            return None
        if len(requirement_ids) == 1:
            return requirement_ids[0]
        selected, accepted = QInputDialog.getItem(
            self,
            title,
            "Governed requirement:",
            list(requirement_ids),
            0,
            False,
        )
        if not accepted:
            return None
        value = selected.strip()
        return value or None

    def _prepare_formation(self: Any) -> None:
        from vscs.infrastructure.production_execution.h3_progressive import FormationStage

        from .h3_formation_review import review

        try:
            _, backend = self._scheduled_h3()
            if self.profile.currentText() != "production":
                raise ValueError("Select the production profile.")
            stage = FormationStage(backend, self._selected_task_id)
            if stage.complete:
                review(self, stage)
                return
            if (stage.root / "launch.json").exists():
                raise ValueError(
                    "Opening launch already claimed. Inspect provider history before recovery. No automatic retry."
                )
            hardware = stage.service.hardware_readiness()
            first = stage.first
            if not self._confirm_one_use_video_gpu_authorization(
                stage.task,
                "production",
                opening=stage.report,
                detail_text=f"Only frames 0-{first.global_through_frame} ({first.provider_frame_count} native). Stop before the formation. No assembly or approval. {hardware.label()}",
            ):
                return
            thread = QThread(self)
            worker = _AutomatedSpanWorker(lambda: stage.render(hardware, authorized=True))
            worker.moveToThread(thread)
            thread.started.connect(worker.run)
            worker.succeeded.connect(self._formation_ready)
            worker.failed.connect(self._formation_failed)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(self._automated_span_finished)
            thread.finished.connect(thread.deleteLater)
            self._automated_span_thread = thread
            self._automated_span_worker = worker
            self._set_timed_span_controls_busy(True)
            self.summary.setText("Rendering H3 opening only. Wait for the verified boundary.")
            thread.start()
        except Exception as exc:
            QMessageBox.warning(self, "H3 formation", str(exc))

    @Slot(str)
    def _formation_failed(self, message: str) -> None:
        self.summary.setText(
            "H3 opening stopped. Check launch evidence before considering any retry."
        )
        QMessageBox.warning(self, "H3 formation", message)

    @Slot(object)
    def _formation_ready(self, value: object) -> None:
        self._provider_execution_readiness = None
        self.summary.setText(
            "Opening saved. Choose Prepare / Review H3 Formation again to review the introduction without another GPU run."
        )

    def _confirm_one_use_video_gpu_authorization(
        self, task_id: str, profile: str, *, opening: Any = None, detail_text: str = ""
    ) -> bool:
        """Require an exact, copyable, per-attempt phrase before a real provider run."""
        readiness = self._provider_execution_readiness
        if opening is not None:
            readiness = opening
        elif readiness is None or not readiness.ready_to_execute:
            return False
        if readiness is None:
            return False
        phrase = f"AUTHORIZE VIDEO GPU {uuid4().hex}"
        dialog = QDialog(self)
        dialog.setWindowTitle("One-Use Video GPU Authorization")
        layout = QVBoxLayout(dialog)
        detail = QLabel(
            "This will submit real video-generation work to the selected provider. "
            "It may use substantial GPU memory and time. Generated video remains "
            "unapproved until human review.\n\n"
            f"Task: {task_id}\nExecution profile: {profile}\n"
            f"Provider: {readiness.provider_profile_id}\n"
            f"Provider plan: {opening.plan_id if opening is not None else readiness.provider_plan_id}\n{detail_text}\n"
            "Copy the following one-use phrase and paste it into the field below:"
        )
        detail.setWordWrap(True)
        layout.addWidget(detail)
        if opening is not None:
            audit = QTextEdit()
            audit.setReadOnly(True)
            audit.setPlainText(opening.motion_review)
            layout.addWidget(audit)
            dialog.resize(830, 620)
        expected = QLineEdit(phrase)
        expected.setReadOnly(True)
        expected.setToolTip("Select and copy this qualification-specific phrase.")
        layout.addWidget(expected)
        entered = QLineEdit()
        entered.setPlaceholderText("Paste the exact authorization phrase")
        layout.addWidget(entered)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        entered.textChanged.connect(
            lambda value: buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
                value == phrase
            )
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        return dialog.exec() == QDialog.DialogCode.Accepted and entered.text() == phrase

    def _run_automated_span_orchestration(self) -> None:
        if self._selected_task_id is None or self._timed_span_status is None:
            return
        if self._automated_span_thread is not None:
            return
        service = self._service_provider()
        if service is None:
            return
        task_id = self._selected_task_id
        profile = self.profile.currentText()
        authorized = self._provider_execution_readiness
        if authorized is None or (
            authorized.execution_adapter_id == "minimax_h3_automated_execution"
            and authorized.span_count <= 1
        ):
            return
        if not self._confirm_one_use_video_gpu_authorization(task_id, profile):
            return
        thread = QThread(self)
        worker = _AutomatedSpanWorker(
            lambda: service.run_automated_timed_span_orchestration(
                task_id,
                authorized_readiness=authorized,
                profile=profile,
            )
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.succeeded.connect(self._automated_span_succeeded)
        worker.failed.connect(self._automated_span_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._automated_span_finished)
        thread.finished.connect(thread.deleteLater)
        self._automated_span_thread = thread
        self._automated_span_worker = worker
        provider_label = (
            f"{self._provider_policy_profile.model_family} / "
            f"{self._provider_policy_profile.provider_id}"
            if self._provider_policy_profile is not None
            else "backend default"
        )
        self.summary.setText(
            "Automated timed-span orchestration is running through "
            f"{provider_label}. VSCS will preserve governed span, reference, boundary, "
            "and provider-policy authority through final assembly."
        )
        self.timed_span_state.setText(
            "Timed Span Acceptance: AUTOMATION_RUNNING — provider work is in progress."
        )
        self._set_timed_span_controls_busy(True)
        thread.start()

    @Slot(object)
    def _automated_span_succeeded(self, value: object) -> None:
        if not isinstance(value, TimedSpanAcceptanceStatus):
            self._automated_span_failed(
                "Automated orchestration returned an invalid acceptance status."
            )
            return
        self._timed_span_status = value
        self._provider_execution_readiness = None
        self.provider_readiness_state.setText(
            "Provider Readiness: execution completed — revalidate before any rerun"
        )
        self._render_timed_span_status(value)
        if value.state is TimedSpanAcceptanceState.QC_REQUIRED and value.requirement_count == 0:
            self.summary.setText(
                "Governed monolithic H3 output generated and registered as Generated Media. "
                "Inspect the managed video and complete human review in the Generated Media "
                "workspace; no internal timed-span QC is applicable. Do not rerun generation."
            )
        elif value.state is TimedSpanAcceptanceState.QC_REQUIRED:
            self.summary.setText(
                "Automated span rendering, boundary extraction, Introduction Keyframe synthesis "
                "and Shot assembly completed. Review the assembled transition and Record Visual QC."
            )
        else:
            self.summary.setText(
                "Automated timed-span orchestration completed: "
                f"{value.state.value.upper()} — {value.message}"
            )

    @Slot(str)
    def _automated_span_failed(self, message: str) -> None:
        QMessageBox.warning(self, "Automated Span Orchestration", message)
        self.summary.setText(
            "Automated span orchestration stopped safely. No manual image authoring is required "
            "unless you choose the explicit recovery controls below."
        )

    @Slot()
    def _automated_span_finished(self) -> None:
        self._automated_span_thread = None
        self._automated_span_worker = None
        self._set_timed_span_controls_busy(False)
        self._refresh_timed_span_status()

    def _set_timed_span_controls_busy(self, busy: bool) -> None:
        self.stage_formation_button.setEnabled(not busy)
        self.table.setEnabled(not busy)
        self.profile.setEnabled(not busy)
        self.provider_policy.setEnabled(
            not busy and self._selected_task_id is not None and self.provider_policy.count() > 0
        )
        self.validate_provider_readiness_button.setEnabled(
            not busy and self._selected_task_id is not None and self.provider_policy.count() > 0
        )
        self.refresh_button.setEnabled(not busy)
        if busy:
            for button in (
                self.run_automated_spans_button,
                self.view_injection_candidate_button,
                self.approve_injection_candidate_button,
                self.reject_injection_candidate_button,
                self.view_identity_candidate_button,
                self.approve_identity_candidate_button,
                self.reject_identity_candidate_button,
                self.build_span_packages_button,
                self.approve_introduction_keyframe_button,
                self.assemble_span_outputs_button,
                self.record_span_qc_button,
                self.compile_package_button,
                self.start_button,
                self.status_button,
                self.retry_button,
                self.publish_boundary_button,
            ):
                button.setEnabled(False)
            return
        if self._timed_span_status is not None:
            self._render_timed_span_status(self._timed_span_status)
        self._refresh_execution_availability()
        self._refresh_package_status()
        self._refresh_retry_override_status()
        self._refresh_boundary_status()

    def _build_span_packages(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            paths = service.build_timed_span_packages(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Build Span Packages", str(exc))
            self._refresh_timed_span_status()
            return
        self.summary.setText(
            "Built governed timed-span Candidate C packages: "
            + ", ".join(str(path) for path in paths)
        )
        self._refresh_timed_span_status()

    def _approve_introduction_keyframe(self) -> None:
        if self._selected_task_id is None or self._timed_span_status is None:
            return
        requirement_id = self._select_timed_requirement(
            self._timed_span_status.pending_keyframe_requirement_ids,
            "Approve Introduction Keyframe",
        )
        if requirement_id is None:
            return
        image_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select approved Introduction Keyframe",
            "",
            "Images (*.png *.jpg *.jpeg *.webp);;All Files (*)",
        )
        if not image_path:
            return
        source_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select exact preceding internal-boundary frame",
            "",
            "Images (*.png *.jpg *.jpeg *.webp);;All Files (*)",
        )
        if not source_path:
            return
        approved_by, accepted = QInputDialog.getText(
            self,
            "Approve Introduction Keyframe",
            "Approved by (human operator):",
        )
        if not accepted:
            return
        actor = approved_by.strip()
        if not actor:
            QMessageBox.warning(
                self,
                "Approve Introduction Keyframe",
                "Human approval identity is required.",
            )
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.approve_introduction_keyframe(
                self._selected_task_id,
                requirement_id=requirement_id,
                image_path=Path(image_path),
                source_boundary_image_path=Path(source_path),
                approved_by=actor,
                approved_at=datetime.now(UTC).isoformat(),
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Approve Introduction Keyframe", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self.summary.setText(f"Governed Introduction Keyframe approved for {requirement_id}.")

    def _assemble_span_outputs(self) -> None:
        if self._selected_task_id is None or self._timed_span_status is None:
            return
        expected = self._timed_span_status.span_count
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            f"Select {expected} normalized span outputs in governed sequence",
            "",
            "Video (*.mp4 *.mov *.mkv *.webm);;All Files (*)",
        )
        if not paths:
            return
        if len(paths) != expected:
            QMessageBox.warning(
                self,
                "Verify & Assemble Span Outputs",
                f"Select exactly {expected} span output files in governed sequence.",
            )
            return
        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save assembled governed Shot inside the VSCS project",
            "",
            "MP4 Video (*.mp4)",
        )
        if not output_path:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.assemble_timed_span_outputs(
                self._selected_task_id,
                span_paths=tuple(Path(path) for path in paths),
                output_path=Path(output_path),
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Verify & Assemble Span Outputs", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self.summary.setText(f"Verified and assembled {expected} governed span outputs.")

    def _record_span_qc(self) -> None:
        if self._selected_task_id is None or self._timed_span_status is None:
            return
        requirement_id = self._select_timed_requirement(
            self._timed_span_status.pending_qc_requirement_ids,
            "Record Timed Span Visual QC",
        )
        if requirement_id is None:
            return
        dialog = TimedSpanQcDialog(requirement_id, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        (
            absent_before,
            present_from,
            continuity,
            no_unapproved,
            actor,
            notes,
        ) = dialog.values()
        if not actor:
            QMessageBox.warning(
                self,
                "Record Timed Span Visual QC",
                "Human reviewer identity is required.",
            )
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.record_timed_span_qc(
                self._selected_task_id,
                requirement_id=requirement_id,
                absent_before_boundary=absent_before,
                present_from_target_frame=present_from,
                source_continuity_preserved=continuity,
                no_unapproved_assets=no_unapproved,
                approved_by=actor,
                notes=notes,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Record Timed Span Visual QC", str(exc))
            self._refresh_timed_span_status()
            return
        self._timed_span_status = status
        self._render_timed_span_status(status)
        self.summary.setText(
            f"Timed-span visual QC recorded for {requirement_id}: "
            f"{'PASSED' if status.accepted else status.state.value.upper()}."
        )

    def _refresh_telemetry(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            snapshot = service.telemetry(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self.monitor_note.setText(f"Telemetry unavailable: {exc}")
            return
        self._render_telemetry(snapshot)
        if snapshot.live and not snapshot.terminal:
            self._execution_active = True
            if not self._poll_timer.isActive():
                self._poll_timer.start()
        elif not snapshot.live:
            self._poll_timer.stop()

    def _refresh_package_status(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.package_status(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self._package_status = None
            self.package_state.setText(f"Unable to inspect package: {exc}")
            self._update_start_enabled()
            return
        self._package_status = status
        path = str(status.path) if status.path is not None else "-"
        self.package_state.setText(f"{status.state.value.upper()} — {status.message} Path: {path}")
        self._update_start_enabled()

    def _compile_package(self) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            status = service.compile_package(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Prepare Execution Package", str(exc))
            self._refresh_package_status()
            return
        self._package_status = status
        self.package_state.setText(
            f"{status.state.value.upper()} — {status.message} Path: {status.path or '-'}"
        )
        self.summary.setText(
            f"Production Package compiled for {self._candidates[self._selected_task_id].label}."
        )
        self._refresh_execution_availability()
        self._refresh_retry_override_status()
        self._refresh_boundary_status()
        self._refresh_timed_span_status()
        candidate = self._candidates.get(self._selected_task_id)
        if candidate is not None:
            self._render_candidate(candidate)
        self._update_start_enabled()

    def _update_start_enabled(self) -> None:
        h3 = (
            self._provider_policy_profile is not None
            and self._provider_policy_profile.execution_adapter_id
            == "minimax_h3_automated_execution"
        )
        single = h3 and (self._timed_span_status is None or self._timed_span_status.span_count <= 1)
        self.h3_guidance.setVisible(h3)
        self.h3_guidance.setText(
            "Select production for H3. For a continuous single span, go directly to Readiness & Preview. "
            "Use Prepare Execution Package for multiple spans and review the required keyframes."
        )
        self.provider_readiness_state.setVisible(not single)
        for control in self.h3_controls:
            control.setVisible(single)
            control.setEnabled(
                single
                and self.profile.currentText() == "production"
                and bool(self._selected_task_id)
                and not self._execution_active
                and self._automated_span_thread is None
            )
        self.validate_provider_readiness_button.setVisible(not single)
        self.start_button.setVisible(not h3)
        self.run_automated_spans_button.setVisible(not single)
        timed_span_blocks_monolithic_start = (
            self._timed_span_status is not None and self._timed_span_status.applicable
        ) or (
            self._provider_policy_profile is not None
            and self._provider_policy_profile.execution_adapter_id
            == "minimax_h3_automated_execution"
        )
        self.start_button.setEnabled(
            self._selected_task_id is not None
            and self._package_status is not None
            and self._package_status.executable
            and not self._execution_active
            and not timed_span_blocks_monolithic_start
        )

    def _start(self) -> None:
        if not self.start_button.isEnabled():
            return
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        self._execution_active = True
        self._update_start_enabled()
        try:
            result = service.start(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            self._execution_active = False
            self._refresh_retry_override_status()
            self._refresh_package_status()
            QMessageBox.warning(self, "Start Production", str(exc))
            return
        self._execution_active = not result.terminal
        self._render_result(result)
        self._refresh_retry_override_status()
        self._update_start_enabled()
        self.status_button.setEnabled(not result.terminal)
        self._refresh_telemetry()

    def _reconcile(self) -> None:
        self._refresh_execution(show_warning=True)

    def _poll_live_status(self) -> None:
        if not self._execution_active or self._selected_task_id is None:
            self._poll_timer.stop()
            return
        self._refresh_execution(show_warning=False)

    def _refresh_execution(self, *, show_warning: bool) -> None:
        if self._selected_task_id is None:
            return
        service = self._service_provider()
        if service is None:
            return
        try:
            result = service.reconcile(
                self._selected_task_id,
                profile=self.profile.currentText(),
            )
        except Exception as exc:
            if show_warning:
                QMessageBox.warning(self, "Production Execution Status", str(exc))
            else:
                self.monitor_note.setText(f"Automatic monitoring paused: {exc}")
                self._poll_timer.stop()
            return
        self._execution_active = not result.terminal
        self._render_result(result)
        self._refresh_telemetry()
        self._refresh_retry_override_status()
        self._refresh_boundary_status()
        if show_warning:
            self._refresh_package_status()
        self.status_button.setEnabled(not result.terminal)
        if result.terminal:
            self._poll_timer.stop()
            self._update_start_enabled()

    def _render_candidate(self, candidate: ProductionExecutionCandidate) -> None:
        status = self._package_status
        package_text = status.state.value if status is not None else "unknown"
        self.details.setPlainText(
            "\n".join(
                (
                    f"Task ID: {candidate.task_id}",
                    f"Type: {candidate.task_type.value}",
                    f"Production: {candidate.production_id}",
                    f"Episode: {candidate.episode_id}",
                    f"Scene: {candidate.scene_id or '-'}",
                    f"Shot: {candidate.shot_id or '-'}",
                    f"Scheduled Resource: {candidate.resource_id}",
                    f"Queue Entry: {candidate.queue_entry_id}",
                    f"Production Package: {package_text}",
                    f"Profile: {self.profile.currentText()}",
                )
            )
        )

    def _render_result(self, result: ProductionExecutionResult) -> None:
        progress = "-" if result.progress is None else f"{result.progress * 100:.1f}%"
        media = ", ".join(result.generated_media_ids) or "none yet"
        self.summary.setText(
            f"{result.candidate.label}: {result.state.value.upper()} — progress {progress}"
        )
        self.details.setPlainText(
            "\n".join(
                (
                    f"Task ID: {result.candidate.task_id}",
                    f"Profile: {self.profile.currentText()}",
                    f"Provider: {result.provider_id or '-'}",
                    f"Execution ID: {result.execution_id or '-'}",
                    f"Provider Job: {result.provider_job_id or '-'}",
                    f"State: {result.state.value}",
                    f"Progress: {progress}",
                    f"Project Media Output: {result.media_output_directory or '-'}",
                    f"Generated Media: {media}",
                    f"Message: {result.message or '-'}",
                )
            )
        )

    def _render_telemetry(self, snapshot: ProductionTelemetrySnapshot) -> None:
        mode = "LIVE" if snapshot.live else "DURABLE SUMMARY"
        self.monitor_state.setText(f"{mode} — {snapshot.state.value.upper()}")
        if snapshot.progress is None:
            self.overall_progress.setValue(0)
            self.overall_progress.setFormat("Progress unavailable")
        else:
            percent = max(0, min(100, round(snapshot.progress * 100)))
            self.overall_progress.setValue(percent)
            self.overall_progress.setFormat(f"{snapshot.state.value.upper()} — {percent}%")
        self.monitor_stage.setText(snapshot.current_node or snapshot.stage or "-")
        self.monitor_queue.setText(_queue_text(snapshot))
        self.monitor_elapsed.setText(_duration_text(snapshot.elapsed_seconds))
        self.monitor_eta.setText(_duration_text(snapshot.estimated_remaining_seconds))
        self.monitor_provider.setText(snapshot.provider_id or "-")
        self.monitor_prompt.setText(snapshot.provider_job_id or "-")
        self.monitor_health.setText(_health_text(snapshot.provider_healthy, snapshot.live))
        self.monitor_device.setText(_device_text(snapshot.devices))
        if snapshot.step_current is not None and snapshot.step_total is not None:
            percent = round(snapshot.step_current * 100 / snapshot.step_total)
            self.step_progress.setValue(percent)
            self.step_progress.setFormat(
                f"{snapshot.step_current} / {snapshot.step_total} — {percent}%"
            )
        else:
            self.step_progress.setValue(0)
            self.step_progress.setFormat("Detailed step progress unavailable")
        self.monitor_note.setText(snapshot.message)

    def _reset_monitor(self) -> None:
        self.monitor_state.setText("No execution selected.")
        self.overall_progress.setValue(0)
        self.overall_progress.setFormat("No active execution")
        self.step_progress.setValue(0)
        self.step_progress.setFormat("Detailed step progress unavailable")
        self.monitor_stage.setText("-")
        self.monitor_queue.setText("-")
        self.monitor_elapsed.setText("-")
        self.monitor_eta.setText("-")
        self.monitor_provider.setText("-")
        self.monitor_prompt.setText("-")
        self.monitor_health.setText("-")
        self.monitor_device.setText("-")
        self.monitor_note.setText("")


def _duration_text(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _queue_text(snapshot: ProductionTelemetrySnapshot) -> str:
    parts = [snapshot.queue_state]
    if snapshot.queue_position is not None:
        parts.append(f"position {snapshot.queue_position}")
    if snapshot.live:
        parts.append(
            f"running {snapshot.queue_running_count}, pending {snapshot.queue_pending_count}"
        )
    return " — ".join(parts)


def _health_text(healthy: bool | None, live: bool) -> str:
    if not live:
        return "Not live"
    if healthy is True:
        return "Healthy"
    if healthy is False:
        return "Unavailable / unhealthy"
    return "Unknown"


def _device_text(devices: tuple[ProductionDeviceTelemetry, ...]) -> str:
    if not devices:
        return "-"
    device = devices[0]
    used = device.used_memory_bytes
    total = device.total_memory_bytes
    if used is not None and total is not None and total > 0:
        return f"{device.name} — VRAM {_gib(used):.2f} / {_gib(total):.2f} GiB"
    return device.name


def _gib(value: int) -> float:
    return value / (1024**3)
