"""Scheduling suggestions. Only explicit registration and review persist decisions."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMenu, QPushButton, QWidget

from vscs.application.production_tasks import ProductionCapability, ProductionTaskState
from vscs.infrastructure.configuration.hardware_observation import HardwareObservationService


def next_id(prefix: str, used: Iterable[str]) -> str:
    taken = {value.upper() for value in used}
    number = 1
    while f"{prefix}-{number:02}" in taken:
        number += 1
    return f"{prefix}-{number:02}"


def device_prefix(name: str) -> str:
    model = re.search(r"(?:RTX|GTX)\s*\d{3,4}(?:\s*TI)?(?:\s*SUPER)?", name.upper())
    slug = re.sub("[^A-Z0-9]", "", model.group() if model else name.upper())
    return "GPU-" + (slug[:36] or "LOCAL")


class Capabilities(QPushButton):
    """Checkable menu exposing only supported enum values."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        menu = QMenu(self)
        self.setMenu(menu)
        self.choices = {
            item: menu.addAction(item.value.replace("_", " ").title())
            for item in ProductionCapability
        }
        for action in self.choices.values():
            action.setCheckable(True)
            action.triggered.connect(self._display)
        self.clear()

    def selected(self) -> str:
        return ", ".join(
            sorted(item.value for item, action in self.choices.items() if action.isChecked())
        )

    def _display(self) -> None:
        labels = [action.text() for action in self.choices.values() if action.isChecked()]
        self.setText(
            ", ".join(labels)
            if len(labels) <= 3 and labels
            else f"{len(labels)} capabilities"
            if labels
            else "Select capabilities…"
        )
        self.setToolTip(self.selected() or "Select one or more capabilities.")

    def choose(
        self,
        values: Iterable[ProductionCapability],
        allowed: Iterable[ProductionCapability] = tuple(ProductionCapability),
    ) -> None:
        selected = set(values)
        available = set(allowed)
        for item, action in self.choices.items():
            action.setEnabled(item in available)
            action.setChecked(item in selected and item in available)
        self._display()

    def clear(self) -> None:
        self.choose(())


def review_key(w: Any, snapshot: Any) -> tuple[object, ...]:
    return (
        w.projects.project_directory,
        w._scheduling_production_id(),
        snapshot.schedule_id,
        snapshot.revision,
        snapshot.fingerprint,
    )


def draft_review(w: Any, snapshot: Any) -> None:
    key = review_key(w, snapshot)
    if w.review_key == key:
        return
    w.review_key = key
    w.scheduling_reviewer.clear()
    suggested = w.production_task_approved_by.text().strip()
    if suggested:
        w.scheduling_reviewer.addItem(suggested)
    w.scheduling_reviewer.setEditText(w.session_reviewer or suggested)
    tasks = {
        task.task_id: task for task in w.production_scheduling.tasks(w._scheduling_production_id())
    }
    lines = [
        f"{key[1]} • Schedule revision {snapshot.revision} • {len(snapshot.schedule.assignments)} assigned, {len(snapshot.schedule.deferrals)} deferred."
    ]
    for assignment in snapshot.schedule.assignments:
        task = tasks.get(assignment.task_id)
        shot = task.shot_id if task and task.shot_id else assignment.task_id
        capabilities = ", ".join(sorted(item.value for item in assignment.required_capabilities))
        lines.append(
            f"{shot} → {assignment.resource_id} ({assignment.priority.name}, {capabilities})"
        )
    for deferred in snapshot.schedule.deferrals:
        lines.append(f"{deferred.task_id} deferred — {deferred.reason.value}")
    lines.append("Provider readiness and execution require separate checks.")
    w.review_draft = "\n".join(lines)
    w.scheduling_review_notes.setPlainText(w.review_draft)


def resource_changed(w: Any) -> None:
    selected = w.scheduling_worker_resource_id.currentText()
    caps: frozenset[ProductionCapability] = next(
        (r.capabilities for r in w.production_scheduling.resources() if r.resource_id == selected),
        frozenset(),
    )
    w.scheduling_worker_capabilities.choose(caps, caps)
    w.scheduling_register_worker_button.setEnabled(bool(caps))


def sync_resources(w: Any) -> None:
    combo = w.scheduling_worker_resource_id
    ids = [r.resource_id for r in w.production_scheduling.resources()]
    if ids != [combo.itemText(i) for i in range(combo.count())]:
        current = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(ids)
        if current in ids:
            combo.setCurrentText(current)
        combo.blockSignals(False)
        resource_changed(w)


def new_worker(w: Any) -> None:
    w.scheduling_worker_id.setText(
        next_id("WORKER-GPU", (r.worker_id for r in w.production_scheduling.workers()))
    )
    w.scheduling_worker_state.setCurrentIndex(0)
    resource_changed(w)


def new_resource(w: Any) -> None:
    prefix = w.device_list.currentData() or "LOCAL"
    w.scheduling_resource_id.setText(
        next_id(prefix, (r.resource_id for r in w.production_scheduling.resources()))
    )
    w.scheduling_resource_state.setCurrentIndex(0)
    w.scheduling_resource_capabilities.choose(w.suggested_caps)
    w.resource_draft = True
    w.manual_resource = prefix == "LOCAL"


