"""Offline evidence for environment relationships. Never grants reference authority."""

from __future__ import annotations

import re

_PLANET = re.compile(r"CAP-PLN-\d{3,}", re.I)


def associated_planet(geography: str, dependencies: tuple[str, ...]) -> str | None:
    """Only a reviewed association or explicit planet reference can supply pixels."""
    targets = {item.upper() for item in dependencies if _PLANET.fullmatch(item)}
    lines = [line.strip() for line in geography.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        match = re.fullmatch(r"Associated Planet(?:\s*:\s*(.*))?", line, re.I)
        if not match:
            continue
        value = match[1] or (lines[index + 1] if index + 1 < len(lines) else "")
        identity = re.fullmatch(r"(CAP-PLN-\d{3,})(?:\s+[-\u2013\u2014]\s+.+)?", value, re.I)
        if not identity or len(_PLANET.findall(value)) != 1:
            raise ValueError("Review Associated Planet in geography: expected one planet ID")
        targets.add(identity[1].upper())
    if len(targets) > 1:
        raise ValueError("Conflicting associated planets: review the environment geography")
    return next(iter(targets), None)


def transit_destination(
    system: str, action: str, contract: str, planets: tuple[str, ...]
) -> str | None:
    """Recognise a single named transit route. Extra system cues require visual review.

    Inputs are normalized text, including all Shot fields and relevant Scene evidence.
    """
    if not system.endswith(" system") or system in {
        "star system",
        "solar system",
        "planetary system",
    }:
        return None
    route = rf"\bthrough (?:the )?{re.escape(system)}\b"
    if len(re.findall(route, action)) != 1:
        return None
    # A second reference, a system-wide view, or an explicit depiction blocks exemption.
    remainder = re.sub(route, "", contract)
    if re.search(
        r"\b(?:its|their) (?:stars?|planets?|moons?|layout|boundaries|structure)\b", remainder
    ):
        return None
    if re.search(r"\bsystems?\b", remainder) or re.search(
        r"\b(?:panorama|panoramic|map|diagram|orbital paths|all planets|multiple planets)\b",
        remainder,
    ):
        return None
    if re.search(
        r"\b(?:show|reveal|depict|frame|display|render|capture) (?:the )?(?:view |flight )?through\b",
        contract,
    ):
        return None
    matches = [name for name in planets if name and re.search(rf"\b{re.escape(name)}\b", contract)]
    if len(matches) != 1:
        return None
    destination = matches[0]
    target = rf"\btowards? (?:the )?(?:distant )?(?:blue green )?(?:(?:planet|world) )?{re.escape(destination)}\b"
    if not re.search(target, action):
        return None
    return destination
