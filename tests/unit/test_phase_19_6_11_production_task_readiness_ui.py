"""Qt validation for persisted ProductionTask state and readiness controls."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QTabWidget, QTextEdit

from vscs.application.production_tasks import (
    ProductionAuthorityType,
    ProductionCapability,
    ProductionTask,
    ProductionTaskAuthority,
    ProductionTaskState,
    ProductionTaskType,
)
from vscs.application.production_tasks.current_authority import upd_authority_fingerprint
from vscs.application.projects import ProjectService
from vscs.bootstrap import (
    ApplicationContext,
    BootstrapOptions,
    StartupMode,
    build_application_context,
)

_NOW = datetime(2026, 8, 18, 13, 45, tzinfo=UTC)
_SHOT_ID = "EP-001-SCN-001-SHT-001"


@pytest.fixture
def application_context(tmp_path: Path) -> Iterator[ApplicationContext]:
    context = build_application_context(
        BootstrapOptions(
            mode=StartupMode.TEST,
            config_path=tmp_path / "settings.yaml",
            plugin_root=tmp_path / "plugins",
            configure_logging=False,
            discover_plugins=False,
            load_plugins=False,
            validate_environment=False,
        )
    )
    try:
        yield context
    finally:
        context.shutdown()


def _task() -> ProductionTask:
    return ProductionTask(
        task_id="PT-READINESS-001",
        production_id="PROD-READINESS",
        episode_id="EP-001",
        scene_id="SCN-001",
        shot_id=_SHOT_ID,
        task_type=ProductionTaskType.VIDEO_GENERATION,
        authority=ProductionTaskAuthority(
            authority_type=ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION,
            authority_id=f"UPD-{_SHOT_ID}",
            revision=1,
            fingerprint=upd_authority_fingerprint({"production": {"qualification": "readiness"}}),
            approved=True,
            approved_by="planner",
        ),
        capabilities=(ProductionCapability.VIDEO_GENERATION,),
        expected_outputs=("video/shot",),
        state=ProductionTaskState.PLANNED,
        created_at=_NOW,
    )


def _scope_workspace(workspace: object) -> None:
    workspace._selected_shot_id = _SHOT_ID  # type: ignore[attr-defined]
    workspace.production_task_production_id.setText("PROD-READINESS")  # type: ignore[attr-defined]


def test_persisted_task_is_reloaded_into_production_tasks_table(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    _scope_workspace(workspace)
    workspace.production_scheduling.register_compiled_tasks((_task(),))
    workspace._refresh_production_tasks()

    assert workspace.production_task_table.rowCount() == 1
    assert workspace.production_task_table.item(0, 2).text() == "planned"

    second_window = application_context.create_main_window()
    qtbot.addWidget(second_window)  # type: ignore[attr-defined]
    second_workspace = second_window.production_package_workspace
    _scope_workspace(second_workspace)
    second_workspace._refresh_production_tasks()

    assert second_workspace.production_task_table.rowCount() == 1
    assert second_workspace.production_task_table.item(0, 0).text() == "PT-READINESS-001"


def test_compile_persists_task_and_refreshes_readiness_immediately(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    _scope_workspace(workspace)

    workspace._refresh_production_task_context = lambda: None
    workspace._production_task_blocker = lambda: ""
    workspace._production_task_context = lambda: object()
    workspace.production_task_compiler.compile_shot = lambda _shot, _context: (_task(),)

    workspace._compile_production_tasks()

    persisted = workspace.production_scheduling.tasks("PROD-READINESS")
    assert len(persisted) == 1
    assert persisted[0].task_id == "PT-READINESS-001"
    assert workspace.production_task_refresh_readiness_button.isEnabled()
    assert (
        "Authoritative persisted ProductionTask state: planned"
        in workspace.production_task_readiness_status.text()
    )


def test_refresh_task_readiness_updates_authoritative_state_and_table(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    workspace.production_scheduling._current_package = lambda shot: SimpleNamespace(
        shot_id=shot,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={"production": {"qualification": "readiness"}},
    )
    _scope_workspace(workspace)
    workspace.production_scheduling.register_compiled_tasks((_task(),))
    workspace._refresh_production_tasks()

    assert workspace.production_task_refresh_readiness_button.isEnabled()
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.production_task_refresh_readiness_button,
        Qt.MouseButton.LeftButton,
    )

    tasks = workspace.production_scheduling.tasks("PROD-READINESS")
    assert tasks[0].state is ProductionTaskState.READY
    assert workspace.production_task_table.item(0, 2).text() == "ready"
    assert "Current authoritative state: ready" in workspace.production_task_readiness_status.text()


def test_current_shot_compilation_context_inherits_previous_video_task_dependency(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    workspace.production_scheduling._current_package = lambda shot: SimpleNamespace(
        shot_id=shot,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={"production": {"qualification": "readiness"}},
    )

    predecessor = replace(
        _task(),
        task_id="PT-VIDEO-GENERATION-PREVIOUS",
        shot_id="EP-001-SCN-001-SHT-001",
    )
    workspace.production_scheduling.register_compiled_tasks((predecessor,))
    workspace._selected_shot_id = "EP-001-SCN-001-SHT-002"
    workspace.production_task_production_id.setText("PROD-READINESS")
    workspace.packages.current_package = lambda _shot_id: SimpleNamespace(
        continuity={
            "governed": {
                "previous_shot_id": "EP-001-SCN-001-SHT-001",
            },
            "production": {
                "previous_shot_id": "EP-001-SCN-001-SHT-001",
            },
        }
    )

    dependencies, blocker = workspace._production_task_dependencies()

    assert blocker == ""
    assert dependencies == (predecessor.task_id,)


def test_previous_shot_dependency_reads_governed_fallback_when_production_view_missing(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    workspace.production_scheduling._current_package = lambda shot: SimpleNamespace(
        shot_id=shot,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={"production": {"qualification": "readiness"}},
    )

    predecessor = replace(
        _task(),
        task_id="PT-VIDEO-GENERATION-PREVIOUS",
        shot_id="EP-001-SCN-001-SHT-001",
    )
    workspace.production_scheduling.register_compiled_tasks((predecessor,))
    workspace._selected_shot_id = "EP-001-SCN-001-SHT-002"
    workspace.production_task_production_id.setText("PROD-READINESS")
    workspace.packages.current_package = lambda _shot_id: SimpleNamespace(
        continuity={
            "governed": {
                "previous_shot_id": "EP-001-SCN-001-SHT-001",
            }
        }
    )

    dependencies, blocker = workspace._production_task_dependencies()

    assert blocker == ""
    assert dependencies == (predecessor.task_id,)


def test_series_entry_continuity_produces_no_task_dependency(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace

    workspace._selected_shot_id = "EP-001-SCN-001-SHT-001"
    workspace.production_task_production_id.setText("PROD-READINESS")
    workspace.packages.current_package = lambda _shot_id: SimpleNamespace(
        continuity={
            "governed": {"previous_shot_id": ""},
            "production": {"previous_shot_id": ""},
        }
    )

    dependencies, blocker = workspace._production_task_dependencies()

    assert blocker == ""
    assert dependencies == ()


def test_completion_reconciliation_control_enables_only_for_completable_task(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    _scope_workspace(workspace)

    ready = replace(_task(), state=ProductionTaskState.READY)
    workspace.production_scheduling.register_compiled_tasks((ready,))
    workspace._refresh_production_tasks()
    workspace.production_task_table.selectRow(0)
    qapp.processEvents()

    assert workspace.production_task_reconcile_completion_button.isEnabled()
    assert "governed Generated Media" in (
        workspace.production_task_reconcile_completion_button.toolTip()
    )


def test_obsolete_ready_row_is_not_h3_ready_and_current_replacement_is_explicit(
    qtbot: object, qapp: QApplication, tmp_path: Path, application_context: ApplicationContext
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    _scope_workspace(workspace)
    old = replace(_task(), state=ProductionTaskState.READY)
    new_upd = {"production": {"qualification": "new-opening-reference"}}
    new = replace(
        _task(),
        task_id="PT-NEW-OPENING",
        authority=replace(old.authority, fingerprint=upd_authority_fingerprint(new_upd)),
    )
    workspace.production_scheduling._current_package = lambda shot: SimpleNamespace(
        shot_id=shot,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description=new_upd,
    )
    workspace.production_scheduling.register_compiled_tasks((old,))
    workspace._refresh_production_tasks()
    workspace.production_task_table.selectRow(0)
    qapp.processEvents()
    assert workspace.production_task_table.item(0, 2).text() == "ready"
    assert workspace.production_task_table.item(0, 10).text() == "Obsolete"
    assert "Obsolete UPD authority" in workspace.production_task_readiness_status.text()
    assert not workspace.h3_verify_readiness_button.isEnabled()
    assert not workspace.h3_motion_review_button.isEnabled()

    # A successful compile persists the replacement, retaining the old task until
    # the operator explicitly confirms supersession. A blocked compile does not
    # re-register any cached historical table rows.
    workspace._refresh_production_task_context = lambda: None
    workspace._production_task_blocker = lambda: ""
    workspace._production_task_context = lambda: object()
    workspace.production_task_compiler.compile_shot = lambda *_: (new,)
    workspace._compile_production_tasks()
    states = {
        task.task_id: task.state
        for task in workspace.production_scheduling.tasks(old.production_id)
    }
    assert states == {
        old.task_id: ProductionTaskState.READY,
        new.task_id: ProductionTaskState.PLANNED,
    }
    register = workspace.production_scheduling.register_compiled_tasks

    def fail_if_registered(*_args):
        pytest.fail("Blocked compilation must not persist cached historical tasks")

    workspace.production_scheduling.register_compiled_tasks = fail_if_registered
    workspace._production_task_blocker = lambda: "Blocked by current UPD"
    workspace._compile_production_tasks()
    workspace.production_scheduling.register_compiled_tasks = register
    workspace.production_scheduling.supersede_task(
        old.task_id, replacement_task_id=new.task_id, reason="qualified replacement"
    )
    workspace._production_task_refresh_readiness()
    for row in range(workspace.production_task_table.rowCount()):
        if workspace.production_task_table.item(row, 0).text() == new.task_id:
            workspace.production_task_table.selectRow(row)
            assert workspace.production_task_table.item(row, 10).text() == "Current"
            break
    qapp.processEvents()
    assert workspace.h3_verify_readiness_button.isEnabled()
    assert workspace.h3_motion_review_button.isEnabled()
    # The other H3 review controls use the same current/READY gate even
    # when their action tab was not active during the readiness refresh.
    assert workspace.h3_qualify_execution_button.isEnabled()
    assert workspace.h3_corrective_execution_button.isEnabled()
    assert workspace.h3_temporal_qc_button.isEnabled()
    assert workspace.h3_trajectory_review_button.isEnabled()
    assert workspace.h3_multi_anchor_execution_button.isEnabled()
    assert workspace.h3_multi_anchor_qc_button.isEnabled()


def test_h3_motion_review_displays_exact_conditioning_without_live_call(
    qtbot: object,
    tmp_path: Path,
    application_context: ApplicationContext,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from vscs.infrastructure.production_execution import MiniMaxH3AutomatedExecutionService

    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    task = replace(_task(), state=ProductionTaskState.READY)
    workspace._selected_persisted_production_task = lambda: task
    for name, value in (
        ("VSCS_H3_COMFYUI_ENDPOINT", "http://127.0.0.1:8188"),
        ("VSCS_H3_COMFYUI_INPUT_DIR", str(tmp_path)),
        ("VSCS_H3_COMFYUI_OUTPUT_DIR", str(tmp_path)),
    ):
        monkeypatch.setenv(name, value)
    calls = []
    exact = "EXACT COMFYUI TEXT INPUT (node 138)\n<Picture 1> literal prompt"

    def preflight(task_id):
        calls.append(task_id)
        return SimpleNamespace(motion_review=exact)

    def forbidden(*args, **kwargs):
        pytest.fail("Review must not perform live hardware probing or execute a provider job")

    monkeypatch.setattr(
        MiniMaxH3AutomatedExecutionService,
        "from_project_services",
        lambda *args, **kwargs: SimpleNamespace(
            preflight=preflight, hardware_readiness=forbidden, execute=forbidden
        ),
    )

    def inspect(dialog):
        assert "No Generation" in dialog.windowTitle()
        details = dialog.findChild(QTextEdit, "h3_motion_review_details")
        assert details is not None and details.isReadOnly()
        assert details.toPlainText() == exact
        return 0

    monkeypatch.setattr(QDialog, "exec", inspect)
    workspace._verify_h3_operator_readiness(inspect_motion=True)
    assert calls == [task.task_id]
    assert "no provider job submitted" in workspace.production_task_readiness_status.text()


def test_production_task_actions_are_grouped_and_tab_switching_is_read_only(
    qtbot: object,
    qapp: QApplication,
    tmp_path: Path,
    application_context: ApplicationContext,
) -> None:
    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Project", name="Project")
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace
    _scope_workspace(workspace)

    task = replace(_task(), state=ProductionTaskState.COMPLETED)
    historical = replace(_task(), task_id="PT-HISTORICAL", state=ProductionTaskState.SUPERSEDED)
    workspace.production_scheduling.register_compiled_tasks((task, historical))
    workspace._refresh_production_tasks()
    table = workspace.production_task_table
    row = next(
        index for index in range(table.rowCount()) if table.item(index, 0).text() == task.task_id
    )
    table.selectRow(row)

    tabs = workspace.findChild(QTabWidget, "production_task_action_tabs")
    assert tabs is not None
    assert tabs.currentIndex() == 0
    groups = (
        (
            "Task workflow",
            (
                workspace.compile_production_tasks_button,
                workspace.production_task_refresh_readiness_button,
                workspace.production_task_priority_combo,
                workspace.production_task_priority_apply_button,
                workspace.production_task_reconcile_completion_button,
                workspace.episode_shots_complete_button,
            ),
        ),
        (
            "H3 qualification",
            (
                workspace.h3_verify_readiness_button,
                workspace.h3_motion_review_button,
                workspace.h3_qualify_execution_button,
                workspace.h3_temporal_qc_button,
                workspace.h3_corrective_execution_button,
                workspace.h3_trajectory_review_button,
                workspace.h3_multi_anchor_execution_button,
                workspace.h3_multi_anchor_qc_button,
            ),
        ),
        (
            "Recovery and exceptions",
            (
                workspace.production_task_supersede_button,
                workspace.production_task_reconcile_accepted_provider_button,
            ),
        ),
    )
    assert tabs.count() == len(groups)
    assert not tabs.isAncestorOf(table)
    assert not tabs.isAncestorOf(workspace.production_task_readiness_status)

    before = workspace.production_scheduling.tasks(task.production_id)
    status = workspace.production_task_readiness_status.text()
    for index, (title, controls) in enumerate(groups):
        assert tabs.tabText(index) == title
        tabs.setCurrentIndex(index)
        qapp.processEvents()
        for group_index, (_, group_controls) in enumerate(groups):
            for control in group_controls:
                assert tabs.widget(group_index).isAncestorOf(control)
                assert control.isVisibleTo(tabs) == (index == group_index)
        assert table.currentRow() == row
        assert workspace._selected_persisted_production_task().task_id == task.task_id
        assert workspace.production_task_readiness_status.text() == status
        assert workspace.production_scheduling.tasks(task.production_id) == before
        assert all(control.isVisibleTo(tabs) for control in controls)

    # No ability was gained or lost by moving the controls. The terminal task
    # permits idempotent completion only, not H3 generation, recovery or priority.
    assert workspace.production_task_reconcile_completion_button.isEnabled()
    assert not workspace.production_task_priority_apply_button.isEnabled()
    assert not any(control.isEnabled() for control in groups[1][1])
    assert not any(control.isEnabled() for control in groups[2][1])
    tabs.setCurrentIndex(0)
    assert workspace.production_task_reconcile_completion_button.isVisibleTo(tabs)
