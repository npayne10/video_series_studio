"""Compare human-accepted specialist proposals without changing production authority."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vscs.domain.camera_height import CameraHeightFrame

from ..story.camera_planning import CameraPlan, GovernedCameraPlanningService
from ..story.environment_planning import (
    PHYSICAL_LIMITS,
    EnvironmentPlan,
    GovernedEnvironmentPlanningService,
)
from ..story.lighting_planning import GovernedLightingPlanningService, LightingPlan
from ..story_analysis.cache import StoryAnalysisCacheService
from ..story_analysis.source_reader import StorySourceReader
from .accepted_proposal_integration import (
    _camera_from_proposal,
    _compiled_report,
    _environment_from_proposal,
    _lighting_from_proposal,
)
from .camera_reference import FrameResolution, resolve_camera
from .contracts import AutomationProposal, AutomationProposalType
from .service import AutomationProposalService

type Plan = CameraPlan | LightingPlan | EnvironmentPlan
type Planner = (
    GovernedCameraPlanningService
    | GovernedLightingPlanningService
    | GovernedEnvironmentPlanningService
)

CAMERA = (
    "shot_size",
    "angle",
    "movement",
    "lens_family",
    "focal_length_mm",
    "camera_height_frame",
    "camera_height_m",
    "screen_direction",
    "composition",
    "focus_strategy",
    "movement_notes",
    "continuity_notes",
    "camera_constraints",
    "camera_profile_asset_id",
)
LIGHTING = (
    "lighting_intent",
    "key_direction",
    "key_quality",
    "color_temperature_k",
    "fill_level_percent",
    "exposure_intent",
    "source_strategy",
    "shadow_strategy",
    "subject_readability",
    "separation_strategy",
    "continuity_notes",
    "lighting_constraints",
    "lighting_profile_asset_id",
)


ENVIRONMENT = (
    "environment_context",
    "time_context",
    "atmosphere_state",
    "weather_state",
    *PHYSICAL_LIMITS,
    "surface_state",
    "environmental_motion",
    "hazard_notes",
    "continuity_notes",
    "environment_constraints",
)


def editable(plan: Plan) -> tuple[str, ...]:
    if isinstance(plan, EnvironmentPlan):
        return ENVIRONMENT
    return CAMERA if isinstance(plan, CameraPlan) else LIGHTING


def changed_fields(before: Plan | None, after: Plan) -> list[str]:
    return [
        key
        for key in editable(after)
        if before is None or getattr(before, key) != getattr(after, key)
    ]


def history(path: Path) -> dict[str, list[dict[str, Any]]]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8")).get("proposal_history", {})
    if not isinstance(data, dict) or any(
        not isinstance(events, list) or not all(isinstance(e, dict) for e in events)
        for events in data.values()
    ):
        raise ValueError("Invalid planner source history")
    return data


def history_for_write(
    path: Path, plans: tuple[Plan, ...], event: tuple[str, dict[str, Any]] | None
) -> dict[str, list[dict[str, Any]]]:
    """Write receipts atomically alongside plans, outside production hashes."""
    old = history(path)
    saved = {p.shot_id: old[p.shot_id] for p in plans if p.shot_id in old}
    if event:
        shot, receipt = event
        saved.setdefault(shot, []).append({**receipt, "time": datetime.now(UTC).isoformat()})
    return saved


@dataclass(frozen=True)
class Review:
    project: Path
    current: Plan | None
    candidate: Plan
    proposal: AutomationProposal | None
    camera_reference: FrameResolution | None = None
    frame_choice: CameraHeightFrame | None = None

    @property
    def resolved_states(self) -> dict[str, dict[str, Any]]:
        if (
            self.camera_reference
            and self.proposal
            and "camera_height_frame" not in self.proposal.payload
        ):
            ref = self.camera_reference
            return {
                "camera_height_frame": {
                    "original": None,
                    "resolved": ref.frame.value,
                    "reason": ref.reason,
                    "environment_id": ref.environment_id,
                    "operator_choice": ref.operator_choice,
                }
            }
        if not self.proposal or not isinstance(self.candidate, EnvironmentPlan):
            return {}
        return {
            k: {
                "original": self.proposal.payload.get(k),
                "resolved": getattr(self.candidate, k).value,
            }
            for k in ("atmosphere_state", "weather_state")
            if self.proposal.payload.get(k) != getattr(self.candidate, k).value
        }

    @property
    def changes(self) -> list[str]:
        return changed_fields(self.current, self.candidate)


def _verify_story(service: Planner, shot_id: str, story_id: str, revision: str) -> None:
    scenes = getattr(service.shots, "scenes", None)
    if scenes is None:
        # Standalone planners have only the persisted compilation authority.
        return
    shot = service.shots.plan(shot_id)
    scene = scenes.plan(shot.scene_id) if shot else None
    episode = scenes.episodes.plan(scene.episode_id) if scene else None
    if not episode or episode.story_id != story_id:
        raise ValueError("Compiled Story does not own this Shot. Check the episode mapping.")
    story = scenes.episodes.stories.story(story_id, include_archived=False)
    if (
        not story
        or StoryAnalysisCacheService.revision(story, StorySourceReader().read(story)) != revision
    ):
        raise ValueError(
            "Story revision changed. Refresh analysis and compilation before applying."
        )


def _resolve(service: Planner, base: Plan) -> AutomationProposal | None:
    store = AutomationProposalService(service.projects, install_hooks=False)
    kind = (
        AutomationProposalType.ENVIRONMENT
        if isinstance(base, EnvironmentPlan)
        else AutomationProposalType.CAMERA
        if isinstance(base, CameraPlan)
        else AutomationProposalType.LIGHTING
    )
    accepted = [p for p in store.list_proposals() if p.proposal_type is kind and p.consumable]
    if not accepted:
        return None
    report = _compiled_report(store)
    story = report.get("story_id")
    rev = report.get("source_revision")
    mapping = report.get("authority_map")
    if not story or not rev or not isinstance(mapping, dict):
        raise ValueError(
            "Accepted proposals exist but the compilation mapping is missing. Check Story compilation."
        )
    keys = [k for k, v in mapping.items() if v == base.shot_id]
    if len(keys) != 1:
        raise ValueError("Missing or ambiguous Shot mapping. Check Story compilation.")
    matches = [p for p in accepted if p.target_id == keys[0]]
    if not matches:
        return None
    current = [
        p
        for p in matches
        if p.provenance.source_story_id == story and p.provenance.source_revision == rev
    ]
    if not current:
        raise ValueError(
            "Accepted proposal belongs to another Story or stale revision. Review current proposals."
        )
    _verify_story(service, base.shot_id, story, rev)
    proposal = max(
        current,
        key=lambda p: (p.provenance.proposal_version, p.provenance.generated_at, p.proposal_id),
    )
    if (
        not proposal.human_reviewed
        or proposal.payload.get("shot_id", proposal.target_id) != proposal.target_id
    ):
        raise ValueError("Proposal review or Shot identity is inconsistent.")
    if isinstance(service, GovernedLightingPlanningService):
        parent = proposal.metadata.get("parent_camera_proposal_id")
        events = history(service.camera.planning_file).get(base.shot_id, [])
        prior = next((e.get("proposal_id") for e in reversed(events) if e.get("proposal_id")), None)
        if parent and prior and parent != prior:
            raise ValueError(
                "Lighting references a different Camera proposal. Review the Camera source first."
            )
    return proposal


def source_for_shot(service: Planner, shot_id: str) -> AutomationProposal | None:
    """Read the matched proposal independently of its ability to seed a plan."""
    return _resolve(service, service.default_plan(shot_id))


def preview(
    service: Planner, shot_id: str, *, frame_choice: CameraHeightFrame | None = None
) -> Review:
    reference = None
    base = service.default_plan(shot_id)
    current = service.plan(base.shot_id)
    p = _resolve(service, base)
    candidate = base
    if p and isinstance(base, EnvironmentPlan):
        candidate = _environment_from_proposal(base, p)
    elif p:
        for key in editable(base):
            if key not in p.payload:
                continue
            value = p.payload[key]
            if key in ("focal_length_mm", "color_temperature_k", "fill_level_percent"):
                if type(value) is not int:
                    raise ValueError(f"Invalid integer for {key}")
            elif key.endswith("_constraints"):
                if not isinstance(value, (list, tuple)) or any(
                    not isinstance(v, str) for v in value
                ):
                    raise ValueError(f"Invalid constraints for {key}")
            elif key != "camera_height_m" and not isinstance(value, str):
                raise ValueError(f"Expected text for {key}")
        if isinstance(base, CameraPlan) and isinstance(service, GovernedCameraPlanningService):
            shot = service.shots.plan(base.shot_id)
            assert shot is not None
            scenes = getattr(service.shots, "scenes", None)
            scene = scenes.plan(shot.scene_id) if scenes else None
            reference = resolve_camera(
                AutomationProposalService(service.projects, install_hooks=False),
                p,
                shot_text=" ".join(
                    (shot.required_action, shot.production_objective, shot.continuity_in)
                ),
                scene_text=str(getattr(scene, "setting_requirement", "")),
                choice=frame_choice,
            )
            camera = _camera_from_proposal(base, p, resolved_frame=reference.frame)
            service._focal_length(camera.focal_length_mm)
            service._required(camera.composition, "Composition")
            service._required(camera.focus_strategy, "Focus strategy")
            service._validate_profile(camera.camera_profile_asset_id)
            candidate = camera
        elif isinstance(base, LightingPlan) and isinstance(
            service, GovernedLightingPlanningService
        ):
            light = _lighting_from_proposal(base, p)
            service._temperature(light.color_temperature_k)
            service._fill(light.fill_level_percent)
            service._required(light.source_strategy, "Source strategy")
            service._required(light.shadow_strategy, "Shadow strategy")
            service._required(light.subject_readability, "Subject readability")
            service._validate_profile(light.lighting_profile_asset_id)
            candidate = light
    return Review(service.planning_file, current, candidate, p, reference, frame_choice)


def apply_review(service: Planner, review: Review, selected: set[str] | None = None) -> Plan:
    """Re-read authority and the saved plan after confirmation, before a single governed write."""
    shot = review.candidate.shot_id
    fresh = preview(service, shot, frame_choice=review.frame_choice)
    if fresh != review:
        raise ValueError("Proposal, project, dependencies or plan changed. Reopen the comparison.")
    proposal = fresh.proposal
    if not proposal:
        raise ValueError("No eligible accepted proposal.")
    old = fresh.current
    if old and old.status.value != "draft":
        raise ValueError("Ready plans are protected. Return to Draft before applying changes.")
    if not service.assets.shot_ready(shot):
        raise ValueError("Resolve the Shot assets before applying a proposal.")
    fields = editable(fresh.candidate)
    chosen = set(fields) if selected is None else set(selected)
    if not chosen or not chosen.issubset(fields) or (not old and chosen != set(fields)):
        raise ValueError("Choose valid Draft fields or create the complete proposal.")
    if old and chosen != set(fields):
        for pair in (
            {"camera_height_m", "camera_height_frame"},
            {"lens_family", "focal_length_mm"},
        ):
            if (
                pair.issubset(fresh.changes)
                and chosen.intersection(pair)
                and not pair.issubset(chosen)
            ):
                raise ValueError(
                    "Select both height and frame, or both lens and focal length, when both values differ."
                )
    if old and not chosen.intersection(fresh.changes):
        raise ValueError("No selected differences to apply.")
    values = {k: getattr(fresh.candidate if k in chosen else old, k) for k in fields}
    if isinstance(service, GovernedEnvironmentPlanningService) and isinstance(
        fresh.candidate, EnvironmentPlan
    ):
        from dataclasses import replace

        # A partial transfer must never adjust a field the operator kept.
        service._validate_physical_consistency(replace(fresh.candidate, **values))
    prov = proposal.provenance
    receipt = {
        "source": "Accepted proposal",
        "proposal_id": proposal.proposal_id,
        "version": prov.proposal_version,
        "story": prov.source_story_id,
        "revision": prov.source_revision,
        "target": proposal.target_id,
        "provider": prov.provider,
        "model": prov.model,
        "accepted_by": proposal.accepted_by,
        "reviewed_by": proposal.reviewed_by,
        "fields": sorted(chosen),
        "previous": {k: getattr(old, k) for k in chosen} if old else {},
        "applied": {k: values[k] for k in chosen},
    }
    if fresh.resolved_states and (not fresh.camera_reference or "camera_height_frame" in chosen):
        receipt["proposal_resolution"] = fresh.resolved_states
    if old:
        return service.update(shot, _receipt=receipt, **values)
    return service.create(shot_id=shot, _receipt=receipt, **values)
