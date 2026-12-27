"""Tests for Phase 19.3.4 governed Shot asset resolution."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from vscs.application.asset_resolution import register_asset_resolution
from vscs.application.assets import AssetService
from vscs.application.caps import CanonicalReferenceService, CAPService
from vscs.application.projects import ProjectService
from vscs.application.story import (
    AssetBindingStatus,
    EpisodePlanningService,
    GovernedAssetResolutionError,
    GovernedAssetResolutionService,
    GovernedShotPlanningService,
    ScenePlanningService,
    ShotAssetInferenceSource,
    ShotAssetRequirementProposal,
    ShotAssetVisualScope,
    StoryLifecycleService,
    StoryService,
    register_governed_asset_resolution,
)
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.domain.assets import AssetCategory, AssetCreate, AssetStatus, AssetUpdate
from vscs.domain.caps import (
    CanonicalReferenceCreate,
    CanonicalReferenceRole,
    CanonicalReferenceType,
    CAPCreate,
    CAPStatus,
)


def _options(tmp_path: Path) -> BootstrapOptions:
    return BootstrapOptions(
        mode=StartupMode.TEST,
        config_path=tmp_path / "settings.yaml",
        plugin_root=tmp_path / "plugins",
        configure_logging=False,
        discover_plugins=False,
        load_plugins=False,
        validate_environment=False,
    )


def _planning(
    tmp_path: Path,
    *,
    setting: str = "Xorix orbit",
    scene_scope: str = "Mauritania settles into orbit.",
):
    context = build_application_context(_options(tmp_path))
    projects = context.services.require(ProjectService)
    projects.create(tmp_path / "Demo", name="Demo")
    lifecycle = StoryLifecycleService(projects)
    story = lifecycle.create_story(title="Xorix")
    episodes = EpisodePlanningService(projects, lifecycle)
    episode = episodes.create(
        story_id=story.story_id,
        sequence_number=1,
        title="Arrival",
        story_scope="Arrival in orbit.",
        production_objective="Establish Xorix.",
        target_runtime_seconds=600,
    )
    episode = episodes.mark_ready(episode.episode_id)
    scenes = ScenePlanningService(projects, episodes, StoryService(projects))
    scene = scenes.create(
        episode_id=episode.episode_id,
        sequence_number=1,
        title="Orbital Arrival",
        story_scope=scene_scope,
        production_objective="Establish planetary scale.",
        target_runtime_seconds=60,
        setting_requirement=setting,
        required_events=("Xorix fills the forward view",),
    )
    scene = scenes.mark_ready(scene.scene_id)
    from vscs.application.shots import ShotPlanningService

    shots = GovernedShotPlanningService(
        projects,
        scenes,
        context.services.require(ShotPlanningService),
    )
    shot = shots.create(
        scene_id=scene.scene_id,
        sequence_number=1,
        title="Reveal Xorix",
        narrative_purpose="Reveal the scale of Xorix.",
        production_objective="Orient the audience.",
        target_runtime_seconds=10,
        required_action="Mauritania crosses frame above Xorix.",
    )
    shot = shots.mark_ready(shot.shot_id)
    context.services.register(GovernedShotPlanningService, shots)
    register_asset_resolution(context.services)
    governed_assets = register_governed_asset_resolution(context.services)
    return context, shots, governed_assets, shot


def _approved_ship(context, tmp_path: Path, asset_id: str = "CAP-SHP-IRON-HORIZON") -> str:
    assets = context.services.require(AssetService)
    assets.create(
        AssetCreate(
            asset_id=asset_id,
            name="Iron Horizon",
            category=AssetCategory.SHIP,
            description="Guild survey spacecraft.",
            status=AssetStatus.APPROVED,
        )
    )
    caps = context.services.require(CAPService)
    cap = caps.create(
        CAPCreate(
            asset_id=asset_id,
            title="Iron Horizon",
            version="2.0",
            status=CAPStatus.APPROVED,
            canonical_description="A 145 metre Guild survey spacecraft.",
            visual_identity="Four rear fusion engines.",
            production_notes="Controlled blue-white engine trails.",
        )
    )
    reference_path = tmp_path / "Demo" / "references" / "iron_horizon.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    reference_path.write_bytes(b"reference")
    references = context.services.require(CanonicalReferenceService)
    created = references.create(
        asset_id,
        CanonicalReferenceCreate(
            cap_id=cap.id,
            reference_type=CanonicalReferenceType.IMAGE,
            role=CanonicalReferenceRole.PRIMARY,
            title="Iron Horizon primary",
            file_path=reference_path,
        ),
    )
    candidate = references.mark_candidate(created.id)
    references.approve(candidate.id, "Neill")
    return asset_id


def _approved_named_asset(
    context,
    tmp_path: Path,
    *,
    asset_id: str,
    name: str,
    category: AssetCategory,
) -> str:
    assets = context.services.require(AssetService)
    assets.create(
        AssetCreate(
            asset_id=asset_id,
            name=name,
            category=category,
            description=f"Canonical {category.value} asset for {name}.",
            status=AssetStatus.APPROVED,
        )
    )
    caps = context.services.require(CAPService)
    cap = caps.create(
        CAPCreate(
            asset_id=asset_id,
            title=name,
            version="1.0",
            status=CAPStatus.APPROVED,
            canonical_description=f"Canonical production identity for {name}.",
            visual_identity=f"Approved visual identity for {name}.",
            production_notes="Preserve approved canonical identity.",
        )
    )
    reference_path = tmp_path / "Demo" / "references" / f"{asset_id}.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    reference_path.write_bytes(b"reference")
    references = context.services.require(CanonicalReferenceService)
    created = references.create(
        asset_id,
        CanonicalReferenceCreate(
            cap_id=cap.id,
            reference_type=CanonicalReferenceType.IMAGE,
            role=CanonicalReferenceRole.PRIMARY,
            title=f"{name} primary",
            file_path=reference_path,
        ),
    )
    candidate = references.mark_candidate(created.id)
    references.approve(candidate.id, "Neill")
    return asset_id


def _binding(
    service: GovernedAssetResolutionService,
    shot_id: str,
    *,
    asset_id: str = "",
):
    return service.create(
        shot_id=shot_id,
        sequence_number=1,
        role="Hero spacecraft",
        requirement="The Iron Horizon must be visible and canonically identifiable.",
        expected_category=AssetCategory.SHIP,
        asset_id=asset_id,
    )


def _inspection_shot(shots, shot, *, action: str):
    """Replace the fixture's Ready Shot without weakening governed contracts."""
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Automated Console Inspection",
        narrative_purpose="Reveal the diagnostic console controls.",
        production_objective="Keep the freestanding console and workstation distinct.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=action,
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=("No objects move and no operator enters the room.",),
    )
    return shots.mark_ready(updated.shot_id)


def _camera_binding(context, service, shot):
    context.services.require(AssetService).create(
        AssetCreate(
            asset_id="CAP-TEC-001",
            name="Automated inspection camera",
            category=AssetCategory.TECHNOLOGY,
            description="Unapproved inspection camera proposal.",
            status=AssetStatus.DRAFT,
        )
    )
    return service.create(
        shot_id=shot.shot_id,
        sequence_number=1,
        role="Prop/Technology",
        requirement="Automated inspection camera is required by the governed Shot.",
        expected_category=AssetCategory.TECHNOLOGY,
        asset_id="CAP-TEC-001",
        inference_source=ShotAssetInferenceSource.DETERMINISTIC,
    )


