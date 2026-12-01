"""Offline classification and validation of multi-angle camera conditioning.

The CameraAngle node emits text. Its angles must never be represented as a
physical camera transform or an independently verified geometric elevation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CameraControlCapability:
    """Auditable capability statement for a compiled ComfyUI camera route."""

    mode: str
    camera_node_type: str
    conditioning_route: str
    horizontal_degrees: int
    vertical_degrees: int
    zoom: int
    geometric_transform: bool
    verified: bool
    failures: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "camera_node_type": self.camera_node_type,
            "conditioning_route": self.conditioning_route,
            "horizontal_degrees": self.horizontal_degrees,
            "vertical_degrees": self.vertical_degrees,
            "zoom": self.zoom,
            "geometric_transform": self.geometric_transform,
            "verified": self.verified,
            "failures": list(self.failures),
        }


def inspect_compiled_camera_conditioning(
    graph: dict[str, Any],
    *,
    horizontal_degrees: int,
    vertical_degrees: int,
    prompt_fragment: str,
) -> CameraControlCapability:
    """Verify Qwen text conditioning, MASTER binding and active LoRA path.

    A valid classification means the *prompt* is wired; it does not mean the
    resulting pixels exhibit a correct physical camera angle.
    """
    failures: list[str] = []

    def inputs(node_id: str, node_type: str) -> dict[str, Any]:
        node = graph.get(node_id)
        if not isinstance(node, dict) or node.get("class_type") != node_type:
            failures.append(f"Missing or incorrect {node_type} node {node_id}")
            return {}
        values = node.get("inputs")
        if not isinstance(values, dict):
            failures.append(f"Missing inputs for {node_id}")
            return {}
        return values

    camera = inputs("221", "CameraAngle")
    positive = inputs("219:151", "TextEncodeQwenImageEditPlus")
    routing = inputs("219:148", "FluxKontextMultiReferenceLatentMethod")
    sampler = inputs("219:169", "KSampler")
    scale = inputs("219:160", "FluxKontextImageScale")
    lora = inputs("219:220", "LoraLoaderModelOnly")
    sampling = inputs("219:145", "ModelSamplingAuraFlow")

    if camera.get("horizontal_angle") != horizontal_degrees:
        failures.append("CameraAngle horizontal setting does not match requested angle")
    if camera.get("vertical_angle") != vertical_degrees:
        failures.append("CameraAngle vertical setting does not match requested angle")
    if camera.get("image") != ["1", 0]:
        failures.append("CameraAngle preview is not bound to the MASTER loader")
    if scale.get("image") != ["1", 0] or positive.get("image1") != ["219:160", 0]:
        failures.append("Qwen image conditioning is not bound to the MASTER")
    prompt = positive.get("prompt")
    if not isinstance(prompt, str) or "<sks>" not in prompt or prompt_fragment not in prompt:
        failures.append("Camera description does not reach Qwen positive text conditioning")
    if routing.get("conditioning") != ["219:151", 0] or sampler.get("positive") != [
        "219:148",
        0,
    ]:
        failures.append("Qwen positive camera conditioning does not reach KSampler")
    if sampling.get("model") != ["219:220", 0] or "multiple-angles-lora" not in str(
        lora.get("lora_name", "")
    ):
        failures.append("Qwen multiple-angle LoRA is not in the active model route")

    return CameraControlCapability(
        mode="prompt_guided_image_edit",
        camera_node_type="CameraAngle",
        conditioning_route="literal_camera_text_to_qwen_positive",
        horizontal_degrees=horizontal_degrees,
        vertical_degrees=vertical_degrees,
        zoom=int(camera.get("zoom", 0)) if isinstance(camera.get("zoom"), int) else 0,
        geometric_transform=False,
        verified=not failures,
        failures=tuple(failures),
    )
