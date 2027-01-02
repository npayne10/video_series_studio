"""Integrated assessment, persistence and operator workspace qualification."""

from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QMessageBox

from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.correction_prioritisation import Priority, WorkAction
from vscs.application.caps.production_criticality import CriticalityReview
from vscs.application.caps.production_preparation import (
    CacheOnlyProvider,
    ProductionPreparationService,
    parse_planning_reviews,
)
from vscs.application.caps.proportional_cinematic_acceptance import (
    AssessmentScope,
    CinematicReview,
    CinematicReviewFile,
    Criterion,
    Finding,
    VisualObservation,
)
from vscs.application.caps.reference_library import ReferenceLibraryStore
from vscs.application.caps.shot_reference_requirements import ViewRequest
from vscs.application.caps.visual_proposals import CacheOnlyVisualProvider, VisualProposal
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
from vscs.infrastructure.ai.configured_openai import ConfiguredOpenAI
from vscs.infrastructure.configuration import AIProvider, ConfigurationService
from vscs.presentation.widgets.production_preparation import (
    CinematicObservationDialog,
    ProductionPreparationDialog,
)


def fixture(tmp_path):
    shots = MagicMock()
    bindings = MagicMock()
    legacy = shots.legacy_shots
    bindings.shots = shots
    bindings.projects = legacy.projects = shots.projects
    bindings.projects.project_directory = tmp_path
    configuration = ConfigurationService(tmp_path / "settings.yaml")
    configuration.settings.ai.provider = AIProvider.OPENAI
    configuration.settings.ai.openai_model = "test-vision"
    bindings.projects.configuration = configuration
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
    bindings.resolver.assets.get.return_value.category = AssetCategory.PROP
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


def scoped_observations(current):
    scopes = {
        Criterion.IDENTITY: AssessmentScope.ASSET_APPEARANCE,
        Criterion.GEOMETRY: AssessmentScope.ASSET_APPEARANCE,
        Criterion.DETAIL: AssessmentScope.ASSET_APPEARANCE,
        Criterion.VIEWPOINT: AssessmentScope.ASSET_VIEWPOINT,
        Criterion.CONTINUITY: AssessmentScope.STATIC_CONTINUITY,
        Criterion.TECHNICAL: AssessmentScope.TECHNICAL,
    }
    return tuple(
        item.model_copy(
            update={
                "assessment_scope": scopes[item.criterion],
                "image_evidence": "Controlled visible regression evidence.",
            }
        )
        for item in review(current).observations
    )


def visual_provider(current):
    provider = MagicMock()
    provider.identity = "openai:test-vision"
    provider.propose.return_value = VisualProposal(observations=scoped_observations(current))
    return provider


def propose(service, current, provider, *, live=False, summary="Local diagnostics"):
    return service.propose_visual(
        current,
        current.references.coverage[0],
        asset_id="asset",
        shot_id="shot",
        view=CanonicalReferenceView.MASTER,
        orientation="",
        technical_summary=summary,
        provider=provider,
        allow_one_request=live,
    )


def test_visual_proposal_cache_and_explicit_review(tmp_path):
    service, _, bindings, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    provider = visual_provider(current)
    assert propose(service, current, provider).proposal is None
    provider.propose.assert_not_called()
    result = propose(service, current, provider, live=True)
    assert result.requests == 1 and result.cache_hits == 0
    assert result.proposal is not None
    assert current == service.assess("story", "episode")
    cached = propose(service, current, CacheOnlyVisualProvider("test-vision"))
    assert cached.proposal == result.proposal
    assert cached.requests == 0 and cached.cache_hits == 1
    provider.propose.assert_called_once()
    human = review(current).model_copy(
        update={
            "observations": cached.proposal.proposal.observations,
            "proposal_fingerprint": cached.proposal.fingerprint,
            "proposal_provider": cached.proposal.provider,
        }
    )
    saved = service.save_visual(current, human)
    assert saved.priorities.items[0].action is WorkAction.DEFER
    assert saved.visual_reviews.reviews[0].proposal_fingerprint == cached.proposal.fingerprint
    assert saved == ProductionPreparationService(bindings).assess("story", "episode")
    assert not saved.priorities.execution_authorized
    bindings.mark_ready.assert_not_called()
    bindings.resolver.references.approve.assert_not_called()


@pytest.mark.parametrize("failure", ["duplicate", "flags", "incomplete"])
def test_invalid_visual_proposal_not_cached(tmp_path, failure):
    service, _, _, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    provider = visual_provider(current)
    observations = scoped_observations(current)
    if failure == "duplicate":
        observations += (observations[0],)
    elif failure == "flags":
        observations = (
            observations[0].model_copy(update={"affects_shot": True}),
            *observations[1:],
        )
    else:
        observations = observations[:-1]
    provider.propose.return_value = VisualProposal(observations=observations)
    with pytest.raises(ValueError):
        propose(service, current, provider, live=True)
    assert not list((tmp_path / ".vscs" / "production_preparation").glob("proposal-*.json"))
    assert not service.assess("story", "episode").visual_reviews.reviews


def test_visual_proposal_stale_image_and_provider_failure(tmp_path):
    service, _, _, path = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    provider = visual_provider(current)
    provider.propose.side_effect = RuntimeError("secret-token")
    with pytest.raises(RuntimeError, match="no automatic retry") as caught:
        propose(service, current, provider, live=True)
    assert "secret-token" not in str(caught.value)
    provider.propose.assert_called_once()
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        propose(service, current, provider, live=True)
    provider.propose.assert_called_once()


