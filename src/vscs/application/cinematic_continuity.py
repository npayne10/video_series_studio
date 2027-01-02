"""Review-only interpretation of a shot opening against published final-frame evidence."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from vscs.application.production_execution.shot_boundary_keyframes import (
    GovernedShotBoundaryError,
    GovernedShotBoundaryStore,
    boundary_evidence,
)
from vscs.application.production_package import ProductionPackage
from vscs.application.timed_asset_presence import TimedAssetPresencePlan

_CONTINUE = re.compile(
    r"\b(?:continues?|continuing|maintains?|preserv(?:e|es|ed)|unchanged|same as|carries forward)\b",
    re.I,
)
_CUT = re.compile(
    r"\b(?:cut to|cuts to|hard cut|new (?:composition|viewpoint|angle)|scene change|time jump|reverse angle)\b",
    re.I,
)
_CONTRA = re.compile(
    r"\b(?:not|never|no longer|revers(?:e|es|ed|ing)|opposite|turns? (?:back|away)|away from|reced(?:es|ing)|stops?|stationary|disappears?|abruptly|teleports?)\b",
    re.I,
)
_RESERVED = {
    "the",
    "and",
    "a",
    "an",
    "its",
    "as",
    "to",
    "for",
    "of",
    "in",
    "on",
    "is",
    "are",
    "with",
    "from",
    "both",
    "clearly",
    "under",
    "shot",
    "previous",
    "established",
    "approach",
    "direction",
    "heading",
    "preserved",
    "scale",
    "design",
    "relationship",
    "toward",
    "towards",
    "spatial",
    "continues",
    "unchanged",
    "remains",
    "lighting",
    "starlight",
    "visible",
    "position",
    "same",
    "at",
    "by",
    "this",
    "their",
    "it",
    "screen",
    "through",
    "moving",
    "forward",
    "stable",
}


def _words(value: str) -> set[str]:
    return set(re.findall(r"[\w-]{3,}", value.casefold())) - _RESERVED


def _field(data: dict[str, Any], key: str) -> str:
    for layer in (data.get("production"), data.get("governed"), data):
        if isinstance(layer, dict) and layer.get(key) is not None:
            return str(layer[key]).strip().casefold()
    return ""


def _names(package: ProductionPackage) -> dict[str, str]:
    names = {}
    for item in package.assets:
        view = item.get("production") or item
        key = str(view.get("asset_id", ""))
        match = re.match(r"(.+?)\s+is required\b", str(view.get("requirement", "")), re.I)
        name = str(view.get("name") or (match[1] if match else "")).strip()
        if name and key:
            names[key] = name
    return names


def _mentions(text: str, name: str) -> bool:
    return bool(name and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I))


def reconcile(
    value: dict[str, Any],
    package: ProductionPackage,
    previous: ProductionPackage | None,
    root: Path,
    choice: str,
    declared: str,
) -> dict[str, Any]:
    """Keep normal series entries and legacy pre-production directives usable."""
    if choice not in {"auto", "continuous", "new_composition"}:
        raise ValueError("Unknown opening choice")
    source = value["previous_shot_id"]
    if not source:
        return value
    opening = value["current_opening_state"]
    closing = value["previous_closing_state"]
    directive = value["shot_boundary_mode"] == "continuous"
    same_episode = source.partition("-SCN-")[0] == package.shot_id.partition("-SCN-")[0]
    store = GovernedShotBoundaryStore(root)
    problem = ""
    frame = None
    try:
        if store.current_closing(source):
            frame = store.require_current_closing(source)
    except (GovernedShotBoundaryError, OSError, ValueError, TypeError) as exc:
        problem = f"Cannot verify the published closing frame. {exc}"
    semantic = bool(
        _CONTINUE.search(opening)
        and re.search(
            r"\b(?:preserved|established|unchanged|same|continuing|maintain|preserve)\b",
            opening,
            re.I,
        )
    )
    if (
        choice == "auto"
        and not frame
        and not problem
        and not (semantic and not directive and package.timed_asset_presence)
    ):
        return value
    value.update(
        boundary_choice=choice,
        boundary_assessment="review required",
        boundary_source="",
        later_introductions=[],
    )
    cut = bool(
        _CUT.search(opening) and not re.search(r"\b(?:no|without|avoid|never|not)\b", opening, re.I)
    )
    if choice == "new_composition" or (choice == "auto" and cut and not directive):
        value.update(
            shot_boundary_mode="new_composition",
            source_shot_id="",
            effective_opening_state=opening,
            opening_resolution="intentional-new-composition",
            inheritance_mode="new-composition",
            carry_forward_required_asset_ids=[],
            missing_carried_asset_ids=[],
            continuity_conflicts=[],
            blocking_continuity_conflicts=[],
            boundary_assessment="Intentional new composition · no frame inherited",
        )
        if not opening or (directive and not cut and len(_words(opening)) == 0):
            value["blocking_continuity_conflicts"] = [
                "Define a new opening in Action Performance before choosing a cut."
            ]
        return value
    issues = []
    if not previous or (declared and declared != source) or source >= package.shot_id:
        issues.append("Check the declared predecessor. A current earlier shot is required.")
    if problem or frame is None:
        issues.append(
            problem or f"No published closing frame for {source}. Publish it before inheriting."
        )
    else:
        value["boundary_source"] = (
            f"{source} · revision {frame.source_media_revision} · frame {frame.frame_index} of {frame.frame_count} · {frame.source_media_id} · {frame.boundary_id}"
        )
        value["boundary_evidence"] = boundary_evidence(frame)
    required = [
        key
        for key in value["previous_final_active_asset_ids"]
        if key not in value["previous_boundary_exit_asset_ids"]
    ]
    active = value["current_opening_active_asset_ids"]
    missing = [key for key in required if key not in active]
    extra = [key for key in active if key not in required]
    value.update(carry_forward_required_asset_ids=required, missing_carried_asset_ids=missing)
    if missing:
        issues.append(
            "Missing carried assets at frame zero. Review timing or previous exits for "
            + ", ".join(missing)
        )
    if extra:
        issues.append(
            "New assets at frame zero cannot use the same image. Review timing or select a cut for "
            + ", ".join(extra)
        )
    names = _names(package)
    if package.timed_asset_presence:
        plan = TimedAssetPresencePlan.from_dict(package.timed_asset_presence)
        if plan.shot_id != package.shot_id:
            issues.append("Timing belongs to another shot.")
        for row in plan.presences:
            if row.from_frame and row.asset_id not in active:
                value["later_introductions"].append(
                    f"{row.asset_id} · {row.introduction.value} from frame {row.from_frame}"
                )
                if _mentions(opening, row.asset_id) or _mentions(
                    opening, names.get(row.asset_id, "")
                ):
                    issues.append(
                        f"Opening mentions delayed asset {row.asset_id}. Check Action Performance."
                    )
    old = value["previous_screen_direction"]
    if old == "preserve_previous" and previous:
        old = _field(previous.continuity, "screen_direction") or old
    new = value["current_screen_direction"]
    inherit = new in ("preserve_previous", "same", "unchanged", "")
    value["resolved_screen_direction"] = old if inherit else new
    if old and not inherit and old != new:
        issues.append(f"Screen direction changes from {old} to {new}. Review Camera.")
    opposed = {"left_to_right": "right to left", "right_to_left": "left to right"}.get(old)
    if opposed and opposed in opening.lower().replace("-", " "):
        issues.append("Opening direction contradicts the previous camera.")
    if previous:
        for key in ("key_direction", "key_quality"):
            before = _field(previous.lighting, key)
            after = _field(package.lighting, key)
            if before and after and before != after and after != "preserve_previous":
                issues.append(f"Lighting {key} changes from {before} to {after}. Review Lighting.")
    lighting = value["current_lighting_continuity"]
    if re.search(r"\b(?:reverse|opposite|replace|change|switch)\b", lighting, re.I):
        issues.append("Lighting notes indicate a possible change. Review Lighting.")
    if cut or _CONTRA.search(opening):
        issues.append(
            "Opening signals a cut, reversal or possible contradiction. Check the opening or choose a new composition."
        )
    shared = _words(opening) & _words(closing)
    matched = [
        k
        for k in required
        if k in names and _mentions(opening, names[k]) and _mentions(closing, names[k])
    ]
    compatible = bool(
        semantic
        and (matched or len(shared) >= 2)
        and required
        and lighting
        and old
        and same_episode
    )
    if choice == "auto" and not (
        same_episode and (directive or compatible or (opening and opening == closing and required))
    ):
        issues.append(
            "Opening intent is ambiguous. Choose continuous inheritance or an intentional new composition."
        )
    if not closing:
        issues.append("The previous shot has no closing state.")
    value.update(continuity_conflicts=list(issues), blocking_continuity_conflicts=issues)
    if issues:
        value.update(
            shot_boundary_mode="review_required",
            source_shot_id="",
            boundary_assessment="Review required · " + " ".join(issues),
        )
        return value
    value.update(
        shot_boundary_mode="continuous",
        source_shot_id=source,
        inheritance_mode="previous-shot-closing-state",
        effective_opening_state=closing,
        opening_resolution="verified-closing-frame",
        boundary_assessment=(
            "Explicit continuous choice" if choice == "continuous" else "Compatible continuation"
        )
        + " · verified frame, matching opening assets · preserve heading, scale, relative position and lighting at the join",
    )
    return value
