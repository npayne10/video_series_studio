"""Provider-neutral GPU observation is read-only and independent of production authority."""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.infrastructure.configuration import ConfigurationService
from vscs.infrastructure.configuration.hardware_observation import (
    HardwareObservationService,
    observe_hardware,
)
from vscs.presentation.dialogs.settings_dialog import SettingsDialog


def test_observation_distinguishes_host_and_endpoint_devices(monkeypatch) -> None:
    from vscs.infrastructure.configuration import hardware_observation as module

    run = Mock(
        return_value=subprocess.CompletedProcess(
            ["nvidia-smi"], 0, "NVIDIA GeForce RTX 5060 Ti, 16311, 14500\n", ""
        )
    )
    monkeypatch.setattr(module.subprocess, "run", run)
    request_urls = []
    payload = {
        "system": {
            "ram_total": 32 * 1024**3,
            "ram_free": 24 * 1024**3,
            "comfyui_version": "0.48.0",
        },
        "devices": [
            {"name": "CPU", "type": "cpu", "vram_total": 32 * 1024**3},
            {
                "name": "Endpoint GPU",
                "type": "cuda",
                "vram_total": 16 * 1024**3,
                "vram_free": 12 * 1024**3,
            },
            {"name": "Second GPU", "total_vram": 8 * 1024**3},
        ],
    }

    def urlopen(request, *, timeout):
        request_urls.append((request.full_url, request.get_method(), timeout))
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(module.urllib.request, "urlopen", urlopen)
    observed = observe_hardware("http://127.0.0.1:8188")
    assert observed.local.devices[0].name == "NVIDIA GeForce RTX 5060 Ti"
    assert observed.local.devices[0].total_bytes == 16311 * 1024**2
    assert observed.comfyui.devices[0].free_bytes == 12 * 1024**3
    assert observed.comfyui.devices[1].free_bytes is None
    assert len(observed.comfyui.devices) == 2
    assert request_urls == [("http://127.0.0.1:8188/system_stats", "GET", 3)]
    assert run.call_args.kwargs["timeout"] == 3
    assert "15.93 GiB total" in observed.label()
    assert "UTC" in observed.label()
    assert observed.runtime is not None
    assert observed.runtime.ram_free_bytes == 24 * 1024**3
    assert "Endpoint RAM: 32.00 GiB total, 24.00 GiB free" in observed.label()
    assert "ComfyUI 0.48.0" in observed.label()


def test_unavailable_hardware_has_no_fabricated_vram(monkeypatch) -> None:
    from vscs.infrastructure.configuration import hardware_observation as module

    monkeypatch.setattr(module.subprocess, "run", Mock(side_effect=FileNotFoundError))
    endpoint = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(module.urllib.request, "urlopen", endpoint)
    observed = observe_hardware("http://127.0.0.1:8188")
    assert observed.local.devices == observed.comfyui.devices == ()
    assert "Unavailable" in observed.label()
    assert "8 GB" not in observed.label()
    endpoint.reset_mock()
    assert "Disabled" in observe_hardware(None).comfyui.label()
    endpoint.assert_not_called()


def test_refresh_is_shared_and_settings_display_current_observation(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    from vscs.infrastructure.configuration import hardware_observation as module

    monkeypatch.setattr(
        module.subprocess,
        "run",
        Mock(return_value=subprocess.CompletedProcess([], 0, "RTX 5060 Ti, 16384, 8192", "")),
    )
    monkeypatch.setattr(
        module.urllib.request,
        "urlopen",
        lambda *args, **kwargs: io.BytesIO(
            b'{"devices":[{"name":"Comfy GPU","vram_total":17179869184}]}'
        ),
    )
    context = build_application_context(
        BootstrapOptions(
            mode=StartupMode.TEST,
            config_path=tmp_path / "settings.yaml",
            plugin_root=tmp_path / "plugins",
            configure_logging=False,
            discover_plugins=False,
            load_plugins=False,
            validate_environment=False,
        )
    )
    service = context.services.require(HardwareObservationService)
    config = context.services.require(ConfigurationService)
    dialog = SettingsDialog(config, hardware_observation=service)
    qtbot.addWidget(dialog)
    dialog.show()
    assert service.snapshot() is None
    dialog.refresh_hardware_button.click()
    qtbot.waitUntil(lambda: "RTX 5060 Ti" in dialog.hardware_status.text(), timeout=5000)
    assert service.snapshot() is not None
    assert "Comfy GPU" in dialog.hardware_status.text()
    assert "16.00 GiB total" in dialog.hardware_status.text()
    config.settings.renderers["comfyui"].api_url = "http://127.0.0.1:8288"
    assert service.snapshot() is None
    assert "not observed" in service.label()
    dialog.close()
    context.shutdown()
