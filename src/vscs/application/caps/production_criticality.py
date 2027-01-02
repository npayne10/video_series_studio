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
from vscs.application.caps.contextual_criticality import POLICY, interpret_composition, shot_fields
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
    reviewable_pairs: tuple[tuple[str, str], ...] = ()
    shot_context: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = ()
    binding_context: tuple[tuple[str, str, str, str, bool, bool], ...] = ()
    shot_scope_fingerprints: tuple[tuple[str, str], ...] = ()

    # Advisory names only. Never treated as reviewed role evidence.
    role_subjects: tuple[tuple[str, str, str, str], ...] = ()

    @property
    def unresolved_pairs(self) -> tuple[tuple[str, str], ...]:
        pairs = set()
        for assessment in self.assessments:
            for shot in assessment.shots:
                if shot.review_required:
                    pairs.add((assessment.asset_id, shot.evidence[0].shot_id))
            pairs.update((assessment.asset_id, shot_id) for shot_id in assessment.missing_shot_ids)
        return tuple(sorted(pairs))


@dataclass(frozen=True, slots=True)
class CriticalityReview:
    asset_id: str
    shot_id: str
    reviewer: str
    reason: str
    usage: AssetUsage
    visible: bool
    story_critical_visual_identity: bool = False
    detailed_fidelity_required: bool = False
    material_interaction: bool = False
    material_continuity_dependency: bool = False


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
        scene_by_id = {scene.scene_id: scene for scene in scenes}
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
        registered = {asset.asset_id: asset for asset in assets}
        names: dict[str, int] = {}
        for asset in assets:
            key = asset.name.strip().casefold()
            names[key] = names.get(key, 0) + 1
        registered_names = tuple(sorted(asset.name for asset in assets))
        shot_context: list[tuple[str, tuple[tuple[str, str], ...]]] = []
        shot_scope_fingerprints: list[tuple[str, str]] = []
        binding_context: list[tuple[str, str, str, str, bool, bool]] = []
        subjects: list[tuple[str, str, str, str]] = []
        reviewable: set[tuple[str, str]] = set()
        warnings: list[str] = []
        evidence: dict[str, list[AssetShotEvidence]] = {}
        expected: dict[str, set[str]] = {}
        # Existing planning records do not attest exhaustive per-asset coverage.
        # Never claim the selected episode is complete merely from its bindings.
        if not selected or {shot.scene_id for shot in selected} != scene_ids:
            warnings.append("Episode has missing Scene or Shot coverage")
        payload: list[object] = [
            POLICY,
            registered_names,
            asdict(story),
            asdict(episode),
            [asdict(scene) for scene in sorted(scenes, key=lambda item: item.scene_id)],
        ]
        for shot in sorted(selected, key=lambda item: item.shot_id):
            current = self.shots.is_production_ready(shot)
            shot_context.append((shot.shot_id, shot_fields(shot)))
            matched = legacy_by_id.get(shot.shot_id)
            if matched is not None and (
                matched.scene_id != shot.scene_id or matched.sequence_number != shot.sequence_number
            ):
                raise ShotTextAuthorityError("Legacy and governed Shot identity conflict")
            linked = sorted(by_shot.get(shot.shot_id, []), key=lambda item: item.binding_id)
            shot_scope_fingerprints.append(
                (
                    shot.shot_id,
                    _fingerprint(
                        [
                            POLICY,
                            asdict(story),
                            asdict(episode),
                            asdict(scene_by_id[shot.scene_id]),
                            asdict(shot),
                            asdict(matched) if matched is not None else None,
                            [asdict(binding) for binding in linked],
                            registered_names,
                            current,
                        ]
                    ),
                )
            )
            if not current or not linked:
                warnings.append(f"{shot.shot_id}: stale Shot or missing bindings")
            payload.append(asdict(shot))
            payload.append(asdict(matched) if matched is not None else None)
            vessel_names: dict[str, str] | None = None
            for binding in linked:
                if not binding.asset_id or binding.asset_id not in registered:
                    warnings.append(f"{binding.binding_id}: unresolved asset identity")
                    payload.append(asdict(binding))
                    continue
                upstream = self.bindings.is_upstream_current(binding)
                exempt = current and upstream and self.bindings.is_scope_exempt(binding)
                asset = registered[binding.asset_id]
                name = asset.name.strip()
                unique_name = bool(name) and names[name.casefold()] == 1
                binding_context.append(
                    (
                        binding.binding_id,
                        binding.asset_id,
                        name,
                        binding.visual_scope.value,
                        current and upstream,
                        exempt,
                    )
                )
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
                        name,
                        unique_name,
                        POLICY,
                        registered_names,
                        binding.expected_category.value,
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
                if current and upstream:
                    reviewable.add((binding.asset_id, shot.shot_id))
                    if unique_name and visible is True:
                        phrase = ""
                        if binding.expected_category.value == "ship":
                            if vessel_names is None:
                                vessel_names = self.bindings.story_vessel_mentions(shot)
                            mapped = vessel_names.get(binding.asset_id)
                            if isinstance(mapped, str):
                                phrase = mapped
                        subjects.append((binding.asset_id, shot.shot_id, name, phrase))
                    if unique_name:
                        interpretation = interpret_composition(
                            shot,
                            name,
                            registered_names=registered_names,
                            is_setting=binding.expected_category.value
                            in {"location", "environment"},
                        )
                        warnings.extend(
                            f"{binding.binding_id}: {warning}"
                            for warning in interpretation.warnings
                        )
                        for finding in interpretation.findings:
                            evidence[binding.asset_id].append(
                                AssetShotEvidence(
                                    asset_id=binding.asset_id,
                                    story_id=story_id,
                                    scene_id=shot.scene_id,
                                    shot_id=shot.shot_id,
                                    source=f"{finding.field}: {finding.excerpt}",
                                    source_fingerprint=revision,
                                    usage=finding.usage,
                                    visible=True,
                                    story_critical_visual_identity=finding.hero or None,
                                    detailed_fidelity_required=finding.detail or None,
                                    material_interaction=finding.interaction or None,
                                    material_continuity_dependency=finding.continuity or None,
                                )
                            )
                    else:
                        warnings.append(f"{binding.binding_id}: ambiguous canonical asset name")
                if not any(
                    evidence_item.visible is not None
                    for evidence_item in evidence[binding.asset_id]
                    if evidence_item.shot_id == shot.shot_id
                ):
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
                scope_id=f"{story_id}:{episode_id}",
                evidence=tuple(evidence.get(asset_id, [])),
                expected_shot_ids=tuple(sorted(shot_ids)),
                scope_complete=False,
            )
            for asset_id, shot_ids in sorted(expected.items())
        )
        return ProductionCriticalitySnapshot(
            story_id,
            episode_id,
            assessments,
            tuple(warnings),
            fingerprint,
            tuple(sorted(reviewable)),
            tuple(shot_context),
            tuple(binding_context),
            tuple(shot_scope_fingerprints),
            tuple(subjects),
        )

    def review(
        self,
        snapshot: ProductionCriticalitySnapshot,
        decisions: tuple[CriticalityReview, ...],
    ) -> tuple[AssetCriticalityAssessment, ...]:
        """Return advisory reviewed evidence, never persist or override conflicts."""
        self.assert_fresh(snapshot)
        by_pair: dict[tuple[str, str], CriticalityReview] = {}
        for submitted in decisions:
            pair = (submitted.asset_id, submitted.shot_id)
            if (
                pair not in snapshot.unresolved_pairs
                or pair not in snapshot.reviewable_pairs
                or pair in by_pair
                or not submitted.reviewer.strip()
                or not submitted.reason.strip()
            ):
                raise ShotTextAuthorityError(
                    "Review requires current unresolved identity and reason"
                )
            by_pair[pair] = submitted
        results: list[AssetCriticalityAssessment] = []
        for assessment in snapshot.assessments:
            items: list[AssetShotEvidence] = []
            for shot in assessment.shots:
                items.extend(shot.evidence)
                original = shot.evidence[0]
                decision = by_pair.get((assessment.asset_id, original.shot_id))
                if decision is not None:
                    items.append(
                        AssetShotEvidence(
                            asset_id=assessment.asset_id,
                            story_id=snapshot.story_id,
                            scene_id=original.scene_id,
                            shot_id=original.shot_id,
                            source=f"review:{decision.reviewer}: {decision.reason}",
                            source_fingerprint=_fingerprint(
                                [snapshot.fingerprint, asdict(decision)]
                            ),
                            usage=decision.usage,
                            visible=decision.visible,
                            story_critical_visual_identity=decision.story_critical_visual_identity,
                            detailed_fidelity_required=decision.detailed_fidelity_required,
                            material_interaction=decision.material_interaction,
                            material_continuity_dependency=decision.material_continuity_dependency,
                        )
                    )
            results.append(
                assess_asset_criticality(
                    asset_id=assessment.asset_id,
                    scope_id=assessment.scope_id,
                    evidence=tuple(items),
                    expected_shot_ids=tuple(
                        sorted({item.shot_id for item in items} | set(assessment.missing_shot_ids))
                    ),
                    scope_complete=False,
                )
            )
        return tuple(results)
