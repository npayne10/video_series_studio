from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from vscs.application.automation import (
    AutomationProposal,
    AutomationProposalService,
    AutomationProposalStatus,
    AutomationProposalType,
    AutomationProvenance,
    AutomationSourceKind,
)
from vscs.application.story import (
    AssetBindingStatus,
    CameraAngle,
    CameraMovement,
    CameraPlanStatus,
    CinematicCoverageRole,
    GovernedCameraPlanningError,
    GovernedCameraPlanningService,
    LensFamily,
    ScreenDirection,
    ShotAssetBinding,
    ShotAssetVisualScope,
    ShotPlan,
    ShotPlanStatus,
    ShotSize,
)
from vscs.domain.assets import AssetCategory


@dataclass
class FakeProjects:
    project_directory: Path


class FakeShots:
    def __init__(self, shot: ShotPlan) -> None:
        self.shot = shot

    def plan(self, shot_id: str) -> ShotPlan | None:
        return self.shot if shot_id.strip().upper() == self.shot.shot_id else None

    def is_production_ready(self, shot: ShotPlan) -> bool:
        return shot.status is ShotPlanStatus.READY


class FakeAssets:
    def __init__(self, shot_id: str) -> None:
        self.ready = False
        self.binding = ShotAssetBinding(
            binding_id=f"{shot_id}-AST-001",
            shot_id=shot_id,
            sequence_number=1,
            role="Primary subject",
            requirement="Required subject",
            expected_category=AssetCategory.SHIP,
            asset_id="CAP-SHP-001",
            shot_contract_hash="shot",
            asset_dependency_hash="asset-v1",
            status=AssetBindingStatus.READY,
        )

    def shot_ready(self, shot_id: str) -> bool:
        return self.ready

    def list_bindings(self, *, shot_id: str | None = None):
        if shot_id is None or shot_id == self.binding.shot_id:
            return (self.binding,)
        return ()

    def is_production_ready(self, binding: ShotAssetBinding) -> bool:
        return self.ready and binding.asset_dependency_hash == self.binding.asset_dependency_hash

    def is_scope_exempt(self, binding: ShotAssetBinding) -> bool:
        return (
            binding.visual_scope is ShotAssetVisualScope.CAMERA_VIEWPOINT
            and binding.scope_reviewed_by == "Operator"
        )


class FakeResolver:
    def resolve(self, _request):
        raise AssertionError("Camera profile resolution was not expected in this test")


class FakeBrowser:
    def browse(self, _filter):
        return SimpleNamespace(items=())


def _shot(*, dialogue: str = "") -> ShotPlan:
    return ShotPlan(
        shot_id="EP-001-SCN-001-SHT-001",
        scene_id="EP-001-SCN-001",
        sequence_number=1,
        title="Orbital arrival",
        narrative_purpose="Establish the planet and spacecraft scale",
        production_objective="Ground the arrival in believable orbital geography",
        target_runtime_seconds=12,
        required_action="Mauritania approaches Xorix in stable orbital flight",
        dialogue_requirement=dialogue,
        continuity_in="Ship emerges from transit",
        continuity_out="Orbital insertion established",
        scene_contract_hash="scene-v1",
        status=ShotPlanStatus.READY,
    )


def _service(tmp_path: Path, shot: ShotPlan | None = None):
    selected = shot or _shot()
    shots = FakeShots(selected)
    assets = FakeAssets(selected.shot_id)
    service = GovernedCameraPlanningService(
        FakeProjects(tmp_path),  # type: ignore[arg-type]
        shots,  # type: ignore[arg-type]
        assets,  # type: ignore[arg-type]
        FakeResolver(),  # type: ignore[arg-type]
        FakeBrowser(),  # type: ignore[arg-type]
    )
    return service, shots, assets


def test_suggested_plan_is_deterministic_and_grounded(tmp_path: Path) -> None:
    service, _shots, _assets = _service(tmp_path)

    plan = service.suggested_plan("EP-001-SCN-001-SHT-001")

    assert plan.shot_size is ShotSize.WIDE
    assert plan.focal_length_mm == 28
    assert plan.camera_height_m == pytest.approx(1.6)
    assert "plausible" in plan.focus_strategy.lower()
    assert "screen direction" in plan.continuity_notes.lower() or plan.continuity_notes


