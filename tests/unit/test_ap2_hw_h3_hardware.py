"""AP2-HW provider inventory gates: no GPU, real network or generation."""

from __future__ import annotations

from pathlib import Path

import pytest

from vscs.infrastructure.configuration.hardware_observation import parse_comfy_runtime
from vscs.infrastructure.production_execution import h3_hardware
from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
    LiveMiniMaxH3ComfyUISpanProvider,
    MiniMaxH3ComfyUIProviderError,
    MiniMaxH3ComfyUIWorkflowCompiler,
)

GIB = 1024**3
MODELS = {
    "UNETLoader": ("unet_name", [r"minimax\minimax_h3_ref2va_pruned_int8_convrot.safetensors"]),
    "CLIPLoader": ("clip_name", [r"minimax\qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"]),
    "VAELoader": (
        "vae_name",
        [
            r"minimax\minimax_h3_video_vae_fp16.safetensors",
            r"minimax\minimax_h3_audio_vae_fp32.safetensors",
        ],
    ),
}


class InventoryTransport:
    def __init__(self):
        self.calls = []
        self.stats = {
            "system": {"ram_total": 32 * GIB, "ram_free": 20 * GIB, "comfyui_version": "0.48.0"},
            "devices": [
                {
                    "name": "NVIDIA RTX 5060 Ti",
                    "type": "cuda",
                    "vram_total": 16 * GIB,
                    "vram_free": 14 * GIB,
                }
            ],
        }
        self.nodes = {
            node: {}
            for node in {
                *MiniMaxH3ComfyUIWorkflowCompiler.REQUIRED_NODE_TYPES.values(),
                "VAEDecode",
                "VAEDecodeAudio",
            }
        }
        for node, (field, values) in MODELS.items():
            self.nodes[node] = {"input": {"required": {field: [list(values)]}}}
        self.queue = {"queue_running": [], "queue_pending": []}

    def request(self, method, path, payload=None):
        assert method == "GET"
        assert payload is None
        self.calls.append(path)
        return {"/system_stats": self.stats, "/object_info": self.nodes, "/queue": self.queue}[path]


@pytest.fixture
def endpoint(tmp_path: Path, monkeypatch):
    transport = InventoryTransport()
    for directory in ("input", "output", "project"):
        (tmp_path / directory).mkdir()
    monkeypatch.setattr(h3_hardware.shutil, "which", lambda name: name)
    provider = LiveMiniMaxH3ComfyUISpanProvider(
        tmp_path / "project",
        endpoint="http://127.0.0.1:8188",
        comfyui_input_directory=tmp_path / "input",
        comfyui_output_directory=tmp_path / "output",
        transport=transport,
    )
    return provider, transport


def test_h3_comfyui_probe_is_get_only_and_validates_pinned_models(endpoint):
    provider, transport = endpoint
    result = provider.probe_readiness()
    assert result.endpoint == "http://127.0.0.1:8188"
    assert result.runtime.graphics.devices[0].free_bytes == 14 * GIB
    assert result.runtime.ram_free_bytes == 20 * GIB
    assert len(result.model_choices) == 4
    assert len(result.disk_free_bytes) == 3
    assert "fit" in result.label() and "unverified" in result.label()
    assert "inventory PASS" in result.label()
    assert transport.calls == ["/system_stats", "/object_info", "/queue"]
    assert not list(provider.project_directory.iterdir())
    assert not list(provider.compiler.comfyui_input_directory.iterdir())
    assert not list(provider.comfyui_output_directory.iterdir())
    # Refresh observes a different free-memory value, not cached readiness.
    transport.stats["devices"][0]["vram_free"] = 3 * GIB
    assert provider.probe_readiness().runtime.graphics.devices[0].free_bytes == 3 * GIB


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("type", "cpu", "CUDA"),
        ("type", "", "CUDA"),
        ("vram_total", True, "CUDA"),
        ("vram_free", None, "free VRAM"),
        ("vram_free", 0, "free VRAM"),
        ("vram_free", 17 * GIB, "free VRAM"),
        ("name", "", "identity"),
    ],
)
def test_h3_ambiguous_or_missing_device_evidence_blocks(endpoint, key, value, message):
    provider, transport = endpoint
    transport.stats["devices"][0][key] = value
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match=message):
        provider.probe_readiness()
    assert transport.calls == ["/system_stats"]


def test_h3_multiple_cuda_gpus_not_aggregated(endpoint):
    provider, transport = endpoint
    transport.stats["devices"].append(dict(transport.stats["devices"][0]))
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="unambiguous"):
        provider.probe_readiness()


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("ram_total", 0, "RAM"),
        ("ram_free", 0, "RAM"),
        ("ram_free", True, "RAM"),
        ("ram_free", 33 * GIB, "RAM"),
        ("comfyui_version", "", "version"),
    ],
)
def test_h3_missing_runtime_evidence_blocks(endpoint, key, value, message):
    provider, transport = endpoint
    transport.stats["system"][key] = value
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match=message):
        provider.probe_readiness()


def test_h3_comfyui_probe_blocks_missing_model_without_submission(endpoint):
    provider, transport = endpoint
    # A filename listed in an unrelated field is not an available loader choice.
    original = transport.nodes["CLIPLoader"]
    transport.nodes["CLIPLoader"] = {"description": str(original)}
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="model choices are missing"):
        provider.probe_readiness()


def test_h3_requires_decoder_node(endpoint):
    provider, transport = endpoint
    del transport.nodes["VAEDecode"]
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="VAEDecode"):
        provider.probe_readiness()


@pytest.mark.parametrize(
    "queue", [{"queue_running": []}, {"queue_running": [1], "queue_pending": []}]
)
def test_h3_queue_must_be_known_idle(endpoint, queue):
    provider, transport = endpoint
    transport.queue = queue
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="queue"):
        provider.probe_readiness()


def test_h3_missing_media_tools_block(endpoint, monkeypatch):
    provider, _ = endpoint
    monkeypatch.setattr(h3_hardware.shutil, "which", lambda name: None)
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="ffmpeg"):
        provider.probe_readiness()


def test_h3_unavailable_disk_blocks(endpoint, monkeypatch):
    provider, _ = endpoint
    monkeypatch.setattr(
        h3_hardware.shutil, "disk_usage", lambda path: (_ for _ in ()).throw(OSError())
    )
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="disk space"):
        provider.probe_readiness()


def test_shared_parser_never_fabricates_memory():
    inventory = parse_comfy_runtime({"devices": [], "system": {"ram_total": True, "ram_free": 3}})
    assert inventory.ram_total_bytes is None
    assert inventory.ram_free_bytes is None
    assert inventory.version is None