def test_ai_dialog_draft_requires_confirmation_and_preserves_human_findings(qtbot, tmp_path):
    service, _, _, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    dialog = CinematicObservationDialog(
        service,
        current,
        current.priorities.items[0],
        current.references.coverage[0],
        "operator",
        configured=ConfiguredOpenAI.resolve(service.bindings.projects.configuration),
    )
    qtbot.addWidget(dialog)
    choice, note = dialog.findings[Criterion.IDENTITY]
    choice.setCurrentIndex(1)
    note.setText("Human identity finding retained.")
    provider = visual_provider(current)
    propose(service, current, provider, live=True, summary=dialog.technical_summary)
    dialog.cached_button.click()
    assert "cache hits" in dialog.proposal_status.text()
    assert note.text() == "Human identity finding retained."
    assert "6/6" in dialog.completion.text()
    with pytest.raises(ValueError, match="Confirm"):
        dialog.review()
    assert not service.assess("story", "episode").visual_reviews.reviews
    dialog.confirm.setChecked(True)
    saved = service.save_visual(current, dialog.review())
    assert saved.priorities.items[0].action is WorkAction.DEFER
    assert saved.visual_reviews.reviews[0].proposal_provider == "openai:test-vision"


def test_missing_reviewer_retains_worklist_and_remembers_identity(qtbot, tmp_path, monkeypatch):
    service, _, _, _ = fixture(tmp_path)
    classify(service, service.assess("story", "episode"))
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(
        "vscs.presentation.widgets.production_preparation.QSettings", lambda *args: settings
    )
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: None)
    dialog = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(dialog)
    dialog.reviewer.clear()
    dialog.visual_button.click()
    assert dialog.table.rowCount() == 1
    assert dialog.current is not None
    dialog.reviewer.setText("Test operator")
    dialog.reviewer.editingFinished.emit()
    reopened = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(reopened)
    assert reopened.reviewer.text() == "Test operator"


def test_actual_review_material_explicit_violation_blocks(qtbot, tmp_path):
    service, _, _, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    dialog = CinematicObservationDialog(
        service, current, current.priorities.items[0], current.references.coverage[0], "operator"
    )
    qtbot.addWidget(dialog)
    for criterion, (choice, note) in dialog.findings.items():
        choice.setCurrentIndex(5 if criterion is Criterion.DETAIL else 1)
        note.setText("Controlled explicit requirement violation test.")
    dialog.confirm.setChecked(True)
    saved = service.save_visual(current, dialog.review())
    assert saved.priorities.items[0].priority is Priority.BLOCKING
    assert saved.priorities.items[0].action is WorkAction.CORRECT
    assert not saved.priorities.execution_authorized


def test_configured_model_is_read_only_and_refreshes(qtbot, tmp_path):
    service, _, bindings, _ = fixture(tmp_path)
    dialog = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(dialog)
    assert dialog.model.isReadOnly()
    assert dialog.model.text() == "test-vision"
    assert dialog.cache_button.isEnabled()
    bindings.projects.configuration.settings.ai.openai_model = "changed-model"
    dialog.refresh()
    assert dialog.model.text() == "changed-model"
    bindings.projects.configuration.settings.ai.provider = AIProvider.TEMPLATE
    dialog.refresh()
    assert not dialog.cache_button.isEnabled()
    assert not dialog.semantic_button.isEnabled()
    assert dialog.table.rowCount() == 1
    assert dialog.classify_button.isEnabled()


def test_configured_visual_cache_separates_model_ids(tmp_path):
    service, _, bindings, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    provider = visual_provider(current)
    assert propose(service, current, provider, live=True).requests == 1
    config = bindings.projects.configuration
    configured = ConfiguredOpenAI.resolve(config)
    hit = propose(service, current, CacheOnlyVisualProvider(configured.model))
    assert hit.cache_hits == 1 and hit.requests == 0
    config.settings.ai.openai_model = "other-model"
    configured = ConfiguredOpenAI.resolve(config)
    miss = propose(service, current, CacheOnlyVisualProvider(configured.model))
    assert miss.cache_hits == 0 and miss.requests == 0 and miss.proposal is None


def test_visual_settings_change_requires_reopen(qtbot, tmp_path, monkeypatch):
    service, _, bindings, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    config = bindings.projects.configuration
    dialog = CinematicObservationDialog(
        service,
        current,
        current.priorities.items[0],
        current.references.coverage[0],
        "operator",
        configured=ConfiguredOpenAI.resolve(config),
    )
    qtbot.addWidget(dialog)
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: messages.append(args[-1]))
    config.settings.ai.openai_model = "new-model"
    dialog.cached_button.click()
    assert "reopen" in messages[0]
    assert not service.assess("story", "episode").visual_reviews.reviews


