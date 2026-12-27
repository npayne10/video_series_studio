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
    """Return the uniquely evidenced destination, if any."""
    return transit_assessment(system, action, contract, planets)[0]


def transit_assessment(
    system: str,
    action: str,
    contract: str,
    planets: tuple[str, ...],
    scene_fields: tuple[tuple[str, str], ...] = (),
) -> tuple[str | None, str]:
    """Require a route in the Shot. Scene metadata may corroborate or veto it."""
    if not system.endswith(" system") or system in {
        "star system",
        "solar system",
        "planetary system",
    }:
        return None, "A uniquely named system is required."
    named = rf"(?:the )?{re.escape(system)}\b"
    route = rf"\bthrough {named}"
    if len(re.findall(route, action)) != 1:
        return None, f"Expected one passage through {system} in the Shot action."
    depiction = (
        r"\b(?:panorama|panoramic|map|diagram|orbital paths|all planets|multiple planets|every planet|planetary alignment|"
        r"system wide|entire system|whole system|star chart|constellation)\b"
        r"|\b(?:its|their) (?:stars?|planets?|moons?|layout|boundaries|structure)\b"
        r"|\b(?:show|reveal|depict|frame|display|render|capture) (?:the )?(?:view |flight )?through\b"
        rf"|\b{named} (?:s |is |remains )?(?:visible|shown|depicted|revealed|stars?|planets?|moons?|layout|structure|boundaries)\b"
    )
    for field, text in (("Shot", contract), *scene_fields):
        if not text:
            continue
        remainder = re.sub(route, "", text)
        if field != "Shot":
            # Trim only the location clause. Keep the rest of the field for
            # conflict checks, even when it repeats the same place later.
            remainder = re.sub(rf"\b(?:in|within|inside) {named}", "", remainder)
            if field == "Scene setting" and re.fullmatch(
                rf"(?:(?:exterior|orbital|space|approach|deep|setting|near|orbit) )*{named}", text
            ):
                remainder = ""
        if re.search(depiction, text) or re.search(r"\bsystems?\b", remainder):
            return (
                None,
                f"{field} contains a possible system view or another system mention. Check this wording: {text}",
            )
    matches = [name for name in planets if name and re.search(rf"\b{re.escape(name)}\b", contract)]
    if len(matches) != 1:
        return None, "Expected one registered planet in the Shot. Matches: " + (
            ", ".join(matches) or "none"
        )
    destination = matches[0]
    for field, text in scene_fields:
        if any(
            other and other != destination and re.search(rf"\b{re.escape(other)}\b", text)
            for other in planets
        ):
            return None, f"{field} names a different planet. Check this wording: {text}"
    target = rf"\btowards? (?:the )?(?:distant )?(?:blue green )?(?:(?:planet|world) )?{re.escape(destination)}\b"
    if not re.search(target, action):
        return None, f"The Shot action does not establish travel toward {destination}."
    return destination, ""
