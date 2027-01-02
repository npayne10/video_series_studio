"""Resolve proposal model and credentials from the existing VSCS configuration."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import Any

from vscs.application.caps.provider_diagnostics import provider_failure
from vscs.infrastructure.ai.credentials import AICredentialStore
from vscs.infrastructure.configuration import AIProvider, ConfigurationService


@dataclass(frozen=True, slots=True)
class ConfiguredOpenAI:
    model: str

    @classmethod
    def resolve(cls, configuration: ConfigurationService) -> ConfiguredOpenAI:
        settings = configuration.settings.ai
        if settings.provider is not AIProvider.OPENAI:
            raise ValueError(
                "OpenAI is not enabled in VSCS Settings; offline assessment remains available"
            )
        model = settings.openai_model.strip()
        if not model:
            raise ValueError("Configure an OpenAI model in VSCS Settings")
        return cls(model)

    def api_key(self) -> str:
        try:
            key = AICredentialStore().get_openai_api_key()
        except Exception:
            raise ValueError(
                "Unable to read OpenAI credentials; check secure storage in Settings"
            ) from None
        if not key:
            raise ValueError("Configure an OpenAI API key in VSCS Settings")
        return key


def checked_client(api_key: str, model: str, *, vision: bool) -> Any:
    """Verify API visibility before inference; metadata is not capability proof."""
    try:
        module = import_module("openai")
        client = module.OpenAI(api_key=api_key, max_retries=0, timeout=90)
        metadata = client.models.retrieve(model)
    except Exception as exc:
        raise ValueError(
            f"Model availability check failed: {provider_failure(exc, vision=vision)}. "
            "No inference submitted."
        ) from None
    # Only explicit capability metadata can establish lack of support.
    # Standard /models responses normally omit these optional fields.
    modalities = getattr(metadata, "input_modalities", None)
    if vision and isinstance(modalities, (list, tuple)) and "image" not in modalities:
        raise ValueError(
            "Configured model does not advertise image input; change VSCS Settings. No inference submitted."
        )
    structured = getattr(metadata, "supports_structured_outputs", None)
    if structured is False:
        raise ValueError(
            "Configured model does not support structured output; change VSCS Settings. No inference submitted."
        )
    return client
