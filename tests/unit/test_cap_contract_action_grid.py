"""W2.5.3.2: CAP actions use three rows while retaining their real instances."""

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPushButton, QVBoxLayout

from vscs.presentation.widgets.cap_contract_action_grid import (
    ACTION_ATTRIBUTES,
    arrange_cap_contract_actions,
)


def test_compact_action_grid_retains_connections_and_states(qtbot) -> None:
    dialog = QDialog()
    qtbot.addWidget(dialog)
    outer = QVBoxLayout(dialog)
    header = QPushButton("Header")
    outer.addWidget(header)
    calls: list[str] = []
    original = []
    for index, attr in enumerate(ACTION_ATTRIBUTES):
        button = QPushButton(attr)
        button.setObjectName(f"action{index}")
        button.setToolTip(f"Tooltip {index}")
        button.clicked.connect(lambda _checked=False, name=attr: calls.append(name))
        if index == 3:
            button.setEnabled(False)
        setattr(dialog, attr, button)
        outer.addWidget(button)
        original.append(button)
    footer = QDialogButtonBox(QDialogButtonBox.StandardButton.Save)
    outer.addWidget(footer)

    container = arrange_cap_contract_actions(dialog)
    assert container is not None
    assert container.objectName() == "capProductionContractActionGrid"
    assert outer.itemAt(0).widget() is header
    assert outer.itemAt(1).widget() is container
    assert outer.itemAt(2).widget() is footer
    grid = container.layout()
    assert grid is not None
    for index, button in enumerate(original):
        assert grid.itemAtPosition(index // 3, index % 3).widget() is button
        assert button.toolTip() == f"Tooltip {index}"
        assert button.objectName() == f"action{index}"
    assert not original[3].isEnabled()
    original[0].click()
    assert calls == [ACTION_ATTRIBUTES[0]]
    assert arrange_cap_contract_actions(dialog) is container


def test_action_grid_does_not_move_incomplete_action_set(qtbot) -> None:
    dialog = QDialog()
    qtbot.addWidget(dialog)
    outer = QVBoxLayout(dialog)
    first = QPushButton("First")
    setattr(dialog, ACTION_ATTRIBUTES[0], first)
    outer.addWidget(first)

    assert arrange_cap_contract_actions(dialog) is None
    assert outer.itemAt(0).widget() is first