def test_unsupported_quote_preserves_partial_proposal_and_cache(tmp_path):
    service, _, _, _ = fixture(tmp_path)
    current = classify(service, service.assess("story", "episode"))
    provider = visual_provider(current)
    original = scoped_observations(current)
    provider.propose.return_value = VisualProposal(
        observations=tuple(
            item.model_copy(update={"shot_requirement": "invented quotation"})
            if item.criterion is Criterion.IDENTITY
            else item
            for item in original
        )
    )
    result = propose(service, current, provider, live=True)
    assert result.requests == 1 and result.proposal is not None
    observations = result.proposal.proposal.observations
    identity = next(item for item in observations if item.criterion is Criterion.IDENTITY)
    assert identity.finding is Finding.UNKNOWN
    assert identity.shot_requirement == ""
    assert "Unverified shot quotation" in identity.explanation
    assert [item for item in observations if item.criterion is not Criterion.IDENTITY] == [
        item for item in original if item.criterion is not Criterion.IDENTITY
    ]
    assert current == service.assess("story", "episode")
    cached = propose(service, current, CacheOnlyVisualProvider("test-vision"))
    assert cached.cache_hits == 1 and cached.requests == 0
    assert cached.proposal == result.proposal
    provider.propose.assert_called_once()
    reviewed = service.save_visual(
        current, review(current).model_copy(update={"observations": observations})
    )
    assert reviewed.priorities.items[0].action is WorkAction.REVIEW
    assert not reviewed.priorities.execution_authorized


def test_shot_view_generation_binds_current_requirement_and_requires_consent(
    qtbot, tmp_path, monkeypatch
):
    service, shots, _, _ = fixture(tmp_path)
    action = "From a three-quarter front-left view, the camera advances towards the console."
    shot = replace(shots.plan.return_value, required_action=action)
    shots.plan.return_value = shot
    shots.list_plans.return_value = (shot,)
    current = service.assess("story", "episode")
    # Explicit camera-target evidence already resolves classification; do not override it.
    assert not current.unresolved_pairs
    assert not current.planning.decisions
    current = service.save_view(
        current,
        ViewRequest(
            "asset",
            "shot",
            CanonicalReferenceView.PRIMARY_THREE_QUARTER,
            "required_action",
            action,
            "operator",
            "The viewpoint applies directly to the visible console.",
            "front-left",
        ),
    )
    item = next(item for item in current.priorities.items if item.orientation == "front-left")
    generator = MagicMock()
    generator.name = "test-generator"
    generation = MagicMock(return_value=(2,))
    monkeypatch.setattr(
        "vscs.application.caps.production_preparation.DerivedReferenceGenerationService.generate",
        generation,
    )
    assert service.generate_shot_view(current, item, generator, "operator") == (2,)
    args = generation.call_args
    assert args.args == ("asset", (CanonicalReferenceView.PRIMARY_THREE_QUARTER,))
    assert args.kwargs["orientation"] == "front-left"
    assert args.kwargs["expected_master"] == ("master", current.references.coverage[0].sha256)
    assert args.kwargs["shot_scope"] == ("shot", current.references.fingerprint)
    with pytest.raises(ValueError, match="current unresolved"):
        service.generate_shot_view(
            current, replace(item, orientation="front-right"), generator, "operator"
        )
    generation.assert_called_once()
    dialog = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(dialog)
    dialog.reviewer.setText("operator")
    row = next(
        i for i, work in enumerate(current.priorities.items) if work.orientation == "front-left"
    )
    dialog.table.selectRow(row)
    assert dialog.shot_view_button.isEnabled()
    submit = MagicMock()
    monkeypatch.setattr(service, "generate_shot_view", submit)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    dialog.shot_view_button.click()
    submit.assert_not_called()


def _reviewed_view(service, shots):
    action = "From a three-quarter front-left view, the camera advances towards the console."
    shot = replace(shots.plan.return_value, required_action=action)
    shots.plan.return_value = shot
    shots.list_plans.return_value = (shot,)
    current = service.assess("story", "episode")
    if current.unresolved_pairs:
        current = classify(service, current)
    return service.save_view(
        current,
        ViewRequest(
            "asset",
            "shot",
            CanonicalReferenceView.PRIMARY_THREE_QUARTER,
            "required_action",
            action,
            "operator",
            "The viewpoint applies directly to the visible console.",
            "front-left",
        ),
    )


def _approve_derived(tmp_path, bindings):
    store = ReferenceLibraryStore(tmp_path)
    master = store.load().entries[0]
    derived = ReferenceLibraryEntry(
        reference_record_id=2,
        asset_id="asset",
        reference_id="view",
        family=CanonicalReferenceFamily.PRODUCTION_VIEW,
        view=CanonicalReferenceView.PRIMARY_THREE_QUARTER,
        origin=CanonicalReferenceOrigin.VSCS_DERIVED,
        lifecycle=CanonicalReferenceLifecycle.APPROVED,
        parent_reference_id="master",
        source_master_version="1",
        orientation="front-left",
        approved_by="operator",
    )
    path = tmp_path / "view.png"
    path.write_bytes(b"derived reference bytes")
    refs = bindings.resolver.references
    records = {
        1: refs.get.return_value,
        2: MagicMock(
            cap_id=9,
            status=CanonicalReferenceStatus.APPROVED,
            reference_type=CanonicalReferenceType.IMAGE,
            locked=True,
            approved_by="operator",
            version="1",
            file_path=path,
        ),
    }
    refs.get.side_effect = records.__getitem__
    store.save(ReferenceLibrarySnapshot(entries=(master, derived)))
    return path


def _view_review(current):
    reference = next(item for item in current.references.coverage if item.reference_id == "view")
    return review(current, Finding.PASS).model_copy(
        update={
            "reference_id": reference.reference_id,
            "reference_version": reference.version,
            "image_sha256": reference.sha256,
            "view": CanonicalReferenceView.PRIMARY_THREE_QUARTER,
            "orientation": "front-left",
        }
    )


