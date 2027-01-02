"""Review-only role suggestions from explicit, current Shot evidence."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .asset_criticality import AssetCriticality as Role
from .contextual_criticality import _NEGATIVE
from .production_criticality import ProductionCriticalitySnapshot


@dataclass(frozen=True, slots=True)
class RoleSuggestion:
    role: Role
    reason: str
    source: str


def suggest_role(
    snapshot: ProductionCriticalitySnapshot, asset_id: str, shot_id: str
) -> RoleSuggestion | None:
    pair = (asset_id, shot_id)
    if pair not in snapshot.reviewable_pairs or pair not in snapshot.unresolved_pairs:
        return None
    subjects = [s for s in snapshot.role_subjects if s[:2] == pair]
    if len(subjects) != 1:
        return None
    _, _, name, mapped = subjects[0]
    evidence = [
        shot
        for asset in snapshot.assessments
        if asset.asset_id == asset_id
        for shot in asset.shots
        if shot.evidence and shot.evidence[0].shot_id == shot_id
    ]
    if (
        len(evidence) != 1
        or evidence[0].conflicts
        or any(e.visible is False for e in evidence[0].evidence)
    ):
        return None

    # Shorter registered names must not inherit another subject's role.
    longer = {
        b[2]
        for b in snapshot.binding_context
        if b[1] != asset_id and len(b[2]) > len(name) and name.casefold() in b[2].casefold()
    }
    findings: list[RoleSuggestion] = []
    continuity: RoleSuggestion | None = None
    for field, text in dict(snapshot.shot_context).get(shot_id, ()):
        for clause in re.split(r"[.!?;\n]+", text):
            for phrase in (name, mapped):
                if not phrase:
                    continue
                match = re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", clause, re.I)
                if not match:
                    continue
                if phrase == name and any(
                    other.casefold() in clause.casefold() for other in longer
                ):
                    return None
                if _NEGATIVE.search(clause) or re.search(
                    r"\b(?:absent|invisible|possibly|optional|may|or)\b", clause, re.I
                ):
                    return None
                source = f"{field} — {clause.strip()}"
                if phrase != name:
                    source = f"Story mapping to {asset_id}. {source}"
                before = clause[: match.start()].lower().strip()
                after = clause[match.end() :].lower().strip()
                if field in {"continuity_in", "continuity_out"}:
                    if field == "continuity_in" and re.search(
                        r"\b(?:carry forward|maintain|preserve)\b", before
                    ):
                        continuity = RoleSuggestion(
                            Role.SUPPORTING,
                            f"Keep {name} recognisable for continuity with the previous shot.",
                            source,
                        )
                    continue
                if field not in {"required_action", "production_objective", "narrative_purpose"}:
                    continue
                suggestion = _role_in_clause(name, before, after, source)
                if suggestion:
                    findings.append(suggestion)
    if len({s.role for s in findings}) > 1:
        return None
    return findings[0] if findings else continuity


def _role_in_clause(name: str, before: str, after: str, source: str) -> RoleSuggestion | None:
    if re.match(r"(?:is |remains )?(?:only )?in the background\b", after):
        return RoleSuggestion(Role.BACKGROUND, f"{name} provides background detail.", source)
    if re.search(r"\b(?:hero shot of|hero close up of) (?:the )?$", before + " "):
        return RoleSuggestion(
            Role.HERO, f"The hero framing requires the visual identity of {name}.", source
        )
    if re.match(
        r"(?:continues|approaches|travels|moves|flies|passes|crosses|enters|leaves)\b", after
    ):
        return RoleSuggestion(
            Role.FEATURED, f"Follow {name} as the moving subject of this shot.", source
        )
    if re.search(r"\b(?:towards?|approaches) (?:distant )?$", before + " "):
        return RoleSuggestion(
            Role.FEATURED, f"Establish {name} as the visible destination of the approach.", source
        )
    if re.match(r"(?:become|becomes|remain|remains) visible\b", after):
        return RoleSuggestion(
            Role.FEATURED, f"The reveal makes {name} a primary subject of this shot.", source
        )
    if re.search(r"\b(?:show|establish|reveal|frame|feature) (?:the |a |an )?$", before + " ") or (
        re.search(r"\b(?:show|establish|reveal|frame|feature)\b", before)
        and re.search(r"\band (?:the )?(?:layered |distant )?$", before + " ")
    ):
        return RoleSuggestion(
            Role.FEATURED, f"Show {name} clearly as a primary subject of the composition.", source
        )
    return None
