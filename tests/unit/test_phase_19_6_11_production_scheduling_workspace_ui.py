"""Qt coverage for Phase 19.6.11 Production Scheduling UI."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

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

_NOW = datetime(2026, 8, 18, 11, 15, tzinfo=UTC)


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
        task_id="PT-UI-001",
        production_id="PROD-UI",
        episode_id="EP-001",
        scene_id="SCN-001",
        shot_id="SHT-001",
        task_type=ProductionTaskType.VIDEO_GENERATION,
        authority=ProductionTaskAuthority(
            authority_type=ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION,
            authority_id="UPD-UI-001",
            revision=1,
            fingerprint=upd_authority_fingerprint({"production": {"qualification": "scheduling"}}),
            approved=True,
            approved_by="planner",
        ),
        capabilities=(ProductionCapability.VIDEO_GENERATION,),
        expected_outputs=("video/shot",),
        state=ProductionTaskState.PLANNED,
        created_at=_NOW,
    )


def test_production_planning_installs_scheduling_tab(
    qtbot: object,
    qapp: QApplication,
    application_context: ApplicationContext,
) -> None:
    window = application_context.create_main_window()
    qtbot.addWidget(window)  # type: ignore[attr-defined]
    workspace = window.production_package_workspace

    labels = [
        workspace.compiler_tabs.tabText(index) for index in range(workspace.compiler_tabs.count())
    ]

    assert "Scheduling" in labels
    assert workspace.findChild(QWidget, "production_scheduling_tab") is not None
    scroll = workspace.findChild(QScrollArea, "production_scheduling_scroll_area")
    assert scroll is not None
    assert scroll.widgetResizable()
    assert workspace.production_scheduling_status is not None
    assert not workspace.scheduling_create_revision_button.isEnabled()
    assert not workspace.scheduling_approve_button.isEnabled()
    assert not workspace.scheduling_compile_queue_button.isEnabled()


def test_session_resource_and_worker_forms_restore_registered_values(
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
    workspace.production_task_production_id.setText("PROD-UI")

    workspace.scheduling_resource_id.setText("LOCAL-GPU-01")
    workspace.scheduling_resource_capabilities.choose([ProductionCapability.VIDEO_GENERATION])
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_register_resource_button,
        Qt.MouseButton.LeftButton,
    )

    workspace.scheduling_worker_id.setText("LOCAL-WORKER-01")
    workspace.scheduling_worker_resource_id.setCurrentText("LOCAL-GPU-01")
    workspace.scheduling_worker_capabilities.choose([ProductionCapability.VIDEO_GENERATION])
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_register_worker_button,
        Qt.MouseButton.LeftButton,
    )

    workspace.scheduling_resource_id.clear()
    workspace.scheduling_resource_capabilities.clear()
    workspace.scheduling_worker_id.clear()
    workspace.scheduling_worker_resource_id.clear()
    workspace.scheduling_worker_capabilities.clear()
    workspace._refresh_production_scheduling()

    assert workspace.scheduling_resource_id.text() == "LOCAL-GPU-01"
    assert workspace.scheduling_resource_capabilities.selected() == "video_generation"
    assert workspace.scheduling_worker_id.text() == "LOCAL-WORKER-01"
    assert workspace.scheduling_worker_resource_id.currentText() == "LOCAL-GPU-01"
    assert workspace.scheduling_worker_capabilities.selected() == "video_generation"


def test_operator_can_review_schedule_and_compile_queue_without_execution(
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
    workspace.production_task_production_id.setText("PROD-UI")
    workspace._refresh_production_scheduling()

    workspace.scheduling_resource_id.setText("GPU-01")
    workspace.scheduling_resource_capabilities.choose([ProductionCapability.VIDEO_GENERATION])
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_register_resource_button,
        Qt.MouseButton.LeftButton,
    )
    assert workspace.scheduling_resource_table.rowCount() == 1

    workspace.production_scheduling._current_package = lambda shot: SimpleNamespace(
        shot_id=shot,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={"production": {"qualification": "scheduling"}},
    )
    workspace.production_scheduling.register_compiled_tasks((_task(),))
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_refresh_readiness_button,
        Qt.MouseButton.LeftButton,
    )
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_create_revision_button,
        Qt.MouseButton.LeftButton,
    )

    assert workspace.scheduling_schedule_table.rowCount() == 1
    assert workspace.scheduling_approve_button.isEnabled()
    assert not workspace.scheduling_compile_queue_button.isEnabled()

    assert "1 assigned" in workspace.scheduling_review_notes.toPlainText()
    assert "GPU-01" in workspace.scheduling_review_notes.toPlainText()
    workspace.scheduling_reviewer.setEditText("operator")
    workspace.scheduling_review_notes.setPlainText(
        "Reviewed task priority and resource assignment."
    )
    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_approve_button,
        Qt.MouseButton.LeftButton,
    )

    assert "approved" in workspace.scheduling_review_status.text().lower()
    assert workspace.scheduling_compile_queue_button.isEnabled()

    qtbot.mouseClick(  # type: ignore[attr-defined]
        workspace.scheduling_compile_queue_button,
        Qt.MouseButton.LeftButton,
    )

    assert workspace.scheduling_queue_table.rowCount() == 1
    assert (
        "external execution has not started"
        in workspace.production_scheduling_status.text().lower()
    )
    queue = workspace.production_scheduling.queue("PROD-UI")
    assert queue is not None
    assert queue.entries[0].state.value == "ready"


def test_automatic_scheduling_suggestions_are_editable_and_side_effect_free(
    qtbot, tmp_path, application_context
):
    from dataclasses import replace

    from vscs.presentation.widgets import scheduling_assistance as assist

    projects = application_context.services.require(ProjectService)
    projects.create(tmp_path / "Auto", name="Auto")
    window = application_context.create_main_window()
    qtbot.addWidget(window)
    w = window.production_package_workspace
    w.production_task_production_id.setText("PROD-UI")
    service = w.production_scheduling
    service._current_package = lambda shot: SimpleNamespace(
        shot_id=shot,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={"production": {"qualification": "scheduling"}},
    )
    service.register_compiled_tasks((replace(_task(), state=ProductionTaskState.READY),))
    device = SimpleNamespace(name="NVIDIA GeForce RTX 5060 Ti", total_bytes=16 * 2**30)
    w.scheduling_hardware = SimpleNamespace(
        snapshot=lambda: SimpleNamespace(local=SimpleNamespace(devices=(device,)))
    )
    assist.suggestions(w)
    assert w.scheduling_resource_id.text() == "GPU-RTX5060TI-01"
    assert w.scheduling_resource_capabilities.selected() == "video_generation"
    assert service.resources() == ()
    assert service.latest_schedule("PROD-UI") is None
    w.scheduling_resource_capabilities.choices[ProductionCapability.IMAGE_GENERATION].trigger()
    assert w.scheduling_resource_capabilities.selected() == "image_generation, video_generation"
    w.scheduling_register_resource_button.click()
    assert len(service.resources()) == 1
    assert w.scheduling_worker_resource_id.currentText() == "GPU-RTX5060TI-01"
    assert w.scheduling_worker_capabilities.selected() == "image_generation, video_generation"
    assert not w.scheduling_worker_capabilities.choices[ProductionCapability.DELIVERY].isEnabled()
    assert not service.workers()
    w.add_resource.click()
    assert w.scheduling_resource_id.text() == "GPU-RTX5060TI-02"
    w.scheduling_create_revision_button.click()
    assert "SHT-001" in w.scheduling_review_notes.toPlainText()
    w.scheduling_review_notes.setPlainText("Private draft")
    w._refresh_production_scheduling()
    assert w.scheduling_review_notes.toPlainText() == "Private draft"
    w.scheduling_create_revision_button.click()
    assert "Private draft" not in w.scheduling_review_notes.toPlainText()
    assert service.queue("PROD-UI") is None


def test_worker_and_resource_ids_are_collision_safe():
    from vscs.presentation.widgets.scheduling_assistance import next_id

    assert next_id("WORKER-GPU", ["worker-gpu-01", "WORKER-GPU-02"]) == "WORKER-GPU-03"