def test_draft_requirement_can_be_saved_unbound(tmp_path: Path) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    binding = _binding(service, shot.shot_id)

    assert binding.binding_id == f"{shot.shot_id}-AST-001"
    assert binding.status is AssetBindingStatus.DRAFT
    assert binding.asset_id == ""
    assert service.list_bindings(shot_id=shot.shot_id) == (binding,)
    context.shutdown()


def test_cinematic_mode_is_explicit_persisted_and_editable_only_in_draft(
    tmp_path: Path,
) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    binding = service.create(
        shot_id=shot.shot_id,
        sequence_number=1,
        role="Hero spacecraft",
        requirement="Visible ship",
        expected_category=AssetCategory.SHIP,
        cinematic_references=True,
    )
    assert binding.cinematic_references
    assert service.binding(binding.binding_id).cinematic_references
    saved = json.loads(service.planning_file.read_text(encoding="utf-8"))
    assert "cinematic_references" in str(saved)
    changed = service.update(
        binding.binding_id,
        role=binding.role,
        requirement=binding.requirement,
        expected_category=binding.expected_category,
        asset_id="",
        notes="Strict reference use",
        cinematic_references=False,
    )
    assert not changed.cinematic_references
    assert not service.binding(binding.binding_id).cinematic_references
    context.shutdown()


def test_asset_resolution_requires_current_ready_shot(tmp_path: Path) -> None:
    context, shots, service, shot = _planning(tmp_path)
    shots.return_to_draft(shot.shot_id)

    with pytest.raises(GovernedAssetResolutionError, match="Ready governed Shot Plan"):
        _binding(service, shot.shot_id)
    context.shutdown()


def test_shot_ready_returns_false_without_reinferring_for_non_ready_shot(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    binding = _binding(service, shot.shot_id)
    service._write(
        (
            replace(
                binding,
                inference_source=ShotAssetInferenceSource.DETERMINISTIC,
            ),
        )
    )
    shots.return_to_draft(shot.shot_id)

    def _unexpected_inference(*_args, **_kwargs):
        raise AssertionError("shot_ready must not infer requirements for a non-ready Shot")

    monkeypatch.setattr(service, "infer_requirements", _unexpected_inference)

    assert not service.shot_ready(shot.shot_id)
    context.shutdown()


def test_camera_and_lighting_categories_are_owned_by_later_planners(tmp_path: Path) -> None:
    context, _shots, service, shot = _planning(tmp_path)

    with pytest.raises(GovernedAssetResolutionError, match="Camera Planner"):
        service.create(
            shot_id=shot.shot_id,
            sequence_number=1,
            role="Camera profile",
            requirement="A restrained orbital reveal.",
            expected_category=AssetCategory.CAMERA,
        )
    context.shutdown()


def test_ready_binding_requires_approved_asset_cap_and_reference(tmp_path: Path) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    binding = _binding(service, shot.shot_id, asset_id=asset_id)

    ready = service.mark_ready(binding.binding_id)

    assert ready.status is AssetBindingStatus.READY
    assert service.is_production_ready(ready)
    assert service.shot_ready(shot.shot_id)
    context.shutdown()


def test_ready_binding_must_return_to_draft_before_reapproval(tmp_path: Path) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    ready = service.mark_ready(_binding(service, shot.shot_id, asset_id=asset_id).binding_id)

    context.services.require(AssetService).update(
        asset_id,
        AssetUpdate(description="Changed after approval."),
    )

    with pytest.raises(GovernedAssetResolutionError, match="return to Draft"):
        service.mark_ready(ready.binding_id)
    context.shutdown()


def test_asset_change_marks_ready_binding_stale(tmp_path: Path) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    ready = service.mark_ready(_binding(service, shot.shot_id, asset_id=asset_id).binding_id)
    assert service.is_asset_current(ready)

    context.services.require(AssetService).update(
        asset_id,
        AssetUpdate(description="Updated canonical registry description."),
    )

    stale = service.binding(ready.binding_id)
    assert stale is not None
    assert not service.is_asset_current(stale)
    assert not service.is_production_ready(stale)
    context.shutdown()


def test_shot_change_marks_asset_binding_stale(tmp_path: Path) -> None:
    context, shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    ready = service.mark_ready(_binding(service, shot.shot_id, asset_id=asset_id).binding_id)
    assert service.is_upstream_current(ready)

    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title=draft.title,
        narrative_purpose=draft.narrative_purpose,
        production_objective="Orient the audience and establish ship scale.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=draft.required_action,
        dialogue_requirement=draft.dialogue_requirement,
        continuity_in=draft.continuity_in,
        continuity_out=draft.continuity_out,
        shot_constraints=draft.shot_constraints,
    )
    shots.mark_ready(updated.shot_id)

    stale = service.binding(ready.binding_id)
    assert stale is not None
    assert not service.is_upstream_current(stale)
    assert not service.is_production_ready(stale)
    context.shutdown()


def test_inference_extracts_explicit_shot_asset_and_matches_current_canonical_authority(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Iron Horizon Establish",
        narrative_purpose="Establish the Iron Horizon in Xorix orbit.",
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="The Iron Horizon crosses frame above Xorix.",
        dialogue_requirement=draft.dialogue_requirement,
        continuity_in=draft.continuity_in,
        continuity_out=draft.continuity_out,
        shot_constraints=draft.shot_constraints,
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)

    matched = next(proposal for proposal in proposals if proposal.matched_asset_id == asset_id)
    assert matched.expected_category is AssetCategory.SHIP
    assert matched.source is ShotAssetInferenceSource.CANONICAL_MATCH
    assert matched.confidence == 1.0
    assert matched.canonical_status == "resolved"
    assert "Explicit canonical asset name" in matched.rationale
    context.shutdown()


def test_inference_candidate_scan_does_not_eagerly_resolve_unmatched_assets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Iron Horizon Establish",
        narrative_purpose="Establish the Iron Horizon.",
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="The Iron Horizon crosses frame.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    monkeypatch.setattr(
        type(service.browser),
        "browse",
        lambda *_args, **_kwargs: pytest.fail(
            "deterministic inference must not resolve the entire Asset Browser"
        ),
    )

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)

    assert any(proposal.matched_asset_id == asset_id for proposal in proposals)
    context.shutdown()


def test_shot_ready_reuses_one_inference_pass_for_multiple_inferred_bindings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    for asset_id, name, category in (
        ("CAP-SHP-002", "Iron Horizon", AssetCategory.SHIP),
        ("CAP-PLN-002", "Xorix", AssetCategory.PLANET),
    ):
        _approved_named_asset(
            context,
            tmp_path,
            asset_id=asset_id,
            name=name,
            category=category,
        )
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Iron Horizon over Xorix",
        narrative_purpose="Establish the Iron Horizon over Xorix.",
        production_objective="Orient the audience.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="The Iron Horizon crosses frame above Xorix.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    updated = shots.mark_ready(updated.shot_id)
    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    created = service.apply_inferred_requirements(updated.shot_id, proposals)
    for binding in created:
        service.mark_ready(binding.binding_id)

    original = service.infer_requirements
    calls = 0

    def counted_inference(shot_id: str, *, include_ai: bool = True):
        nonlocal calls
        calls += 1
        return original(shot_id, include_ai=include_ai)

    monkeypatch.setattr(service, "infer_requirements", counted_inference)

    assert service.shot_ready(updated.shot_id)
    assert calls == 1
    context.shutdown()


