"""W2.5.3.3: visible, honest, thread-safe SIEE progress while the API waits."""

import threading
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget

from vscs.presentation.widgets.cap_reference_semantic_evaluation import (
    SemanticEvaluationProgressDialog,
    run_semantic_with_progress,
)


def test_semantic_progress_is_indeterminate_and_cannot_be_dismissed(qtbot) -> None:
    progress = SemanticEvaluationProgressDialog()
    qtbot.addWidget(progress)
    assert progress.progress_bar.minimum() == 0
    assert progress.progress_bar.maximum() == 0
    progress.reject()
    assert progress._running
    progress._tick()
    assert progress.elapsed_label.text() == "Elapsed: 1 seconds"
    progress.finish()
    assert not progress._timer.isActive()


def test_semantic_worker_keeps_gui_responsive_and_reports_saving(qtbot) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)
    gui_thread = threading.get_ident()
    details: dict[str, object] = {}

    def operation(status):
        details["worker_thread"] = threading.get_ident()
        time.sleep(0.15)
        status("Saving the semantic evaluation report…")
        return {"score": 91}

    def tick() -> None:
        details["timer_thread"] = threading.get_ident()

    QTimer.singleShot(40, tick)
    result, error = run_semantic_with_progress(parent, operation)
    assert error is None
    assert result == {"score": 91}
    assert details["worker_thread"] != gui_thread
    assert details["timer_thread"] == gui_thread


def test_semantic_worker_exposes_error_without_hanging(qtbot) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)

    def fail(_status):
        raise RuntimeError("Provider unavailable")

    result, error = run_semantic_with_progress(parent, fail)
    assert result is None
    assert isinstance(error, RuntimeError)
    assert str(error) == "Provider unavailable"
