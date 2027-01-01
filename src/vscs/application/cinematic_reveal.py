"""Deterministic, review-only projections from compiled Action & Performance."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)

_RANGE = re.compile(
    r"(?<![\w.+-])(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s)?\s*(?:[-\u2013—]|to)\s*"
    r"(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s)\s*[:\uff1a]",
    re.I,
)
_REVEAL = re.compile(r"\b(?:becomes? visible|(?:is |are )?revealed|reveal(?:s|ing)?)\b", re.I)
_GROUP = re.compile(r"\bformations?\b", re.I)
_CONFLICT = re.compile(
    r"\b(?:not|never|no|without|invisible|already|hidden|until|disappears?|exits?|leaves?|or)\b",
    re.I,
)
_MARK = "Gradual reveal through frame "
_MARKER = re.compile(r"Gradual reveal through frame (\d+) \((asset|formation)\)\.")


@dataclass(frozen=True)
class RevealProposal:
    plan: TimedAssetPresencePlan
    summary: str
    package_fingerprint: str
    boundary: str = ""


def _names(assets: tuple[dict[str, Any], ...]) -> dict[str, str]:
    result: dict[str, str] = {}
    for asset in assets:
        record = asset.get("production") or asset
        key = str(record.get("asset_id") or "").upper()
        match = re.match(r"^(.+?)\s+is\s+required\b", str(record.get("requirement", "")), re.I)
        name = str(record.get("name") or (match[1] if match else "")).strip()
        if key and name:
            result[key] = name
    return result


def _mentions(text: str, name: str) -> bool:
    return bool(name and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I))


def _resolve(
    subject: str, narrative: str, names: dict[str, str], ships: set[str], opening: str
) -> str:
    matches = {k for k, v in names.items() if _mentions(subject, k) or _mentions(subject, v)}
    if _GROUP.search(subject) and not matches:
        # A collective noun can refer to a named ship class only when the
        # narrative explicitly links the two and the prefix is unambiguous.
        for sentence in re.split(r"[.!?;\n]", narrative):
            if not _GROUP.search(sentence):
                continue
            for key in ships:
                name = names.get(key, "")
                stem = re.sub(
                    r"\s+(?:battleship|warship|cruiser|frigate|ship)$", "", name, flags=re.I
                )
                if not stem or stem.casefold() in {"ship", "warship", "battleship", "the", "a"}:
                    continue
                if re.search(
                    rf"\b{re.escape(stem)}\s+(?:(?:warship|ship|battleship|defensive)\s+){{0,2}}formations?\b",
                    sentence,
                    re.I,
                ):
                    matches.add(key)
    if len(matches) != 1:
        raise ValueError(
            "Reveal subject missing or ambiguous. Review the named asset and timing notes."
        )
    target = next(iter(matches))
    if (
        _mentions(opening, names[target])
        or _mentions(opening, target)
        or (_GROUP.search(subject) and _GROUP.search(opening))
    ):
        raise ValueError(
            f"{target} is mentioned in the opening and a later reveal. Review its opening state."
        )
    return target


def propose(
    plan: TimedAssetPresencePlan,
    assets: tuple[dict[str, Any], ...],
    action: dict[str, Any],
    fingerprint: str,
) -> RevealProposal | None:
    notes = str(action.get("timing_notes") or "")
    narrative = str(action.get("temporal_narrative") or "")
    if not _REVEAL.search(notes + narrative):
        return None
    ranges = list(_RANGE.finditer(notes))
    if not ranges or not _REVEAL.search(notes) or notes[: ranges[0].start()].strip():
        raise ValueError(
            "No unambiguous timed reveal. Review Action Performance for an explicit start and end."
        )
    names = _names(assets)
    ships = {p.asset_id.upper() for p in plan.presences if p.asset_kind is TimedAssetKind.SHIP}
    changes: dict[str, tuple[int, int, bool]] = {}
    previous = 0
    for i, match in enumerate(ranges):
        start, end = (Decimal(n) * plan.frames_per_second for n in match.groups())
        if (
            start != int(start)
            or end != int(end)
            or start < previous
            or start >= end
            or end > plan.frame_count
        ):
            raise ValueError(
                "Timing ranges overlap, are unordered, off the frame grid or outside the Shot."
            )
        previous = int(end)
        clause = notes[match.end() : ranges[i + 1].start() if i + 1 < len(ranges) else None].strip()
        if re.search(r"\b(?:disappears?|exits?|leaves?|hides?|enters?|appears?)\b", clause, re.I):
            raise ValueError("Additional entrance or removal needs explicit timing review.")
        if not _REVEAL.search(clause):
            continue
        if not start or _CONFLICT.search(clause) or len(_REVEAL.findall(clause)) != 1:
            raise ValueError(
                "Conflicting or ambiguous reveal. Review the opening and timing notes."
            )
        key = _resolve(clause, narrative, names, ships, str(action.get("opening_state") or ""))
        if key in changes or key not in ships:
            raise ValueError("Repeated reveal or unsupported subject. Review timing explicitly.")
        changes[key] = (int(start), int(end) - 1, bool(_GROUP.search(clause)))
    if not changes:
        return None
    rows = []
    explanations = []
    for row in plan.presences:
        window = changes.get(row.asset_id.upper())
        if window:
            first, last, formation = window
            if row.from_frame or row.through_frame != plan.frame_count - 1 or row.notes:
                raise ValueError("Existing timing or notes require individual review.")
            note = f"{_MARK}{last} ({'formation' if formation else 'asset'})."
            row = replace(
                row, from_frame=first, introduction=AssetPresenceIntroduction.REVEAL, notes=note
            )
            explanations.append(
                f"{row.asset_id} · {first}\u2013{last} gradual reveal · visible through {row.through_frame}"
            )
        rows.append(row)
    if len(explanations) != len(changes):
        raise ValueError("Reveal does not map uniquely to the governed asset rows.")
    summary = " | ".join(explanations)
    if any(group for _, _, group in changes.values()):
        summary += ". One shared design. Review vessel count, spacing and motion in the introduction guide and video."
    return RevealProposal(replace(plan, presences=tuple(rows)), summary, fingerprint)


def formation_end(row: TimedAssetPresence) -> int | None:
    marker = _MARKER.fullmatch(row.notes)
    if not marker or marker[2] != "formation":
        return None
    end = int(marker[1])
    if (
        row.introduction is not AssetPresenceIntroduction.REVEAL
        or row.asset_kind is not TimedAssetKind.SHIP
        or not 0 < row.from_frame <= end <= row.through_frame
    ):
        raise ValueError("Invalid formation reveal range")
    return end


def opening_intent(
    intent: dict[str, Any], plan: TimedAssetPresencePlan, assets: tuple[dict[str, Any], ...]
) -> dict[str, Any]:
    """Limit still-image conditioning to frame-zero facts while keeping original evidence."""
    later = {row.asset_id.upper() for row in plan.presences if formation_end(row) is not None}
    if not later:
        return intent
    names = _names(assets)
    terms = {"formation", "formations", "fleet", "fleets", "warships", "battleships", *later}
    for key in later:
        name = names.get(key, "")
        if name:
            terms.add(name)
            terms.add(
                re.sub(r"\s+(?:battleship|warship|ship|cruiser|frigate)$", "", name, flags=re.I)
            )

    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items()}
        if isinstance(value, (tuple, list)):
            return [clean(item) for item in value]
        if isinstance(value, str):
            return " ".join(
                part
                for part in re.split(r"(?<=[.!?])\s+|\n+", value)
                if not any(_mentions(part, t) for t in terms)
            )
        return value

    if any(_mentions(str(intent["opening_state"]), term) for term in terms):
        raise ValueError(
            "Opening state mentions the later formation. Review frame-zero continuity."
        )
    result = {
        key: clean(value) if key not in {"reference_evidence", "opening_state"} else value
        for key, value in intent.items()
    }
    result["objective"] = intent["opening_state"]
    return result


def span_reveal(
    plan: TimedAssetPresencePlan, first: int, last: int, active: tuple[str, ...]
) -> tuple[tuple[str, ...], str]:
    """Compile only fixed vocabulary from reviewed markers, never free-form notes."""
    hidden: list[str] = []
    directions: list[str] = []
    for row in plan.presences:
        if not row.notes.startswith(_MARK):
            continue
        marker = _MARKER.fullmatch(row.notes)
        if (
            not marker
            or row.introduction is not AssetPresenceIntroduction.REVEAL
            or not row.from_frame
            or row.asset_kind is not TimedAssetKind.SHIP
        ):
            raise ValueError("Invalid reviewed reveal interval.")
        end = int(marker[1])
        if not row.from_frame <= end <= row.through_frame:
            raise ValueError("Reveal end outside governed presence.")
        formation = marker[2] == "formation"
        if last < row.from_frame:
            if formation:
                hidden.extend(
                    (
                        "formation",
                        "formations",
                        "fleet",
                        "fleets",
                        "warship",
                        "warships",
                        "battleship",
                        "battleships",
                    )
                )
            continue
        if first > row.through_frame:
            continue
        if row.asset_id.upper() not in active or first < row.from_frame or last > row.through_frame:
            raise ValueError("Reveal and active span disagree.")
        subject = f"the {'formation using' if formation else 'vessel'} {row.asset_id}"
        if formation:
            directions.append(
                f"Show multiple distinct vessels sharing the {row.asset_id} design in formation. Preserve their separation, relative scale and spacing throughout the reveal and continuing travel."
            )
        if first > end:
            directions.append(f"Keep {subject} established while motion continues.")
            continue
        duration = (min(last, end) - first + 1) / plan.frames_per_second
        finish = (
            "Maintain the established view with continuous movement."
            if end <= last
            else "Continue the partial reveal."
        )
        directions.append(
            f"Continue from the local guide. Gradually reveal {subject} over the first {duration:g} seconds of this segment. Preserve heading and camera travel without a cut or sudden appearance. {finish}"
        )
    return tuple(hidden), " ".join(directions)


def reviewed_reveal_plan(raw: dict[str, Any] | None) -> TimedAssetPresencePlan | None:
    if raw and any(
        isinstance(row, dict) and str(row.get("notes", "")).startswith(_MARK)
        for row in raw.get("presences", ())
    ):
        return TimedAssetPresencePlan.from_dict(raw)
    return None