def test_ready_binding_exposes_structured_cap_production_projection(
    tmp_path: Path,
) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    binding = service.create(
        shot_id=shot.shot_id,
        sequence_number=1,
        role="Vehicle/Ship",
        requirement="Iron Horizon is required.",
        expected_category=AssetCategory.SHIP,
        asset_id=asset_id,
    )
    ready = service.mark_ready(binding.binding_id)

    projection = service.production_projection(ready)

    assert projection is not None
    assert projection.identity.asset_id == asset_id
    context.shutdown()


def test_inferred_requirements_materialize_only_as_draft_bindings(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Iron Horizon Establish",
        narrative_purpose="Establish the Iron Horizon.",
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="The Iron Horizon crosses frame.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    updated = shots.mark_ready(updated.shot_id)
    proposals = service.infer_requirements(updated.shot_id, include_ai=False)

    created = service.apply_inferred_requirements(updated.shot_id, proposals)

    assert created
    assert all(binding.status is AssetBindingStatus.DRAFT for binding in created)
    assert any(binding.asset_id == asset_id for binding in created)
    assert not service.shot_ready(updated.shot_id)
    context.shutdown()


def test_inferred_reconciliation_refreshes_supported_and_retires_stale_machine_bindings(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    asset_id = _approved_ship(context, tmp_path)

    supported = service.create(
        shot_id=shot.shot_id,
        sequence_number=1,
        role="Vehicle/Ship",
        requirement="Iron Horizon is required by the governed Shot.",
        expected_category=AssetCategory.SHIP,
        asset_id=asset_id,
        notes="Old inferred authority.",
        inference_source=ShotAssetInferenceSource.CANONICAL_MATCH,
    )
    stale = service.create(
        shot_id=shot.shot_id,
        sequence_number=2,
        role="Prop/Technology",
        requirement="Legacy display detail is required.",
        expected_category=AssetCategory.SHIP,
        asset_id=asset_id,
        notes="Old AI inference.",
        inference_source=ShotAssetInferenceSource.AI_SEMANTIC,
    )
    manual = service.create(
        shot_id=shot.shot_id,
        sequence_number=3,
        role="Manual Production Asset",
        requirement="Human-authored requirement must be preserved.",
        expected_category=AssetCategory.SHIP,
        asset_id=asset_id,
        notes="Human authority.",
    )

    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Iron Horizon Progression",
        narrative_purpose="Continue the governed bridge beat.",
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="The Iron Horizon remains in the governed progression.",
        dialogue_requirement="",
        continuity_in=draft.continuity_in,
        continuity_out=draft.continuity_out,
        shot_constraints=draft.shot_constraints,
    )
    updated = shots.mark_ready(updated.shot_id)

    proposal = ShotAssetRequirementProposal(
        proposal_id=f"{updated.shot_id}-AIR-CURRENT",
        shot_id=updated.shot_id,
        role="Vehicle/Ship",
        requirement="Iron Horizon is required by the governed Shot.",
        expected_category=AssetCategory.SHIP,
        matched_asset_id=asset_id,
        matched_asset_name="Iron Horizon",
        confidence=1.0,
        source=ShotAssetInferenceSource.CANONICAL_MATCH,
        rationale="Current governed Shot authority requires Iron Horizon.",
        canonical_status="resolved",
    )

    assert service.inferred_reconciliation_counts(updated.shot_id, (proposal,)) == (0, 1, 1)

    changed = service.apply_inferred_requirements(updated.shot_id, (proposal,))
    assert len(changed) == 1
    refreshed = changed[0]
    assert refreshed.binding_id == supported.binding_id
    assert refreshed.status is AssetBindingStatus.DRAFT
    assert service.is_upstream_current(refreshed)

    current = service.list_bindings(shot_id=updated.shot_id)
    current_ids = {binding.binding_id for binding in current}
    assert stale.binding_id not in current_ids
    assert manual.binding_id in current_ids
    assert service.binding(manual.binding_id) == manual
    context.shutdown()


def test_legacy_inferred_binding_becomes_stale_when_current_inference_drops_match(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-LOC-008",
        name="Bridge",
        category=AssetCategory.LOCATION,
    )
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Iron Horizon Bridge",
        narrative_purpose="Establish the Iron Horizon bridge.",
        production_objective="Show the Iron Horizon bridge before the anomaly is known.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="Establish the Iron Horizon bridge with the crew at their stations.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    updated = shots.mark_ready(updated.shot_id)

    binding = service.create(
        shot_id=updated.shot_id,
        sequence_number=1,
        role="Location",
        requirement="Bridge is required.",
        expected_category=AssetCategory.LOCATION,
        asset_id="CAP-LOC-008",
    )
    ready = service.mark_ready(binding.binding_id)
    assert service.is_production_ready(ready)

    payload = json.loads(service.planning_file.read_text(encoding="utf-8"))
    payload["bindings"][0]["notes"] = (
        "Inferred via canonical_match; confidence 1.00. "
        "Explicit canonical asset name 'Bridge' occurs in governed Shot text."
    )
    payload["bindings"][0].pop("inference_source", None)
    service.planning_file.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    legacy = service.binding(ready.binding_id)
    assert legacy is not None
    assert legacy.inference_source is ShotAssetInferenceSource.CANONICAL_MATCH
    assert all(
        proposal.matched_asset_id != "CAP-LOC-008"
        for proposal in service.infer_requirements(updated.shot_id, include_ai=False)
    )
    assert not service.is_inference_current(legacy)
    assert not service.is_production_ready(legacy)
    assert not service.shot_ready(updated.shot_id)

    editable = service.return_to_draft(legacy.binding_id)
    service.update(
        editable.binding_id,
        role=editable.role,
        requirement=editable.requirement,
        expected_category=editable.expected_category,
        asset_id=editable.asset_id,
        notes=editable.notes,
    )
    human_reviewed = service.binding(editable.binding_id)
    assert human_reviewed is not None
    assert human_reviewed.inference_source is None
    context.shutdown()


def test_optional_ai_inference_runs_only_when_deterministic_requirements_are_insufficient(
    tmp_path: Path,
) -> None:
    context, _shots, service, shot = _planning(tmp_path)

    class _AIProvider:
        provider_name = "test-ai"
        model_name = "semantic-test"

        def __init__(self) -> None:
            self.calls = 0

        def infer_requirements(self, *, shot, scene_text, deterministic):
            self.calls += 1
            assert shot.shot_id
            assert scene_text
            assert deterministic == ()
            return (
                ShotAssetRequirementProposal(
                    proposal_id=f"{shot.shot_id}-AI-001",
                    shot_id=shot.shot_id,
                    role="Information-bearing Shot element",
                    requirement="Signal display is required to show the repeating pattern.",
                    expected_category=AssetCategory.TECHNOLOGY,
                    confidence=0.78,
                    source=ShotAssetInferenceSource.AI_SEMANTIC,
                    rationale="Semantic inference from the governed required action.",
                    canonical_status="unresolved",
                ),
            )

    provider = _AIProvider()
    service.semantic_provider = provider

    proposals = service.infer_requirements(shot.shot_id)

    assert provider.calls == 1
    assert len(proposals) == 1
    assert proposals[0].source is ShotAssetInferenceSource.AI_SEMANTIC
    assert proposals[0].matched_asset_id == ""
    created = service.apply_inferred_requirements(shot.shot_id, proposals)
    assert len(created) == 1
    assert created[0].asset_id == ""
    assert created[0].status is AssetBindingStatus.DRAFT
    context.shutdown()


def test_optional_ai_is_not_called_when_deterministic_canonical_match_is_sufficient(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    _approved_ship(context, tmp_path)
    draft = shots.return_to_draft(shot.shot_id)
    updated = replace(
        draft,
        title="Iron Horizon",
        required_action="Iron Horizon crosses frame.",
    )
    shots._replace(updated)
    shots.mark_ready(updated.shot_id)

    class _UnexpectedAI:
        provider_name = "test-ai"
        model_name = "should-not-run"

        def infer_requirements(self, **_kwargs):
            raise AssertionError("AI should not run when deterministic matching is sufficient")

    service.semantic_provider = _UnexpectedAI()

    proposals = service.infer_requirements(updated.shot_id)

    assert any(proposal.matched_asset_id == "CAP-SHP-IRON-HORIZON" for proposal in proposals)
    context.shutdown()


def test_inference_suppresses_story_placeholder_when_canonical_asset_covers_same_entity(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-PLN-002",
        name="Xorix",
        category=AssetCategory.PLANET,
    )
    context.services.require(AssetService).create(
        AssetCreate(
            asset_id="STORY-LOC-B6E569C147",
            name="Xorix system",
            category=AssetCategory.LOCATION,
            description="Story-derived placeholder location.",
            status=AssetStatus.APPROVED,
        )
    )
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Xorix Reveal",
        narrative_purpose="Show Xorix beyond the bridge.",
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="The Xorix system remains visible on the forward display.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)

    assert any(proposal.matched_asset_id == "CAP-PLN-002" for proposal in proposals)
    assert all(proposal.matched_asset_id != "STORY-LOC-B6E569C147" for proposal in proposals)
    context.shutdown()


def test_inference_classifies_dialogue_speaker_and_supporting_character(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-CHR-002",
        name="Captain Cheryl Draker",
        category=AssetCategory.CHARACTER,
    )
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-CHR-001",
        name="Commander James Spence",
        category=AssetCategory.CHARACTER,
    )
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Put It Through — Dialogue",
        narrative_purpose="Let the bridge hear the signal.",
        production_objective="Move the anomaly into direct investigation.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=(
            "Captain Cheryl Draker orders the signal put through. "
            "Commander James Spence watches the display."
        ),
        dialogue_requirement="Put it through.",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    by_asset = {proposal.matched_asset_id: proposal for proposal in proposals}

    assert by_asset["CAP-CHR-002"].role == "Dialogue Speaker"
    assert by_asset["CAP-CHR-001"].role == "Supporting Character"
    context.shutdown()


