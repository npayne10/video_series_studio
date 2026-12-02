"""Read-only governed planning integration for advisory asset criticality."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from vscs.application.caps.asset_criticality import (
    AssetCriticalityAssessment,
    AssetShotEvidence,
    AssetUsage,
    assess_asset_criticality,
)
from vscs.application.caps.authoritative_shot_text import ShotTextAuthorityError
from vscs.application.shots.service import ShotPlanningService
from vscs.application.story.asset_resolver import (
    AssetBindingStatus,
    GovernedAssetResolutionService,
    ShotAssetBinding,
    ShotAssetVisualScope,
)
from vscs.application.story.lifecycle import StoryStatus
from vscs.application.story.shot_planning import GovernedShotPlanningService


@dataclass(frozen=True, slots=True)
class ProductionCriticalitySnapshot:
    story_id: str
    episode_id: str
    assessments: tuple[AssetCriticalityAssessment, ...]
    warnings: tuple[str, ...]
    fingerprint: str


def _fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _unique(ids: tuple[str, ...], label: str) -> None:
    if any(not item.strip() for item in ids) or len(set(ids)) != len(ids):
        raise ShotTextAuthorityError(f"Missing or duplicate {label} identities")


def binding_usage(
    binding: ShotAssetBinding,
    *,
    current: bool,
    scope_exempt: bool,
    subject_bound: bool,
) -> tuple[AssetUsage, bool | None]:
    """Use current reviewed scope, never default visibility or category as proof."""
    if not current:
        return AssetUsage.UNKNOWN, None
    if scope_exempt and binding.visual_scope is not ShotAssetVisualScope.VISIBLE_ASSET:
        # A conflicting explicit subject binding must not silently become contextual.
        if subject_bound:
            return AssetUsage.UNKNOWN, None
        return AssetUsage.CONTEXT_ONLY, False
    if (
        binding.visual_scope is ShotAssetVisualScope.VISIBLE_ASSET
        and binding.status is AssetBindingStatus.READY
    ):
        return (AssetUsage.PRIMARY if subject_bound else AssetUsage.UNKNOWN), True
    return AssetUsage.UNKNOWN, None


class ProductionCriticalityAdapter:
    """Read current project services without CAP resolution, inference or writes."""

    def __init__(
        self,
        shots: GovernedShotPlanningService,
        bindings: GovernedAssetResolutionService,
        legacy: ShotPlanningService,
    ) -> None:
        if bindings.shots is not shots:
            raise ValueError("Binding and Shot readers must share planning authority")
        if not (shots.projects is bindings.projects is legacy.projects):
            raise ValueError("Planning readers must share project authority")
        self.shots = shots
        self.bindings = bindings
        self.legacy = legacy

    def capture(self, story_id: str, episode_id: str) -> ProductionCriticalitySnapshot:
        """Refuse results if relevant evidence changes during capture."""
        first = self._capture(story_id, episode_id)
        if first != self._capture(story_id, episode_id):
            raise ShotTextAuthorityError("Production criticality evidence changed during capture")
        return first

    def assert_fresh(self, snapshot: ProductionCriticalitySnapshot) -> None:
        if snapshot != self.capture(snapshot.story_id, snapshot.episode_id):
            raise ShotTextAuthorityError("Production criticality evidence changed; review again")

    def _capture(self, story_id: str, episode_id: str) -> ProductionCriticalitySnapshot:
        episodes = self.shots.scenes.episodes
        story = episodes.stories.story(story_id)
        episode = episodes.plan(episode_id)
        if (
            story is None
            or story.status not in {StoryStatus.APPROVED, StoryStatus.LOCKED}
            or episode is None
            or episode.episode_id != episode_id
            or episode.story_id != story_id
        ):
            raise ShotTextAuthorityError("Approved Story and exact Episode ownership required")
        scenes = self.shots.scenes.list_plans(episode_id=episode_id)
        _unique(tuple(scene.scene_id for scene in scenes), "Scene")
        scene_ids = {scene.scene_id for scene in scenes}
        shots = self.shots.list_plans()
        _unique(tuple(shot.shot_id for shot in shots), "Shot")
        selected = tuple(shot for shot in shots if shot.scene_id in scene_ids)
        legacy = self.legacy.list_shots()
        _unique(tuple(shot.shot_id for shot in legacy), "legacy Shot")
        legacy_by_id = {shot.shot_id: shot for shot in legacy}
        bindings = self.bindings.list_bindings()
        _unique(tuple(binding.binding_id for binding in bindings), "binding")
        by_shot: dict[str, list[ShotAssetBinding]] = {}
        for binding in bindings:
            by_shot.setdefault(binding.shot_id, []).append(binding)
        assets = self.bindings.browser.assets.list()
        _unique(tuple(asset.asset_id for asset in assets), "asset")
        registered = {asset.asset_id for asset in assets}
        warnings: list[str] = []
        evidence: dict[str, list[AssetShotEvidence]] = {}
        expected: dict[str, set[str]] = {}
        # Existing planning records do not attest exhaustive per-asset coverage.
        # Never claim the selected episode is complete merely from its bindings.
        if not selected or {shot.scene_id for shot in selected} != scene_ids:
            warnings.append("Episode has missing Scene or Shot coverage")
        payload: list[object] = [
            asdict(story),
            asdict(episode),
            [asdict(scene) for scene in sorted(scenes, key=lambda item: item.scene_id)],
        ]
        for shot in sorted(selected, key=lambda item: item.shot_id):
            current = self.shots.is_production_ready(shot)
            matched = legacy_by_id.get(shot.shot_id)
            if matched is not None and (
                matched.scene_id != shot.scene_id or matched.sequence_number != shot.sequence_number
            ):
                raise ShotTextAuthorityError("Legacy and governed Shot identity conflict")
            linked = sorted(by_shot.get(shot.shot_id, []), key=lambda item: item.binding_id)
            if not current or not linked:
                warnings.append(f"{shot.shot_id}: stale Shot or missing bindings")
            payload.append(asdict(shot))
            payload.append(asdict(matched) if matched is not None else None)
            for binding in linked:
                if not binding.asset_id or binding.asset_id not in registered:
                    warnings.append(f"{binding.binding_id}: unresolved asset identity")
                    payload.append(asdict(binding))
                    continue
                upstream = self.bindings.is_upstream_current(binding)
                exempt = current and upstream and self.bindings.is_scope_exempt(binding)
                revision = _fingerprint(
                    [
                        asdict(story),
                        asdict(episode),
                        asdict(shot),
                        asdict(binding),
                        asdict(matched) if matched is not None else None,
                        current,
                        upstream,
                        exempt,
                    ]
                )
                payload.append(revision)
                # Exact identity alone cannot establish that legacy subject intent
                # is current against the governed plan. Retain it for review only.
                subject_bound = (
                    matched is not None and binding.asset_id in matched.subject_asset_ids
                )
                usage, visible = binding_usage(
                    binding,
                    current=current and upstream,
                    scope_exempt=exempt,
                    subject_bound=False,
                )
                if subject_bound:
                    warnings.append(
                        f"{binding.binding_id}: legacy subject intent needs reconciliation"
                    )
                    if usage is AssetUsage.CONTEXT_ONLY:
                        usage, visible = AssetUsage.UNKNOWN, None
                item = AssetShotEvidence(
                    asset_id=binding.asset_id,
                    story_id=story_id,
                    scene_id=shot.scene_id,
                    shot_id=shot.shot_id,
                    source=f"governed-binding:{binding.binding_id}",
                    source_fingerprint=revision,
                    usage=usage,
                    visible=visible,
                )
                evidence.setdefault(binding.asset_id, []).append(item)
                expected.setdefault(binding.asset_id, set()).add(shot.shot_id)
                if item.visible is None:
                    warnings.append(f"{binding.binding_id}: visibility not established")
            if matched is not None:
                bound = {binding.asset_id for binding in linked}
                for asset_id in sorted(set(matched.subject_asset_ids + matched.required_asset_ids)):
                    if asset_id not in bound:
                        warnings.append(f"{shot.shot_id}: unreconciled asset {asset_id}")
                        if asset_id in registered:
                            expected.setdefault(asset_id, set()).add(shot.shot_id)
        fingerprint = _fingerprint(payload)
        assessments = tuple(
            assess_asset_criticality(
                asset_id=asset_id,
                scope_id=f"{story_id}:{episode_id}:{fingerprint}",
                evidence=tuple(evidence.get(asset_id, [])),
                expected_shot_ids=tuple(sorted(shot_ids)),
                scope_complete=False,
            )
            for asset_id, shot_ids in sorted(expected.items())
        )
        return ProductionCriticalitySnapshot(
            story_id, episode_id, assessments, tuple(warnings), fingerprint
        )
