"""Compile accepted design text into a single view without changing the CAP audit."""

from __future__ import annotations

import re
from dataclasses import dataclass

from vscs.domain.assets.models import AssetCategory

# Ordered visual fields. Do not implicitly publish new metadata or operational knowledge.
_WORLD = ("geography", "terrain", "sky", "atmosphere", "climate")
_VESSEL = ("silhouette", "dimensions", "hull", "propulsion", "markings")
_OBJECT = ("geometry", "scale", "dimensions", "components", "controls", "display")
_FIELDS = {
    AssetCategory.ENVIRONMENT: _WORLD,
    AssetCategory.PLANET: _WORLD,
    AssetCategory.SHIP: _VESSEL,
    AssetCategory.VEHICLE: _VESSEL,
    AssetCategory.CHARACTER: (
        "anatomy",
        "proportions",
        "face",
        "eyes",
        "skin",
        "hair",
        "costume",
        "insignia",
    ),
    AssetCategory.LOCATION: (
        "layout",
        "scale",
        "architecture",
        "spatial_anchors",
        "fixtures",
        "windows",
        "doors",
    ),
    AssetCategory.PROP: _OBJECT,
    AssetCategory.TECHNOLOGY: _OBJECT,
    AssetCategory.UNIFORM: ("cut", "fit", "fabric", "insignia"),
}
_COMMON = (
    "appearance",
    "visual_identity",
    "materials",
    "colour",
    "colours",
    "colors",
    "texture",
    "palette",
)
_FRAMING = {
    AssetCategory.PLANET: "Show the entire planetary disc from orbit with space around the limb.",
    AssetCategory.ENVIRONMENT: "Show the environment from one natural viewpoint.",
    AssetCategory.LOCATION: "Show the spatial layout and fixed architectural relationships from one viewpoint.",
    AssetCategory.CHARACTER: "Show one person in a natural full-length pose with a clearly visible face.",
    AssetCategory.SHIP: "Show the entire vessel from outside in a single three-quarter view.",
    AssetCategory.VEHICLE: "Show the complete vehicle from outside in a single three-quarter view.",
}
_ID = re.compile(r"\b(?:CAP|STORY|EP|SC|SHT|REF)-[a-z0-9_-]+\b|\b[a-f0-9]{64}\b", re.I)
_HEADINGS = {
    "associated planet",
    "visual composition",
    "environmental conditions",
    "atmospheric colours",
    "atmospheric composition",
    "planetary appearance",
    "surface design language",
    "stellar composition",
    "primary worlds",
    "lighting design",
    "physical specifications",
    "hull materials",
    "colour scheme",
    "exterior design",
    "hull architecture",
    "dominion identification",
    "main engines",
    "propulsion system",
    "manoeuvring system",
    "configuration",
    "identification",
    "primary",
    "secondary",
    "lighting scheme",
    "technical specifications",
    "lighting variants",
    "colour palette",
    "color palette",
    "visual identity",
    "lighting",
    "illumination",
}
# Non-visible clauses within mixed legacy sections. Keep visible prohibitions intact.
_NONVISUAL = re.compile(
    r"\b(?:radiation hazards?|micrometeoroid|orbital mechanics|survey operations|"
    r"jump approach corridors?|well mapped|strategic purpose|ecosystem appears|permanently locked|"
    r"stable gravitational|navigation corridors?|safest in|breathable|oxygen-rich|"
    r"atmospheric density|jump system|quantum transition drive|attitude control|"
    r"asset id|reference id|production metadata|primary function|operating status|"
    r"registry assigned|mission role|crew capacity|operational status|"
    r"reference pack|reviewer|fingerprint|schema version)\b|^vacuum[.]?$",
    re.I,
)
_LAYOUT = re.compile(
    r"\b(?:reference sheet|specification sheet|infographic|contact sheet|"
    r"multiple views|side.by.side|three views|orthographic pack|turnaround sheet|"
    r"multi[- ]view|split[- ]screen|colour swatches|color swatches|comparison grid)\b",
    re.I,
)
_STATE = re.compile(
    r"^(?P<name>day(?:time|light)?|noon|morning|sunrise|sunset|evening|dusk|dawn|"
    r"terminator|night(?:time)?|canonical|default)"
    r"(?:\s+(?:orbit|side|lighting|view|state|mode))?"
    r"(?P<preferred>\s*\((?:canonical|default)\))?\s*(?:[:—-]\s*(?P<body>.*))?$",
    re.I,
)


@dataclass(frozen=True)
class VisualPrompt:
    positive: str
    negative: str
    blockers: tuple[str, ...]


def _lines(value: str) -> list[str]:
    return [line.strip(" \t#*_•-") for line in value.splitlines() if line.strip()]


