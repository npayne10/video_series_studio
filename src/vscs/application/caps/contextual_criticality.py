"""Conservative shot-local composition interpretation, not asset approval."""

from __future__ import annotations

import re
from dataclasses import dataclass

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.criticality_prominence import ProminenceFinding, extract_prominence
from vscs.application.story.shot_planning import ShotPlan

POLICY = "W2.6.1C.1-v1"
_NEGATIVE = re.compile(
    r"\b(?:not|never|no|without|offscreen|off-screen|unseen|hidden|excluded|"
    r"avoid|omit|imagined|hypothetical|might|could|if|unless|instead)\b",
    re.IGNORECASE,
)
_CAMERA = (
    r"(?:the\s+)?(?:[\w-]+\s+){0,3}(?:camera|viewpoint)"
    r"\s+(?:slowly\s+|smoothly\s+|gradually\s+)?"
)
_TARGET = (
    r"(?:approaches|advances towards?|moves towards?|pushes in towards?|"
    r"dollies towards?|tracks towards?|focuses on|centres on|centers on|"
    r"settles on|holds on|frames|reveals)"
)
_SETTING = (
    r"(?:moves through|travels through|tracks through|glides through|"
    r"advances through|pans across|establishes|reveals)"
)
_ARTICLE = r"(?:the\s+|an?\s+)?"


@dataclass(frozen=True, slots=True)
class ContextualInterpretation:
    findings: tuple[ProminenceFinding, ...]
    warnings: tuple[str, ...] = ()


def shot_fields(shot: ShotPlan) -> tuple[tuple[str, str], ...]:
    return (
        ("required_action", shot.required_action),
        ("production_objective", shot.production_objective),
        ("narrative_purpose", shot.narrative_purpose),
        ("continuity_in", shot.continuity_in),
        ("continuity_out", shot.continuity_out),
        *(("shot_constraints", text) for text in shot.shot_constraints),
    )


def _name_pattern(name: str) -> str:
    return r"(?<!\w)" + re.escape(name.strip()) + r"(?!\w)"


def interpret_composition(
    shot: ShotPlan,
    name: str,
    *,
    registered_names: tuple[str, ...],
    is_setting: bool,
) -> ContextualInterpretation:
    """Interpret named camera targets and explicit shared framing in Shot fields.

    A spatial association alone cannot establish visibility. Match complete
    canonical names, reject ambiguous overlaps and avoid extrapolation from Scene
    context, camera category, runtime or a binding's READY status.
    """
    if not name.strip():
        return ContextualInterpretation(())
    exact = _name_pattern(name)
    fields = shot_fields(shot)
    # A contradictory or conditional mention anywhere in the Shot needs review.
    for field, text in fields:
        for clause in re.split(r"[.!?;\n]+", text):
            if re.search(exact, clause, re.IGNORECASE) and _NEGATIVE.search(clause):
                return ContextualInterpretation((), (f"{field}: ambiguous/negative asset mention",))
    findings = list(extract_prominence(shot, name))
    asset = _ARTICLE + re.escape(name.strip())
    # Require a grammatical boundary, not just a word prefix (console cabinet).
    tail = r"(?=\s*(?:$|[,;:]|\b(?:beside|next to|within|inside|in|while|with)\b))"
    rules = [
        (rf"{_CAMERA}{_TARGET}\s+{asset}{tail}", AssetUsage.PRIMARY),
        (
            rf"{asset}\s+(?:remains|stays|is)\s+(?:clearly\s+)?visible"
            r"(?:\s+(?:beside|next to|in the same frame as)\b|$)",
            AssetUsage.SECONDARY,
        ),
        (
            rf"{asset}\s+(?:remains|stays|is)\s+in (?:the )?background\b",
            AssetUsage.INCIDENTAL,
        ),
    ]
    if is_setting:
        rules.append((rf"{_CAMERA}{_SETTING}\s+{asset}{tail}", AssetUsage.PRIMARY))
        rules.append(
            (
                rf"(?:establish|show|reveal)\s+{asset}{tail}",
                AssetUsage.PRIMARY,
            )
        )
    for field, text in fields:
        if field not in {"required_action", "production_objective", "narrative_purpose"}:
            continue
        for clause in re.split(r"[.!?;\n]+", text):
            excerpt = clause.strip()
            if not excerpt or _NEGATIVE.search(excerpt):
                continue
            # Suppress shorter names when a longer canonical name occurs in the
            # same clause. Conservative even if both could be intended.
            if any(
                other.strip().casefold() != name.strip().casefold()
                and len(other.strip()) > len(name.strip())
                and re.search(exact, other.strip(), re.IGNORECASE)
                and re.search(_name_pattern(other), excerpt, re.IGNORECASE)
                for other in registered_names
                if other.strip()
            ):
                continue
            for pattern, usage in rules:
                if not re.search(r"(?<!\w)" + pattern, excerpt, re.IGNORECASE):
                    continue
                finding = ProminenceFinding(field, excerpt, usage)
                if finding not in findings:
                    findings.append(finding)
    return ContextualInterpretation(tuple(findings))