def test_inference_uses_specific_production_role_labels_for_asset_categories(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    for asset_id, name, category in (
        ("CAP-LOC-008", "Iron Horizon Bridge", AssetCategory.LOCATION),
        ("CAP-ENV-004", "Xorix Orbit", AssetCategory.ENVIRONMENT),
        ("CAP-PLN-002", "Xorix", AssetCategory.PLANET),
        ("CAP-SHP-002", "Iron Horizon", AssetCategory.SHIP),
        ("CAP-TEC-001", "Signal Display", AssetCategory.TECHNOLOGY),
    ):
        _approved_named_asset(
            context,
            tmp_path,
            asset_id=asset_id,
            name=name,
            category=category,
        )
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Signal Display in Xorix Orbit",
        narrative_purpose="Show the signal detail on the Bridge.",
        production_objective="Preserve the Iron Horizon bridge context.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=(
            "On the Bridge of the Iron Horizon, show the Signal Display with Xorix visible "
            "while the ship remains in Xorix Orbit."
        ),
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    roles = {proposal.matched_asset_id: proposal.role for proposal in proposals}

    assert roles["CAP-LOC-008"] == "Location"
    assert roles["CAP-ENV-004"] == "Environment Context"
    assert roles["CAP-PLN-002"] == "Visible Planet"
    assert roles["CAP-SHP-002"] == "Vehicle/Ship"
    assert roles["CAP-TEC-001"] == "Prop/Technology"
    context.shutdown()


def test_environment_family_keeps_distinct_location_environment_and_visible_planet(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    for asset_id, name, category in (
        ("CAP-LOC-008", "Iron Horizon Bridge", AssetCategory.LOCATION),
        ("CAP-ENV-004", "Xorix Orbit", AssetCategory.ENVIRONMENT),
        ("CAP-PLN-002", "Xorix", AssetCategory.PLANET),
    ):
        _approved_named_asset(
            context,
            tmp_path,
            asset_id=asset_id,
            name=name,
            category=category,
        )
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Bridge Over Xorix",
        narrative_purpose="Establish the Iron Horizon Bridge in Xorix Orbit.",
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="Show Xorix from the Iron Horizon Bridge while in Xorix Orbit.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    ids = {proposal.matched_asset_id for proposal in proposals}

    assert {"CAP-LOC-008", "CAP-ENV-004", "CAP-PLN-002"}.issubset(ids)
    context.shutdown()


def _refresh_shot_after_scene_change(shots, shot):
    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title=draft.title,
        narrative_purpose=draft.narrative_purpose,
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=draft.required_action,
        dialogue_requirement=draft.dialogue_requirement,
        continuity_in=draft.continuity_in,
        continuity_out=draft.continuity_out,
        shot_constraints=draft.shot_constraints,
    )
    return shots.mark_ready(updated.shot_id)


def test_character_inference_uses_shot_local_authority_not_general_scene_presence(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    for asset_id, name in (
        ("CAP-CHR-001", "Commander James Spence"),
        ("CAP-CHR-002", "Captain Cheryl Draker"),
        ("CAP-CHR-003", "Sandra Crawford"),
    ):
        _approved_named_asset(
            context,
            tmp_path,
            asset_id=asset_id,
            name=name,
            category=AssetCategory.CHARACTER,
        )

    scene = shots.scenes.plan(shot.scene_id)
    assert scene is not None
    scene = shots.scenes.return_to_draft(scene.scene_id)
    scene = shots.scenes.update(
        scene.scene_id,
        title=scene.title,
        story_scope=(
            "Sandra Crawford reports an unusual signal to Commander James Spence. "
            "Captain Cheryl Draker is elsewhere in the broader Scene."
        ),
        production_objective=scene.production_objective,
        target_runtime_seconds=scene.target_runtime_seconds,
        setting_requirement=scene.setting_requirement,
        required_events=scene.required_events,
        continuity_in=scene.continuity_in,
        continuity_out=scene.continuity_out,
        scene_constraints=scene.scene_constraints,
    )
    shots.scenes.mark_ready(scene.scene_id)

    draft = shots.return_to_draft(shot.shot_id)
    shot = shots.update(
        draft.shot_id,
        title="Nine Days in Xorix Orbit — Dialogue",
        narrative_purpose="Sandra reports the unusual signal to James.",
        production_objective="Introduce the first anomaly.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=(
            "Sandra Crawford looks up from the control station and reports something "
            "unusual to Commander James Spence."
        ),
        dialogue_requirement="Commander, I have something unusual.",
        continuity_in="Sandra Crawford is already studying the control display.",
        continuity_out="Commander James Spence turns toward Sandra Crawford.",
        shot_constraints=(),
    )
    shot = shots.mark_ready(shot.shot_id)

    proposals = service.infer_requirements(shot.shot_id, include_ai=False)
    by_asset = {proposal.matched_asset_id: proposal for proposal in proposals}

    assert by_asset["CAP-CHR-003"].role == "Dialogue Speaker"
    assert by_asset["CAP-CHR-001"].role == "Supporting Character"
    assert "CAP-CHR-002" not in by_asset
    context.shutdown()


