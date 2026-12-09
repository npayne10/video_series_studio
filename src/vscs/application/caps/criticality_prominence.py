"""Narrow, asset-specific cinematic evidence from current governed Shot text."""

from __future__ import annotations

import re
from dataclasses import dataclass

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.story.shot_planning import ShotPlan


@dataclass(frozen=True, slots=True)
class ProminenceFinding:
    field: str
    excerpt: str
    usage: AssetUsage
    hero: bool = False
    detail: bool = False
    interaction: bool = False
    continuity: bool = False


def extract_prominence(shot: ShotPlan, name: str) -> tuple[ProminenceFinding, ...]:
    """Match explicit positive clauses only; a name mention is never prominence.

    No inference from camera size, total runtime, category or other assets.
    Unsupported language stays unknown rather than receiving a guessed class.
    """
    if not name.strip():
        return ()
    asset = r"(?:the\s+)?" + re.escape(name.strip())
    rules = (
        (rf"primary subject\s*:\s*{asset}", AssetUsage.PRIMARY, False, False, False, False),
        (
            rf"(?:observe|show|focus on|inspect|feature)\s+{asset}",
            AssetUsage.PRIMARY,
            False,
            False,
            False,
            False,
        ),
        (
            rf"(?:the\s+)?camera\s+(?:approaches|focuses on|tracks|moves through)\s+{asset}",
            AssetUsage.PRIMARY,
            False,
            False,
            False,
            False,
        ),
        (rf"secondary subject\s*:\s*{asset}", AssetUsage.SECONDARY, False, False, False, False),
        (
            rf"{asset}\s+is\s+(?:a\s+)?visible secondary (?:asset|subject)",
            AssetUsage.SECONDARY,
            False,
            False,
            False,
            False,
        ),
        (
            rf"{asset}\s+is\s+(?:an\s+)?incidental background (?:asset|object)",
            AssetUsage.INCIDENTAL,
            False,
            False,
            False,
            False,
        ),
        (rf"background asset\s*:\s*{asset}", AssetUsage.INCIDENTAL, False, False, False, False),
        (
            rf"story-critical visual identity\s*:\s*{asset}",
            AssetUsage.UNKNOWN,
            True,
            False,
            False,
            False,
        ),
        (
            rf"primary subject requiring detailed fidelity\s*:\s*{asset}",
            AssetUsage.PRIMARY,
            False,
            True,
            False,
            False,
        ),
        (
            rf"visible material interaction\s*:\s*{asset}",
            AssetUsage.UNKNOWN,
            False,
            False,
            True,
            False,
        ),
        (
            rf"visible continuity dependency\s*:\s*{asset}",
            AssetUsage.UNKNOWN,
            False,
            False,
            False,
            True,
        ),
    )
    fields = (
        ("required_action", shot.required_action),
        ("production_objective", shot.production_objective),
        ("narrative_purpose", shot.narrative_purpose),
        ("continuity_in", shot.continuity_in),
        ("continuity_out", shot.continuity_out),
        *(("shot_constraints", value) for value in shot.shot_constraints),
    )
    findings: list[ProminenceFinding] = []
    for field, text in fields:
        for clause in re.split(r"[.!?;\n]+", text):
            excerpt = clause.strip()
            for pattern, usage, hero, detail, interaction, continuity in rules:
                if re.fullmatch(pattern, excerpt, re.IGNORECASE):
                    finding = ProminenceFinding(
                        field, excerpt, usage, hero, detail, interaction, continuity
                    )
                    if finding not in findings:
                        findings.append(finding)
    return tuple(findings)
