"""UI must keep acquisition separate from explicit human geometry approval."""

from pathlib import Path
from types import SimpleNamespace

from PySide6.QtWidgets import QMessageBox

from vscs.presentation.widgets.workstation_geometry_review_dialog import (
    WorkstationGeometryReviewDialog,
)


def test_workstation_geometry_review_starts_without_approval(qtbot, tmp_path: Path) -> None:
    master = tmp_path / "master.png"
    master.write_bytes(b"master")
    service = SimpleNamespace(
        _resolve_locked_master=lambda _asset: (tmp_path, (), None, None, master)
    )
    dialog = WorkstationGeometryReviewDialog(service)
    qtbot.addWidget(dialog)
    assert dialog.acquire_button.objectName() == "acquireWorkstationGlb"
    assert dialog.approve_button.objectName() == "approveWorkstationGeometry"
    assert not dialog.approve_button.isEnabled()
    assert not dialog.external_inspection.isChecked()
    assert not any(box.isChecked() for box in dialog.components.values())
    assert not any(box.isChecked() for box in dialog.views.values())
    assert dialog.dimensions.currentData() == "proposed_unverified"
    assert not (tmp_path / "Canonical Assets").exists()


def test_bad_intake_does_not_enable_approval(qtbot, tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "master.png"
    master.write_bytes(b"master")
    service = SimpleNamespace(
        _resolve_locked_master=lambda _asset: (tmp_path, (), None, None, master)
    )
    dialog = WorkstationGeometryReviewDialog(service)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.StandardButton.Ok)
    dialog.source.setText(str(tmp_path / "nonexistent.glb"))
    dialog.provenance.setText("Original geometry")
    dialog.acquire_button.click()
    assert dialog.manifest is None
    assert not dialog.approve_button.isEnabled()