def _actions(current):
    return {item.orientation or "master": item.action for item in current.priorities.items}


def test_scoped_review_survives_approved_alternative_and_invalidates_changed_image(tmp_path):
    service, shots, bindings, master_path = fixture(tmp_path)
    initial = _reviewed_view(service, shots)
    saved = service.save_visual(initial, review(initial, Finding.PASS))
    assert _actions(saved) == {"master": WorkAction.REUSE, "front-left": WorkAction.REVIEW}
    derived_path = _approve_derived(tmp_path, bindings)
    refreshed = ProductionPreparationService(bindings).assess("story", "episode")
    assert refreshed.references.fingerprint != saved.references.fingerprint
    assert refreshed.visual_reviews.reviews == saved.visual_reviews.reviews
    assert _actions(refreshed) == {"master": WorkAction.REUSE, "front-left": WorkAction.REVIEW}
    with pytest.raises(ValueError, match="changed"):
        service.save_visual(saved, review(saved, Finding.PASS))
    qualified = service.save_visual(refreshed, _view_review(refreshed))
    assert _actions(qualified) == {"master": WorkAction.REUSE, "front-left": WorkAction.REUSE}
    assert qualified == ProductionPreparationService(bindings).assess("story", "episode")
    derived_path.write_bytes(b"modified derived image")
    stale = service.assess("story", "episode")
    assert _actions(stale) == {"master": WorkAction.REUSE, "front-left": WorkAction.REVIEW}
    assert "image hash changed" in stale.visual_review_notices[0][1]
    assert len(stale.visual_history.entries) == 2
    master_path.write_bytes(b"modified MASTER image")
    stale = service.assess("story", "episode")
    assert _actions(stale) == {"master": WorkAction.REVIEW, "front-left": WorkAction.REVIEW}
    assert not stale.visual_reviews.reviews
    assert all("MASTER authority" in reason for _, reason in stale.visual_review_notices)
    bindings.resolver.references.approve.assert_not_called()


def test_exact_legacy_master_recovery_keeps_current_view_review(tmp_path):
    service, shots, bindings, _ = fixture(tmp_path)
    initial = _reviewed_view(service, shots)
    master_review = review(initial, Finding.PASS)
    old_file = service._visual_path(initial.references)
    service._save(
        old_file,
        CinematicReviewFile(
            reference_report_fingerprint=initial.references.fingerprint,
            reviews=(master_review,),
        ),
    )
    before = old_file.read_bytes()
    _approve_derived(tmp_path, bindings)
    current = service.assess("story", "episode")
    assert current.visual_reviews.reviews == (master_review,)
    assert "exact evidence verified" in current.visual_review_notices[0][1]
    assert not service._history_path(initial.snapshot).exists()
    front_review = _view_review(current)
    current_file = service._visual_path(current.references)
    service._save(
        current_file,
        CinematicReviewFile(
            reference_report_fingerprint=current.references.fingerprint,
            reviews=(front_review,),
        ),
    )
    current_before = current_file.read_bytes()
    recovered = service.assess("story", "episode")
    assert _actions(recovered) == {"master": WorkAction.REUSE, "front-left": WorkAction.REUSE}
    assert {item.reference_id for item in recovered.visual_reviews.reviews} == {"master", "view"}
    saved = service.save_visual(recovered, front_review)
    assert _actions(saved) == _actions(recovered)
    assert len(saved.visual_history.entries) == 2
    assert old_file.read_bytes() == before
    assert current_file.read_bytes() == current_before
    assert saved == ProductionPreparationService(bindings).assess("story", "episode")


def test_legacy_recovery_requires_identical_master_hash_and_planning(tmp_path):
    service, shots, bindings, master_path = fixture(tmp_path)
    initial = _reviewed_view(service, shots)
    service._save(
        service._visual_path(initial.references),
        CinematicReviewFile(
            reference_report_fingerprint=initial.references.fingerprint,
            reviews=(review(initial, Finding.PASS),),
        ),
    )
    _approve_derived(tmp_path, bindings)
    master_path.write_bytes(b"changed master")
    refreshed = service.assess("story", "episode")
    assert not refreshed.visual_reviews.reviews
    assert _actions(refreshed) == {"master": WorkAction.REVIEW, "front-left": WorkAction.REVIEW}


def test_viewpoint_planning_change_does_not_invalidate_master_review(tmp_path):
    service, shots, bindings, _ = fixture(tmp_path)
    current = _reviewed_view(service, shots)
    _approve_derived(tmp_path, bindings)
    current = service.assess("story", "episode")
    current = service.save_visual(current, review(current, Finding.PASS))
    current = service.save_visual(current, _view_review(current))
    request = current.planning.view_requests[0]
    changed = service.save_view(current, replace(request, reason="Revised viewpoint rationale."))
    assert _actions(changed) == {"master": WorkAction.REUSE, "front-left": WorkAction.REVIEW}
    assert "viewpoint evidence changed" in changed.visual_review_notices[0][1]
    assert len(changed.visual_history.entries) == 2