def _lighting(text: str) -> str:
    """Choose one labelled block, preferring explicit canon, then day, then source order."""
    blocks: list[tuple[int, list[str]]] = []
    current: list[str] = []
    for line in _lines(text.replace(";", "\n")):
        line = re.sub(r"^(?:illumination|lighting(?: design)?)\s*:\s*", "", line, flags=re.I)
        match = _STATE.fullmatch(line)
        if not match:
            current.append(line)
            continue
        name = match["name"].lower()
        preferred = bool(match["preferred"]) or name in {"canonical", "default"}
        priority = 0 if preferred else 1 if name.startswith("day") else 2
        current = []
        if name not in {"canonical", "default"}:
            current.append(
                "Natural daylight" if name.startswith("day") else f"{name.title()} lighting"
            )
        if match["body"]:
            current.append(match["body"])
        blocks.append((priority, current))
    if not blocks:
        return text
    return "\n".join(min(blocks, key=lambda block: block[0])[1])


def _details(key: str, value: str) -> list[str]:
    label = key.replace("_", " ")
    result = []
    # Keep dimensions paired with their axes when a legacy file uses separate lines.
    if key == "dimensions":
        value = re.sub(
            r"(?im)^(?:overall )?(length|beam|height|width)[: \t]*\n\s*([0-9][^\n]*)",
            lambda m: f"{m[2]} in {m[1].lower()}",
            value,
        )
    exclusion = False
    for raw_line in value.splitlines():
        raw = raw_line.strip(" \t#*_•-")
        if raw.casefold() in {
            "do not introduce:",
            "never introduce:",
            "avoid:",
            "must never resemble:",
        }:
            exclusion = True
            continue
        if not raw_line.lstrip().startswith(("•", "-", "*")):
            exclusion = False
        line = re.sub(rf"^(?:{re.escape(label)}|{re.escape(key)})\s*:\s*", "", raw, flags=re.I)
        if line.casefold().startswith("associated planet") or _ID.match(line):
            continue
        line = _ID.sub("", line).strip(" —-")
        if not line or line.endswith(":") or line.casefold() in _HEADINGS | {label}:
            continue
        if _NONVISUAL.search(line) or _LAYOUT.search(line):
            continue
        if line.casefold() in {"overall length", "height", "beam"}:
            continue
        # Suppress inline field names but retain the visible value.
        line = re.sub(r"^[\w /-]{1,40}:\s+", "", line)
        line = re.sub(r"\b(?:approved )?MASTER\b", "original", line)
        line = re.sub(r"^Proposed\s+", "", line, flags=re.I)
        if exclusion and line:
            line = "Exclude " + line
        if line.strip(". "):
            result.append(line.rstrip(". "))
    return result


def compile_visual_prompt(
    category: AssetCategory,
    title: str,
    accepted: tuple[tuple[str, str], ...],
    *,
    inherited: bool = False,
) -> VisualPrompt:
    """Produce provider-neutral prose from reviewed fields and verified image roles."""
    values = dict(accepted)
    details = []
    for key in (*_FIELDS.get(category, _OBJECT), *_COMMON):
        parts = _details(key, values.get(key, ""))
        if not parts:
            continue
        if key in {"hair", "eyes", "skin", "face", "costume", "fabric", "insignia"}:
            details.append(f"The {key} should appear " + ", ".join(parts))
        elif key == "geography" and category in {AssetCategory.ENVIRONMENT, AssetCategory.PLANET}:
            features = [
                part
                for part in parts
                if len(part.split()) <= 4
                and not part.lower().startswith(("no ", "the ", "space ", "it "))
            ]
            if features:
                details.append("Show " + ", ".join(features))
            details.extend(part for part in parts if part not in features)
        elif key == "dimensions" and len(parts) > 1:
            details.append("Preserve the proportions implied by " + ", ".join(parts))
        elif key == "atmosphere" and category in {AssetCategory.ENVIRONMENT, AssetCategory.PLANET}:
            details.append("Render " + ", ".join(part.lower() for part in parts))
        else:
            details.extend(parts)
    blockers = (
        () if details else ("No visible design detail remains. Review the accepted CAP fields.",)
    )
    lighting = values.get("illumination") or values.get("lighting") or ""
    light = _details("illumination", _lighting(lighting))
    if light:
        details.append("Use " + ", ".join(light))
    subject = _ID.sub("", title).strip(" —-:") or f"the {category.value}"
    if _LAYOUT.search(subject) or "\n" in subject:
        subject = f"the {category.value}"
    framing = _FRAMING.get(
        category, "Keep the complete subject visible against a simple background."
    )
    if category is AssetCategory.ENVIRONMENT and inherited:
        framing = (
            "Show the entire disc of the supplied planet against deep space, with a clear margin "
            "around its limb. Match the image's coastlines, continental shapes, ocean distribution, "
            "orientation, colours and atmospheric rim. Exclude ships, fleets, artificial satellites, "
            "stations and debris. Keep concealed technology invisible."
        )
    elif inherited:
        framing += (
            " Match the supplied objects exactly in form, proportions, materials and placement."
        )
    prose = ". ".join(dict.fromkeys(details))
    prompt = (
        f"Create one photorealistic image of {subject} from a single camera position. "
        f"Fill the frame edge to edge with one continuous scene. {framing} {prose}."
    )
    negative = (
        "text overlays, captions, added lettering, diagrams, borders, inset images, split screens, "
        "comparison panels, multiple views, specification sheets, colour swatches, invented silhouette, "
        "unverified markings, inconsistent geometry"
    )
    return VisualPrompt(prompt, negative, blockers)