def test_reviewed_offscreen_viewpoint_routes_to_draft_camera_movement(tmp_path: Path) -> None:
    shot = replace(
        _shot(),
        required_action=(
            "An automated inspection camera advances toward the console, "
            "then holds the camera view while objects remain stationary."
        ),
    )
    service, _shots, assets = _service(tmp_path, shot)
    assets.binding = replace(
        assets.binding,
        status=AssetBindingStatus.DRAFT,
        expected_category=AssetCategory.TECHNOLOGY,
        visual_scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
        scope_reviewed_by="Operator",
        scope_source_evidence=shot.required_action,
    )

    proposal = service.suggested_plan(shot.shot_id)

    assert proposal.movement is CameraMovement.PUSH_IN
    assert "Reviewed offscreen camera viewpoint" in proposal.movement_notes
    assert shot.required_action in proposal.movement_notes
    assert proposal.status is CameraPlanStatus.DRAFT

    assets.binding = replace(assets.binding, scope_reviewed_by="")
    unreviewed = service.suggested_plan(shot.shot_id)
    assert "Reviewed offscreen" not in unreviewed.movement_notes


def test_draft_camera_work_can_begin_before_assets_are_ready(tmp_path: Path) -> None:
    service, _shots, _assets = _service(tmp_path)
    plan = service.create_suggested("EP-001-SCN-001-SHT-001")

    assert plan.status is CameraPlanStatus.DRAFT
    with pytest.raises(GovernedCameraPlanningError, match="asset requirement"):
        service.mark_ready(plan.shot_id)


def test_camera_plan_becomes_ready_only_with_current_asset_context(tmp_path: Path) -> None:
    service, _shots, assets = _service(tmp_path)
    plan = service.create_suggested("EP-001-SCN-001-SHT-001")
    assets.ready = True
    plan = service.update(
        plan.shot_id,
        shot_size=plan.shot_size,
        angle=plan.angle,
        movement=plan.movement,
        lens_family=plan.lens_family,
        focal_length_mm=plan.focal_length_mm,
        camera_height_m=plan.camera_height_m,
        screen_direction=plan.screen_direction,
        composition=plan.composition,
        focus_strategy=plan.focus_strategy,
        movement_notes=plan.movement_notes,
        continuity_notes=plan.continuity_notes,
        camera_constraints=plan.camera_constraints,
        camera_profile_asset_id="",
    )

    ready = service.mark_ready(plan.shot_id)

    assert ready.status is CameraPlanStatus.READY
    assert service.is_production_ready(ready)
    reloaded = service.plan(plan.shot_id)
    assert reloaded == ready


def test_changed_shot_makes_ready_camera_plan_stale(tmp_path: Path) -> None:
    service, shots, assets = _service(tmp_path)
    assets.ready = True
    plan = service.create_suggested(shots.shot.shot_id)
    plan = service.update(
        plan.shot_id,
        shot_size=plan.shot_size,
        angle=plan.angle,
        movement=plan.movement,
        lens_family=plan.lens_family,
        focal_length_mm=plan.focal_length_mm,
        camera_height_m=plan.camera_height_m,
        screen_direction=plan.screen_direction,
        composition=plan.composition,
        focus_strategy=plan.focus_strategy,
        movement_notes=plan.movement_notes,
        continuity_notes=plan.continuity_notes,
        camera_constraints=plan.camera_constraints,
        camera_profile_asset_id="",
    )
    ready = service.mark_ready(plan.shot_id)

    shots.shot = replace(shots.shot, required_action="Mauritania begins descent")

    assert not service.is_upstream_current(ready)
    assert not service.is_production_ready(ready)


