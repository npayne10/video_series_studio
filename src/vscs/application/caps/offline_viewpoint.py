"""Advisory, shot-local viewpoint suggestions. No persistence or provider access."""

from __future__ import annotations

import re
from dataclasses import dataclass

from vscs.domain.caps.production_contract import CanonicalReferenceView as View

from .production_criticality import ProductionCriticalitySnapshot

# A hint opens a human review. It never requests or authorises a new image.
_DIRECTION = r"(?:front|rear|back)[ -](?:left|right)"
_ANGLE = re.compile(
    rf"\b(?:three[ -]quarter(?:s)?(?:[ -]{_DIRECTION})?|{_DIRECTION}(?:[ -]three[ -]quarter)?"
    r"|(?:left|right)[ -]profile|close[ -]up|detail insert"
    r"|(?:front|rear|back|side|port|starboard|left|right|top|bottom|aerial|interior|orbit)"
    r"(?=[ -](?:views?|angles?|shots?)\b)|profile|overhead|from (?:above|below|behind)"
    r"|from (?:the )?(?:front|rear|back|port|starboard|side)(?![ -](?:left|right)))\b",
    re.I,
)
_ORBIT = re.compile(r"\borbit\b", re.I)
# These may describe camera motion or an angle outside the supported vocabulary.
_MANUAL = re.compile(
    r"\b(?:orbits? around|camera orbits?|fly[ -]?around|turntable|360[ -]degree|"
    r"low[ -]angle|high[ -]angle|bird.s[ -]eye|(?:front|rear|left|right) and "
    r"(?:front|rear|left|right)|(?:front|rear|side|profile) views)\b",
    re.I,
)
_UNCERTAIN = re.compile(
    r"\b(?:not|never|no|without|avoid|omit|off[ -]?screen|hidden|instead|if|unless|"
    r"might|could|possibly|optional|or|either|unseen|excluded)\b",
    re.I,
)
_OTHER = re.compile(r"\bno close[ -]up characters?\b", re.I)
_VIEWS = {
    "front": View.FRONT,
    "rear": View.REAR,
    "back": View.REAR,
    "port": View.PORT,
    "starboard": View.STARBOARD,
    "left": View.LEFT,
    "right": View.RIGHT,
    "top": View.TOP,
    "bottom": View.BOTTOM,
    "aerial": View.AERIAL,
    "overhead": View.TOP,
    "interior": View.INTERIOR,
    "orbit": View.ORBIT,
    "left profile": View.PROFILE_LEFT,
    "right profile": View.PROFILE_RIGHT,
    "close up": View.DETAIL,
    "detail insert": View.DETAIL,
    "from above": View.TOP,
    "from below": View.BOTTOM,
    "from behind": View.REAR,
}


def viewpoint_hint(text: str) -> bool:
    return bool(_ANGLE.search(text) or _ORBIT.search(text) or _MANUAL.search(text))


@dataclass(frozen=True, slots=True)
class ViewSuggestion:
    field: str
    excerpt: str
    view: View | None
    orientation: str
    reason: str


def _angle(value: str) -> tuple[View | None, str]:
    direction = re.search(_DIRECTION, value, re.I)
    if direction or "quarter" in value.lower():
        orientation = (
            direction.group().lower().replace(" ", "-").replace("back-", "rear-")
            if direction
            else ""
        )
        return View.PRIMARY_THREE_QUARTER, orientation
    key = value.lower().replace("-", " ")
    if key.startswith("from ") and key not in _VIEWS:
        key = key.split()[-1]
    return _VIEWS.get(key), ""


