"""Integrated assessment, persistence and operator workspace qualification."""

from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from PySide6.QtGui import QImage

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.correction_prioritisation import Priority, WorkAction
from vscs.application.caps.production_criticality import CriticalityReview
from vscs.application.caps.production_preparation import (
    CacheOnlyProvider,
    ProductionPreparationService,
    parse_planning_reviews,
)
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicReview,
    Criterion,
    Finding,
    VisualObservation,
)
from vscs.application.caps.reference_library import ReferenceLibraryStore
from vscs.application.caps.shot_reference_requirements import ViewRequest
from vscs.application.story.asset_resolver import AssetBindingStatus, ShotAssetBinding
from vscs.application.story.episode_planning import EpisodePlan, EpisodePlanStatus
from vscs.application.story.lifecycle import StoryRecord, StoryStatus
from vscs.application.story.scene_planning import ScenePlan
from vscs.application.story.shot_planning import ShotPlan, ShotPlanStatus
from vscs.domain.assets.models import Asset, AssetCategory
from vscs.domain.caps import CanonicalReferenceStatus, CanonicalReferenceType
from vscs.domain.caps.production_contract import (
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceOrigin,
    CanonicalReferenceView,
)
from vscs.domain.caps.reference_library import ReferenceLibraryEntry, ReferenceLibrarySnapshot
from vscs.presentation.widgets.production_preparation import ProductionPreparationDialog


def fixture(tmp_path):
    shots = MagicMock()
    bindings = MagicMock()
    legacy = shots.legacy_shots
    bindings.shots = shots
    bindings.projects = legacy.projects = shots.projects
    bindings.projects.project_directory = tmp_path
    episodes = shots.scenes.episodes
    episodes.stories.story.return_value = StoryRecord("story", "Story", status=StoryStatus.APPROVED)
    episodes.plan.return_value = EpisodePlan(
        "episode", "story", 1, "Episode", "Scope", "Objective", 18, status=EpisodePlanStatus.READY
    )
    shots.scenes.list_plans.return_value = (
        ScenePlan("scene", "episode", 1, "Scene", "Scope", "Objective", 18, "Setting", ("Event",)),
    )
    shot = ShotPlan(
        "shot",
        "scene",
        1,
        "Title",
        "",
        "",
        18,
        "The console is mentioned.",
        status=ShotPlanStatus.READY,
    )
    shots.list_plans.return_value = (shot,)
    shots.plan.return_value = shot
    shots.is_production_ready.return_value = True
    legacy.list_shots.return_value = ()
    bindings.list_bindings.return_value = (
        ShotAssetBinding(
            "binding",
            "shot",
            1,
            "Prop",
            "Requirement",
            AssetCategory.PROP,
            asset_id="asset",
            status=AssetBindingStatus.READY,
        ),
    )
    bindings.browser.assets.list.return_value = (
        Asset.model_construct(asset_id="asset", name="console"),
    )
    bindings.is_upstream_current.return_value = True
    bindings.is_scope_exempt.return_value = False
    refs = bindings.resolver.references
    refs.caps.get.return_value.id = 9
    path = tmp_path / "master.png"
    image = QImage(640, 640, QImage.Format.Format_RGB32)
    image.fill(0xFF888888)
    assert image.save(str(path))
    refs.get.return_value = MagicMock(
        cap_id=9,
        status=CanonicalReferenceStatus.APPROVED,
        reference_type=CanonicalReferenceType.IMAGE,
        locked=True,
        approved_by="operator",
        version="1",
        file_path=path,
    )
    master = ReferenceLibraryEntry(
        reference_record_id=1,
        asset_id="asset",
        reference_id="master",
        family=CanonicalReferenceFamily.MASTER,
        view=CanonicalReferenceView.MASTER,
        origin=CanonicalReferenceOrigin.CHATGPT_MASTER,
        lifecycle=CanonicalReferenceLifecycle.LOCKED,
        approved_by="operator",
    )
    store = ReferenceLibraryStore(tmp_path)
    store.save(ReferenceLibrarySnapshot(entries=(master,)))
    return ProductionPreparationService(bindings), shots, bindings, path


