"""Compact the existing CAP Production Contract actions without altering their behavior."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QGridLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

ACTION_ATTRIBUTES = (
    "regenerate_feedback_button",
    "production_readiness_button",
    "candidate_quality_button",
    "candidate_saved_review_button",
    "candidate_correction_button",
    "candidate_human_correction_button",
    "candidate_requalification_button",
    "evaluate_reference_button",
    "semantic_evaluate_button",
)


def arrange_cap_contract_actions(dialog: Any) -> QWidget | None:
    """Move the nine installed buttons into a three-column grid in reading order."""
    outer = dialog.layout()
    if not isinstance(outer, QVBoxLayout):
        return None
    existing = getattr(dialog, "contract_action_grid", None)
    if isinstance(existing, QWidget) and outer.indexOf(existing) >= 0:
        return existing
    buttons: list[QPushButton] = []
    for attr in ACTION_ATTRIBUTES:
        button = getattr(dialog, attr, None)
        if not isinstance(button, QPushButton) or outer.indexOf(button) < 0:
            return None
        buttons.append(button)

    positions = [outer.indexOf(button) for button in buttons]
    insert_at = min(positions)
    # Preserve the original QPushButton instances: connections, state, tooltips and
    # object names are retained, including future enable/disable updates.
    for position in sorted(positions, reverse=True):
        outer.takeAt(position)

    container = QWidget(dialog)
    container.setObjectName("capProductionContractActionGrid")
    grid = QGridLayout(container)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(8)
    grid.setVerticalSpacing(6)
    for index, button in enumerate(buttons):
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        grid.addWidget(button, index // 3, index % 3)
    outer.insertWidget(insert_at, container)
    dialog.contract_action_grid = container
    return container


def install_cap_contract_action_grid() -> None:
    """Apply the grid after all existing CAP editor action installers have run."""
    from vscs.presentation.widgets import cap_manager

    editor = cap_manager.CAPEditorDialog
    if getattr(editor, "_contract_action_grid_installed", False):
        return
    original_init = editor.__init__

    def grid_init(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        arrange_cap_contract_actions(self)

    editor.__init__ = grid_init  # type: ignore[method-assign]
    editor._contract_action_grid_installed = True  # type: ignore[attr-defined]