@pytest.mark.parametrize(
    ("name", "action", "continuity", "role"),
    [
        (
            "Xorix",
            "The ISG Mauritania continues toward distant Xorix through the Kallambar System.",
            "",
            "B",
        ),
        (
            "Mauritania",
            "The ISG Mauritania continues toward distant Xorix through the Kallambar System.",
            "",
            "B",
        ),
        (
            "Xorix",
            "The Mauritania continues along its established approach.",
            "Carry forward the carrier design, Xorix's appearance, relative orientation, approach direction, scale and lighting from Arrival.",
            "C",
        ),
        (
            "Mauritania",
            "The Mauritania continues along its established approach as distant Zagkron warship formations become visible ahead.",
            "",
            "B",
        ),
        (
            "Zagkron Battleship",
            "The Mauritania continues along its established approach as distant Zagkron warship formations become visible ahead.",
            "",
            "B",
        ),
        (
            "Xorix",
            "Show Xorix and the layered Zagkron warship formations oriented inward toward the system.",
            "",
            "B",
        ),
        (
            "Zagkron Battleship",
            "Show Xorix and the layered Zagkron warship formations oriented inward toward the system.",
            "",
            "B",
        ),
        ("Zagkron Battleship", "Show the Zagkron Ambassador.", "", None),
        ("console", "Do not show the console.", "", None),
        ("console", "Show the console or the display.", "", None),
        ("console", "The console is mentioned.", "", None),
        ("console", "Show the console. The console is in the background.", "", None),
        ("console", "Show the console.", "", None),
        ("console", "Hero shot of the console.", "", "A"),
        ("console", "The console is only in the background.", "", "D"),
    ],
)
def test_offline_role_evidence(tmp_path, name, action, continuity, role):
    from vscs.application.caps.offline_classification import suggest_role

    service, shots, bindings, _ = fixture(tmp_path)
    shots.list_plans.return_value = (
        replace(shots.plan.return_value, required_action=action, continuity_in=continuity),
    )
    bindings.browser.assets.list.return_value = (
        Asset.model_construct(asset_id="asset", name=name),
    )
    if name in {"Mauritania", "Zagkron Battleship"}:
        bindings.list_bindings.return_value = (
            replace(bindings.list_bindings.return_value[0], expected_category=AssetCategory.SHIP),
        )
        bindings.story_vessel_mentions.return_value = (
            {"asset": "zagkron warship formations"} if name.startswith("Zagkron") else {}
        )
    snapshot = service.adapter.capture("story", "episode")
    suggestion = suggest_role(snapshot, "asset", "shot")
    if role is None:
        assert suggestion is None
    else:
        assert suggestion and suggestion.role.value == role
        assert name in suggestion.reason
        assert (continuity or action).rstrip(".") in suggestion.source
        assert suggest_role(replace(snapshot, reviewable_pairs=()), "asset", "shot") is None
        assert suggest_role(snapshot, "asset", "another") is None
        if name == "Zagkron Battleship":
            bindings.story_vessel_mentions.return_value = {}
            assert (
                suggest_role(service.adapter.capture("story", "episode"), "asset", "shot") is None
            )


def test_offline_role_confirmation_and_edits(qtbot, tmp_path, monkeypatch):
    from vscs.presentation.widgets.production_preparation import ClassificationDialog

    service, shots, _bindings, _ = fixture(tmp_path)
    shots.list_plans.return_value = (
        replace(shots.plan.return_value, required_action="The console moves through space."),
    )
    window = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(window)
    window.reviewer.setText("Operator")
    assert "Offline suggestion B" in window.detail.toPlainText()
    assert not window.current.planning.decisions

    def cancel(d):
        assert d.role.currentData() == "B"
        assert "required_action" in d.reason.toPlainText()
        assert d.save_button.isEnabled()
        d.reason.setPlainText("My reviewed explanation")
        d.role.setCurrentIndex(d.role.findData("C"))
        assert not d.reason.toPlainText() and not d.save_button.isEnabled()
        d.reason.setPlainText("Supporting context")
        d.role.setCurrentIndex(d.role.findData("B"))
        assert d.reason.toPlainText() == "My reviewed explanation"
        return d.DialogCode.Rejected

    monkeypatch.setattr(ClassificationDialog, "exec", cancel)
    window.classify_button.click()
    assert not service.assess("story", "episode").planning.decisions

    def confirm(d):
        d.save_button.click()
        return d.result()

    monkeypatch.setattr(ClassificationDialog, "exec", confirm)
    window.classify_button.click()
    saved = service.assess("story", "episode").planning.decisions
    assert len(saved) == 1 and saved[0].reviewer == "Operator"
    assert (
        saved[0].usage is AssetUsage.PRIMARY
        and "The console moves through space" in saved[0].reason
    )
    window.refresh()
    assert window.current.planning.decisions == saved


def test_unresolved_role_has_no_default_and_context_is_excluded(tmp_path, qtbot):
    from vscs.application.caps.offline_classification import suggest_role
    from vscs.application.story.asset_resolver import ShotAssetVisualScope
    from vscs.presentation.widgets.production_preparation import ClassificationDialog

    service, _shots, bindings, _ = fixture(tmp_path)
    window = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(window)
    dialog = ClassificationDialog(window.current, window._selected(), "Operator", None, window)
    assert dialog.role.currentData() == "" and not dialog.save_button.isEnabled()
    dialog.role.setCurrentIndex(dialog.role.findData("C"))
    dialog.reason.setPlainText("   ")
    assert not dialog.save_button.isEnabled()
    dialog.reason.setPlainText("Visible secondary subject")
    assert dialog.review().usage is AssetUsage.SECONDARY
    bindings.list_bindings.return_value = (
        replace(
            bindings.list_bindings.return_value[0],
            visual_scope=ShotAssetVisualScope.SETTING_CONTEXT,
        ),
    )
    bindings.is_scope_exempt.return_value = True
    snapshot = service.adapter.capture("story", "episode")
    assert not snapshot.role_subjects and suggest_role(snapshot, "asset", "shot") is None
    with pytest.raises(ValueError, match="changed"):
        service.save_classification(window.current, dialog.review())


