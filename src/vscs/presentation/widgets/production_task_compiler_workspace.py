"""ProductionTask compilation UI extension for Phase 19.6.2."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any, cast

from PySide6.QtWidgets import (
    QAbstractItemView,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vscs.application.production_tasks import (
    ProductionTask,
    ProductionTaskCompilationContext,
    ProductionTaskCompilationError,
    ProductionTaskCompilerService,
)
from vscs.application.production_tasks.current_authority import HISTORICAL_TASK_STATES
from vscs.application.universal_production_description_compiler import (
    UniversalProductionDescriptionStatus,
)

_SHOT_HIERARCHY_PATTERN = re.compile(
    r"^(?P<episode>EP-[A-Z0-9]+)-(?P<scene>SCN-[A-Z0-9]+)-(?P<shot>SHT-[A-Z0-9]+)$",
    flags=re.IGNORECASE,
)
_EPISODE_ID_PATTERN = re.compile(r"EP-[A-Z0-9]+", flags=re.IGNORECASE)
_SCENE_ID_PATTERN = re.compile(r"SCN-[A-Z0-9]+", flags=re.IGNORECASE)


def install_production_task_compiler_workspace(workspace_class: type[Any]) -> None:
    """Extend the Production Planning workspace with governed ProductionTask compilation."""
    if getattr(workspace_class, "_production_task_compiler_workspace_installed", False):
        return

    workspace_type: Any = workspace_class
    original_init = workspace_type.__init__
    original_refresh = workspace_type.refresh
    original_selection_changed = workspace_type._selection_changed

    def production_task_init(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        self.production_task_compiler = ProductionTaskCompilerService(
            self.universal_compiler,
            self.packages,
        )
        compiled_production_tasks: dict[str, tuple[ProductionTask, ...]] = {}
        self._compiled_production_tasks = compiled_production_tasks
        self._build_production_tasks_tab()
        self._refresh_production_tasks()
        self._apply_production_planning_refresh_policy()

    def _build_production_tasks_tab(self: Any) -> None:
        tab = QWidget(self.compiler_tabs)
        tab.setObjectName("production_tasks_tab")
        layout = QVBoxLayout(tab)

        group = QGroupBox("Governed Production Tasks", tab)
        group_layout = QVBoxLayout(group)
        guidance = QLabel(
            "Compile tasks from the selected Shot's approved Universal Production Description. "
            "Readiness, scheduling, execution and media completion are separately governed.",
            group,
        )
        guidance.setWordWrap(True)
        group_layout.addWidget(guidance)

        self.production_task_status = QLabel("", group)
        self.production_task_status.setObjectName("production_task_status_label")
        self.production_task_status.setWordWrap(True)
        group_layout.addWidget(self.production_task_status)

        context_group = QGroupBox("Governed compilation context", group)
        context_form = QFormLayout(context_group)
        self.production_task_production_id = QLineEdit(context_group)
        self.production_task_production_id.setObjectName("production_task_production_id")
        self.production_task_episode_id = QLineEdit(context_group)
        self.production_task_episode_id.setObjectName("production_task_episode_id")
        self.production_task_scene_id = QLineEdit(context_group)
        self.production_task_scene_id.setObjectName("production_task_scene_id")
        self.production_task_approved_by = QLineEdit(context_group)
        self.production_task_approved_by.setObjectName("production_task_approved_by")
        self.production_task_authority_revision = QLineEdit(context_group)
        self.production_task_authority_revision.setObjectName("production_task_authority_revision")
        for editor in (
            self.production_task_production_id,
            self.production_task_episode_id,
            self.production_task_scene_id,
            self.production_task_approved_by,
            self.production_task_authority_revision,
        ):
            editor.setReadOnly(True)
        context_form.addRow("Production ID", self.production_task_production_id)
        context_form.addRow("Episode ID", self.production_task_episode_id)
        context_form.addRow("Scene ID", self.production_task_scene_id)
        context_form.addRow("Approved by", self.production_task_approved_by)
        context_form.addRow("UPD authority revision", self.production_task_authority_revision)
        group_layout.addWidget(context_group)

        self.production_task_context_source = QLabel("", group)
        self.production_task_context_source.setObjectName("production_task_context_source_label")
        self.production_task_context_source.setWordWrap(True)
        group_layout.addWidget(self.production_task_context_source)

        self.production_task_actions_layout = QHBoxLayout()
        self.compile_production_tasks_button = QPushButton("Compile Production Tasks", group)
        self.compile_production_tasks_button.setObjectName("compile_production_tasks_button")
        self.production_task_actions_layout.addWidget(self.compile_production_tasks_button)
        self.production_task_actions_layout.addStretch(1)
        group_layout.addLayout(self.production_task_actions_layout)

        self.production_task_table = QTableWidget(0, 11, group)
        self.production_task_table.setObjectName("production_task_table")
        self.production_task_table.setHorizontalHeaderLabels(
            (
                "Task ID",
                "Type",
                "State",
                "Authority Revision",
                "Approved By",
                "Capabilities",
                "Required Inputs",
                "Expected Outputs",
                "Authority Fingerprint",
                "Priority",
                "Authority Freshness",
            )
        )
        self.production_task_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.production_task_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.production_task_table.setAlternatingRowColors(True)
        self.production_task_table.horizontalHeader().setStretchLastSection(True)
        group_layout.addWidget(self.production_task_table, 1)
        layout.addWidget(group, 1)
        self.compiler_tabs.addTab(tab, "Production Tasks")

        self.compile_production_tasks_button.clicked.connect(self._compile_production_tasks)

    def _production_task_shot_id(self: Any) -> str:
        return str(self._selected_shot_id or "").strip().upper()

    def _production_task_context(self: Any) -> ProductionTaskCompilationContext:
        revision_text = self.production_task_authority_revision.text().strip()
        revision = int(revision_text) if revision_text.isdigit() else 0
        return ProductionTaskCompilationContext(
            production_id=self.production_task_production_id.text().strip(),
            episode_id=self.production_task_episode_id.text().strip(),
            scene_id=self.production_task_scene_id.text().strip() or None,
            approved_by=self.production_task_approved_by.text().strip(),
            authority_revision=revision,
        )

    def _refresh_production_task_context(self: Any) -> None:
        shot_id = self._production_task_shot_id()
        production_id = ""
        episode_id = ""
        scene_id = ""
        approved_by = ""
        revision = 0
        sources: list[str] = []
        legacy_fallbacks: list[str] = []

        draft = self.universal_compiler.draft(shot_id) if shot_id else None
        self._identity_error = ""
        approval_lookup = getattr(self.universal_compiler, "approval_provenance", None)
        if draft is not None and callable(approval_lookup):
            try:
                approval = approval_lookup(shot_id)
            except (OSError, RuntimeError, ValueError) as exc:
                self._identity_error = f"Cannot verify UPD approver: {exc}"
                approval = None
            if approval is not None:
                approved_by = str(getattr(approval, "approved_by", "") or "").strip()
                if approved_by:
                    sources.append("current READY UPD approval provenance")

        package = self.packages.current_package(shot_id) if shot_id else None
        if package is not None:
            universal_description = getattr(package, "universal_description", None)
            universal_sources = _nested_governed_sources(universal_description)
            package_sources = (
                *universal_sources,
                getattr(package, "production_review", None),
                universal_description,
                getattr(package, "validation", None),
                getattr(package, "story_context", None),
                getattr(package, "shot", None),
            )
            production_id = _first_governed_value(
                package_sources,
                ("production_id", "project_id"),
            )
            episode_id = _canonical_episode_id(
                _first_governed_value(package_sources, ("episode_id",))
            )
            scene_id = _canonical_scene_id(_first_governed_value(package_sources, ("scene_id",)))
            if not approved_by:
                approved_by = _first_governed_value(
                    package_sources,
                    (
                        "production_review_approved_by",
                        "authority_approved_by",
                        "approved_by",
                    ),
                )
            revision_value = _first_governed_value(
                package_sources,
                ("upd_authority_revision", "authority_revision", "upd_revision"),
            )
            if revision_value.isdigit() and int(revision_value) >= 1:
                revision = int(revision_value)
            if any((production_id, episode_id, scene_id, approved_by, revision)):
                sources.append("current governed Production Package")

        hierarchy = _shot_hierarchy(shot_id)
        if not episode_id and hierarchy is not None:
            episode_id = hierarchy[0]
            sources.append("governed Shot hierarchy")
        if not scene_id and hierarchy is not None:
            scene_id = hierarchy[1]
            if "governed Shot hierarchy" not in sources:
                sources.append("governed Shot hierarchy")

        review_approver = _approved_production_reviewer(self, shot_id)
        if not approved_by and review_approver:
            approved_by = review_approver
            sources.append("current approved Production Review")

        project = getattr(getattr(self, "projects", None), "current_project", None)
        if not production_id and project is not None:
            production_id = str(
                getattr(project, "project_id", "") or getattr(project, "name", "") or ""
            ).strip()
            if production_id:
                legacy_fallbacks.append("Production ID uses current project identity")
        if not approved_by and project is not None:
            approved_by = str(getattr(project, "author", "") or "").strip()
            if approved_by:
                legacy_fallbacks.append("approver uses project author")

        if revision < 1:
            revision = 1
            legacy_fallbacks.append("UPD revision defaults to 1")

        self.production_task_production_id.setText(production_id)
        self.production_task_episode_id.setText(episode_id)
        self.production_task_scene_id.setText(scene_id)
        self.production_task_approved_by.setText("" if self._identity_error else approved_by)
        self.production_task_authority_revision.setText(str(revision))

        source_text = "Derived automatically"
        if sources:
            source_text += " from " + ", ".join(dict.fromkeys(sources))
        source_text += "."
        if legacy_fallbacks:
            source_text += " Legacy compatibility: " + "; ".join(legacy_fallbacks) + "."
        self.production_task_context_source.setText(source_text)

    def _production_task_blocker(self: Any) -> str:
        if getattr(self, "_identity_error", ""):
            return str(self._identity_error)
        shot_id = self._production_task_shot_id()
        if not shot_id:
            return "Select a Shot before compiling ProductionTasks."
        draft = self.universal_compiler.draft(shot_id)
        if draft is None:
            return "No Universal Production Description exists for the selected Shot."
        if draft.status is not UniversalProductionDescriptionStatus.READY:
            return (
                "Universal Production Description must be Ready before ProductionTask compilation."
            )
        if not self.universal_compiler.is_current(draft):
            return "Universal Production Description is stale against current production authority."
        package = self.packages.current_package(shot_id)
        if package is None:
            return "No current Production Package exists for the selected Shot."
        if package.validation.get("universal_description_complete") is not True:
            return (
                "Universal Production Description authority is not compiled in the current package."
            )
        if package.validation.get("cross_authority_consistent") is not True:
            return "Universal Production Description has unresolved cross-authority consistency."
        if not self.production_task_production_id.text().strip():
            return "Governed Production ID is unavailable from the current project or package."
        if not self.production_task_episode_id.text().strip():
            return "Governed Episode ID is unavailable from the current Shot hierarchy or package."
        if not self.production_task_approved_by.text().strip():
            return (
                "UPD approver identity is unavailable from governed authority or project metadata."
            )
        revision = self.production_task_authority_revision.text().strip()
        if not revision.isdigit() or int(revision) < 1:
            return "UPD authority revision is unavailable from governed authority."
        return ""

    def _refresh_production_task_eligibility(self: Any, *_args: Any) -> None:
        blocker = self._production_task_blocker()
        self.compile_production_tasks_button.setEnabled(not blocker)
        if blocker:
            self.production_task_status.setText(blocker)
            return
        shot_id = self._production_task_shot_id()
        tasks = self._compiled_production_tasks.get(shot_id, ())
        if tasks:
            self.production_task_status.setText(
                f"{len(tasks)} ProductionTask(s) compiled for {shot_id}. Recompilation is deterministic "
                "for the same governed authority and context revision."
            )
        else:
            self.production_task_status.setText(
                "Governed compilation context resolved. Ready to compile provider-neutral "
                "ProductionTasks; no execution will be submitted."
            )

    def _compile_production_tasks(self: Any) -> tuple[ProductionTask, ...] | None:
        self._refresh_production_task_context()
        blocker = self._production_task_blocker()
        if blocker:
            self.production_task_status.setText(blocker)
            return None
        shot_id = self._production_task_shot_id()
        try:
            tasks = self.production_task_compiler.compile_shot(
                shot_id,
                self._production_task_context(),
            )
        except (ProductionTaskCompilationError, ValueError) as exc:
            self.production_task_status.setText(str(exc))
            QMessageBox.warning(self, "ProductionTask Compilation", str(exc))
            return None
        self._compiled_production_tasks[shot_id] = tasks
        self._render_production_tasks(tasks)
        self._refresh_production_task_eligibility()
        return cast(tuple[ProductionTask, ...], tasks)

    def _render_production_tasks(self: Any, tasks: tuple[ProductionTask, ...]) -> None:
        self.production_task_table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            scheduling = getattr(self, "production_scheduling", None)
            blocker = scheduling.task_authority_blocker(task) if scheduling is not None else ""
            freshness = (
                "Historical"
                if task.state in HISTORICAL_TASK_STATES
                else "Obsolete"
                if blocker.startswith("Obsolete UPD")
                else "Unavailable"
                if blocker
                else "Current"
                if scheduling is not None
                else "Not verified"
            )
            values = (
                task.task_id,
                task.task_type.value,
                task.state.value,
                str(task.authority.revision),
                task.authority.approved_by or "",
                ", ".join(item.value for item in task.capabilities),
                "\n".join(task.required_inputs),
                "\n".join(task.expected_outputs),
                task.authority.fingerprint,
                task.priority.name,
                freshness,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (2, 10):
                    item.setToolTip(blocker or f"Authority freshness: {freshness}")
                self.production_task_table.setItem(row, column, item)
        self.production_task_table.resizeColumnsToContents()

    def _apply_production_planning_refresh_policy(self: Any) -> None:
        shot_id = self._production_task_shot_id()
        if not shot_id:
            return
        refresh_bindings = (
            ("action_performance", "refresh_source_button"),
            ("asset_compiler", "asset_refresh_button"),
            ("camera_compiler", "camera_refresh_button"),
            ("lighting_compiler", "lighting_refresh_button"),
            ("continuity_compiler", "continuity_refresh_button"),
            ("style_compiler", "style_refresh_button"),
            ("universal_compiler", "universal_refresh_button"),
        )
        for service_name, button_name in refresh_bindings:
            service = getattr(self, service_name, None)
            button = getattr(self, button_name, None)
            if service is None or button is None:
                continue
            draft = service.draft(shot_id)
            if draft is None:
                continue
            status = getattr(getattr(draft, "status", None), "value", "")
            button.setEnabled(status != "ready")

    def _refresh_production_tasks(self: Any) -> None:
        if not hasattr(self, "production_task_table"):
            return
        self._refresh_production_task_context()
        shot_id = self._production_task_shot_id()
        self._render_production_tasks(self._compiled_production_tasks.get(shot_id, ()))
        self._refresh_production_task_eligibility()

    def production_task_refresh(self: Any) -> None:
        original_refresh(self)
        self._refresh_production_tasks()
        self._apply_production_planning_refresh_policy()

    def production_task_selection_changed(self: Any) -> None:
        original_selection_changed(self)
        self._refresh_production_tasks()
        self._apply_production_planning_refresh_policy()

    workspace_type.__init__ = production_task_init
    workspace_type._build_production_tasks_tab = _build_production_tasks_tab
    workspace_type._production_task_shot_id = _production_task_shot_id
    workspace_type._production_task_context = _production_task_context
    workspace_type._refresh_production_task_context = _refresh_production_task_context
    workspace_type._production_task_blocker = _production_task_blocker
    workspace_type._refresh_production_task_eligibility = _refresh_production_task_eligibility
    workspace_type._compile_production_tasks = _compile_production_tasks
    workspace_type._render_production_tasks = _render_production_tasks
    workspace_type._apply_production_planning_refresh_policy = (
        _apply_production_planning_refresh_policy
    )
    workspace_type._refresh_production_tasks = _refresh_production_tasks
    workspace_type.refresh = production_task_refresh
    workspace_type._selection_changed = production_task_selection_changed
    workspace_type._production_task_compiler_workspace_installed = True


def _shot_hierarchy(shot_id: str) -> tuple[str, str] | None:
    match = _SHOT_HIERARCHY_PATTERN.fullmatch(shot_id.strip().upper())
    if match is None:
        return None
    return match.group("episode"), match.group("scene")


def _canonical_episode_id(value: str) -> str:
    match = _EPISODE_ID_PATTERN.search(value.strip().upper())
    return match.group(0) if match is not None else ""


def _canonical_scene_id(value: str) -> str:
    match = _SCENE_ID_PATTERN.search(value.strip().upper())
    return match.group(0) if match is not None else ""


def _approved_production_reviewer(self: Any, shot_id: str) -> str:
    if not shot_id:
        return ""

    legacy_service = getattr(self, "production_review_service", None)
    if legacy_service is not None:
        current_review = getattr(legacy_service, "current_review", None)
        if callable(current_review):
            try:
                review = current_review(shot_id, "production")
            except (OSError, RuntimeError, TypeError, ValueError):
                review = None
            if review is not None:
                status = str(getattr(getattr(review, "status", None), "value", "")).strip().lower()
                if status in {"approved", "approved-for-production"}:
                    reviewer = str(
                        getattr(review, "reviewed_by", "") or getattr(review, "reviewer", "") or ""
                    ).strip()
                    if reviewer:
                        return reviewer

    service = getattr(self, "production_review", None)
    if service is None:
        return ""
    latest_review = getattr(service, "latest_review", None)
    if not callable(latest_review):
        return ""
    try:
        review = latest_review(shot_id)
    except (OSError, RuntimeError, ValueError):
        return ""
    if review is None:
        return ""
    status = str(getattr(getattr(review, "status", None), "value", "")).strip().lower()
    if status not in {"approved", "approved-for-production"}:
        return ""
    return str(getattr(review, "reviewer", "") or getattr(review, "reviewed_by", "") or "").strip()


def _nested_governed_sources(source: Any) -> tuple[dict[str, Any], ...]:
    if not isinstance(source, dict):
        return ()
    nested: list[dict[str, Any]] = []
    for key in ("approval", "production", "governed"):
        value = source.get(key)
        if isinstance(value, dict):
            nested.append(value)
    return tuple(nested)


def _first_governed_value(sources: Iterable[Any], keys: tuple[str, ...]) -> str:
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in keys:
            value = source.get(key)
            if value is not None and str(value).strip():
                return str(value).strip()
    return ""
