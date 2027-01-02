"""AP2-PROG-01: real Qt GET-only polling against a fake local provider, no GPU."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QMessageBox, QWidget

from vscs.infrastructure.configuration import ConfigurationService
from vscs.infrastructure.rendering.comfyui_feedback import (
    feedback_endpoints,
    latest_sampler_line,
    new_terminal_entries,
    parse_feedback_queue,
    parse_terminal_buffer,
    terminal_provider_status,
    terminal_text,
)
from vscs.presentation.dialogs.settings_dialog import SettingsDialog
from vscs.presentation.widgets.comfyui_feedback_window import ComfyUIFeedbackWindow


@pytest.fixture
def fake_provider():
    state = {
        "queue": {"queue_running": [], "queue_pending": []},
        "logs": {"entries": [{"t": "old", "m": "ComfyUI ready"}]},
        "stats": {
            "system": {
                "comfyui_version": "0.48.0",
                "ram_total": 32 * 1024**3,
                "ram_free": 2 * 1024**3,
            },
            "devices": [
                {
                    "name": "RTX 5060 Ti",
                    "type": "cuda",
                    "vram_total": 16 * 1024**3,
                    "vram_free": 1024**3,
                }
            ],
        },
        "history": {},
        "requests": [],
        "logs_available": True,
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["requests"].append(("GET", self.path))
            responses = {
                "/queue": state["queue"],
                "/internal/logs/raw": state["logs"] if state["logs_available"] else None,
                "/system_stats": state["stats"],
            }
            payload = (
                state["history"] if self.path.startswith("/history/") else responses.get(self.path)
            )
            if payload is None:
                self.send_error(404)
                return
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            state["requests"].append(("POST", self.path))
            self.send_error(405)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_safe_endpoint_resolution_and_strict_queue():
    assert feedback_endpoints(
        "http://127.0.0.1:8188/",
        "http://127.0.0.1:8188",
        "https://server/ComfyUI",
        "ftp://bad",
        "http://user:secret@server",
        "http://server:wrong",
        "http://server?q=prompt",
    ) == ("http://127.0.0.1:8188", "https://server/ComfyUI")
    queue = parse_feedback_queue({"queue_running": [[1, "a"]], "queue_pending": [[2, "b"]]})
    assert queue.active == ("a", "b")
    with pytest.raises(ValueError):
        parse_feedback_queue({"queue_running": [], "queue_pending": [[1, None]]})
    with pytest.raises(ValueError):
        parse_feedback_queue({"queue_running": []})


def test_terminal_buffer_and_actual_sampler_observation():
    a = {"t": "a", "m": "\x1b[31mready\x1b[0m\rhello"}
    b = {"t": "b", "m": "10%|██| 2/20 [00:30<04:30, 15.00s/it]"}
    c = {"t": "c", "m": "15%|███| 3/20 [00:45<04:15, 15.00s/it]"}
    before = parse_terminal_buffer({"entries": [a, b]})
    after = parse_terminal_buffer({"entries": [b, c]})
    assert terminal_text(before).startswith("a  ready\nhello")
    assert latest_sampler_line(new_terminal_entries(before, after)) == c["m"]
    assert not new_terminal_entries(before, before)
    assert not new_terminal_entries(before, parse_terminal_buffer({"entries": [c]}))
    assert not new_terminal_entries((), after)
    with pytest.raises(ValueError):
        parse_terminal_buffer({"entries": ["bad"]})
    assert len(terminal_text(parse_terminal_buffer({"entries": [{"m": "x" * 500_000}]}))) <= 256_000


def test_history_never_infers_completion_from_missing_or_incomplete_state():
    assert terminal_provider_status({}, "a") == "terminal state not confirmed"
    assert (
        terminal_provider_status(
            {"a": {"status": {"status_str": "success", "completed": False}}}, "a"
        )
        == "terminal state not confirmed"
    )
    assert "completion" in terminal_provider_status(
        {"a": {"status": {"status_str": "success", "completed": True}}}, "a"
    )
    assert (
        terminal_provider_status(
            {"a": {"status": {"status_str": "error", "completed": False}}}, "a"
        )
        == "provider reported error"
    )


def test_feedback_setting_roundtrip_opt_in(qtbot, tmp_path, monkeypatch):
    config = ConfigurationService(tmp_path / "settings.yaml")
    config.load()
    credentials = Mock()
    credentials.get_openai_api_key.return_value = ""
    monkeypatch.setattr(
        "vscs.presentation.dialogs.settings_dialog.AICredentialStore", lambda: credentials
    )
    monkeypatch.setattr(QMessageBox, "information", Mock())
    dialog = SettingsDialog(config)
    qtbot.addWidget(dialog)
    assert not dialog.comfyui_feedback_enabled.isChecked()
    dialog.comfyui_feedback_enabled.setChecked(True)
    dialog._save()
    reloaded = ConfigurationService(config.config_path)
    reloaded.load()
    assert reloaded.settings.workspace.comfyui_feedback_enabled
    dialog = SettingsDialog(reloaded)
    qtbot.addWidget(dialog)
    dialog.comfyui_feedback_enabled.setChecked(False)
    dialog.reject()
    assert ConfigurationService(config.config_path).load().workspace.comfyui_feedback_enabled
    dialog = SettingsDialog(reloaded)
    qtbot.addWidget(dialog)
    dialog.comfyui_feedback_enabled.setChecked(False)
    dialog._save()
    assert not ConfigurationService(config.config_path).load().workspace.comfyui_feedback_enabled


def test_feedback_window_live_fake_provider(qtbot, tmp_path, monkeypatch, fake_provider):
    endpoint, state = fake_provider
    config = ConfigurationService(tmp_path / "settings.yaml")
    config.load()
    config.settings.environment.comfyui_url = endpoint
    config.settings.renderers["comfyui"].api_url = endpoint
    monkeypatch.setenv("VSCS_COMFYUI_URL", endpoint)
    monkeypatch.setenv("VSCS_H3_COMFYUI_ENDPOINT", endpoint)
    parent = QWidget()
    qtbot.addWidget(parent)
    window = ComfyUIFeedbackWindow(parent)
    qtbot.addWidget(window)
    window.configure(config)
    assert not window.panels and not state["requests"]
    config.settings.workspace.comfyui_feedback_enabled = True
    window.configure(config)
    assert len(window.panels) == 1
    panel = window.panels[endpoint]
    try:
        qtbot.waitUntil(lambda: "ComfyUI ready" in panel.log_view.toPlainText(), timeout=5000)
        qtbot.waitUntil(lambda: "RTX 5060 Ti" in panel.hardware.text(), timeout=5000)
        assert not window.isVisible()
        state["queue"] = {"queue_running": [[0, "prompt-A"]], "queue_pending": []}
        qtbot.waitUntil(window.isVisible, timeout=5000)
        assert "prompt-A" in panel.queue_status.text()
        qtbot.waitUntil(lambda: panel._fresh_log_baseline, timeout=5000)
        line = "10%|██| 2/20 [00:30<04:30, 15.00s/it]"
        state["logs"] = {"entries": state["logs"]["entries"] + [{"t": "new", "m": line}]}
        qtbot.waitUntil(lambda: line in panel.sampler_status.text(), timeout=5000)
        assert line in panel.log_view.toPlainText()
        window.close()
        assert not window.isVisible()
        qtbot.wait(1200)
        assert not window.isVisible(), "Closing must not reopen for the same job"
        state["queue"] = {"queue_running": [], "queue_pending": []}
        state["history"] = {"prompt-A": {"status": {"status_str": "success", "completed": True}}}
        qtbot.waitUntil(
            lambda: "provider reported completion" in panel.history_status.text(), timeout=5000
        )
        state["queue"] = {"queue_running": [[0, "prompt-B"]], "queue_pending": []}
        state["logs_available"] = False
        qtbot.waitUntil(window.isVisible, timeout=5000)
        qtbot.waitUntil(lambda: "unavailable" in panel.log_status.text(), timeout=5000)
        assert "prompt-B" in panel.queue_status.text()
        config.settings.workspace.comfyui_feedback_enabled = False
        window.configure(config)
        assert not window.panels and not window.isVisible()
        qtbot.wait(100)
        before = len(state["requests"])
        qtbot.wait(1200)
        assert len(state["requests"]) == before
        assert all(method == "GET" for method, _ in state["requests"])
        assert not any(path in {"/prompt", "/interrupt", "/free"} for _, path in state["requests"])
    finally:
        window.stop()
