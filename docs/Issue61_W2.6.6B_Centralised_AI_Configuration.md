# W2.6.6B — Centralised AI configuration for production preparation

Both semantic and visual proposals use the active ProjectService's
ConfigurationService.settings.ai.provider and openai_model. No parallel
settings file, default model substitution, or editable workflow model field.
The existing Settings model selector is the only desktop model configuration
authority. Template/offline mode disables proposal actions, not manual review.
Refresh/reopen reflects Settings changes and clears stale unsaved semantic
proposals. A visual dialog with changed configuration must be reopened.

Cache lookup uses the configured exact model ID with the existing policy and
evidence fingerprints, without reading credentials or making network calls.
A changed model naturally misses the prior cache. Human-confirmed reviews
are unaffected. Live requests require explicit consent, existing credential
vault, and models.retrieve availability check before inference. No retries.
The standard OpenAI model metadata does not guarantee image input or
structured output capabilities; explicit negative metadata is rejected,
otherwise the authorized inference establishes compatibility. No capability
probe consuming extra inference credits and no fallback model.

Provider failures are reported using fixed sanitized messages for 404,
401, 403, 429, 400, network/timeouts and 5xx, without raw error bodies,
credentials, headers or prompt/image data. Availability failure prevents
inference. This increment integrates the desktop preparation workflows;
legacy explicit-model command-line audit entry point remains available
for reproducible offline/controlled qualification. Other existing AI
workflows and startup provider registration are not redesigned.
