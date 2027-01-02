"""AP2-HW: read-only, endpoint-bound observations, not a GPU fit predictor."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from vscs.infrastructure.configuration.hardware_observation import ComfyRuntimeInventory


class H3HardwareError(RuntimeError):
    """Current inventory cannot support a no-generation readiness pass."""


@dataclass(frozen=True, slots=True)
class H3HardwareReadiness:
    endpoint: str
    observed_at: datetime
    runtime: ComfyRuntimeInventory
    node_types: tuple[str, ...]
    model_choices: tuple[str, ...]
    disk_free_bytes: tuple[tuple[str, int], ...]

    def runtime_identity(self) -> tuple[object, ...]:
        """Compare stable endpoint identity without treating free resources as a reservation."""
        return (
            self.endpoint,
            tuple(
                (gpu.name, gpu.total_bytes, gpu.device_type)
                for gpu in self.runtime.graphics.devices
            ),
            self.runtime.ram_total_bytes,
            self.runtime.version,
            self.node_types,
            self.model_choices,
        )

    def label(self) -> str:
        disk = ", ".join(f"{name} {free / 1024**3:.1f} GiB" for name, free in self.disk_free_bytes)
        return (
            f"H3 hardware inventory PASS ({self.endpoint}; "
            f"{self.observed_at:%Y-%m-%d %H:%M:%S} UTC): "
            f"{self.runtime.graphics.label()} • {self.runtime.label()} • "
            f"{len(self.node_types)} required nodes, {len(self.model_choices)} exact model "
            f"choices present; queue idle; FFmpeg/ffprobe present; free disk: {disk}. "
            "GPU/RAM/disk fit and native size remain unverified; separate live approval required."
        )


def validate_h3_resources(
    runtime: ComfyRuntimeInventory,
    *,
    project: Path,
    input_directory: Path,
    output_directory: Path,
) -> tuple[tuple[str, int], ...]:
    """Check availability, not invented minimum memory or disk requirements.

    Never aggregate free memory across devices, infer available VRAM from total,
    or reuse LTX duration capability as H3 evidence.
    """
    devices = runtime.graphics.devices
    if len(devices) != 1 or devices[0].device_type != "cuda":
        raise H3HardwareError("H3 requires one unambiguous reported CUDA device")
    device = devices[0]
    if device.name == "Unknown GPU" or device.free_bytes is None or device.free_bytes <= 0:
        raise H3HardwareError("H3 CUDA device identity or positive free VRAM not reported")
    if runtime.ram_total_bytes is None or not runtime.ram_free_bytes:
        raise H3HardwareError("H3 endpoint total and positive free system RAM not reported")
    if not runtime.version:
        raise H3HardwareError("ComfyUI runtime version not reported")
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise H3HardwareError(f"{tool} not found on PATH")
    disk = []
    for name, directory in (
        ("project", project),
        ("input", input_directory),
        ("output", output_directory),
    ):
        if not directory.is_dir():
            raise H3HardwareError(f"H3 {name} directory unavailable")
        try:
            free = shutil.disk_usage(directory).free
        except OSError as exc:
            raise H3HardwareError(f"Cannot observe H3 {name} disk space: {exc}") from exc
        if free <= 0:
            raise H3HardwareError(f"No free disk space reported for H3 {name}")
        disk.append((name, free))
    return tuple(disk)