def test_changed_asset_context_makes_camera_plan_stale(tmp_path: Path) -> None:
    service, shots, assets = _service(tmp_path)
    assets.ready = True
    plan = service.create_suggested(shots.shot.shot_id)
    plan = service.update(
        plan.shot_id,
        shot_size=plan.shot_size,
        angle=plan.angle,
        movement=plan.movement,
        lens_family=plan.lens_family,
        focal_length_mm=plan.focal_length_mm,
        camera_height_m=plan.camera_height_m,
        screen_direction=plan.screen_direction,
        composition=plan.composition,
        focus_strategy=plan.focus_strategy,
        movement_notes=plan.movement_notes,
        continuity_notes=plan.continuity_notes,
        camera_constraints=plan.camera_constraints,
        camera_profile_asset_id="",
    )
    ready = service.mark_ready(plan.shot_id)

    assets.binding = replace(assets.binding, asset_dependency_hash="asset-v2")

    assert not service.is_asset_context_current(ready)
    assert not service.is_production_ready(ready)


def test_ready_camera_plan_is_immutable_until_returned_to_draft(tmp_path: Path) -> None:
    service, shots, assets = _service(tmp_path)
    assets.ready = True
    plan = service.create_suggested(shots.shot.shot_id)
    plan = service.update(
        plan.shot_id,
        shot_size=plan.shot_size,
        angle=plan.angle,
        movement=plan.movement,
        lens_family=plan.lens_family,
        focal_length_mm=plan.focal_length_mm,
        camera_height_m=plan.camera_height_m,
        screen_direction=plan.screen_direction,
        composition=plan.composition,
        focus_strategy=plan.focus_strategy,
        movement_notes=plan.movement_notes,
        continuity_notes=plan.continuity_notes,
        camera_constraints=plan.camera_constraints,
        camera_profile_asset_id="",
    )
    service.mark_ready(plan.shot_id)

    with pytest.raises(GovernedCameraPlanningError, match="return to Draft"):
        service.delete(plan.shot_id)

    draft = service.return_to_draft(plan.shot_id)
    assert draft.status is CameraPlanStatus.DRAFT
    assert service.delete(plan.shot_id)


def test_dialogue_suggestion_keeps_speaker_readable_despite_generic_action_text(
    tmp_path: Path,
) -> None:
    shot = replace(
        _shot(dialogue='Sandra must report: "Commander, I have something unusual."'),
        title="Nine Days in Xorix Orbit — Dialogue",
        production_objective=(
            "Show the bridge environment with Xorix visible while Sandra Crawford reports."
        ),
        required_action=(
            "Frame the speaker delivering the governed dialogue while the physical action "
            "continues consistently with: Sandra Crawford looks up from the control station "
            "and reports something unusual to Commander James Spence."
        ),
    )
    service, _shots, _assets = _service(tmp_path, shot)

    plan = service.suggested_plan(shot.shot_id)

    assert plan.shot_size is ShotSize.MEDIUM_CLOSE
    assert plan.movement is CameraMovement.STATIC
    assert plan.lens_family is LensFamily.NORMAL
    assert plan.focal_length_mm == 50
    assert "dialogue speaker" in plan.focus_strategy.lower()


def test_negated_reaction_guardrail_does_not_override_establishing_camera(
    tmp_path: Path,
) -> None:
    shot = replace(
        _shot(),
        title="Nine Days in Xorix Orbit — Establish",
        narrative_purpose="Establish the bridge geography and participants before the anomaly.",
        production_objective=(
            "Show the bridge environment with Xorix visible, Sandra at the control station, "
            "and James at the forward display."
        ),
        required_action=(
            "Establish the full spatial relationship of the Iron Horizon bridge. "
            "Sandra notices an unusual reading and looks toward James. "
            "Do not spend this Shot on a close reaction or insert."
        ),
        coverage_role=CinematicCoverageRole.ESTABLISHING,
    )
    service, _shots, _assets = _service(tmp_path, shot)

    plan = service.suggested_plan(shot.shot_id)

    assert plan.shot_size is ShotSize.WIDE
    assert plan.lens_family is LensFamily.WIDE
    assert plan.focal_length_mm == 28
    assert plan.movement is not CameraMovement.PUSH_IN
    assert "spatial geography" in plan.composition.lower()


