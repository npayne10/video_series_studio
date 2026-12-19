"""Read-only machine and ComfyUI GPU inventory; not production capability authority."""

from __future__ import annotations

import csv
import io
import json
import subprocess
import threading
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .service import ConfigurationService

_MIB = 1024**2
_GIB = 1024**3


@dataclass(frozen=True, slots=True)
class GraphicsDevice:
    name: str
    total_bytes: int
    free_bytes: int | None
    device_type: str = ""

    def label(self) -> str:
        free = (
            f"{self.free_bytes / _GIB:.2f} GiB free"
            if self.free_bytes is not None
            else "free VRAM unknown"
        )
        return f"{self.name} ({self.total_bytes / _GIB:.2f} GiB total, {free})"


@dataclass(frozen=True, slots=True)
class GraphicsInventory:
    devices: tuple[GraphicsDevice, ...] = ()
    status: str = "Not observed"

    def label(self) -> str:
        if self.devices:
            return "; ".join(device.label() for device in self.devices)
        return self.status


@dataclass(frozen=True, slots=True)
class ComfyRuntimeInventory:
    """Reported endpoint inventory; no inferred allocation or duration limits."""

    graphics: GraphicsInventory
    ram_total_bytes: int | None = None
    ram_free_bytes: int | None = None
    version: str | None = None

    def label(self) -> str:
        ram = (
            f"{self.ram_total_bytes / _GIB:.2f} GiB total"
            if self.ram_total_bytes is not None
            else "total unknown"
        )
        free = (
            f"{self.ram_free_bytes / _GIB:.2f} GiB free"
            if self.ram_free_bytes is not None
            else "free unknown"
        )
        return f"Endpoint RAM: {ram}, {free} • ComfyUI {self.version or 'version unknown'}"


@dataclass(frozen=True, slots=True)
class HardwareObservation:
    endpoint: str | None
    observed_at: datetime
    local: GraphicsInventory
    comfyui: GraphicsInventory
    runtime: ComfyRuntimeInventory | None = None

    def label(self) -> str:
        return (
            f"Local NVIDIA: {self.local.label()} • ComfyUI endpoint: {self.comfyui.label()}"
            f" • {self.runtime.label() if self.runtime else 'Endpoint RAM/version unknown'}"
            f" • Observed {self.observed_at:%Y-%m-%d %H:%M:%S} UTC"
        )


def _local_inventory() -> GraphicsInventory:
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return GraphicsInventory(status="Unavailable (nvidia-smi)")
    devices: list[GraphicsDevice] = []
    for row in csv.reader(io.StringIO(result.stdout)):
        if len(row) != 3:
            continue
        name, total_text, free_text = (field.strip() for field in row)
        try:
            total = int(total_text) * _MIB
        except ValueError:
            continue
        try:
            free: int | None = int(free_text) * _MIB
        except ValueError:
            free = None
        if name and total > 0:
            devices.append(GraphicsDevice(name, total, _valid_free(free, total)))
    return GraphicsInventory(tuple(devices), "No NVIDIA GPU VRAM reported")


def _bytes(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _valid_free(free: int | None, total: int) -> int | None:
    return free if free is not None and 0 <= free <= total else None


def parse_comfy_runtime(raw: object) -> ComfyRuntimeInventory:
    """One shared parser for Settings, Shot Planner and provider qualification."""
    if not isinstance(raw, dict) or not isinstance(raw.get("devices"), list):
        return ComfyRuntimeInventory(
            GraphicsInventory(status="Invalid system_stats device inventory")
        )
    devices: list[GraphicsDevice] = []
    for item in raw["devices"]:
        if not isinstance(item, dict):
            continue
        device_type = str(item.get("type", "")).casefold()
        if device_type == "cpu":
            continue
        total = next(
            (
                value
                for key in ("vram_total", "total_vram", "torch_vram_total")
                if (value := _bytes(item.get(key))) is not None and value > 0
            ),
            None,
        )
        if total is None:
            continue
        name = str(item.get("name") or item.get("device_name") or "Unknown GPU")
        free = _valid_free(_bytes(item.get("vram_free")), total)
        devices.append(GraphicsDevice(name, total, free, device_type))
    system = raw.get("system")
    if not isinstance(system, dict):
        system = {}
    ram_total = _bytes(system.get("ram_total")) or None
    ram_free = (
        _valid_free(_bytes(system.get("ram_free")), ram_total) if ram_total is not None else None
    )
    version = system.get("comfyui_version")
    return ComfyRuntimeInventory(
        GraphicsInventory(tuple(devices), "No GPU VRAM reported"),
        ram_total,
        ram_free,
        version.strip() if isinstance(version, str) and version.strip() else None,
    )


def _comfy_runtime(endpoint: str | None) -> ComfyRuntimeInventory:
    if endpoint is None:
        return ComfyRuntimeInventory(GraphicsInventory(status="Disabled or not configured"))
    try:
        request = urllib.request.Request(
            f"{endpoint}/system_stats",
            method="GET",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            raw = json.loads(response.read(1024 * 1024))
    except (OSError, ValueError):
        return ComfyRuntimeInventory(GraphicsInventory(status="Unavailable (system_stats)"))
    return parse_comfy_runtime(raw)


def observe_hardware(endpoint: str | None) -> HardwareObservation:
    """Observe hardware without selecting a provider, allocating VRAM or writing files."""
    local = _local_inventory()
    runtime = _comfy_runtime(endpoint)
    return HardwareObservation(endpoint, datetime.now(UTC), local, runtime.graphics, runtime)


class HardwareObservationService:
    """Application-scoped, explicitly refreshable observation shared by all projects."""

    def __init__(self, configuration: ConfigurationService) -> None:
        self.configuration = configuration
        self._lock = threading.Lock()
        self._observation: HardwareObservation | None = None
        self._running = False

    def _endpoint(self) -> str | None:
        settings = self.configuration.settings
        renderer = settings.renderers.get("comfyui")
        if renderer is not None and not renderer.enabled:
            return None
        url = (
            renderer.api_url
            if renderer is not None and renderer.api_url
            else settings.environment.comfyui_url
        )
        return url.strip().rstrip("/") or None

    def request_refresh(self) -> bool:
        """Start at most one bounded background observation; never submit a provider job."""
        endpoint = self._endpoint()
        with self._lock:
            if self._running:
                return False
            self._running = True
        thread = threading.Thread(target=self._observe, args=(endpoint,), daemon=True)
        thread.start()
        return True

    def _observe(self, endpoint: str | None) -> None:
        try:
            observation = observe_hardware(endpoint)
        except Exception:
            # Fail closed for optional diagnostics; never leave refresh permanently busy.
            observation = HardwareObservation(
                endpoint,
                datetime.now(UTC),
                GraphicsInventory(status="Observation failed"),
                GraphicsInventory(status="Observation failed"),
            )
        with self._lock:
            self._observation = observation
            self._running = False

    def snapshot(self) -> HardwareObservation | None:
        endpoint = self._endpoint()
        with self._lock:
            observation = self._observation
            if observation is not None and observation.endpoint == endpoint:
                return observation
            return None

    def is_refreshing(self) -> bool:
        with self._lock:
            return self._running

    def label(self) -> str:
        observation = self.snapshot()
        if self.is_refreshing():
            return "Detecting graphics hardware…"
        if observation is None:
            return "Graphics hardware not observed — use Settings → Refresh Hardware."
        return observation.label()
