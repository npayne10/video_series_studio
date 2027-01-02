"""One explicitly authorised OpenAI opening edit. No retries, fallback or approval."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from typing import Any

from vscs.application.production_execution.openai_opening import (
    ENDPOINT,
    checked_layout_guide,
    validate_opening_config,
)
from vscs.application.production_execution.opening_refinement import (
    REFINEMENT,
    protect_frame,
    refinement_inputs,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    OpeningImageInput,
    OpeningImageOutput,
    ShotOpeningCandidateError,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningRequest,
    digest,
    verified_raster,
)


def _client(model: str) -> Any:
    from vscs.infrastructure.ai.configured_openai import ConfiguredOpenAI

    key = ConfiguredOpenAI(model).api_key()
    try:
        module = import_module("openai")
        return module.OpenAI(
            api_key=key,
            base_url=ENDPOINT,
            max_retries=0,
            timeout=240,
            http_client=module.DefaultHttpxClient(follow_redirects=False),
        )
    except Exception:
        raise ShotOpeningCandidateError(
            "Unable to initialise OpenAI Images. Check the SDK and VSCS Settings."
        ) from None


@dataclass(frozen=True)
class OpenAIOpeningProvider:
    config: OpeningImageConfiguration
    client_factory: Callable[[str], Any] = _client

    def configuration_for(self, request: ShotOpeningRequest) -> OpeningImageConfiguration:
        validate_opening_config(request, self.config)
        return self.config

    def generate(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        inputs: tuple[OpeningImageInput, ...],
        attempt_id: str,
    ) -> OpeningImageOutput:
        if (
            configuration != self.configuration_for(request)
            or tuple(i.reference for i in inputs) != request.references
        ):
            raise ShotOpeningCandidateError("Approved opening or ordered references changed.")
        files = []
        for index, item in enumerate(inputs, 1):
            if digest(item.content) != item.reference.sha256:
                raise ShotOpeningCandidateError("Reference content changed.")
            kind, width, height = verified_raster(item.content)
            if (width, height) != (item.reference.width, item.reference.height):
                raise ShotOpeningCandidateError("Reference geometry changed.")
            files.append((f"input-{index}.{kind.lower()}", item.content, "image/" + kind.lower()))
        settings = json.loads(configuration.settings_json)
        options: dict[str, Any] = {}
        refinement = configuration.workflow_id == REFINEMENT
        if refinement:
            parent, mask = refinement_inputs(request, configuration)
            files.insert(0, ("opening.png", parent, "image/png"))
            options["mask"] = ("mask.png", mask, "image/png")
        else:
            files.append(
                (
                    settings["layout_guide"]["filename"],
                    checked_layout_guide(configuration),
                    "image/png",
                )
            )
        try:
            with self.client_factory(configuration.model) as client:
                response = client.images.edit(
                    model=configuration.model,
                    image=files,
                    prompt=settings["prompt"],
                    quality=settings["quality"],
                    size=settings["size"],
                    n=1,
                    output_format="png",
                    **options,
                )
            if len(response.data or ()) != 1:
                raise ValueError("Expected one image")
            raw = base64.b64decode(response.data[0].b64_json or "", validate=True)
            if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Expected PNG")
            if refinement:
                raw = protect_frame(parent, mask, raw)
            usage = getattr(response, "usage", None)
            counts = {
                name: getattr(usage, name, None)
                for name in ("input_tokens", "output_tokens", "total_tokens")
            }
            return OpeningImageOutput(
                raw,
                str(getattr(response, "_request_id", "") or ""),
                {
                    name: value
                    for name, value in counts.items()
                    if type(value) is int and value >= 0
                },
            )
        except ShotOpeningCandidateError:
            raise
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            detail = f"HTTP {status}" if type(status) is int else "Connection or response error"
            raise ShotOpeningCandidateError(
                f"{detail}. Check account access, billing, model and SDK. No automatic retry. "
                "Check usage before authorising another attempt."
            ) from None