def test_saved_role_wins_and_edited_reason_survives_reopening(tmp_path, qtbot):
    from vscs.presentation.widgets.production_preparation import ClassificationDialog

    service, shots, _, _ = fixture(tmp_path)
    shots.list_plans.return_value = (
        replace(shots.plan.return_value, required_action="The console moves through space."),
    )
    window = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(window)
    dialog = ClassificationDialog(window.current, window._selected(), "Operator", None, window)
    dialog.role.setCurrentIndex(dialog.role.findData("C"))
    dialog.reason.setPlainText("Operator confirms a secondary role.")
    service.save_classification(window.current, dialog.review())
    window.refresh()
    reopened = ClassificationDialog(window.current, window._selected(), "Operator", None, window)
    assert reopened.role.currentData() == "C"
    assert reopened.reason.toPlainText() == "Operator confirms a secondary role."
    shots.list_plans.return_value = (
        replace(shots.plan.return_value, required_action="The console is mentioned."),
    )
    window.refresh()
    revised = ClassificationDialog(window.current, window._selected(), "Operator", None, window)
    assert not revised.role.currentData() and not revised.reason.toPlainText()


@pytest.mark.parametrize(
    ("name", "action"),
    [
        (name, action)
        for action, names in (
            (
                "The ISG Mauritania continues toward distant Xorix through the Kallambar System.",
                ("Xorix", "Mauritania"),
            ),
            (
                "The Mauritania continues along its established approach as distant Zagkron warship formations become visible ahead, holding a deliberate defensive posture.",
                ("Mauritania", "Zagkron Battleship"),
            ),
            (
                "Show Xorix and the layered Zagkron warship formations oriented inward toward the system.",
                ("Xorix", "Zagkron Battleship"),
            ),
        )
        for name in names
    ],
)
def test_episode_viewpoint_proposals_are_advisory(tmp_path, name, action):
    from vscs.application.caps.offline_viewpoint import suggest_viewpoint

    service, shots, bindings, _ = fixture(tmp_path)
    shot = replace(
        shots.plan.return_value,
        required_action=action,
        shot_constraints=("No close-up characters, generated text or title cards.",),
    )
    shots.plan.return_value = shot
    shots.list_plans.return_value = (shot,)
    bindings.browser.assets.list.return_value = (
        Asset.model_construct(asset_id="asset", name=name),
    )
    if name != "Xorix":
        bindings.list_bindings.return_value = (
            replace(bindings.list_bindings.return_value[0], expected_category=AssetCategory.SHIP),
        )
        bindings.story_vessel_mentions.return_value = (
            {"asset": "zagkron warship formations"} if name.startswith("Zagkron") else {}
        )
    current = service.assess("story", "episode")
    if current.unresolved_pairs:
        current = classify(service, current)
    assert any(r.view is None for r in current.references.requirements)
    snap = current.snapshot
    answer = suggest_viewpoint(snap, "asset", "shot")
    assert answer and answer.view is None and answer.orientation == ""
    assert answer.excerpt == action and answer.field == "required_action"
    assert name in answer.reason
    assert not current.planning.view_requests
    assert suggest_viewpoint(replace(snap, reviewable_pairs=()), "asset", "shot") is None
    assert suggest_viewpoint(replace(snap, role_subjects=()), "asset", "shot") is None
    assert service.assess("story", "episode") == current


@pytest.mark.parametrize(
    ("action", "expected", "orientation"),
    [
        (
            "From a three-quarter front-left view, the camera advances towards the console.",
            "primary_three_quarter",
            "front-left",
        ),
        ("Show a rear view of the console.", "rear", ""),
        ("Show the console from above.", "top", ""),
        ("Show the console from the rear.", "rear", ""),
        ("Close-up of the console.", "detail", ""),
        (
            "Show the console in a three-quarter rear-right view.",
            "primary_three_quarter",
            "rear-right",
        ),
        ("Show the console in a left profile.", "profile_left", ""),
        ("The console is in orbit.", None, ""),
        ("The camera shows a rear view. The console is visible.", "manual", ""),
        ("Rear view of the console. Front view of the console.", "manual", ""),
        ("No close-up of the console.", "manual", ""),
        ("Side view of the console.", "manual", ""),
        ("Show a front view of the console or an overhead view.", "manual", ""),
        ("Rear view of the carrier beside the console.", "manual", ""),
        ("The camera orbits around the console.", "manual", ""),
        ("Show front and rear views of the console.", "manual", ""),
    ],
)
def test_viewpoint_attribution(tmp_path, action, expected, orientation):
    from vscs.application.caps.offline_viewpoint import suggest_viewpoint, viewpoint_hint

    service, shots, _, _ = fixture(tmp_path)
    shots.list_plans.return_value = (replace(shots.plan.return_value, required_action=action),)
    snap = service.adapter.capture("story", "episode")
    assert viewpoint_hint(action)
    proposal = suggest_viewpoint(snap, "asset", "shot")
    if expected == "manual":
        assert proposal is None
    else:
        assert proposal and proposal.excerpt == action
        assert proposal.view == (CanonicalReferenceView(expected) if expected else None)
        assert proposal.orientation == orientation


