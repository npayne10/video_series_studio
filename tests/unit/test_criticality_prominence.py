"""Offline prominence extraction and complete adapter-path regression."""

from dataclasses import replace
from unittest.mock import MagicMock

import pytest

from vscs.application.caps.asset_criticality import AssetCriticality, AssetUsage
from vscs.application.caps.authoritative_shot_text import ShotTextAuthorityError
from vscs.application.caps.criticality_prominence import extract_prominence
from vscs.application.caps.production_criticality import (
    CriticalityReview,
    ProductionCriticalityAdapter,
)
from vscs.application.story.asset_resolver import AssetBindingStatus, ShotAssetBinding
from vscs.application.story.episode_planning import EpisodePlan, EpisodePlanStatus
from vscs.application.story.lifecycle import StoryRecord, StoryStatus
from vscs.application.story.scene_planning import ScenePlan
from vscs.application.story.shot_planning import ShotPlan, ShotPlanStatus
from vscs.domain.assets.models import Asset, AssetCategory


def shot(action: str) -> ShotPlan:
    return ShotPlan("shot", "scene", 1, "Title", "", "", 18, action, status=ShotPlanStatus.READY)


@pytest.mark.parametrize(
    ("action", "usage"),
    [
        ("Camera approaches the console.", AssetUsage.PRIMARY),
        ("Observe the console.", AssetUsage.PRIMARY),
        ("Secondary subject: console.", AssetUsage.SECONDARY),
        ("Background asset: console.", AssetUsage.INCIDENTAL),
        ("The console is an incidental background object.", AssetUsage.INCIDENTAL),
    ],
)
def test_positive(action: str, usage: AssetUsage) -> None:
    findings = extract_prominence(shot(action), "console")
    assert len(findings) == 1
    assert findings[0].usage is usage
    assert findings[0].excerpt


@pytest.mark.parametrize(
    "action",
    [
        "Do not show the console.",
        "Camera approaches the console but stops before it is visible.",
        "Camera approaches the console cabinet.",
        "The console is mentioned.",
        "Camera approaches the workstation beside the console.",
    ],
)
def test_unresolved(action: str) -> None:
    assert not extract_prominence(shot(action), "console")


def fixture(action: str):
    shots = MagicMock()
    bindings = MagicMock()
    legacy = MagicMock()
    bindings.shots = shots
    bindings.projects = legacy.projects = shots.projects
    episodes = shots.scenes.episodes
    episodes.stories.story.return_value = StoryRecord("story", "Story", status=StoryStatus.APPROVED)
    episodes.plan.return_value = EpisodePlan(
        "episode", "story", 1, "Episode", "Scope", "Objective", 18, status=EpisodePlanStatus.READY
    )
    shots.scenes.list_plans.return_value = (
        ScenePlan("scene", "episode", 1, "Scene", "Scope", "Objective", 18, "Setting", ("Event",)),
    )
    shots.list_plans.return_value = (shot(action),)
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
    return ProductionCriticalityAdapter(shots, bindings, legacy), shots, bindings


def test_full_capture_and_freshness() -> None:
    adapter, shots, bindings = fixture("Camera approaches the console.")
    result = adapter.capture("story", "episode")
    assert result.assessments[0].highest_evidenced_class is AssetCriticality.FEATURED
    assert not result.unresolved_pairs
    assert not result.assessments[0].scope_complete
    adapter.assert_fresh(result)
    shots.list_plans.return_value = (shot("Background asset: console."),)
    with pytest.raises(ShotTextAuthorityError, match="changed"):
        adapter.assert_fresh(result)
    assert adapter.capture("story", "episode").assessments[0].highest_evidenced_class is (
        AssetCriticality.BACKGROUND
    )
    bindings.is_asset_current.assert_not_called()
    bindings.infer_requirements.assert_not_called()
    bindings.mark_ready.assert_not_called()


def test_review_only_current_unknown() -> None:
    adapter, _, bindings = fixture("The console is mentioned.")
    snapshot = adapter.capture("story", "episode")
    assert snapshot.unresolved_pairs == (("asset", "shot"),)
    decision = CriticalityReview(
        "asset", "shot", "operator", "Visible beside subject", AssetUsage.SECONDARY, True
    )
    reviewed = adapter.review(snapshot, (decision,))
    assert reviewed[0].highest_evidenced_class is AssetCriticality.SUPPORTING
    assert snapshot.assessments[0].highest_evidenced_class is None
    with pytest.raises(ShotTextAuthorityError, match="Review requires"):
        adapter.review(snapshot, (replace(decision, shot_id="other"),))
    bindings.is_upstream_current.return_value = False
    with pytest.raises(ShotTextAuthorityError, match="changed"):
        adapter.review(snapshot, (decision,))


def test_conflicting_prominence_stays_unresolved() -> None:
    adapter, _, _ = fixture("Primary subject: console. Background asset: console.")
    result = adapter.capture("story", "episode")
    assert result.unresolved_pairs == (("asset", "shot"),)
    assert result.assessments[0].shots[0].conflicts


def test_ambiguous_names_and_stale_binding() -> None:
    adapter, _, bindings = fixture("Observe the console.")
    bindings.browser.assets.list.return_value += (
        Asset.model_construct(asset_id="other", name="Console"),
    )
    assert adapter.capture("story", "episode").unresolved_pairs
    bindings.is_upstream_current.return_value = False
    snapshot = adapter.capture("story", "episode")
    assert not snapshot.reviewable_pairs
    assert snapshot.assessments[0].highest_evidenced_class is None
