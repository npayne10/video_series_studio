"""Central configuration and safe OpenAI availability checks."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from vscs.application.caps.provider_diagnostics import provider_failure
from vscs.infrastructure.ai.configured_openai import ConfiguredOpenAI
from vscs.infrastructure.ai.criticality_provider import OpenAICriticalityProvider
from vscs.infrastructure.ai.visual_provider import OpenAIVisualProvider
from vscs.infrastructure.configuration import AIProvider, ConfigurationService


def test_resolve_central_settings_without_credentials(tmp_path, monkeypatch):
    config = ConfigurationService(tmp_path / "settings.yaml")
    credentials = MagicMock(side_effect=AssertionError("No credential lookup during resolution"))
    monkeypatch.setattr("vscs.infrastructure.ai.configured_openai.AICredentialStore", credentials)
    with pytest.raises(ValueError, match="not enabled"):
        ConfiguredOpenAI.resolve(config)
    config.settings.ai.provider = AIProvider.OPENAI
    config.settings.ai.openai_model = "exact-configured-id"
    config.save()
    assert ConfiguredOpenAI.resolve(config).model == "exact-configured-id"
    credentials.assert_not_called()


@pytest.fixture
def client(monkeypatch):
    sdk = MagicMock()
    instance = sdk.OpenAI.return_value
    instance.models.retrieve.return_value = SimpleNamespace(id="configured-id")
    monkeypatch.setattr("vscs.infrastructure.ai.configured_openai.import_module", lambda _: sdk)
    credentials = MagicMock()
    credentials.get_openai_api_key.return_value = "test-key"
    monkeypatch.setattr(
        "vscs.infrastructure.ai.configured_openai.AICredentialStore", lambda: credentials
    )
    return sdk, instance


@pytest.mark.parametrize("provider", [OpenAIVisualProvider, OpenAICriticalityProvider])
def test_exact_model_preflight(provider, client):
    sdk, instance = client
    result = provider.from_configuration(ConfiguredOpenAI("configured-id"))
    assert result.identity == "openai:configured-id"
    sdk.OpenAI.assert_called_once_with(api_key="test-key", max_retries=0, timeout=90)
    instance.models.retrieve.assert_called_once_with("configured-id")
    instance.responses.parse.assert_not_called()


@pytest.mark.parametrize("status", [401, 403, 404, 429, 500])
def test_preflight_errors_are_redacted(status, client):
    _, instance = client
    failure = RuntimeError("secret-token raw request body")
    failure.status_code = status
    instance.models.retrieve.side_effect = failure
    with pytest.raises(ValueError, match="No inference submitted") as caught:
        OpenAIVisualProvider.from_configuration(ConfiguredOpenAI("configured-id"))
    assert "secret-token" not in str(caught.value)
    assert "raw request" not in str(caught.value)
    instance.responses.parse.assert_not_called()


def test_explicit_unsupported_capabilities(client):
    _, instance = client
    instance.models.retrieve.return_value = SimpleNamespace(input_modalities=["text"])
    with pytest.raises(ValueError, match="image input"):
        OpenAIVisualProvider.from_configuration(ConfiguredOpenAI("configured-id"))
    OpenAICriticalityProvider.from_configuration(ConfiguredOpenAI("configured-id"))
    instance.models.retrieve.return_value = SimpleNamespace(supports_structured_outputs=False)
    with pytest.raises(ValueError, match="structured output"):
        OpenAICriticalityProvider.from_configuration(ConfiguredOpenAI("configured-id"))
    instance.responses.parse.assert_not_called()


def test_vision_inference_error_does_not_claim_model_incompatible():
    failure = RuntimeError("secret-token")
    failure.status_code = 400
    message = provider_failure(failure, vision=True)
    assert "image-input" in message and "compatibility" in message
    assert "secret-token" not in message


def test_missing_credentials_prevents_network(monkeypatch, client):
    sdk, _ = client
    credentials = MagicMock()
    credentials.get_openai_api_key.return_value = ""
    monkeypatch.setattr(
        "vscs.infrastructure.ai.configured_openai.AICredentialStore", lambda: credentials
    )
    with pytest.raises(ValueError, match="API key"):
        OpenAIVisualProvider.from_configuration(ConfiguredOpenAI("configured-id"))
    sdk.OpenAI.assert_not_called()
