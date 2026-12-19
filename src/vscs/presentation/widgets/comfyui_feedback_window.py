"""Optional central, read-only near-real-time ComfyUI terminal monitor."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from urllib.parse import quote, unquote

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from vscs.infrastructure.configuration import ConfigurationService
from vscs.infrastructure.configuration.hardware_observation import parse_comfy_runtime
from vscs.infrastructure.rendering.comfyui_feedback import (
    FeedbackQueue,
    feedback_endpoints,
    latest_sampler_line,
    new_terminal_entries,
    parse_feedback_queue,
    parse_terminal_buffer,
    terminal_provider_status,
    terminal_text,
)

_MAX_RESPONSE_BYTES = 4_000_000


class ComfyUIFeedbackPanel(QWidget):
    """One endpoint; Qt network requests are asynchronous and GET-only."""

    activity_detected = Signal()

    def __init__(self, endpoint: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.endpoint = endpoint
        self.network = QNetworkAccessManager(self)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._poll)
        self._enabled = False
        self._pending: dict[str, QNetworkReply] = {}
        self._queue: FeedbackQueue | None = None
        self._queue_connected = False
        self._observed_started: float | None = None
        self._departed: dict[str, float] = {}
        self._histories: dict[str, str] = {}
        self._entries: tuple[tuple[str, str], ...] = ()
        self._fresh_log_baseline = False
        self._last_stats_at = float("-inf")
        self.queue_status = QLabel("Waiting for queue observation.")
        self.queue_status.setWordWrap(True)
        self.elapsed = QLabel("Observed elapsed: —")
        self.hardware = QLabel("Awaiting provider GPU/RAM observations.")
        self.hardware.setWordWrap(True)
        self.log_status = QLabel("Awaiting optional ComfyUI terminal buffer.")
        self.log_status.setWordWrap(True)
        self.sampler_status = QLabel("Sampler: awaiting a fresh provider log line.")
        self.sampler_status.setWordWrap(True)
        self.history_status = QLabel("Provider history: no observed job has left the queue.")
        self.history_status.setWordWrap(True)
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("comfyuiFeedbackLog")
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout = QVBoxLayout(self)
        endpoint_label = QLabel(endpoint)
        for widget in (
            endpoint_label,
            self.queue_status,
            self.elapsed,
            self.hardware,
            self.sampler_status,
            self.history_status,
            self.log_status,
        ):
            # Server messages, paths and identifiers are never interpreted as rich HTML.
            widget.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(widget)
        layout.addWidget(self.log_view, 1)

    def start(self) -> None:
        if self._enabled:
            return
        self._enabled = True
        self.timer.start()
        self._poll()

    def stop(self) -> None:
        self._enabled = False
        self.timer.stop()
        pending = tuple(self._pending.values())
        self._pending.clear()
        for reply in pending:
            reply.abort()

    def _request(self, route: str) -> None:
        if not self._enabled or route in self._pending:
            return
        request = QNetworkRequest(QUrl(self.endpoint + route))
        request.setTransferTimeout(4000)
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        request.setRawHeader(b"Accept", b"application/json")
        reply = self.network.get(request)
        self._pending[route] = reply
        reply.downloadProgress.connect(
            lambda received, total: (
                reply.abort()
                if received > _MAX_RESPONSE_BYTES or total > _MAX_RESPONSE_BYTES
                else None
            )
        )
        reply.finished.connect(lambda: self._complete(route, reply))

    def _poll(self) -> None:
        now = time.monotonic()
        self._request("/queue")
        self._request("/internal/logs/raw")
        if now - self._last_stats_at >= 2.0:
            self._last_stats_at = now
            self._request("/system_stats")
        for prompt_id, departed_at in tuple(self._departed.items()):
            if now - departed_at > 30:
                self._departed.pop(prompt_id, None)
                self._record_history(prompt_id, "terminal state not confirmed — inspect ComfyUI")
            elif self._queue_connected:
                self._request(f"/history/{quote(prompt_id, safe='')}")
        if self._observed_started is not None:
            seconds = int(now - self._observed_started)
            suffix = "" if self._queue_connected else " (current queue state unknown)"
            self.elapsed.setText(
                f"Elapsed since first observed active: {seconds // 60}m {seconds % 60:02d}s{suffix}"
            )

    def _complete(self, route: str, reply: QNetworkReply) -> None:
        try:
            if not self._enabled or self._pending.get(route) is not reply:
                return
            self._pending.pop(route, None)
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if reply.error() != QNetworkReply.NetworkError.NoError or status != 200:
                self._unavailable(route)
                return
            if reply.bytesAvailable() > _MAX_RESPONSE_BYTES:
                self._unavailable(route)
                return
            try:
                raw = json.loads(bytes(reply.readAll().data()).decode("utf-8"))
                self._accept(route, raw)
            except (ValueError, TypeError, UnicodeError):
                self._unavailable(route)
        finally:
            reply.deleteLater()

    def _unavailable(self, route: str) -> None:
        if route == "/queue":
            self._queue_connected = False
            self.queue_status.setText(
                "Queue connection unavailable — job state unknown; last observation retained."
            )
        elif route == "/system_stats":
            self.hardware.setText("Current GPU/RAM observation unavailable.")
        elif route == "/internal/logs/raw":
            self._fresh_log_baseline = False
            self.log_status.setText(
                "Live terminal buffer unavailable or unsupported by this server. "
                "Displayed text is last observed; use ComfyUI console for current output."
            )
            self.sampler_status.setText("Current sampler log unavailable.")
        # History retries are observational only; absence/errors never imply success.

    def _accept(self, route: str, raw: object) -> None:
        if route == "/queue":
            queue = parse_feedback_queue(raw)
            previous = self._queue or FeedbackQueue((), ())
            added = set(queue.active) - set(previous.active)
            departed = set(previous.active) - set(queue.active)
            now = time.monotonic()
            for prompt_id in sorted(departed):
                self._departed[prompt_id] = now
                self._record_history(prompt_id, "left queue; checking provider history")
            # Bounded tracking: this is a display, not a durable execution ledger.
            while len(self._departed) > 8:
                self._departed.pop(next(iter(self._departed)))
            for prompt_id in queue.active:
                self._departed.pop(prompt_id, None)
            if queue.running != previous.running:
                self._fresh_log_baseline = False
                self.sampler_status.setText("Sampler: awaiting a fresh provider log line.")
            self._queue, self._queue_connected = queue, True
            stamp = datetime.now().strftime("%H:%M:%S")
            running = ", ".join(queue.running) or "none"
            pending = ", ".join(queue.pending) or "none"
            self.queue_status.setText(
                f"Queue observed {stamp} • Running ({len(queue.running)}): {running}\n"
                f"Pending ({len(queue.pending)}): {pending}"
            )
            if queue.active and self._observed_started is None:
                self._observed_started = now
            if not queue.active:
                self._observed_started = None
                self.elapsed.setText("Queue idle — provider history is checked for observed jobs.")
            if added:
                self.activity_detected.emit()
        elif route == "/system_stats":
            if not isinstance(raw, dict):
                raise ValueError("Invalid system statistics")
            inventory = parse_comfy_runtime(raw)
            self.hardware.setText(f"{inventory.graphics.label()} • {inventory.label()}")
        elif route == "/internal/logs/raw":
            entries = parse_terminal_buffer(raw)
            if (
                self._fresh_log_baseline
                and self._queue_connected
                and self._queue is not None
                and self._queue.running
            ):
                line = latest_sampler_line(new_terminal_entries(self._entries, entries))
                if line:
                    self.sampler_status.setText(
                        f"Latest server sampler line (not overall job %): {line}"
                    )
            self._fresh_log_baseline = True
            if entries != self._entries:
                bar = self.log_view.verticalScrollBar()
                at_bottom = bar.value() >= bar.maximum() - 1
                old_position = bar.value()
                self.log_view.setPlainText(terminal_text(entries))
                bar.setValue(bar.maximum() if at_bottom else min(old_position, bar.maximum()))
                self._entries = entries
            self.log_status.setText(
                f"Server terminal buffer • refreshed {datetime.now():%H:%M:%S} • endpoint-wide, not VSCS-only"
            )
        elif route.startswith("/history/"):
            prompt_id = unquote(route.removeprefix("/history/"))
            if prompt_id not in self._departed:
                return
            state = terminal_provider_status(raw, prompt_id)
            if state != "terminal state not confirmed":
                self._departed.pop(prompt_id, None)
                self._record_history(prompt_id, state)

    def _record_history(self, prompt_id: str, state: str) -> None:
        self._histories[prompt_id] = state
        while len(self._histories) > 3:
            self._histories.pop(next(iter(self._histories)))
        self.history_status.setText(
            "Provider history (observed prompts):\n"
            + "\n".join(f"{key}: {value}" for key, value in self._histories.items())
        )


class ComfyUIFeedbackWindow(QDialog):
    """One reusable window for configured provider endpoints, not a job controller."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.Tool)
        self.setObjectName("comfyuiFeedbackWindow")
        self.setWindowTitle("ComfyUI — Live Provider Feedback")
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.resize(1000, 650)
        self.tabs = QTabWidget(self)
        layout = QVBoxLayout(self)
        notice = QLabel(
            "Read-only provider feedback. Closing hides this window; disable in Settings "
            "to stop observation. Provider logs may contain other jobs and local paths."
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        layout.addWidget(self.tabs)
        self.panels: dict[str, ComfyUIFeedbackPanel] = {}

    def configure(self, configuration: ConfigurationService) -> None:
        settings = configuration.settings
        renderer = settings.renderers.get("comfyui")
        endpoints = (
            feedback_endpoints(
                renderer.api_url if renderer else None,
                settings.environment.comfyui_url,
                os.environ.get("VSCS_COMFYUI_URL"),
                os.environ.get("VSCS_H3_COMFYUI_ENDPOINT"),
            )
            if settings.workspace.comfyui_feedback_enabled
            else ()
        )
        for endpoint in tuple(self.panels):
            if endpoint not in endpoints:
                panel = self.panels.pop(endpoint)
                panel.stop()
                self.tabs.removeTab(self.tabs.indexOf(panel))
                panel.deleteLater()
        for endpoint in endpoints:
            if endpoint not in self.panels:
                panel = ComfyUIFeedbackPanel(endpoint, self.tabs)
                self.panels[endpoint] = panel
                self.tabs.addTab(panel, endpoint)
                panel.activity_detected.connect(lambda target=panel: self._auto_show(target))
                panel.start()
        if not endpoints:
            self.hide()

    def _auto_show(self, panel: ComfyUIFeedbackPanel) -> None:
        if panel.endpoint in self.panels and not self.isVisible():
            self.tabs.setCurrentWidget(panel)
            self.show()

    def stop(self) -> None:
        for panel in self.panels.values():
            panel.stop()
        self.hide()