def test_explicit_scene_persistence_constraint_can_carry_character_into_every_shot(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-CHR-002",
        name="Captain Cheryl Draker",
        category=AssetCategory.CHARACTER,
    )

    scene = shots.scenes.plan(shot.scene_id)
    assert scene is not None
    scene = shots.scenes.return_to_draft(scene.scene_id)
    scene = shots.scenes.update(
        scene.scene_id,
        title=scene.title,
        story_scope="Captain Cheryl Draker remains on the bridge throughout.",
        production_objective=scene.production_objective,
        target_runtime_seconds=scene.target_runtime_seconds,
        setting_requirement=scene.setting_requirement,
        required_events=scene.required_events,
        continuity_in=scene.continuity_in,
        continuity_out=scene.continuity_out,
        scene_constraints=("persistent character: Captain Cheryl Draker",),
    )
    shots.scenes.mark_ready(scene.scene_id)

    shot = _refresh_shot_after_scene_change(shots, shot)
    proposals = service.infer_requirements(shot.shot_id, include_ai=False)
    cheryl = next(proposal for proposal in proposals if proposal.matched_asset_id == "CAP-CHR-002")

    assert cheryl.role == "Supporting Character"
    assert "Explicit Scene persistence constraint" in cheryl.rationale
    context.shutdown()


def test_ai_character_proposal_is_rejected_when_supported_only_by_scene_context(
    tmp_path: Path,
) -> None:
    context, _shots, service, shot = _planning(tmp_path)
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-CHR-002",
        name="Captain Cheryl Draker",
        category=AssetCategory.CHARACTER,
    )

    class _SceneLeakAI:
        provider_name = "test-ai"
        model_name = "scene-leak-test"

        def infer_requirements(self, *, shot, scene_text, deterministic):
            return (
                ShotAssetRequirementProposal(
                    proposal_id=f"{shot.shot_id}-AI-CHR-001",
                    shot_id=shot.shot_id,
                    role="Supporting Character",
                    requirement="Captain Cheryl Draker is present in the Scene.",
                    expected_category=AssetCategory.CHARACTER,
                    matched_asset_id="CAP-CHR-002",
                    matched_asset_name="Captain Cheryl Draker",
                    confidence=0.91,
                    source=ShotAssetInferenceSource.AI_SEMANTIC,
                    rationale="Mentioned in Scene context only.",
                    canonical_status="resolved",
                ),
            )

    service.semantic_provider = _SceneLeakAI()
    proposals = service.infer_requirements(shot.shot_id)

    assert all(proposal.matched_asset_id != "CAP-CHR-002" for proposal in proposals)
    context.shutdown()


def test_dialogue_speaker_classification_does_not_promote_listener_after_speech_verb(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    for asset_id, name in (
        ("CAP-CHR-001", "Commander James Spence"),
        ("CAP-CHR-003", "Sandra Crawford"),
    ):
        _approved_named_asset(
            context,
            tmp_path,
            asset_id=asset_id,
            name=name,
            category=AssetCategory.CHARACTER,
        )

    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Nine Days in Xorix Orbit — Dialogue",
        narrative_purpose="Sandra reports the unusual signal to James.",
        production_objective="Introduce the first anomaly.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=(
            "Sandra Crawford looks up from the control station and reports something "
            "unusual to Commander James Spence."
        ),
        dialogue_requirement="Commander, I have something unusual.",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    by_asset = {proposal.matched_asset_id: proposal for proposal in proposals}

    assert by_asset["CAP-CHR-003"].role == "Dialogue Speaker"
    assert by_asset["CAP-CHR-001"].role == "Supporting Character"
    context.shutdown()


