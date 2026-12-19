"""Qt acceptance tests for the Phase 19.3.3 governed Shot Planner."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QMessageBox, QPlainTextEdit, QScrollArea

from vscs.application.projects import ProjectService
from vscs.application.shots import ProductionShot, ShotPlanningService
from vscs.application.story import (
    EpisodePlanningService,
    GovernedShotPlanningService,
    ScenePlanningService,
    StoryLifecycleService,
    StoryService,
)
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.presentation.widgets.governed_shot_planner import (
    GovernedShotPlannerDialog,
    ShotPlanEditorDialog,
)


def _options(tmp_path: Path) -> BootstrapOptions:
    return BootstrapOptions(
        mode=StartupMode.TEST,
        config_path=tmp_path / "settings.yaml",
        plugin_root=tmp_path / "plugins",
        configure_logging=False,
        discover_plugins=False,
        load_plugins=False,
        validate_environment=False,
    )


def _planning(tmp_path: Path):
    context = build_application_context(_options(tmp_path))
    projects = context.services.require(ProjectService)
    projects.create(tmp_path / "Demo", name="Demo")
    lifecycle = StoryLifecycleService(projects)
    story = lifecycle.create_story(title="Xorix")
    episodes = EpisodePlanningService(projects, lifecycle)
    episode = episodes.create(
        story_id=story.story_id,
        sequence_number=1,
        title="Arrival",
        story_scope="Arrival in orbit.",
        production_objective="Establish Xorix.",
        target_runtime_seconds=600,
    )
    episode = episodes.mark_ready(episode.episode_id)
    scenes = ScenePlanningService(projects, episodes, StoryService(projects))
    scene = scenes.create(
        episode_id=episode.episode_id,
        sequence_number=1,
        title="Orbital Arrival",
        story_scope="Mauritania settles into orbit.",
        production_objective="Establish planetary scale.",
        target_runtime_seconds=60,
        setting_requirement="Xorix orbit",
        required_events=("Xorix fills the forward view",),
        scene_constraints=("Keep motion physically plausible.",),
    )
    scene = scenes.mark_ready(scene.scene_id)
    legacy = ShotPlanningService(projects)
    shots = GovernedShotPlanningService(projects, scenes, legacy)
    return context, shots, legacy, scene


def test_shot_editor_is_lean_scrollable_and_defers_specialist_decisions(
    qtbot,
    tmp_path: Path,
) -> None:
    context, _shots, _legacy, scene = _planning(tmp_path)
    dialog = ShotPlanEditorDialog(scene, scene.scene_constraints)
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.findChild(QScrollArea, "shotPlanScrollArea") is not None
    inherited = dialog.findChild(QPlainTextEdit, "shotInheritedSceneConstraints")
    assert inherited is not None
    assert inherited.isReadOnly()
    assert "physically plausible" in inherited.toPlainText()
    assert dialog.findChildren(QComboBox) == []
    context.shutdown()


def test_governed_shot_planner_shows_budget_governance_and_legacy_rows(
    qtbot,
    tmp_path: Path,
) -> None:
    context, shots, legacy, scene = _planning(tmp_path)
    shot = shots.create(
        scene_id=scene.scene_id,
        sequence_number=1,
        title="Reveal Xorix",
        narrative_purpose="Reveal planetary scale.",
        production_objective="Orient the audience.",
        target_runtime_seconds=5,
        required_action="Mauritania crosses frame.",
    )
    legacy.save_shot(
        ProductionShot(
            shot_id=f"{scene.scene_id}-SHT-007",
            scene_id=scene.scene_id,
            sequence_number=7,
            title="Legacy reveal",
            description="Legacy Phase 17 shot.",
            estimated_duration_seconds=5.0,
        )
    )

    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.table.rowCount() == 2
    assert "0:05 allocated" in dialog.budget_label.text()
    assert dialog.table.item(1, 3).text() == "Legacy / Inactive"

    dialog.table.selectRow(0)
    qtbot.waitUntil(lambda: dialog.table.currentRow() == 0)
    assert dialog.edit_button.isEnabled()
    assert dialog.ready_button.isEnabled()

    shots.mark_ready(shot.shot_id)
    dialog.refresh()
    dialog.table.selectRow(0)
    qtbot.waitUntil(lambda: dialog.table.currentRow() == 0)
    assert not dialog.edit_button.isEnabled()
    assert dialog.draft_button.isEnabled()

    dialog.table.selectRow(1)
    qtbot.waitUntil(lambda: dialog.table.currentRow() == 1)
    assert not dialog.edit_button.isEnabled()
    assert not dialog.delete_button.isEnabled()
    assert not dialog.ready_button.isEnabled()
    context.shutdown()


def test_governed_shot_planner_exposes_provider_neutral_cinematic_replanning(
    qtbot,
    tmp_path: Path,
) -> None:
    context, shots, _legacy, scene = _planning(tmp_path)
    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.replan_button.objectName() == "hardwareAwareSceneReplan"
    assert dialog.replan_button.isEnabled()
    assert "maximum governed Shot 20s" in dialog.hardware_label.text()
    assert "provider-neutral" in dialog.hardware_label.text()
    assert "Provider direct-generation limits" in dialog.hardware_label.text()
    context.shutdown()


def test_shot_editor_caps_manual_runtime_to_hardware_limit(
    qtbot,
    tmp_path: Path,
) -> None:
    context, _shots, _legacy, scene = _planning(tmp_path)
    dialog = ShotPlanEditorDialog(
        scene,
        scene.scene_constraints,
        maximum_runtime_seconds=7,
    )
    qtbot.addWidget(dialog)

    assert dialog.runtime_spin.maximum() == 7
    context.shutdown()


def test_replan_button_archives_and_replaces_scene_after_human_confirmation(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    context, shots, _legacy, scene = _planning(tmp_path)
    previous = shots.create(
        scene_id=scene.scene_id,
        sequence_number=1,
        title="Legacy governed shot",
        narrative_purpose="Old long-form planning assumption.",
        production_objective="Old objective.",
        target_runtime_seconds=5,
        required_action="Old action.",
    )
    shots.mark_ready(previous.shot_id)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Yes,
    )
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Ok,
    )

    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.replan_button.click()

    current = shots.list_plans(scene_id=scene.scene_id)
    assert len(current) == 3
    assert sum(shot.target_runtime_seconds for shot in current) == 60
    assert all(shot.status.value == "draft" for shot in current)
    assert any(
        path.is_file()
        for path in (tmp_path / "Demo" / "planning" / "shot_plan_history" / scene.scene_id).glob(
            "*.json"
        )
    )
    context.shutdown()


def test_replan_confirmation_uses_button_value_equality(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    context, shots, _legacy, scene = _planning(tmp_path)

    class _YesEquivalent:
        def __eq__(self, other: object) -> bool:
            return other == QMessageBox.StandardButton.Yes

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_args, **_kwargs: _YesEquivalent(),
    )
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Ok,
    )

    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.replan_button.click()

    current = shots.list_plans(scene_id=scene.scene_id)
    assert len(current) == 3
    assert sum(shot.target_runtime_seconds for shot in current) == 60
    context.shutdown()


def test_governed_shot_planner_displays_cinematic_coverage_role_column(
    qtbot,
    tmp_path: Path,
) -> None:
    context, shots, _legacy, scene = _planning(tmp_path)
    shots.create(
        scene_id=scene.scene_id,
        sequence_number=1,
        title="Signal Beat",
        narrative_purpose="Reveal a repeating signal.",
        production_objective="Advance the mystery.",
        target_runtime_seconds=60,
        required_action="Sandra studies the signal while James observes.",
    )
    shots.apply_hardware_aware_replan(scene.scene_id)

    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.table.columnCount() == 8
    assert dialog.table.horizontalHeaderItem(4).text() == "Coverage Role"
    roles = {dialog.table.item(row, 4).text() for row in range(dialog.table.rowCount())}
    assert "Establishing" in roles
    assert "Resolve" in roles
    assert "Detail Insert" in roles or "Primary Subject" in roles
    context.shutdown()


def test_replan_preview_marks_produced_prefix_preserved_before_mutation(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    context, shots, _legacy, scene = _planning(tmp_path)
    shots.create(
        scene_id=scene.scene_id,
        sequence_number=1,
        title="Signal Discovery",
        narrative_purpose="Reveal the signal and command response.",
        production_objective="Advance the anomaly investigation.",
        target_runtime_seconds=60,
        required_action="Sandra studies the signal while James observes.",
    )
    monkeypatch.setattr(shots, "governed_shot_limit_seconds", lambda: 7)
    shots.apply_hardware_aware_replan(scene.scene_id)
    current = list(shots.list_plans(scene_id=scene.scene_id))
    current[1] = replace(
        current[1],
        title="Signal Discovery — Accepted Production Override",
        shot_constraints=tuple(
            constraint
            for constraint in current[1].shot_constraints
            if not constraint.startswith("Preserve semantic source Shot ")
        ),
    )
    shots._write(tuple(current))
    current = shots.list_plans(scene_id=scene.scene_id)

    project = tmp_path / "Demo"
    boundary_path = project / ".vscs" / "governed_shot_boundaries.json"
    boundary_path.parent.mkdir(parents=True, exist_ok=True)
    boundary_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "boundaries": [
                    {"shot_id": current[0].shot_id, "status": "published"},
                ],
            }
        ),
        encoding="utf-8",
    )
    acceptance_path = project / ".vscs" / "timed_span_acceptance.json"
    acceptance_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "assemblies": [{"shot_id": current[1].shot_id}],
                "qc_records": [],
                "qc_invalidations": [],
                "assembly_invalidations": [],
            }
        ),
        encoding="utf-8",
    )

    captured: list[str] = []

    def _question(*args, **kwargs):
        captured.append(str(args[2]))
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(shots, "governed_shot_limit_seconds", lambda: 15)
    monkeypatch.setattr(QMessageBox, "question", _question)

    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.replan_button.click()

    assert len(captured) == 1
    message = captured[0]
    assert "Protected produced Shots: 2" in message
    assert "Regenerated future Shots: 4" in message
    assert "Governed cinematic Shot maximum: 15s" in message
    assert "001 —" in message and "PRESERVED" in message
    assert "002 —" in message and "PRESERVED" in message
    assert "003 —" in message and "REGENERATED" in message
    assert shots.list_plans(scene_id=scene.scene_id) == current
    context.shutdown()


def test_shot_planner_uses_shared_hardware_observation_without_replanning(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    from datetime import UTC, datetime

    from vscs.infrastructure.configuration import hardware_observation as module
    from vscs.infrastructure.configuration.hardware_observation import (
        GraphicsDevice,
        GraphicsInventory,
        HardwareObservation,
        HardwareObservationService,
    )

    context, shots, _legacy, scene = _planning(tmp_path)
    service = context.services.require(HardwareObservationService)
    shots.hardware_observation = service
    device = GraphicsDevice("RTX 5060 Ti", 16 * 1024**3, 14 * 1024**3)

    def observe(endpoint):
        return HardwareObservation(
            endpoint, datetime.now(UTC), GraphicsInventory((device,)), GraphicsInventory((device,))
        )

    monkeypatch.setattr(module, "observe_hardware", observe)
    dialog = GovernedShotPlannerDialog(shots, scene)
    qtbot.addWidget(dialog)
    dialog.show()
    before = shots.list_plans(scene_id=scene.scene_id)
    assert service.request_refresh()
    qtbot.waitUntil(lambda: "RTX 5060 Ti" in dialog.hardware_label.text(), timeout=5000)
    assert "maximum governed Shot 20s" in dialog.hardware_label.text()
    assert shots.list_plans(scene_id=scene.scene_id) == before
    assert not (shots.projects.project_directory / shots.HARDWARE_CAPABILITY_FILE).exists()
    dialog.close()
    context.shutdown()
