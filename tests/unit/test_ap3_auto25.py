"""AP3-AUTO-25 historical discovery and explicit operator confirmation."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QInputDialog, QMessageBox

from vscs.application.production_tasks import ProductionTaskState, ProductionTaskType
from vscs.infrastructure.production_execution.ltx25_keyframe_backend import (
    LocalComfyUIProductionExecutionBackend,
)
from vscs.presentation.widgets.production_execution_workspace import ProductionExecutionWorkspace


@pytest.fixture
def history(qtbot):
    service = Mock()
    service.historical_media_choices.return_value = (
        (("EP-001 / SHT-001 · Revision 4", "task1", "m1"),),
        "",
    )
    service.inspect_selected_history.return_value = {
        "task_id": "task1",
        "media_id": "m1",
        "shot_id": "SHT-001",
        "frame_index": 359,
        "frame_count": 360,
        "frame_rate": "24/1",
        "checksum_sha256": "abc",
    }
    widget = ProductionExecutionWorkspace(lambda: service)
    qtbot.addWidget(widget)
    widget.execution_tabs.setCurrentIndex(4)
    return widget, service


def test_auto_inspection_filter_and_empty(history):
    widget, service = history
    service.inspect_selected_history.assert_called_once_with("task1")
    assert widget.historical_publish_button.isEnabled()
    service.historical_media_choices.return_value = (
        (("SHT-001", "task1", "m1"), ("SHT-002", "task2", "m2")),
        "",
    )
    widget.historical_refresh.click()
    assert widget.historical_media.currentIndex() == -1
    assert not widget.historical_publish_button.isEnabled()
    service.inspect_selected_history.return_value = dict(
        service.inspect_selected_history.return_value,
        task_id="task2",
        media_id="m2",
        published_id="BOUNDARY",
    )
    widget.historical_search.setText("sht-002")
    service.inspect_selected_history.assert_called_with("task2")
    assert "PUBLISHED" in widget.historical_boundary_status.text()
    assert not widget.historical_publish_button.isEnabled()
    widget.historical_search.setText("absent")
    assert "No matches" in widget.historical_boundary_status.text()
    service.historical_media_choices.return_value = ((), "No completed video tasks")
    widget.historical_refresh.click()
    assert "No completed" in widget.historical_exclusions.text()
    assert widget.historical_media.count() == 0
    service.publish_closing_boundary.assert_not_called()


@pytest.mark.parametrize("action", ["cancel", "stale", "publish"])
def test_confirmation_rechecks_and_blocks_repeats(history, monkeypatch, action):
    widget, service = history
    actor = Mock(return_value=("Reviewer", True))
    monkeypatch.setattr(QInputDialog, "getText", actor)

    def confirm(parent, title, text, *args):
        assert "\nThis publishes" in text
        if action == "stale":
            service.inspect_selected_history.return_value = dict(
                service.inspect_selected_history.return_value, media_id="changed"
            )
        return (
            QMessageBox.StandardButton.No if action == "cancel" else QMessageBox.StandardButton.Yes
        )

    monkeypatch.setattr(QMessageBox, "question", confirm)
    widget.historical_publish_button.click()
    assert "\nPublished by" in actor.call_args.args[2]
    if action == "publish":
        widget.historical_publish_button.click()
        service.publish_closing_boundary.assert_called_once_with(
            "task1", published_by="Reviewer", profile="production"
        )
    else:
        service.publish_closing_boundary.assert_not_called()
    if action == "stale":
        assert not widget.historical_publish_button.isEnabled()


def test_catalogue_filters_tasks_and_explains_exclusions():
    backend = Mock()
    task = {
        "state": ProductionTaskState.COMPLETED,
        "task_type": ProductionTaskType.VIDEO_GENERATION,
        "production_id": "P",
        "episode_id": "E",
        "scene_id": "S",
        "shot_id": "SHOT",
    }
    backend.tasks.list_all.return_value = (
        SimpleNamespace(state=ProductionTaskState.READY),
        SimpleNamespace(**task, task_id="a"),
        SimpleNamespace(**task, task_id="b"),
    )
    backend._selected_historical_video.side_effect = [
        ValueError("missing selection"),
        SimpleNamespace(
            technical_metadata=(("technical_validation.duration_seconds", "15.0"),),
            revision=4,
            media_id="M",
        ),
    ]
    rows, reason = LocalComfyUIProductionExecutionBackend.historical_media_choices(backend)
    assert len(rows) == 1 and rows[0][1] == "b"
    assert "15 s" in rows[0][0]
    assert "missing selection" in reason


def test_stale_choice_and_failed_inspection_clear_authority(history):
    widget, service = history
    service.inspect_selected_history.return_value["media_id"] = "replaced"
    widget.historical_refresh.click()
    assert "Selection changed" in widget.historical_boundary_status.text()
    assert not widget.historical_publish_button.isEnabled()
    service.inspect_selected_history.side_effect = ValueError("checksum mismatch")
    widget.historical_refresh.click()
    assert "checksum mismatch" in widget.historical_boundary_status.text()
    assert not widget.historical_publish_button.isEnabled()
    service.publish_closing_boundary.assert_not_called()
