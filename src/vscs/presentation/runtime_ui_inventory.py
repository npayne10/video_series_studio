"""Read-only inventory of the *instantiated* VSCS desktop window.

Call only after ApplicationContext.create_main_window() has installed runtime
extensions. This module never invokes actions, edits projects, or calls providers.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractButton,
    QMenu,
    QStackedWidget,
    QTabWidget,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from vscs.presentation.widgets.story_hierarchical_navigation import ACTION_ROLE, SECTION_ROLE

if TYPE_CHECKING:
    from vscs.presentation.windows.main_window import MainWindow


def _menu_entries(menu: QMenu) -> list[dict[str, Any]]:
    """Inspect nested menu entries without triggering or opening any action."""
    entries: list[dict[str, Any]] = []
    for action in menu.actions():
        submenu = action.menu()
        entry = {
            "text": action.text().replace("&", ""),
            "object_name": action.objectName(),
            "enabled": action.isEnabled(),
            "visible": action.isVisible(),
            "separator": action.isSeparator(),
            "has_submenu": submenu is not None,
            "entries": _menu_entries(submenu) if isinstance(submenu, QMenu) else [],
        }
        entries.append(entry)
    return entries


def _navigation_item(item: QTreeWidgetItem | None) -> dict[str, Any]:
    if item is None:
        raise RuntimeError("Missing hierarchical navigation item.")
    section_index = item.data(0, SECTION_ROLE)
    action_key = item.data(0, ACTION_ROLE)
    return {
        "text": item.text(0),
        "section_index": section_index if isinstance(section_index, int) else None,
        "action_key": action_key if isinstance(action_key, str) else None,
        "selectable": bool(item.flags() & Qt.ItemFlag.ItemIsSelectable),
        "enabled": not item.isDisabled(),
        "hidden": item.isHidden(),
        "expanded": item.isExpanded(),
        "children": [_navigation_item(item.child(i)) for i in range(item.childCount())],
    }


def _workspace_controls(widget: QWidget) -> dict[str, Any]:
    """Record existing labelled controls; never read edit values or open dialogs."""
    tab_widgets = widget.findChildren(QTabWidget)
    tabs = [
        {
            "object_name": tab_widget.objectName(),
            "current_index": tab_widget.currentIndex(),
            "pages": [
                {
                    "label": tab_widget.tabText(i),
                    "enabled": tab_widget.isTabEnabled(i),
                    "visible": tab_widget.isTabVisible(i),
                }
                for i in range(tab_widget.count())
            ],
        }
        for tab_widget in tab_widgets
    ]
    buttons: list[dict[str, Any]] = []
    for button in widget.findChildren(QAbstractButton):
        if not button.objectName() and not button.text():
            continue
        tab_path: list[str] = []
        for tab_widget in tab_widgets:
            for i in range(tab_widget.count()):
                page = tab_widget.widget(i)
                if page is not None and page.isAncestorOf(button):
                    tab_path.append(tab_widget.tabText(i))
        buttons.append(
            {
                "label": button.text(),
                "object_name": button.objectName(),
                "widget_type": type(button).__name__,
                "enabled": button.isEnabled(),
                "explicitly_hidden": button.isHidden(),
                "visible_to_workspace": button.isVisibleTo(widget),
                "tab_path": tab_path,
            }
        )
    return {"tabs": tabs, "buttons": buttons}


def collect_runtime_ui_inventory(window: MainWindow) -> dict[str, Any]:
    """Record the no-project runtime structure without activating controls."""
    if window.projects.is_project_open:
        raise ValueError("Close the project before collecting a runtime UI inventory.")
    stack = window.content_stack
    navigation = window.navigation
    if not isinstance(stack, QStackedWidget):
        raise TypeError("Main window has no QStackedWidget content_stack")
    workspaces: list[dict[str, Any]] = []
    workspace_controls: list[dict[str, Any]] = []
    for index in range(stack.count()):
        widget = stack.widget(index)
        if widget is None:
            raise RuntimeError(f"Missing stacked widget at index {index}")
        item = navigation.item(index) if index < navigation.count() else None
        workspace_controls.append({"index": index, **_workspace_controls(widget)})
        workspaces.append(
            {
                "index": index,
                "name": item.text() if item is not None else None,
                "widget_type": type(widget).__name__,
                "widget_module": type(widget).__module__,
                "object_name": widget.objectName(),
                "placeholder": widget.objectName().endswith("Placeholder"),
                "enabled": widget.isEnabled(),
            }
        )
    menus: list[dict[str, Any]] = []
    for menu_action in window.menuBar().actions():
        menu = menu_action.menu()
        if not isinstance(menu, QMenu):
            continue
        menus.append({"name": menu.title().replace("&", ""), "entries": _menu_entries(menu)})
    visible_navigation: dict[str, Any]
    dock_widget = window.navigation_dock.widget()
    if isinstance(dock_widget, QTreeWidget):
        visible_navigation = {
            "widget_type": type(dock_widget).__name__,
            "object_name": dock_widget.objectName(),
            "items": [
                _navigation_item(dock_widget.topLevelItem(i))
                for i in range(dock_widget.topLevelItemCount())
            ],
        }
    else:
        visible_navigation = {
            "widget_type": type(dock_widget).__name__,
            "object_name": dock_widget.objectName() if dock_widget is not None else "",
            "items": [],
        }
    toolbar_actions: list[str] = []
    for toolbar in window.findChildren(QToolBar):
        for action in toolbar.actions():
            if isinstance(action, QAction) and not action.isSeparator():
                toolbar_actions.append(action.text().replace("&", ""))
    workspace_names = {str(row["name"]) for row in workspaces}
    duplicates = sorted(
        {
            str(entry["text"])
            for menu in menus
            for entry in menu["entries"]
            if entry["text"] in workspace_names
        }
    )
    return {
        "schema_version": "1.1",
        "phase": "20.19.2",
        "source": "instantiated_main_window_after_dynamic_installation",
        "project_path_recorded": False,
        "provider_called": False,
        "window_type": type(window).__name__,
        "window_title": window.windowTitle(),
        "workspaces": workspaces,
        "visible_navigation": visible_navigation,
        "flat_navigation_controller_hidden": navigation.isHidden(),
        "workspace_controls": workspace_controls,
        "scope": "no_project_instantiated_controls_only",
        "unopened_dialogs_included": False,
        "menus": menus,
        "toolbar_actions": toolbar_actions,
        "duplicate_menu_workspace_labels": duplicates,
    }


def write_runtime_ui_inventory(window: MainWindow, output: Path) -> Path:
    """Write a new file outside project directories; never overwrite existing evidence."""
    inventory = collect_runtime_ui_inventory(window)
    target = output.expanduser().resolve(strict=False)
    if any((parent / ".vscs").is_dir() for parent in target.parents):
        raise ValueError("Choose an inventory destination outside VSCS project directories.")
    with target.open("x", encoding="utf-8") as handle:
        json.dump(inventory, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return target


def main() -> int:
    """Build a test-mode isolated UI graph; no real project is opened."""
    from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context

    parser = argparse.ArgumentParser(description="VSCS read-only runtime UI inventory")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    owned_app = app is None
    if owned_app:
        app = QApplication([])
    with TemporaryDirectory(prefix="vscs-ui-audit-") as temporary:
        context = build_application_context(
            BootstrapOptions(
                mode=StartupMode.TEST,
                config_path=Path(temporary) / "settings.yaml",
                plugin_root=Path(temporary) / "plugins",
                configure_logging=False,
                discover_plugins=False,
                load_plugins=False,
                validate_environment=False,
            )
        )
        try:
            window = context.create_main_window()
            try:
                path = write_runtime_ui_inventory(window, args.output)
                print(
                    json.dumps(
                        {
                            "status": "INVENTORY_CREATED_NO_PROVIDER_SUBMISSION",
                            "path": str(path),
                        }
                    )
                )
            finally:
                window.close()
        finally:
            context.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