def test_viewpoint_dialog_persists_only_after_confirmation(qtbot, tmp_path, monkeypatch):
    from vscs.presentation.widgets.production_preparation import ViewpointDialog

    service, shots, _, _ = fixture(tmp_path)
    action = "Show the console in orbit."
    shot = replace(
        shots.plan.return_value,
        required_action=action,
        shot_constraints=("No close-up characters.",),
    )
    shots.plan.return_value = shot
    shots.list_plans.return_value = (shot,)
    current = service.assess("story", "episode")
    if current.unresolved_pairs:
        current = classify(service, current)
    window = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(window)
    window.reviewer.setText("Operator")
    window.table.selectRow(
        next(i for i, x in enumerate(current.priorities.items) if x.view is None)
    )
    assert window.view_button.isEnabled()

    def cancel(d):
        assert d.request().view is None
        assert d.request().excerpt == action and d.save_button.isEnabled()
        assert "master" in d.references.text()
        d.reason.setPlainText("Edited evidence")
        d.choice.setCurrentIndex(d.choice.findData("rear"))
        assert d.orientation.isEnabled() and not d.save_button.isEnabled()
        d.reason.setPlainText("Other role")
        d.orientation.setText("rear-left")
        assert not d.save_button.isEnabled()
        d.choice.setCurrentIndex(1)
        assert d.request().orientation == "" and d.request().reason == "Edited evidence"
        d.evidence.setCurrentIndex(2)
        assert not d.save_button.isEnabled()
        return d.DialogCode.Rejected

    monkeypatch.setattr(ViewpointDialog, "exec", cancel)
    window.view_button.click()
    assert not service.assess("story", "episode").planning.view_requests

    def confirm(d):
        d.save_button.click()
        return d.result()

    monkeypatch.setattr(ViewpointDialog, "exec", confirm)
    window.view_button.click()
    restored = service.assess("story", "episode")
    assert len(restored.planning.view_requests) == 1
    assert restored.planning.view_requests[0].reviewer == "Operator"
    assert [r.view for r in restored.references.requirements] == [CanonicalReferenceView.MASTER]
    assert restored.planning.decisions == current.planning.decisions
    assert not restored.visual_reviews.reviews


def test_approved_coverage_scoped_to_asset_and_angle(qtbot, tmp_path):
    from vscs.application.caps.shot_reference_requirements import ApprovedCoverage
    from vscs.presentation.widgets.production_preparation import ViewpointDialog

    service, shots, _, _ = fixture(tmp_path)
    action = "Show a three-quarter front-left view of the console."
    shot = replace(shots.plan.return_value, required_action=action)
    shots.list_plans.return_value = (shot,)
    shots.plan.return_value = shot
    current = service.assess("story", "episode")
    if current.unresolved_pairs:
        current = classify(service, current)
    window = ProductionPreparationDialog(service, "story", "episode")
    qtbot.addWidget(window)
    item = next(x for x in current.priorities.items if x.view is None)
    angle = CanonicalReferenceView.PRIMARY_THREE_QUARTER
    extra = (
        ApprovedCoverage("asset", "candidate", angle, "h", "1"),
        ApprovedCoverage("other", "foreign", angle, "j", "1"),
        ApprovedCoverage("asset", "unrelated", CanonicalReferenceView.REAR, "k", "1"),
    )
    synthetic = replace(
        current,
        references=replace(current.references, coverage=current.references.coverage + extra),
    )
    d = ViewpointDialog(synthetic, item, "Operator", window)
    assert d.request().view is angle and d.request().orientation == "front-left"
    assert "candidate" in d.references.text() and "exact orientation" in d.references.text()
    assert "foreign" not in d.references.text() and "unrelated" not in d.references.text()
    with pytest.raises(ValueError, match="changed"):
        service.save_view(synthetic, d.request())


def test_shot_wide_view_does_not_leak_between_assets(tmp_path):
    from vscs.application.caps.offline_viewpoint import suggest_viewpoint

    service, _, _, _ = fixture(tmp_path)
    snap = service.adapter.capture("story", "episode")
    subjects = (*snap.role_subjects, ("second", "shot", "carrier", ""))
    snap = replace(
        snap, role_subjects=subjects, reviewable_pairs=(*snap.reviewable_pairs, ("second", "shot"))
    )

    def with_text(text):
        return replace(snap, shot_context=(("shot", (("required_action", text),)),))

    shared = with_text("Rear view of the console and the carrier.")
    assert suggest_viewpoint(shared, "asset", "shot") is None
    assert suggest_viewpoint(shared, "second", "shot") is None
    separate = with_text("Rear view of the carrier. Show the console.")
    carrier = suggest_viewpoint(separate, "second", "shot")
    console = suggest_viewpoint(separate, "asset", "shot")
    assert carrier and carrier.view is CanonicalReferenceView.REAR
    assert console and console.view is None


