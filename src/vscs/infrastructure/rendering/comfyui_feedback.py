"""Read-only interpretation of ComfyUI feedback, independent of production authority.

Terminal output is endpoint-wide, not attributed to an individual workflow.
The internal raw log route is optional and version-dependent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

_MAX_ENTRIES = 2000
_MAX_CHARS = 256_000
_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SAMPLER = re.compile(r"\b(\d{1,8})\s*/\s*(\d{1,8})\s*\[[^\n]*\]")


def feedback_endpoints(*values: str | None) -> tuple[str, ...]:
    """Observe only distinct configured HTTP(S) origins/base paths, no credentials."""
    endpoints: list[str] = []
    for value in values:
        endpoint = (value or "").strip().rstrip("/")
        try:
            parts = urlsplit(endpoint)
            valid = (
                parts.scheme in {"http", "https"}
                and bool(parts.hostname)
                and parts.username is None
                and parts.password is None
                and not parts.query
                and not parts.fragment
            )
            # Access validates malformed ports too.
            _ = parts.port
        except ValueError:
            continue
        if valid and endpoint not in endpoints:
            endpoints.append(endpoint)
    return tuple(endpoints)


@dataclass(frozen=True, slots=True)
class FeedbackQueue:
    running: tuple[str, ...]
    pending: tuple[str, ...]

    @property
    def active(self) -> tuple[str, ...]:
        return self.running + self.pending


def parse_feedback_queue(raw: object) -> FeedbackQueue:
    if not isinstance(raw, dict):
        raise ValueError("Queue response is not an object")

    def ids(key: str) -> tuple[str, ...]:
        values = raw.get(key)
        if not isinstance(values, list):
            raise ValueError(f"Queue response missing {key}")
        result: list[str] = []
        for item in values:
            if (
                not isinstance(item, list)
                or len(item) < 2
                or not isinstance(item[1], str)
                or not item[1].strip()
            ):
                raise ValueError(f"Invalid prompt identity in {key}")
            result.append(item[1])
        return tuple(result)

    return FeedbackQueue(ids("queue_running"), ids("queue_pending"))


def parse_terminal_buffer(raw: object) -> tuple[tuple[str, str], ...]:
    if not isinstance(raw, dict) or not isinstance(raw.get("entries"), list):
        raise ValueError("Structured terminal buffer unavailable")
    result: list[tuple[str, str]] = []
    remaining = _MAX_CHARS
    for entry in reversed(raw["entries"][-_MAX_ENTRIES:]):
        if not isinstance(entry, dict) or not isinstance(entry.get("m"), str):
            raise ValueError("Invalid terminal buffer entry")
        message = (
            _CONTROL.sub("", _ANSI.sub("", entry["m"][-_MAX_CHARS:]))
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )
        timestamp = entry.get("t")
        stamp = str(timestamp)[:80] if isinstance(timestamp, (str, int, float)) else ""
        if not message:
            continue
        if remaining <= 0:
            break
        result.append((stamp, message[-remaining:]))
        remaining -= len(message)
    return tuple(reversed(result))


def terminal_text(entries: tuple[tuple[str, str], ...]) -> str:
    return "\n".join(
        f"{stamp}  {message.rstrip()}" if stamp else message.rstrip() for stamp, message in entries
    )


def new_terminal_entries(
    before: tuple[tuple[str, str], ...],
    after: tuple[tuple[str, str], ...],
) -> tuple[tuple[str, str], ...]:
    """Find overlap in the rolling buffer; if lost, no attributable new progress."""
    if not before:
        return ()
    if before == after:
        return ()
    # A bounded buffer may rotate or the server may restart. Match the longest
    # surviving suffix before claiming a sampler line is freshly observed.
    for count in range(min(len(before), len(after)), 0, -1):
        if before[-count:] == after[:count]:
            return after[count:]
    return ()


def latest_sampler_line(entries: tuple[tuple[str, str], ...]) -> str | None:
    """Expose a real tqdm step line, never calculate whole-job progress or ETA."""
    for _, message in reversed(entries):
        for line in reversed(message.splitlines()):
            if "%" not in line or not ("it/s" in line or "s/it" in line):
                continue
            match = _SAMPLER.search(line)
            if match and 0 <= int(match[1]) <= int(match[2]) and int(match[2]) > 0:
                return line.strip()[:300]
    return None


def terminal_provider_status(raw: object, prompt_id: str) -> str:
    if not isinstance(raw, dict) or not isinstance(raw.get(prompt_id), dict):
        return "terminal state not confirmed"
    status = raw[prompt_id].get("status")
    if not isinstance(status, dict):
        return "terminal state not confirmed"
    name = str(status.get("status_str", "")).lower()
    if name in {"error", "failed", "interrupted", "cancelled"}:
        return f"provider reported {name}"
    if name in {"success", "completed"} and status.get("completed") is True:
        return "provider reported completion (not media approval)"
    return "terminal state not confirmed"