def _targeted(text: str, phrase: str, angle: re.Match[str]) -> bool:
    """Require a grammatical link, not merely a subject somewhere in the frame."""
    before, after = text[: angle.start()].strip(), text[angle.end() :].strip()
    name = rf"(?<!\w){re.escape(phrase)}(?!\w)"
    if re.search(
        name + r"(?:['\u2019]s)?(?: (?:seen |shown |viewed )?(?:in|from|at)(?: a| the)?)?$",
        before,
        re.I,
    ):
        return True
    return bool(
        re.match(
            rf"^(?:(?:view|angle|shot) )?(?:of |on |showing |depicting |"
            rf"(?:view|angle|shot),? (?:the )?camera (?:approaches|advances towards?|frames) )"
            rf"(?:the )?{name}",
            after,
            re.I,
        )
    )


def suggest_viewpoint(
    snapshot: ProductionCriticalitySnapshot, asset_id: str, shot_id: str
) -> ViewSuggestion | None:
    """None means undecided. A suggestion with view=None explicitly retains MASTER only."""
    pair = (asset_id, shot_id)
    subjects = [s for s in snapshot.role_subjects if s[:2] == pair]
    if pair not in snapshot.reviewable_pairs or len(subjects) != 1:
        return None
    _, _, name, mapped = subjects[0]
    phrases = tuple(p for p in (name, mapped) if p)
    longer = [
        b[2]
        for b in snapshot.binding_context
        if b[1] != asset_id and name.casefold() in b[2].casefold()
    ]
    fields = dict(snapshot.shot_context).get(shot_id, ())
    basis: tuple[str, str] | None = None
    matches: dict[tuple[View, str], ViewSuggestion] = {}
    for field, text in fields:
        for clause in re.split(r"[.!?;\n]+", text):
            clause = clause.strip()
            if _MANUAL.search(clause):
                return None
            mentions = [
                p for p in phrases if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", clause, re.I)
            ]
            if mentions and any(n.casefold() in clause.casefold() for n in longer):
                return None
            if mentions and _UNCERTAIN.search(clause):
                return None
            if (
                mentions
                and not basis
                and field in {"required_action", "production_objective", "narrative_purpose"}
            ):
                basis = (field, text)
            # A prohibition on character close-ups says nothing about ship or planet angles.
            if not mentions and _OTHER.search(clause):
                clause = _OTHER.sub("", clause)
            for angle in _ANGLE.finditer(clause):
                # A shared instruction can target several subjects. Require attribution.
                if (
                    mentions
                    and re.search(r"\b(?:and|both)\b", clause, re.I)
                    and any(
                        re.search(rf"(?<!\w){re.escape(p)}(?!\w)", clause, re.I)
                        for other, sid, n, alias in snapshot.role_subjects
                        if sid == shot_id and other != asset_id
                        for p in (n, alias)
                        if p
                    )
                ):
                    return None
                if _UNCERTAIN.search(clause):
                    return None
                if not any(_targeted(clause, p, angle) for p in mentions):
                    # Only disregard a cue when it clearly belongs to another asset.
                    if not mentions and any(
                        _targeted(clause, p, angle)
                        for other, sid, n, alias in snapshot.role_subjects
                        if sid == shot_id and other != asset_id
                        for p in (n, alias)
                        if p
                    ):
                        continue
                    return None
                view, orientation = _angle(angle.group())
                if view is None:
                    return None
                matches.setdefault(
                    (view, orientation),
                    ViewSuggestion(
                        field,
                        text,
                        view,
                        orientation,
                        f"The Shot specifies {angle.group()} for {name}. Verify the angle against approved references.",
                    ),
                )
    if matches:
        return next(iter(matches.values())) if len(matches) == 1 else None
    if not basis:
        return None
    reason = f"The shot establishes {name} without specifying a dedicated viewing angle."
    if mapped and mapped.casefold() in basis[1].casefold():
        reason = f"The shot specifies a formation. It does not require a particular view of an individual {name}."
    elif re.search(rf"\btowards? (?:distant )?{re.escape(name)}\b", basis[1], re.I):
        reason = f"The shot establishes {name} as the destination without requiring a particular viewing angle."
    return ViewSuggestion(*basis, None, "", reason)
