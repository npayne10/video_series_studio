"""One-call OpenAI Images API adapter; no fallback and no automatic retry."""

from __future__ import annotations

import base64
import json
from importlib import import_module
from typing import Any

from vscs.application.caps.openai_master_candidates import (
    ImageInput,
    ImageOutput,
    MasterImageRequest,
)
from vscs.application.caps.provider_diagnostics import provider_failure
from vscs.infrastructure.ai.configured_openai import ConfiguredOpenAI


class OpenAIMasterImageProvider:
    def __init__(self, client: Any) -> None:
        self.client = client

    @classmethod
    def from_request(cls, request: MasterImageRequest) -> OpenAIMasterImageProvider:
        key = ConfiguredOpenAI(request.settings.model).api_key()
        try:
            module = import_module("openai")
            client = module.OpenAI(api_key=key, max_retries=0, timeout=180)
        except Exception:
            raise ValueError("Unable to initialise OpenAI Images API; check Settings") from None
        return cls(client)

    def generate(self, request: MasterImageRequest, images: tuple[ImageInput, ...]) -> ImageOutput:
        plan = request.preparation
        parameters = {
            "model": request.settings.model,
            "prompt": plan.provider_prompt,
            "n": 1,
            "quality": request.settings.quality,
            "size": request.size,
            "output_format": "png",
        }
        try:
            if images:
                response = self.client.images.edit(
                    **parameters,
                    image=[
                        (f"input-{index}.{image.filename.rsplit('.', 1)[-1]}", image.content)
                        for index, image in enumerate(images, 1)
                    ],
                )
            else:
                response = self.client.images.generate(**parameters)
            if len(response.data or ()) != 1:
                raise ValueError("Expected one image result")
            data = response.data[0]
            raw = base64.b64decode(data.b64_json or "", validate=True)
            usage = getattr(response, "usage", None)
            return ImageOutput(
                raw,
                str(getattr(response, "_request_id", "") or ""),
                str(getattr(data, "revised_prompt", "") or ""),
                json.dumps(usage.model_dump(mode="json")) if usage is not None else "",
            )
        except Exception as exc:
            raise ValueError(
                "OpenAI image request did not return a usable result. "
                + provider_failure(exc)
                + ". No automatic retry was attempted."
            ) from None