def test_negated_motion_keyword_does_not_create_tracking_camera(tmp_path: Path) -> None:
    shot = replace(
        _shot(),
        title="Quiet bridge hold",
        narrative_purpose="Hold a stable bridge composition.",
        production_objective="Keep the command team readable without camera travel.",
        required_action="Sandra studies the console. Do not move or track the camera.",
        coverage_role=CinematicCoverageRole.UNSPECIFIED,
    )
    service, _shots, _assets = _service(tmp_path, shot)

    plan = service.suggested_plan(shot.shot_id)

    assert plan.movement is CameraMovement.STATIC


def test_explicit_reaction_coverage_role_overrides_broad_establishing_words(
    tmp_path: Path,
) -> None:
    shot = replace(
        _shot(),
        title="Reaction in orbit",
        narrative_purpose="Capture James recognising the anomaly.",
        production_objective="Keep the orbital bridge context subordinate to his reaction.",
        required_action="James recognises the significance of the reading.",
        coverage_role=CinematicCoverageRole.REACTION,
    )
    service, _shots, _assets = _service(tmp_path, shot)

    plan = service.suggested_plan(shot.shot_id)

    assert plan.shot_size is ShotSize.CLOSE_UP
    assert plan.movement is CameraMovement.PUSH_IN
    assert plan.lens_family is LensFamily.PORTRAIT
    assert plan.focal_length_mm == 85


def test_recreate_camera_draft_consumes_mapped_accepted_proposal(tmp_path: Path) -> None:
    service, _shots, assets = _service(tmp_path)
    assets.ready = True
    target = "EP-001-SCN-001-SHT-001"
    source = "EP-001-SC-001-SHT-001"
    initial = service.create_suggested(target)
    assert initial.shot_size is ShotSize.WIDE
    store = AutomationProposalService(FakeProjects(tmp_path))  # type: ignore[arg-type]
    proposal = store.save(
        AutomationProposal(
            proposal_id="AUT-CAMERA-INSPECTION",
            proposal_type=AutomationProposalType.CAMERA,
            target_id=source,
            payload={
                "shot_size": "close_up",
                "angle": "high",
                "movement": "push_in",
                "lens_family": "portrait",
                "focal_length_mm": 65,
                "camera_height_m": 0.16,
                "screen_direction": "neutral",
                "composition": "Complete enclosure from three-quarter front-left.",
                "focus_strategy": "Faceplate and enclosure.",
                "movement_notes": "Slow 15-second approach.",
                "camera_constraints": ["Do not crop the enclosure."],
            },
            provenance=AutomationProvenance(
                source_kind=AutomationSourceKind.AI_INFERENCE,
                source_story_id="STORY-001",
                source_revision="rev-current",
                source_scope="test",
                provider="openai",
                model="test",
            ),
            status=AutomationProposalStatus.ACCEPTED,
            reviewed_by="Neill",
            accepted_by="Neill",
        )
    )
    (tmp_path / "automation" / "automation_compilation.json").write_text(
        json.dumps(
            {
                "report": {
                    "story_id": "STORY-001",
                    "source_revision": "rev-current",
                    "authority_map": {source: target},
                }
            }
        ),
        encoding="utf-8",
    )
    assert service.plan(target) == initial
    assert service.delete(target)
    draft = service.create_suggested(target)
    assert draft.shot_id == target
    assert draft.status is CameraPlanStatus.DRAFT
    assert draft.shot_size is ShotSize.CLOSE_UP
    assert draft.angle is CameraAngle.HIGH
    assert draft.movement is CameraMovement.PUSH_IN
    assert draft.lens_family is LensFamily.PORTRAIT
    assert draft.screen_direction is ScreenDirection.NEUTRAL
    assert draft.focal_length_mm == 65
    assert draft.camera_height_m == pytest.approx(0.16)
    assert draft.composition == proposal.payload["composition"]
    assert draft.camera_constraints == ("Do not crop the enclosure.",)
    assert service.plan(target) == draft
    assert service.mark_ready(target).status is CameraPlanStatus.READY
    assert store.proposal(proposal.proposal_id) == proposal