def inventory(w: Any) -> None:
    service = getattr(w, "scheduling_hardware", None)
    snapshot = service.snapshot() if service else None
    devices = snapshot.local.devices if snapshot else ()
    combo = w.device_list
    previous = combo.currentText()
    combo.blockSignals(True)
    combo.clear()
    for device in devices:
        combo.addItem(
            f"{device.name} • {device.total_bytes / 2**30:.1f} GiB", device_prefix(device.name)
        )
    combo.addItem("Manual resource", "LOCAL")
    if previous and (previous != "Manual resource" or w.manual_resource):
        combo.setCurrentText(previous)
    combo.blockSignals(False)
    if w.resource_draft or (
        not w.scheduling_resource_id.text() and not w.production_scheduling.resources()
    ):
        w.scheduling_resource_id.setText(
            next_id(
                combo.currentData(), (r.resource_id for r in w.production_scheduling.resources())
            )
        )
        w.resource_draft = True


def observe(w: Any) -> None:
    service = getattr(w, "scheduling_hardware", None)
    if service:
        service.request_refresh()
        w.hardware_timer.start()


def suggestions(w: Any) -> None:
    production = w._scheduling_production_id()
    if not production or not w.projects.is_project_open:
        return
    try:
        tasks = w.production_scheduling.tasks(production)
        ready = [
            t
            for t in tasks
            if t.state is ProductionTaskState.READY
            and not w.production_scheduling.task_authority_blocker(t)
        ]
    except (OSError, ValueError, RuntimeError) as exc:
        w.scheduling_hint.setText(f"Check task authority — {exc}")
        return
    resources = w.production_scheduling.resources()
    needs = {item for t in ready for item in t.capabilities}
    w.suggested_caps = needs & {
        ProductionCapability.VIDEO_GENERATION,
        ProductionCapability.IMAGE_GENERATION,
        ProductionCapability.REFERENCE_GENERATION,
    }
    if not resources and not w.resource_edited:
        w.scheduling_resource_capabilities.choose(w.suggested_caps)
    if not w.scheduling_worker_id.text():
        new_worker(w)
    missing = sum(
        not any(
            r.state.value == "available" and set(t.capabilities) <= r.capabilities
            for r in resources
        )
        for t in ready
    )
    hint = (
        "Refresh Task Readiness or resolve task authority."
        if not ready
        else "Register an available resource with the required capabilities."
        if missing
        else "Review the schedule or create a revision."
    )
    w.scheduling_hint.setText(
        f"{len(ready)} current READY tasks • {missing} without a matching resource. {hint} Confirm capabilities and availability before registration."
    )
    inventory(w)


def install(w: Any, tab: QWidget) -> None:
    w.review_key = None
    w.session_reviewer = ""
    w.review_draft = ""
    w.resource_draft = False
    w.manual_resource = False
    w.resource_edited = False
    w.suggested_caps = set()
    w.hardware_timer = QTimer(tab)
    w.hardware_timer.setInterval(350)

    def finished() -> None:
        if not w.scheduling_hardware.is_refreshing():
            w.hardware_timer.stop()
            inventory(w)

    w.hardware_timer.timeout.connect(finished)

    def enter() -> None:
        if w.compiler_tabs.currentWidget() != tab:
            return
        services = getattr(w.window(), "services", None)
        w.scheduling_hardware = services.get(HardwareObservationService) if services else None
        w._refresh_production_scheduling()
        if (
            w.projects.is_project_open
            and w.scheduling_hardware
            and w.scheduling_hardware.snapshot() is None
        ):
            observe(w)

    w.compiler_tabs.currentChanged.connect(enter)
    w.detect_devices.clicked.connect(lambda: observe(w))
    w.device_list.activated.connect(lambda: new_resource(w))
    w.add_resource.clicked.connect(lambda: new_resource(w))
    w.add_worker.clicked.connect(lambda: new_worker(w))
    w.scheduling_resource_id.textEdited.connect(lambda: setattr(w, "resource_draft", False))
    for choice in w.scheduling_resource_capabilities.choices.values():
        choice.triggered.connect(lambda: setattr(w, "resource_edited", True))
    w.scheduling_worker_resource_id.currentTextChanged.connect(lambda: resource_changed(w))
    w.scheduling_register_worker_button.setEnabled(False)

    def select_row(row: int, worker: bool) -> None:
        table = w.scheduling_worker_table if worker else w.scheduling_resource_table
        item = table.item(row, 0)
        if item is None:
            return
        if worker:
            w.scheduling_worker_id.setText(item.text())
        else:
            w.resource_draft = False
            w.scheduling_resource_id.setText(item.text())
        w._refresh_production_scheduling()

    w.scheduling_resource_table.cellClicked.connect(lambda row, _col: select_row(row, False))
    w.scheduling_worker_table.cellClicked.connect(lambda row, _col: select_row(row, True))