def classify(service, current):
    return service.save_classification(
        current,
        CriticalityReview(
            "asset", "shot", "operator", "Visible primary console", AssetUsage.PRIMARY, True
        ),
    )


def review(current, finding=Finding.MINOR):
    ref = current.references.coverage[0]
    return CinematicReview(
        asset_id="asset",
        shot_id="shot",
        view=CanonicalReferenceView.MASTER,
        reference_id=ref.reference_id,
        reference_version=ref.version,
        image_sha256=ref.sha256,
        reviewer="operator",
        observations=tuple(
            VisualObservation(
                criterion=criterion,
                finding=finding if criterion is Criterion.DETAIL else Finding.PASS,
                explanation="Controlled regression observation.",
                affects_shot=False,
                affects_continuity=False,
                violates_explicit_requirement=False,
            )
            for criterion in Criterion
        ),
    )


def test_integrated_persistence_and_invalidation(tmp_path):
    service, shots, bindings, path = fixture(tmp_path)
    initial = service.assess("story", "episode")
    assert initial.unresolved_pairs == (("asset", "shot"),)
    assert initial.priorities.items[0].priority is Priority.MODERATE
    assert not (tmp_path / ".vscs" / "production_preparation").exists()
    classified = classify(service, initial)
    assert not classified.unresolved_pairs
    assert classified.priorities.items[0].action is WorkAction.REVIEW
    assert classified == ProductionPreparationService(bindings).assess("story", "episode")
    assert parse_planning_reviews(classified.planning.model_dump_json()) == classified.planning
    reviewed = service.save_visual(classified, review(classified))
    assert reviewed.priorities.items[0].action is WorkAction.DEFER
    assert not reviewed.priorities.execution_authorized
    assert reviewed == ProductionPreparationService(bindings).assess("story", "episode")
    with pytest.raises(ValueError, match="changed"):
        service.save_visual(classified, review(classified))
    path.write_bytes(b"changed reference")
    refreshed = service.assess("story", "episode")
    assert not refreshed.visual_reviews.reviews
    assert refreshed.priorities.items[0].action is WorkAction.REVIEW
    assert not refreshed.unresolved_pairs
    with pytest.raises(ValueError, match="changed"):
        service.image_bytes(reviewed, reviewed.references.coverage[0])
    shots.list_plans.return_value = (
        replace(shots.plan.return_value, required_action="The console is elsewhere."),
    )
    assert service.assess("story", "episode").unresolved_pairs
    bindings.mark_ready.assert_not_called()
    bindings.resolver.references.approve.assert_not_called()


def test_material_defect_and_cache_only(tmp_path):
    service, _, _, _ = fixture(tmp_path)
    current = service.assess("story", "episode")
    cached = service.semantic(current, CacheOnlyProvider("test-model"))
    assert cached.requests == 0
    current = classify(service, current)
    reviewed = service.save_visual(current, review(current, Finding.MATERIAL))
    assert reviewed.priorities.items[0].action is WorkAction.CORRECT
    assert reviewed.priorities.items[0].priority is Priority.HIGH


def test_viewpoint_dismissal_is_reviewed_and_persistent(tmp_path):
    service, shots, _, _ = fixture(tmp_path)
    action = "From a three-quarter front-left view, the camera advances."
    shot = replace(shots.plan.return_value, required_action=action)
    shots.plan.return_value = shot
    shots.list_plans.return_value = (shot,)
    current = classify(service, service.assess("story", "episode"))
    assert any(item.view is None for item in current.references.requirements)
    result = service.save_view(
        current,
        ViewRequest(
            "asset",
            "shot",
            None,
            "required_action",
            action,
            "operator",
            "The viewpoint applies to another asset.",
        ),
    )
    assert all(item.view is not None for item in result.references.requirements)
    assert result == service.assess("story", "episode")


def test_worklist_and_refresh_ui(qtbot, tmp_path):
    service, _, _, _ = fixture(tmp_path)
    dialog = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(dialog)
    assert dialog.table.rowCount() == 1
    assert dialog.classify_button.isEnabled()
    assert not dialog.visual_button.isEnabled()
    assert dialog.current is not None
    classify(service, dialog.current)
    dialog.refresh_button.click()
    assert dialog.visual_button.isEnabled()
    assert "1 saved classification reviews" in dialog.status.text()
