"""Advisory, production-scoped asset criticality; never changes production authority."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum

POLICY_VERSION = "W2.6.1-v1"


class AssetCriticality(StrEnum):
    HERO = "A"
    FEATURED = "B"
    SUPPORTING = "C"
    BACKGROUND = "D"
    CONTEXTUAL = "E"


class AssetUsage(StrEnum):
    UNKNOWN = "unknown"
    PRIMARY = "primary"
    SECONDARY = "secondary"
    INCIDENTAL = "incidental"
    CONTEXT_ONLY = "context_only"


@dataclass(frozen=True, slots=True)
class AssetShotEvidence:
    """Explicit asset-specific evidence, not inferred from shot-wide camera settings.

    Source identifies the evidence producer and source_fingerprint binds its revision.
    None means unknown, not false. The caller must verify source authority.
    """

    asset_id: str
    story_id: str
    scene_id: str
    shot_id: str
    source: str
    source_fingerprint: str
    usage: AssetUsage = AssetUsage.UNKNOWN
    visible: bool | None = None
    story_critical_visual_identity: bool | None = None
    detailed_fidelity_required: bool | None = None
    material_interaction: bool | None = None
    material_continuity_dependency: bool | None = None

    def __post_init__(self) -> None:
        if not all(
            value.strip()
            for value in (
                self.asset_id,
                self.story_id,
                self.scene_id,
                self.shot_id,
                self.source,
                self.source_fingerprint,
            )
        ):
            raise ValueError("Evidence requires explicit identity, scope and provenance")
        if not isinstance(self.usage, AssetUsage):
            raise ValueError("Invalid asset usage")
        for value in (
            self.visible,
            self.story_critical_visual_identity,
            self.detailed_fidelity_required,
            self.material_interaction,
            self.material_continuity_dependency,
        ):
            if value is not None and not isinstance(value, bool):
                raise ValueError("Evidence flags must be boolean or unknown")


@dataclass(frozen=True, slots=True)
class ShotCriticalityAssessment:
    evidence: tuple[AssetShotEvidence, ...]
    classification: AssetCriticality | None
    reasons: tuple[str, ...]
    conflicts: tuple[str, ...]
    missing: tuple[str, ...]

    @property
    def review_required(self) -> bool:
        return self.classification is None


@dataclass(frozen=True, slots=True)
class AssetCriticalityAssessment:
    asset_id: str
    scope_id: str
    shots: tuple[ShotCriticalityAssessment, ...]
    highest_evidenced_class: AssetCriticality | None
    source_fingerprint: str
    missing_shot_ids: tuple[str, ...]
    scope_complete: bool

    @property
    def review_required(self) -> bool:
        return (
            not self.scope_complete
            or not self.shots
            or bool(self.missing_shot_ids)
            or any(shot.review_required for shot in self.shots)
        )


def _serialized(evidence: AssetShotEvidence) -> str:
    return json.dumps(asdict(evidence), sort_keys=True, ensure_ascii=False)


def _assess_shot(evidence: tuple[AssetShotEvidence, ...]) -> ShotCriticalityAssessment:
    conflicts: list[str] = []
    for field in (
        "visible",
        "story_critical_visual_identity",
        "detailed_fidelity_required",
        "material_interaction",
        "material_continuity_dependency",
    ):
        values = {getattr(item, field) for item in evidence} - {None}
        if len(values) > 1:
            conflicts.append(f"Conflicting {field}")
    usages = {item.usage for item in evidence} - {AssetUsage.UNKNOWN}
    if len(usages) > 1:
        conflicts.append("Conflicting asset usage")
    visible = any(item.visible is True for item in evidence)
    invisible = any(item.visible is False for item in evidence)
    hero = any(item.story_critical_visual_identity is True for item in evidence)
    detailed = any(item.detailed_fidelity_required is True for item in evidence)
    featured = any(
        item.material_interaction is True or item.material_continuity_dependency is True
        for item in evidence
    )
    context = AssetUsage.CONTEXT_ONLY in usages
    visual_role = bool(usages - {AssetUsage.CONTEXT_ONLY})
    if (invisible or context) and (visible or visual_role or hero or detailed or featured):
        conflicts.append("Non-visible context conflicts with visual requirements")
    if conflicts:
        return ShotCriticalityAssessment(evidence, None, (), tuple(conflicts), ())
    if context and invisible:
        classification = AssetCriticality.CONTEXTUAL
        reason = "Explicit non-visible narrative context"
    elif not visible:
        return ShotCriticalityAssessment(
            evidence, None, (), (), ("Explicit asset visibility or non-visible context",)
        )
    elif hero or (AssetUsage.PRIMARY in usages and detailed):
        classification = AssetCriticality.HERO
        reason = "Story-critical visual identity or primary subject requiring detailed fidelity"
    elif featured or AssetUsage.PRIMARY in usages or detailed:
        classification = AssetCriticality.FEATURED
        reason = "Prominent subject, material interaction, continuity or fidelity requirement"
    elif AssetUsage.SECONDARY in usages:
        classification = AssetCriticality.SUPPORTING
        reason = "Recognisable secondary visible asset"
    elif AssetUsage.INCIDENTAL in usages:
        classification = AssetCriticality.BACKGROUND
        reason = "Explicit incidental visible asset"
    else:
        return ShotCriticalityAssessment(
            evidence, None, (), (), ("Explicit visual role or fidelity requirement",)
        )
    return ShotCriticalityAssessment(evidence, classification, (reason,), (), ())


def assess_asset_criticality(
    *,
    asset_id: str,
    scope_id: str,
    evidence: tuple[AssetShotEvidence, ...],
    expected_shot_ids: tuple[str, ...],
    scope_complete: bool = False,
) -> AssetCriticalityAssessment:
    """Aggregate one asset's supplied scope; unknowns never erase evidenced requirements.

    Expected shots are asset-relevant shots, not every shot in an episode. The caller
    must establish their completeness. All results remain advisory.
    """
    if not asset_id.strip() or not scope_id.strip():
        raise ValueError("Asset and scope identity are required")
    if any(not shot.strip() for shot in expected_shot_ids):
        raise ValueError("Expected shot identities must not be blank")
    if len(set(expected_shot_ids)) != len(expected_shot_ids):
        raise ValueError("Duplicate expected shot identities")
    expected = set(expected_shot_ids)
    grouped: dict[str, list[AssetShotEvidence]] = {}
    for item in evidence:
        if item.asset_id != asset_id or item.shot_id not in expected:
            raise ValueError("Evidence outside requested asset or shot scope")
        grouped.setdefault(item.shot_id, []).append(item)
    shots: list[ShotCriticalityAssessment] = []
    for _, items in sorted(grouped.items()):
        if len({(item.story_id, item.scene_id) for item in items}) != 1:
            raise ValueError("Shot identity has conflicting Story or Scene scope")
        ordered = tuple(sorted(set(items), key=_serialized))
        shots.append(_assess_shot(ordered))
    classes = [shot.classification for shot in shots if shot.classification is not None]
    payload = {
        "policy": POLICY_VERSION,
        "asset": asset_id,
        "scope": scope_id,
        "complete": scope_complete,
        "expected": sorted(expected),
        "evidence": sorted({_serialized(item) for item in evidence}),
    }
    fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return AssetCriticalityAssessment(
        asset_id=asset_id,
        scope_id=scope_id,
        shots=tuple(shots),
        highest_evidenced_class=min(classes, default=None),
        source_fingerprint=fingerprint,
        missing_shot_ids=tuple(sorted(expected - grouped.keys())),
        scope_complete=scope_complete,
    )
