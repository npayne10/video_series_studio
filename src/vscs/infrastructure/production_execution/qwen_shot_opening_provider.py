"""Local Qwen reference-conditioned Shot opening candidate adapter.

No calls are made during construction or configuration. The candidate service
owns request-bound operator consent and isolated attempt persistence. A
read-only preflight checks the actual graph against the local node inventory.
This workflow is not yet GPU-qualified.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Any, Protocol
from uuid import uuid4

from vscs.application.caps.guided_edit_live_transport import (
    _history_file,
    _loopback_endpoint,
    _RejectRedirects,
)
from vscs.application.caps.managed_qwen_model_inventory import (
    validate_managed_qwen_model_choices,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    OpeningImageInput,
    OpeningImageOutput,
    ShotOpeningCandidateError,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningRequest,
    canonical_json,
    digest,
    verified_raster,
)
from vscs.infrastructure.workflows.registry import default_workflow_registry
from vscs.infrastructure.xcic_core.client import XCICCoreClient

WORKFLOW_ID = "qwen.shot-opening.v1"
_NEGATIVE = (
    "Redesigned assets, altered geometry or materials, duplicated instruments, "
    "invented components, assets that are absent at frame zero, text overlays, "
    "distorted proportions, unintended cropping, watermark."
)


class OpeningComfyTransport(Protocol):
    def object_info(self) -> dict[str, Any]: ...
    def queue_status(self) -> dict[str, Any]: ...
    def upload(self, content: bytes, filename: str, media_type: str) -> str: ...
    def submit(self, prompt: dict[str, Any]) -> str: ...
    def wait(self, prompt_id: str, timeout_seconds: float) -> dict[str, Any]: ...
    def fetch_output_image(self, image: dict[str, Any]) -> bytes: ...


class LocalOpeningComfyTransport(XCICCoreClient):
    """Reuse XCIC polling and submission with bounded, non-redirecting local I/O."""

    def __init__(self, endpoint: str) -> None:
        super().__init__(_loopback_endpoint(endpoint), timeout=30)
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _RejectRedirects()
        )

    def _read(
        self,
        path: str,
        method: str,
        body: bytes | None = None,
        content_type: str | None = None,
        limit: int = 40 * 1024 * 1024,
    ) -> bytes:
        url = f"{self.base_url}{path}"
        request = urllib.request.Request(
            url,
            data=body,
            method=method,
            headers={"Content-Type": content_type} if content_type else {},
        )
        with self._opener.open(request, timeout=self.timeout) as response:
            if response.geturl() != url or not 200 <= response.status < 300:
                raise ShotOpeningCandidateError("Local ComfyUI request was redirected or rejected")
            raw = bytes(response.read(limit + 1))
        if len(raw) > limit:
            raise ShotOpeningCandidateError("Local ComfyUI response exceeds size limit")
        return raw

    def _request(
        self, method: str, path: str, payload: dict[str, object] | None = None
    ) -> dict[str, Any]:
        if not (
            path in {"/object_info", "/system_stats", "/prompt", "/queue"}
            or re.fullmatch(r"/history/[a-zA-Z0-9_-]+", path)
        ):
            raise ShotOpeningCandidateError("Unexpected opening-frame transport route")
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        result = json.loads(self._read(path, method, body, "application/json" if body else None))
        if not isinstance(result, dict):
            raise ShotOpeningCandidateError("Unexpected local ComfyUI JSON response")
        return result

    def queue_status(self) -> dict[str, Any]:
        return self._request("GET", "/queue")

    def upload(self, content: bytes, filename: str, media_type: str) -> str:
        if not re.fullmatch(r"vscs_open_[0-9a-f]{32}_[1-3]\.(png|jpg|webp)", filename):
            raise ShotOpeningCandidateError("Invalid opening reference upload filename")
        boundary = uuid4().hex
        first = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="image"; filename="{filename}"\r\n'
            f"Content-Type: {media_type}\r\n\r\n"
        ).encode("ascii")
        last = (
            f"\r\n--{boundary}\r\n"
            'Content-Disposition: form-data; name="type"\r\n\r\ninput\r\n'
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="overwrite"\r\n\r\nfalse\r\n'
            f"--{boundary}--\r\n"
        ).encode("ascii")
        result = json.loads(
            self._read(
                "/upload/image",
                "POST",
                first + content + last,
                f"multipart/form-data; boundary={boundary}",
                limit=8192,
            )
        )
        if (
            not isinstance(result, dict)
            or result.get("name") != filename
            or result.get("type") != "input"
            or result.get("subfolder", "") != ""
        ):
            raise ShotOpeningCandidateError("ComfyUI did not confirm the exact reference upload")
        return filename

    def fetch_output_image(self, image: dict[str, Any]) -> bytes:
        filename, subfolder, kind = _history_file({"outputs": {"22": {"images": [image]}}}, "22")
        query = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": kind})
        return self._read(f"/view?{query}", "GET")


class QwenShotOpeningProvider:
    """Dedicated still-image backend; never uses video resolution selection."""

    def __init__(
        self, endpoint: str, *, seed: int = 1, transport: OpeningComfyTransport | None = None
    ) -> None:
        self.endpoint = _loopback_endpoint(endpoint)
        if not 0 <= seed < 2**64:
            raise ShotOpeningCandidateError("Invalid opening composition seed")
        self.seed = seed
        self.transport = transport or LocalOpeningComfyTransport(self.endpoint)

    @staticmethod
    def _template() -> str:
        return default_workflow_registry().require(WORKFLOW_ID).load_text()

    def configuration_for(self, request: ShotOpeningRequest) -> OpeningImageConfiguration:
        # The nominated native canvas uses Qwen's spatial alignment, not H3's
        # ResolutionSelector or a square canonical identity image.
        if request.width % 16 or request.height % 16:
            raise ShotOpeningCandidateError("Opening canvas must be divisible by 16 in both axes")
        if (request.width, request.height) != (1280, 720):
            raise ShotOpeningCandidateError(
                "Initial local Qwen opening qualification only supports the exact 1280x720 canvas"
            )
        template = self._template()
        graph = json.loads(template)
        config = OpeningImageConfiguration(
            provider_id="comfyui-local-qwen-opening",
            model=graph["2"]["inputs"]["unet_name"],
            workflow_id=WORKFLOW_ID,
            workflow_sha256=digest(template.encode("utf-8")),
            settings_json=canonical_json(
                {
                    "endpoint": self.endpoint,
                    "seed": self.seed,
                    "steps": 4,
                    "cfg": 1,
                    "sampler": "euler",
                    "scheduler": "simple",
                    "denoise": 1,
                    "negative_prompt": _NEGATIVE,
                }
            ),
            native_width=request.width,
            native_height=request.height,
            max_references=3,
        )
        config.validate(request)
        return config

    def _graph(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        names: tuple[str, ...],
        attempt: str,
    ) -> dict[str, Any]:
        if configuration != self.configuration_for(request):
            raise ShotOpeningCandidateError("Opening workflow or settings changed after consent")
        if len(names) != len(request.references) or not re.fullmatch(r"[0-9a-f]{32}", attempt):
            raise ShotOpeningCandidateError("Opening reference or attempt binding is incomplete")
        graph: dict[str, Any] = json.loads(self._template())
        graph["9"]["inputs"]["prompt"] = request.prompt
        graph["10"]["inputs"]["prompt"] = _NEGATIVE
        graph["13"]["inputs"].update(width=request.width, height=request.height)
        graph["20"]["inputs"]["seed"] = self.seed
        graph["22"]["inputs"]["filename_prefix"] = f"vscs_open_{attempt}"
        for index, name in enumerate(names, 1):
            node_id = str(30 + index)
            graph[node_id] = {"class_type": "LoadImage", "inputs": {"image": name}}
            for node in ("9", "10"):
                graph[node]["inputs"][f"image{index}"] = [node_id, 0]
        return graph

    @staticmethod
    def _validate_inventory(graph: dict[str, Any], inventory: dict[str, Any]) -> None:
        validate_managed_qwen_model_choices(graph, inventory)
        for node in graph.values():
            node_type = node["class_type"]
            spec = inventory.get(node_type, {})
            inputs = spec.get("input", {})
            required = inputs.get("required", {})
            optional = inputs.get("optional", {})
            bound = node["inputs"]
            if (
                node_type not in inventory
                or not isinstance(required, dict)
                or not isinstance(optional, dict)
                or set(required) - set(bound)
                or set(bound) - set(required) - set(optional)
            ):
                raise ShotOpeningCandidateError(f"Incompatible local ComfyUI schema: {node_type}")
            for field, value in bound.items():
                info = required.get(field, optional.get(field))
                if field == "image" and node_type == "LoadImage":
                    # Uploaded names do not exist until after preflight.
                    continue
                if (
                    isinstance(info, list)
                    and info
                    and isinstance(info[0], list)
                    and not isinstance(value, list)
                    and value not in info[0]
                    and node_type
                    not in {"UNETLoader", "CLIPLoader", "VAELoader", "LoraLoaderModelOnly"}
                ):
                    raise ShotOpeningCandidateError(
                        f"Unsupported ComfyUI choice: {node_type}.{field}"
                    )
                if isinstance(value, int | float) and isinstance(info, list) and len(info) > 1:
                    bounds = info[1]
                    if isinstance(bounds, dict) and (
                        value < bounds.get("min", value) or value > bounds.get("max", value)
                    ):
                        raise ShotOpeningCandidateError(
                            f"Out-of-range ComfyUI value: {node_type}.{field}"
                        )

    def preflight(self, request: ShotOpeningRequest) -> OpeningImageConfiguration:
        """Inventory-only readiness check: no upload, submission or generation."""
        config = self.configuration_for(request)
        names = tuple(f"vscs_open_preflight_{i}.png" for i in range(len(request.references)))
        graph = self._graph(request, config, names, "0" * 32)
        self._validate_inventory(graph, self.transport.object_info())
        queue = self.transport.queue_status()
        if queue.get("queue_running") != [] or queue.get("queue_pending") != []:
            raise ShotOpeningCandidateError(
                "Local ComfyUI queue is busy or unverified; do not submit another GPU job"
            )
        return config

    def generate(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        inputs: tuple[OpeningImageInput, ...],
        attempt_id: str,
    ) -> OpeningImageOutput:
        if configuration != self.preflight(request):
            raise ShotOpeningCandidateError("Opening configuration changed before generation")
        if tuple(item.reference for item in inputs) != request.references or not re.fullmatch(
            r"[0-9a-f]{32}", attempt_id
        ):
            raise ShotOpeningCandidateError("Opening inputs do not match exact reviewed authority")
        prepared = []
        for index, item in enumerate(inputs, 1):
            kind, width, height = verified_raster(item.content)
            if digest(item.content) != item.reference.sha256 or (width, height) != (
                item.reference.width,
                item.reference.height,
            ):
                raise ShotOpeningCandidateError("Opening input bytes changed")
            suffix, mime = {
                "PNG": ("png", "image/png"),
                "JPEG": ("jpg", "image/jpeg"),
                "WEBP": ("webp", "image/webp"),
            }[kind]
            prepared.append((item.content, f"vscs_open_{attempt_id}_{index}.{suffix}", mime))
        names = tuple(self.transport.upload(data, name, mime) for data, name, mime in prepared)
        if names != tuple(item[1] for item in prepared):
            raise ShotOpeningCandidateError("Uploaded opening reference names changed")
        graph = self._graph(request, configuration, names, attempt_id)
        prompt_id = self.transport.submit(graph)
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", prompt_id):
            raise ShotOpeningCandidateError("Invalid local ComfyUI request identity")
        history = self.transport.wait(prompt_id, 3600)
        filename, subfolder, kind = _history_file(history, "22")
        if not re.fullmatch(rf"vscs_open_{attempt_id}_[0-9]+_?\.png", filename):
            raise ShotOpeningCandidateError(
                "Opening output is not associated with the exact attempt"
            )
        raw = self.transport.fetch_output_image(
            {"filename": filename, "subfolder": subfolder, "type": kind}
        )
        return OpeningImageOutput(raw, prompt_id)