def test_dialogue_speaker_prefers_required_action_over_optional_dialogue_listener(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    for asset_id, name in (
        ("CAP-CHR-001", "Commander James Spence"),
        ("CAP-CHR-003", "Sandra Crawford"),
    ):
        _approved_named_asset(
            context,
            tmp_path,
            asset_id=asset_id,
            name=name,
            category=AssetCategory.CHARACTER,
        )

    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Nine Days in Xorix Orbit — Dialogue",
        narrative_purpose=(
            "Present the governed dialogue delivery while preserving the narrative purpose "
            "of this semantic beat."
        ),
        production_objective=(
            "Show Sandra Crawford at the control station and Commander James Spence present."
        ),
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=(
            "Frame the speaker delivering the governed dialogue while the physical action "
            "continues consistently with: Sandra Crawford looks up from the control station "
            "and reports something unusual to Commander James Spence. "
            "Do not invent additional spoken content."
        ),
        dialogue_requirement=(
            'Sandra must report to James: "Commander, I have something unusual." '
            'James may ask: "How unusual?"'
        ),
        continuity_in="Continue directly from the preceding Shot.",
        continuity_out="Continue into the next Shot.",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    by_asset = {proposal.matched_asset_id: proposal for proposal in proposals}

    assert by_asset["CAP-CHR-003"].role == "Dialogue Speaker"
    assert by_asset["CAP-CHR-001"].role == "Supporting Character"
    context.shutdown()


def test_character_inference_matches_canonical_name_without_rank_title(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    _approved_named_asset(
        context,
        tmp_path,
        asset_id="CAP-CHR-003",
        name="Captain Sandra Crawford",
        category=AssetCategory.CHARACTER,
    )

    draft = shots.return_to_draft(shot.shot_id)
    updated = shots.update(
        draft.shot_id,
        title="Nine Days in Xorix Orbit — Dialogue",
        narrative_purpose="Sandra Crawford reports an unusual signal.",
        production_objective="Keep Sandra Crawford at the control station.",
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action=(
            "Sandra Crawford looks up from the control station and reports something unusual."
        ),
        dialogue_requirement='Sandra must report: "Commander, I have something unusual."',
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    shots.mark_ready(updated.shot_id)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    sandra = next(proposal for proposal in proposals if proposal.matched_asset_id == "CAP-CHR-003")

    assert sandra.matched_asset_name == "Captain Sandra Crawford"
    assert sandra.role == "Dialogue Speaker"
    assert "without rank/title" in sandra.rationale
    context.shutdown()


def test_camera_motion_is_suggested_as_viewpoint_but_never_automatically_exempt(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action=(
            "An automated inspection camera advances slowly from a three-quarter front-left "
            "view toward the console. The camera settles and holds its view."
        ),
    )
    binding = _camera_binding(context, service, updated)

    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    camera = next(item for item in proposals if item.matched_asset_id == binding.asset_id)

    assert camera.suggested_scope is ShotAssetVisualScope.CAMERA_VIEWPOINT
    assert "camera advances" in camera.scope_evidence
    assert binding.visual_scope is ShotAssetVisualScope.VISIBLE_ASSET
    assert not service.is_scope_exempt(binding)
    assert not service.shot_ready(updated.shot_id)
    context.shutdown()


def test_human_viewpoint_review_persists_and_exempts_only_that_requirement(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action=(
            "An automated inspection camera advances toward the console from a front-left "
            "view. No camera equipment enters the frame. The camera holds its view."
        ),
    )
    camera = _camera_binding(context, service, updated)
    ship_id = _approved_ship(context, tmp_path)
    ship = service.create(
        shot_id=updated.shot_id,
        sequence_number=2,
        role="Vehicle/Ship",
        requirement="The Iron Horizon is visible in the Shot.",
        expected_category=AssetCategory.SHIP,
        asset_id=ship_id,
    )
    service.mark_ready(ship.binding_id)
    assert not service.shot_ready(updated.shot_id)

    reviewed = service.review_visual_scope(
        camera.binding_id,
        scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
        reviewed_by="Neill",
        reason="Confirmed offscreen viewpoint from governed Shot action.",
    )

    assert reviewed.binding_id == camera.binding_id
    assert reviewed.status is AssetBindingStatus.DRAFT
    assert reviewed.scope_reviewed_by == "Neill"
    assert reviewed.scope_source_evidence
    assert service.binding(camera.binding_id) == reviewed
    assert service.is_scope_exempt(reviewed)
    assert not service.is_production_ready(reviewed)
    assert service.shot_ready(updated.shot_id)
    with pytest.raises(GovernedAssetResolutionError, match="not a visible production asset"):
        service.mark_ready(reviewed.binding_id)

    payload = json.loads(service.planning_file.read_text(encoding="utf-8"))
    saved = next(item for item in payload["bindings"] if item["binding_id"] == camera.binding_id)
    assert saved["visual_scope"] == ShotAssetVisualScope.CAMERA_VIEWPOINT.value
    assert saved["scope_reviewed_by"] == "Neill"
    assert saved["scope_shot_hash"] == reviewed.shot_contract_hash
    assert saved["asset_id"] == "CAP-TEC-001"
    assert saved["scope_review_history"][0]["scene_contract_hash"] == updated.scene_contract_hash
    assert saved["scope_review_history"][0]["reviewed_by"] == "Neill"
    context.shutdown()


def test_viewpoint_review_becomes_stale_after_shot_change_and_is_not_deleted_by_inference(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action="An automated inspection camera advances toward the console and holds its view.",
    )
    camera = _camera_binding(context, service, updated)
    reviewed = service.review_visual_scope(
        camera.binding_id,
        scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
        reviewed_by="Operator",
        reason="Camera is the moving viewpoint, not a visible prop.",
    )
    assert service.is_scope_exempt(reviewed)

    draft = shots.return_to_draft(updated.shot_id)
    changed = shots.update(
        draft.shot_id,
        title=draft.title,
        narrative_purpose=draft.narrative_purpose,
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="A visible camera robot rolls into frame beside the console.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=draft.shot_constraints,
    )
    changed = shots.mark_ready(changed.shot_id)

    assert not service.is_scope_exempt(service.binding(camera.binding_id))
    assert not service.shot_ready(changed.shot_id)
    proposals = service.infer_requirements(changed.shot_id, include_ai=False)
    service.apply_inferred_requirements(changed.shot_id, proposals)
    retained = service.binding(camera.binding_id)
    assert retained is not None
    # The old human decision remains visible as a stale audit entry; it is
    # never considered a current exemption for the changed Shot contract.
    assert retained.visual_scope is ShotAssetVisualScope.CAMERA_VIEWPOINT
    assert retained.scope_reviewed_by == "Operator"
    assert not service.is_scope_exempt(retained)
    context.shutdown()


def test_visible_camera_robot_cannot_be_scoped_out_as_viewpoint(tmp_path: Path) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action=(
            "A visible camera robot enters the frame. The camera housing and wheels "
            "are shown while the unit rolls closer to the console."
        ),
    )
    camera = _camera_binding(context, service, updated)
    suggestion = service.scope_suggestion_for_binding(camera)
    assert suggestion.suggested_scope is ShotAssetVisualScope.VISIBLE_ASSET

    with pytest.raises(GovernedAssetResolutionError, match="does not establish"):
        service.review_visual_scope(
            camera.binding_id,
            scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
            reviewed_by="Operator",
            reason="Not a visible prop.",
        )
    assert service.binding(camera.binding_id) == camera
    context.shutdown()


def test_mixed_camera_motion_and_visible_robot_remains_a_physical_requirement(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action=(
            "The camera pans left as a visible camera robot rolls into the frame "
            "next to the stationary workstation."
        ),
    )
    camera = _camera_binding(context, service, updated)
    suggestion = service.scope_suggestion_for_binding(camera)
    assert suggestion.suggested_scope is ShotAssetVisualScope.VISIBLE_ASSET
    with pytest.raises(GovernedAssetResolutionError, match="does not establish"):
        service.review_visual_scope(
            camera.binding_id,
            scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
            reviewed_by="Operator",
            reason="Ignore the visible camera robot.",
        )
    context.shutdown()


def test_cached_inference_replay_keeps_review_without_paid_semantic_call(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action="An automated inspection camera advances toward the console and holds.",
    )
    camera = _camera_binding(context, service, updated)
    proposals = service.infer_requirements(updated.shot_id, include_ai=False)
    service.apply_inferred_requirements(updated.shot_id, proposals)
    # Replay the exact inferred binding after it has received a human review.
    inferred_camera = next(
        binding
        for binding in service.list_bindings(shot_id=updated.shot_id)
        if binding.asset_id == camera.asset_id and binding.inference_source is not None
    )
    reviewed = service.review_visual_scope(
        inferred_camera.binding_id,
        scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
        reviewed_by="Operator",
        reason="Offscreen camera movement is a cinematic instruction.",
    )

    def forbidden_paid_inference(**_kwargs):
        raise AssertionError("Replaying a cached decision must never make a paid call")

    service.semantic_provider = SimpleNamespace(infer_requirements=forbidden_paid_inference)
    service.apply_inferred_requirements(updated.shot_id, proposals)
    replayed = service.binding(inferred_camera.binding_id)
    assert replayed is not None
    assert replayed.scope_review_history == reviewed.scope_review_history
    assert service.is_scope_exempt(replayed)
    assert (
        len([binding for binding in service.list_bindings() if binding.asset_id == camera.asset_id])
        == 1
    )  # The reviewed inferred binding is refreshed, never duplicated.
    context.shutdown()


def test_setting_context_needs_explicit_review_and_exterior_ship_remains_visible(
    tmp_path: Path,
) -> None:
    context, shots, service, shot = _planning(tmp_path)
    context.services.require(AssetService).create(
        AssetCreate(
            asset_id="CAP-SHP-001",
            name="Deep-space survey vessel",
            category=AssetCategory.SHIP,
            status=AssetStatus.DRAFT,
        )
    )
    updated = _inspection_shot(
        shots,
        shot,
        action=(
            "Inside an engineering bay aboard a deep-space survey vessel, the console "
            "remains visible and the workstation stands nearby."
        ),
    )
    ship = service.create(
        shot_id=updated.shot_id,
        sequence_number=1,
        role="Vehicle/Ship",
        requirement="The deep-space survey vessel provides the scene's setting.",
        expected_category=AssetCategory.SHIP,
        asset_id="CAP-SHP-001",
    )
    assert service.scope_suggestion_for_binding(ship).suggested_scope is (
        ShotAssetVisualScope.SETTING_CONTEXT
    )
    scoped = service.review_visual_scope(
        ship.binding_id,
        scope=ShotAssetVisualScope.SETTING_CONTEXT,
        reviewed_by="Operator",
        reason="The interior bay establishes ship context; no ship exterior is depicted.",
    )
    assert service.is_scope_exempt(scoped)
    assert not service.shot_ready(updated.shot_id)  # Scope-only must not make an empty Shot ready.

    draft = shots.return_to_draft(updated.shot_id)
    exterior = shots.update(
        draft.shot_id,
        title="Exterior survey vessel",
        narrative_purpose=draft.narrative_purpose,
        production_objective=draft.production_objective,
        target_runtime_seconds=draft.target_runtime_seconds,
        required_action="From outside the ship, show an exterior view of the vessel hull.",
        dialogue_requirement="",
        continuity_in="",
        continuity_out="",
        shot_constraints=(),
    )
    exterior = shots.mark_ready(exterior.shot_id)
    assert service.scope_suggestion_for_binding(ship).suggested_scope is (
        ShotAssetVisualScope.VISIBLE_ASSET
    )
    assert not service.is_scope_exempt(scoped)
    context.shutdown()


def test_scope_review_can_be_reversed_to_visible_without_asset_approval(tmp_path: Path) -> None:
    context, shots, service, shot = _planning(tmp_path)
    updated = _inspection_shot(
        shots,
        shot,
        action="An automated inspection camera advances from the left and holds the view.",
    )
    binding = _camera_binding(context, service, updated)
    reviewed = service.review_visual_scope(
        binding.binding_id,
        scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
        reviewed_by="Operator",
        reason="Camera is a production viewpoint.",
    )
    assert service.is_scope_exempt(reviewed)

    restored = service.review_visual_scope(
        binding.binding_id,
        scope=ShotAssetVisualScope.VISIBLE_ASSET,
        reviewed_by="Operator",
        reason="Returning requirement to full physical CAP/reference review.",
    )
    assert restored.visual_scope is ShotAssetVisualScope.VISIBLE_ASSET
    assert not service.is_scope_exempt(restored)
    assert restored.status is AssetBindingStatus.DRAFT
    assert len(restored.scope_review_history) == 2
    assert restored.scope_review_history[0].scope is ShotAssetVisualScope.CAMERA_VIEWPOINT
    assert restored.scope_review_history[1].scope is ShotAssetVisualScope.VISIBLE_ASSET
    context.shutdown()


def test_system_transit_review_preserves_existing_drafts_and_suggests_orbit(
    tmp_path: Path, qtbot, monkeypatch
):
    from unittest.mock import Mock

    from PySide6.QtWidgets import QLabel

    from vscs.presentation.widgets.governed_asset_resolver import (
        AssetVisualScopeReviewDialog,
        GovernedAssetResolverDialog,
    )

    context, shots, service, shot = _planning(
        tmp_path, setting="Exterior orbital approach in the Kallambar System toward Xorix."
    )
    try:
        assets = context.services.require(AssetService)
        system = "CAP-ENV-011"
        assets.create(
            AssetCreate(
                asset_id=system,
                name="Kallambar System",
                category=AssetCategory.ENVIRONMENT,
                status=AssetStatus.APPROVED,
            )
        )
        for key, name, category in (
            ("CAP-PLN-002", "Xorix", AssetCategory.PLANET),
            ("CAP-SHP-001", "Mauritania", AssetCategory.SHIP),
        ):
            _approved_named_asset(context, tmp_path, asset_id=key, name=name, category=category)
        action = "The ISG Mauritania continues toward distant Xorix through the Kallambar System. The carrier and planet are both clearly established by the end of the shot."
        updated = _inspection_shot(shots, shot, action=action)
        proposals = service.infer_requirements(updated.shot_id, include_ai=False)
        assert len(proposals) == 3
        route = next(p for p in proposals if p.matched_asset_id == system)
        assert route.suggested_scope is ShotAssetVisualScope.SETTING_CONTEXT
        assert all(
            p.suggested_scope is ShotAssetVisualScope.VISIBLE_ASSET for p in proposals if p != route
        )
        bindings = service.apply_inferred_requirements(updated.shot_id, proposals)
        draft = next(b for b in bindings if b.asset_id == system)
        assert not service.is_scope_exempt(draft)
        assert not service.related_orbits(draft)
        _approved_named_asset(
            context,
            tmp_path,
            asset_id="CAP-ENV-004",
            name="Xorix Orbit",
            category=AssetCategory.ENVIRONMENT,
        )
        provider = Mock()
        service.semantic_provider = provider
        monkeypatch.setattr(service, "_semantic_inference_needed", lambda *_: True)
        dialog = GovernedAssetResolverDialog(service, updated)
        qtbot.addWidget(dialog)
        assert system in dialog.resolution_details.text()
        assert "Canonical Asset Profile" in dialog.resolution_details.text()
        review = AssetVisualScopeReviewDialog(service, draft)
        qtbot.addWidget(review)
        assert review.scope_combo.currentData() == "setting_context"
        assert action in review.evidence_edit.toPlainText()
        assert "CAP-ENV-004" in review.findChild(QLabel, "relatedOrbitReferences").text()
        review.confirm_box.setChecked(True)
        review.scope_combo.setCurrentIndex(0)
        assert not review.confirm_box.isChecked()
        assert not review.reason_edit.toPlainText()
        review.reject()
        with monkeypatch.context() as patch:
            spec = SimpleNamespace(
                canonical_attributes={"geography": "Associated Planet: CAP-PLN-099"},
                dependency_constraints=(),
            )
            patch.setattr(
                "vscs.application.caps.structured_specification.CAPStructuredSpecificationService.get",
                lambda *_: spec,
            )
            assert not service.related_orbits(draft)
            spec.canonical_attributes["geography"] = "Associated Planet: CAP-PLN-002"
            assert "planet association" in service.related_orbits(draft)[0]
        assert service.binding(draft.binding_id) == draft
        assert not service.is_scope_exempt(draft)
        assert len(service.list_bindings()) == 3
        reviewed = service.review_visual_scope(
            draft.binding_id,
            scope=ShotAssetVisualScope.SETTING_CONTEXT,
            reviewed_by="Operator",
            reason="Only the planet and carrier appear.",
        )
        assert reviewed.status is AssetBindingStatus.DRAFT
        assert service.is_scope_exempt(service.binding(draft.binding_id))
        assert reviewed.scope_review_history[-1].source_evidence == route.scope_evidence
        assert not service.shot_ready(updated.shot_id)
        dialog.refresh()
        assert "1 reviewed nonvisual" in dialog.summary_label.text()
        provider.infer_requirements.assert_not_called()
        assets.update("CAP-PLN-002", AssetUpdate(name="Different planet"))
        assert not service.is_scope_exempt(reviewed)
        blocked = AssetVisualScopeReviewDialog(service, draft)
        qtbot.addWidget(blocked)
        assert "Matches: none" in blocked.evidence_edit.toPlainText()
        assert blocked.scope_combo.currentData() == "visible_asset"
        with pytest.raises(GovernedAssetResolutionError, match="does not establish"):
            service.review_visual_scope(
                draft.binding_id,
                scope=ShotAssetVisualScope.SETTING_CONTEXT,
                reviewed_by="Operator",
                reason="Route",
            )
    finally:
        context.shutdown()


def test_system_route_requires_specific_unambiguous_evidence():
    from vscs.domain.assets.environment_context import transit_destination

    action = "the scout travels through the vela system toward merin"
    assert transit_destination("vela system", action, action, ("merin",)) == "merin"
    for extra in (
        " show the entire vela system",
        " reveal the system map",
        " include all planets",
        " the system remains visible",
        " depict orbital paths",
        " and toria",
    ):
        assert (
            transit_destination("vela system", action, action + extra, ("merin", "toria")) is None
        )
    assert transit_destination("vela system", "show merin", action, ("merin",)) is None
    assert transit_destination("vela system", action, action, ("merin", "merin")) is None
    assert transit_destination("vela system", action, action, ()) is None


@pytest.mark.parametrize(
    "setting",
    [
        "vela system",
        "orbital approach in the vela system",
        "deep space within the vela system",
        "orbital space vela system",
    ],
)
def test_system_scene_setting_alone_is_not_a_depiction(setting):
    from vscs.domain.assets.environment_context import transit_assessment

    action = "carrier travels through the vela system toward merin"
    context = (("Scene setting", setting), ("Scene scope", "arrival in the vela system"))
    assert transit_assessment("vela system", action, action, ("merin",), context) == ("merin", "")
    assert (
        transit_assessment("vela system", "approach merin", "approach merin", ("merin",), context)[
            0
        ]
        is None
    )


@pytest.mark.parametrize(
    "cue",
    [
        "show the vela system",
        "show all planets in the vela system",
        "a map of the vela system",
        "reveal its stars",
        "within the vela system the system remains visible",
        "the ship is heading toward toria",
    ],
)
def test_contextual_scene_does_not_hide_conflicts(cue):
    from vscs.domain.assets.environment_context import transit_assessment

    action = "carrier travels through the vela system toward merin"
    context = (("Scene setting", "deep space in the vela system"), ("Scene objective", cue))
    planet, reason = transit_assessment("vela system", action, action, ("merin", "toria"), context)
    assert planet is None
    assert "Scene objective" in reason and cue in reason


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (
            "ISG Mauritania approaches Xorix through the Kallambar System.",
            {"CAP-SHP-001", "CAP-PLN-002"},
        ),
        (
            "Mauritania approaches Xorix as distant Zagkron warship formations become visible ahead.",
            {"CAP-SHP-001", "CAP-PLN-002", "CAP-SHP-006"},
        ),
        (
            "Show Xorix and the layered Zagkron warship formations oriented inward toward the system.",
            {"CAP-PLN-002", "CAP-SHP-006"},
        ),
        ("Xorix and the Zagkron Ambassador appear together.", {"CAP-PLN-002", "CAP-CHR-017"}),
        ("Xorix and distant warships.", {"CAP-PLN-002"}),
        (
            "Zagkron Ambassador watches the Zagkron warship formations above Xorix.",
            {"CAP-PLN-002", "CAP-SHP-006", "CAP-CHR-017"},
        ),
    ],
)
def test_story_formation_identity_is_shot_local(tmp_path, action, expected):
    from vscs.application.automation.contracts import (
        AutomationProposal,
        AutomationProposalStatus,
        AutomationProposalType,
        AutomationProvenance,
        AutomationSourceKind,
    )
    from vscs.application.automation.service import AutomationProposalService
    from vscs.application.story_analysis.cache import StoryAnalysisCacheService

    context, shots, service, shot = _planning(
        tmp_path, setting="Deep space", scene_scope="An orbital approach."
    )
    try:
        for key, name, category in (
            ("CAP-PLN-002", "Xorix", AssetCategory.PLANET),
            ("CAP-SHP-001", "Mauritania", AssetCategory.SHIP),
            ("CAP-SHP-006", "Zagkron Battleship", AssetCategory.SHIP),
            ("CAP-CHR-017", "Zagkron Ambassador", AssetCategory.CHARACTER),
        ):
            _approved_named_asset(context, tmp_path, asset_id=key, name=name, category=category)
        stories = shots.scenes.episodes.stories
        story = stories.story("STORY-001")
        path = tmp_path / "story.txt"
        path.write_text("Zagkron warship formations", encoding="utf-8")
        story = stories.update_story(
            story.story_id,
            title=story.title,
            description="",
            source_type=story.source_type,
            source_path=str(path),
        )
        current = _inspection_shot(shots, shot, action=action)
        proposals = AutomationProposalService(service.projects)
        record = proposals.save(
            AutomationProposal(
                proposal_id="AUT-ASSET-FORMATION",
                proposal_type=AutomationProposalType.ASSET,
                target_id="CAP-SHP-006",
                provenance=AutomationProvenance(
                    AutomationSourceKind.DETERMINISTIC_RESOLUTION,
                    story.story_id,
                    StoryAnalysisCacheService.revision(story, path.read_text()),
                    "Story",
                ),
                payload={
                    "resolution_kind": "existing_canonical_asset",
                    "canonical_scope": "project_canonical",
                    "expected_asset_category": "ship",
                    "name": "Zagkron warship formations",
                    "matched_asset_id": "CAP-SHP-006",
                    "aliases": ["Zagkron", "warships"],
                },
            )
        )

        def preview():
            return service.infer_requirements(current.shot_id, include_ai=False)

        rows = preview()
        assert {p.matched_asset_id for p in rows} == expected
        assert len(rows) == len(expected)
        assert service.list_bindings() == ()
        if "CAP-SHP-006" not in expected:
            return

        def missing():
            assert all(p.matched_asset_id != "CAP-SHP-006" for p in preview())

        for change in (
            {"canonical_scope": "deferred"},
            {"expected_asset_category": "character"},
            {"rejected_canonical_asset_ids": ["CAP-SHP-006"]},
            {"diagnostics": [{"code": "asset.not_found"}]},
        ):
            proposals.save(replace(record, payload={**record.payload, **change}))
            missing()
        proposals.save(replace(record, status=AutomationProposalStatus.REJECTED))
        missing()
        proposals.save(record)
        conflict = proposals.save(
            replace(
                record,
                proposal_id="AUT-ASSET-OTHER",
                payload={**record.payload, "matched_asset_id": "CAP-SHP-999"},
            )
        )
        missing()
        proposals.save(replace(conflict, status=AutomationProposalStatus.REJECTED))
        assert preview() == rows
        proposals.save(
            replace(record, provenance=replace(record.provenance, source_story_id="STORY-002"))
        )
        missing()
        proposals.save(record)
        path.write_text("Changed.", encoding="utf-8")
        missing()
        assert service.list_bindings() == ()
    finally:
        context.shutdown()


@pytest.mark.parametrize("name", ["Zagkron Ambassador", "Ambassador Zagkron", "Zagkron"])
def test_group_modifier_alone_cannot_establish_cast(name, tmp_path):
    context, _, service, shot = _planning(tmp_path)
    try:
        action = replace(shot, required_action="Zagkron defensive formations hold position.")
        assert not service._character_explicit_in_shot(name, action)
        assert service._character_explicit_in_shot(
            name, replace(action, required_action=f"{name} speaks.")
        )
    finally:
        context.shutdown()
