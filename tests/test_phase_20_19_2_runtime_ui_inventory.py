"""Phase 20.19.2: inspect the fully installed GUI, not base shell alone."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.presentation.runtime_ui_inventory import (
    collect_runtime_ui_inventory,
    write_runtime_ui_inventory,
)


def test_inventory_includes_dynamic_story_and_planning_workspaces(
    qtbot: object, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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
        window = context.create_main_window()
        qtbot.addWidget(window)  # type: ignore[attr-defined]
        menu = window.menuBar().addMenu("Inventory test")
        nested = menu.addMenu("Nested")
        called: list[bool] = []
        action = nested.addAction("Do not invoke")
        action.triggered.connect(lambda: called.append(True))
        inventory = collect_runtime_ui_inventory(window)
        assert called == []
        workspaces = inventory["workspaces"]
        by_name = {row["name"]: row for row in workspaces}
        assert len(workspaces) == window.content_stack.count()
        assert by_name["Story"]["placeholder"] is False
        assert by_name["Production Planning"]["placeholder"] is False
        assert "View" in {menu["name"] for menu in inventory["menus"]}
        assert "Assets" in inventory["duplicate_menu_workspace_labels"]
        assert inventory["provider_called"] is False
        assert inventory["project_path_recorded"] is False
        assert inventory["schema_version"] == "1.1"
        assert inventory["flat_navigation_controller_hidden"] is True
        assert inventory["unopened_dialogs_included"] is False

        tree = {item["text"]: item for item in inventory["visible_navigation"]["items"]}
        assert "Production Packages" in tree
        assert "Production Planning" not in tree
        story = {item["text"]: item for item in tree["Story"]["children"]}
        automation = {item["text"]: item for item in story["Automation"]["children"]}
        assert automation["Planning Proposals"]["action_key"] == "story.planning_proposals"
        canonical = {item["text"]: item for item in story["Canonical Library"]["children"]}
        assert canonical["Import XPD Library…"]["action_key"] == "story.import_xpd"

        menus = {menu["name"]: menu for menu in inventory["menus"]}
        assert menus["Inventory test"]["entries"][0]["entries"][0]["text"] == "Do not invoke"
        controls = {entry["index"]: entry for entry in inventory["workspace_controls"]}
        packages = controls[by_name["Production Planning"]["index"]]
        assert any(
            page["label"] == "Production Tasks"
            for tabs in packages["tabs"]
            for page in tabs["pages"]
        )
        execution = controls[by_name["Production Execution"]["index"]]
        assert not any(
            button["object_name"] == "h3_verify_readiness_button" for button in packages["buttons"]
        )
        h3 = next(
            button
            for button in execution["buttons"]
            if button["object_name"] == "h3_verify_readiness_button"
        )
        assert any("Readiness" in title for title in h3["tab_path"])
        assert "Production Tasks" not in h3["tab_path"]
        assembly = controls[by_name["Episode Assembly"]["index"]]
        obsolete = next(
            button
            for button in assembly["buttons"]
            if button["object_name"] == "episodeDeclareComplete"
        )
        assert obsolete["enabled"] is False

        path = write_runtime_ui_inventory(window, tmp_path / "inventory.json")
        assert json.loads(path.read_text(encoding="utf-8"))["workspaces"] == workspaces
        with pytest.raises(FileExistsError):
            write_runtime_ui_inventory(window, path)

        project = tmp_path / "project"
        (project / ".vscs").mkdir(parents=True)
        with pytest.raises(ValueError, match="outside VSCS project"):
            write_runtime_ui_inventory(window, project / "inventory.json")
        assert not (project / "inventory.json").exists()

        with monkeypatch.context() as patch:
            patch.setattr(type(window.projects), "is_project_open", property(lambda _self: True))
            with pytest.raises(ValueError, match="Close the project"):
                write_runtime_ui_inventory(window, tmp_path / "active.json")
        assert not (tmp_path / "active.json").exists()
    finally:
        context.shutdown()


def test_inventory_does_not_activate_menu_actions(
    qtbot: object, qapp: QApplication, tmp_path: Path
) -> None:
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
        window = context.create_main_window()
        qtbot.addWidget(window)  # type: ignore[attr-defined]
        before = window.navigation.currentRow()
        first = collect_runtime_ui_inventory(window)
        second = collect_runtime_ui_inventory(window)
        assert first == second
        assert window.navigation.currentRow() == before
        assert context.services.require(type(window.projects)).is_project_open is False
    finally:
        context.shutdown()
