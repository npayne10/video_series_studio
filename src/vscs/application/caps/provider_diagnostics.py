"""Redacted diagnostics for bounded advisory provider requests."""

from __future__ import annotations


def provider_failure(exc: Exception, *, vision: bool = False) -> str:
    """Never include raw provider bodies, keys, headers, URLs or input data."""
    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None)
    name = type(exc).__name__
    if status == 404 or name == "NotFoundError":
        return "HTTP 404: configured model unavailable or inaccessible. Check Settings and API project access"
    if status == 401 or name == "AuthenticationError":
        return "HTTP 401: OpenAI authentication failed. Check the API key in Settings"
    if status == 403 or name == "PermissionDeniedError":
        return "HTTP 403: API project lacks permission. Check Settings and project permissions"
    if status == 429 or name == "RateLimitError":
        return "HTTP 429: API quota or rate limit reached. Check API billing and limits"
    if status == 400 or name == "BadRequestError":
        if vision:
            return (
                "HTTP 400: request rejected; check configured model image-input and structured-output "
                "support, or image/request compatibility"
            )
        return "HTTP 400: request rejected; check configured model structured-output support"
    if code == "model_not_found":
        return "Configured model not found. Check Settings and API project access"
    if name in {"APITimeoutError", "TimeoutError", "APIConnectionError"}:
        return "Provider connection or timeout failure. Check network and API availability"
    if isinstance(status, int) and 500 <= status <= 599:
        return "OpenAI service failure (5xx). Check service availability"
    return "Provider request failed; check API configuration and response compatibility"