def two_master_shots(tmp_path):
    service, shots, bindings, path = fixture(tmp_path)
    first = shots.plan.return_value
    second = replace(first, shot_id="other", sequence_number=2)
    shots.list_plans.return_value = (first, second)
    shots.plan.side_effect = {"shot": first, "other": second}.__getitem__
    binding = bindings.list_bindings.return_value[0]
    bindings.list_bindings.return_value = (
        binding,
        replace(binding, shot_id="other", binding_id="binding2"),
    )
    current = classify(service, service.assess("story", "episode"))
    current = service.save_classification(
        current,
        CriticalityReview(
            "asset",
            "other",
            "second reviewer",
            "Supporting console in background",
            AssetUsage.SECONDARY,
            True,
        ),
    )
    return service, current, path


def test_offline_master_reuse_is_editable_and_requires_fresh_inspection(qtbot, tmp_path):
    service, current, path = two_master_shots(tmp_path)
    current = service.save_visual(current, review(current, Finding.PASS))
    item = next(i for i in current.priorities.items if i.shot_id == "other")
    dialog = CinematicObservationDialog(
        service, current, item, current.references.coverage[0], "second reviewer"
    )
    qtbot.addWidget(dialog)
    assert "from shot (operator" in dialog.draft.context
    assert "Supporting console" in dialog.draft.context
    for criterion, (choice, note) in dialog.findings.items():
        if criterion in (Criterion.IDENTITY, Criterion.GEOMETRY):
            assert choice.currentIndex() == 1
            assert note.text() == "Controlled regression observation."
        else:
            assert choice.currentIndex() == 0
    assert "640 x 640" in dialog.findings[Criterion.TECHNICAL][1].text()
    with pytest.raises(ValueError, match="Confirm"):
        dialog.review()
    choice, note = dialog.findings[Criterion.DETAIL]
    choice.setCurrentIndex(1)
    assert "other" in note.text()
    note.setText("Detail visible on the console panel.")
    dialog.confirm.setChecked(True)
    choice.setCurrentIndex(3)
    assert not note.text() and not dialog.confirm.isChecked()
    choice.setCurrentIndex(1)
    assert note.text() == "Detail visible on the console panel."
    dialog.confirm.setChecked(True)
    note.setText("Detail visible on the console side panel.")
    assert not dialog.confirm.isChecked()
    dialog.confirm.setChecked(True)
    draft = dialog.review()
    assert draft.reviewer == "second reviewer" and draft.shot_id == "other"
    dialog.reject()
    assert service.assess("story", "episode") == current
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        service.save_visual(current, draft)
    assert not service.assess("story", "episode").visual_reviews.reviews


def test_offline_no_angle_draft_and_viewpoint_revision(qtbot, tmp_path):
    service, shots, _, _ = fixture(tmp_path)
    action = "From a three-quarter front-left view, the camera advances."
    shot = replace(shots.plan.return_value, required_action=action)
    shots.plan.return_value = shot
    shots.list_plans.return_value = (shot,)
    current = classify(service, service.assess("story", "episode"))
    request = ViewRequest(
        "asset",
        "shot",
        None,
        "required_action",
        action,
        "operator",
        "The viewpoint applies to another asset.",
    )
    current = service.save_view(current, request)
    dialog = CinematicObservationDialog(
        service, current, current.priorities.items[0], current.references.coverage[0], "operator"
    )
    qtbot.addWidget(dialog)
    choice, note = dialog.findings[Criterion.VIEWPOINT]
    assert choice.currentIndex() == 6 and request.reason in note.text()
    assert "Mean luminance" in dialog.findings[Criterion.TECHNICAL][1].text()
    for criterion, (choice, note) in dialog.findings.items():
        if criterion != Criterion.VIEWPOINT:
            choice.setCurrentIndex(1)
            assert len(note.text()) >= 12
    dialog.confirm.setChecked(True)
    saved = service.save_visual(current, dialog.review())
    assert saved.priorities.items[0].action is WorkAction.REUSE
    changed = service.save_view(
        saved, replace(request, reason="The console needs no specific viewing angle.")
    )
    assert not changed.visual_reviews.reviews
    assert changed.visual_review_notices


@pytest.mark.parametrize(
    "change", ["partial", "defect", "version", "hash", "reference", "shot_specific", "class"]
)
def test_reuse_rejects_inapplicable_source(tmp_path, change):
    from vscs.application.caps.visual_evidence_reuse import inspection_draft

    service, current, _ = two_master_shots(tmp_path)
    source = review(current, Finding.MATERIAL if change == "defect" else Finding.PASS)
    if change == "partial":
        source = source.model_copy(update={"observations": source.observations[:2]})
    if change == "shot_specific":
        source = source.model_copy(
            update={
                "observations": tuple(
                    o.model_copy(update={"shot_requirement": "Only for the opening shot."})
                    for o in source.observations
                )
            }
        )
    saved = service.save_visual(current, source)
    if change == "class":
        saved = service.save_classification(
            saved,
            replace(saved.planning.decisions[0], reason="Revised visibility of this console."),
        )
    ref = saved.references.coverage[0]
    if change in {"version", "hash", "reference"}:
        attr = {"version": "version", "hash": "sha256", "reference": "reference_id"}[change]
        ref = replace(ref, **{attr: "different"})
        saved = replace(saved, references=replace(saved.references, coverage=(ref,)))
    target = next(i for i in saved.priorities.items if i.shot_id == "other")
    assert not inspection_draft(saved, target, ref, "640 x 640").observations
