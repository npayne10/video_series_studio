"""AP3-AUTO-10. Exercise accepted data, legacy repair and live planner gates."""

import json
from dataclasses import replace
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox
from tests.unit.test_environment_proposal_automation import _seed_current_prerequisites
from tests.unit.test_governed_environment_planning_service import _service
from tests.unit.test_phase_19_6_2_accepted_proposal_planner_integration import _proposal

from vscs.application.automation import (
    AutomationProposalService,
    AutomationProposalStatus,
    AutomationProposalType,
    EnvironmentProposalAutomationService,
    TemplateEnvironmentProposalProvider,
)
from vscs.application.automation.orchestration import ProposalAcceptanceService
from vscs.application.automation.plan_reconciliation import apply_review, editable, history, preview
from vscs.application.automation.service import AutomationProposalError
from vscs.application.story.environment_planning import (
    PHYSICAL_LIMITS,
    AtmosphereState,
    EnvironmentContext,
    GovernedEnvironmentPlanningError,
    WeatherState,
)
from vscs.presentation.widgets.governed_environment_planner import (
    EnvironmentPlanEditorDialog,
    GovernedEnvironmentPlannerDialog,
)
from vscs.presentation.widgets.plan_reconciliation import ProposalComparison

SHOT = "EP-001-SCN-001-SHT-001"
DATA = {
    "environment_context": "orbital_space",
    "time_context": "not_applicable",
    "atmosphere_state": "unknown",
    "weather_state": "none",
    "surface_state": "Xorix is a distant blue-green world.",
    "environmental_motion": "The Mauritania approaches Xorix steadily after emergence.",
    "continuity_notes": "Maintain stable starlight.",
    "environment_constraints": ["No atmospheric effects."],
    **dict.fromkeys(PHYSICAL_LIMITS),
}


def setup_env(path, **overrides):
    service = _service(path)[0]
    store = AutomationProposalService(service.projects)
    proposal = store.save(_proposal(AutomationProposalType.ENVIRONMENT, {**DATA, **overrides}))
    report = path / "automation" / "automation_compilation.json"
    report.write_text(
        json.dumps(
            {
                "report": {
                    "story_id": "STORY-001",
                    "source_revision": "rev-current",
                    "authority_map": {proposal.target_id: SHOT},
                }
            }
        )
    )
    return service, store, proposal, report


def legacy(service):
    plan = replace(
        service.suggested_plan(SHOT),
        atmosphere_state=AtmosphereState.UNKNOWN,
        continuity_notes="Operator change",
    )
    path = service.planning_file
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        json.dumps({"schema_version": "1.0", "environment_plans": [service._to_dict(plan)]})
    )
    return plan


@pytest.mark.parametrize(
    ("context", "expected"),
    [
        ("orbital_space", "vacuum"),
        ("deep_space", "vacuum"),
        ("underwater", "submerged"),
        ("interior", "unknown"),
        ("exterior_surface", "unknown"),
    ],
)
def test_transfer(tmp_path, context, expected):
    svc, store, p, _ = setup_env(tmp_path, environment_context=context)
    plan = svc.create_suggested(SHOT)
    assert plan.atmosphere_state.value == expected
    assert all(getattr(plan, key) is None for key in PHYSICAL_LIMITS)
    assert plan.weather_state is WeatherState.NONE and plan.status.value == "draft"
    event = history(svc.planning_file)[SHOT][0]
    assert event["previous"] == {} and len(event["fields"]) == 13
    assert event["applied"]["atmosphere_state"] == expected
    assert store.proposal(p.proposal_id) == p
    ready = svc.mark_ready(SHOT)
    assert svc.is_production_ready(ready)
    with pytest.raises(ValueError, match="protected"):
        apply_review(svc, preview(svc, SHOT))


def test_reconcile_existing_without_deletion(tmp_path, qtbot):
    svc, store, p, _ = setup_env(tmp_path)
    old = legacy(svc)
    before = svc.planning_file.read_bytes()
    parent = GovernedEnvironmentPlannerDialog(svc, svc.shots.shot)
    qtbot.addWidget(parent)
    assert parent.proposal_bar.compare.isEnabled() and not parent.ready_button.isEnabled()
    assert "vacuum" in parent.status_label.text()
    review = preview(svc, SHOT)
    assert review.changes == ["atmosphere_state", "continuity_notes"]
    dialog = ProposalComparison(svc, review, parent)
    dialog.show()
    dialog.rows["atmosphere_state"].setCheckState(Qt.CheckState.Checked)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
        dialog.partial.click()
    assert before == svc.planning_file.read_bytes()
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        dialog.partial.click()
    assert svc.plan(SHOT) == replace(old, atmosphere_state=AtmosphereState.VACUUM)
    assert store.proposal(p.proposal_id) == p
    event = history(svc.planning_file)[SHOT][-1]
    assert event["previous"] == {"atmosphere_state": "unknown"}
    assert event["proposal_resolution"]["atmosphere_state"]["resolved"] == "vacuum"
    parent.refresh()
    assert parent.ready_button.isEnabled()
    parent.ready_button.click()
    assert svc.is_production_ready(svc.plan(SHOT))
    assert not parent.edit_button.isEnabled()


@pytest.mark.parametrize(
    "values",
    [
        {"weather_state": "storm"},
        {"atmosphere_state": "breathable"},
        {"pressure_kpa": 0.001},
        {"temperature_c": -274},
        {"visibility_m": -1},
        {"gravity_m_s2": True},
        {"environment_context": "underwater", "atmosphere_state": "vacuum"},
    ],
)
def test_conflict_blocks_individual_and_bulk(tmp_path, values):
    svc, store, p, _ = setup_env(tmp_path, **values)
    with pytest.raises(GovernedEnvironmentPlanningError):
        svc.create_suggested(SHOT)
    assert svc.plan(SHOT) is None
    store.save(replace(p, status=AutomationProposalStatus.PROPOSED, reviewed_by="", accepted_by=""))
    batch = ProposalAcceptanceService(store)
    assert batch.eligibility_message(p)
    result = batch.accept_eligible_current(
        story_id="STORY-001", source_revision="rev-current", reviewed_by="Operator"
    )
    assert result.blocked == 1 and result.accepted_now == 0
    assert store.proposal(p.proposal_id).status is AutomationProposalStatus.PROPOSED
    store.mark_reviewed(p.proposal_id, reviewed_by="Operator")
    with pytest.raises(AutomationProposalError):
        store.accept(p.proposal_id, accepted_by="Operator")


def test_partial_never_rewrites_unselected_or_stale(tmp_path):
    svc, store, p, report = setup_env(tmp_path)
    old = legacy(svc)
    review = preview(svc, SHOT)
    with pytest.raises(GovernedEnvironmentPlanningError):
        apply_review(svc, review, {"continuity_notes"})
    assert svc.plan(SHOT) == old
    store.save(replace(p, payload={**DATA, "surface_state": "Changed"}))
    with pytest.raises(ValueError, match="changed"):
        apply_review(svc, review)
    report.unlink()
    with pytest.raises(ValueError, match="mapping"):
        preview(svc, SHOT)
    assert svc.plan(SHOT) == old


def test_manual_and_editor(tmp_path, qtbot):
    svc, _, _, _ = setup_env(tmp_path)
    old = legacy(svc)
    editor = EnvironmentPlanEditorDialog(svc, svc.shots.shot, old)
    qtbot.addWidget(editor)
    assert editor.values().atmosphere_state is AtmosphereState.VACUUM
    assert editor.values().pressure_kpa is None
    values = {k: getattr(old, k) for k in editable(old)}
    plan = svc.update(SHOT, **values)
    assert plan.atmosphere_state is AtmosphereState.VACUUM
    assert svc.mark_ready(SHOT).status.value == "ready"


def test_generation(tmp_path):
    svc = _service(tmp_path)[0]
    store = AutomationProposalService(svc.projects)
    _seed_current_prerequisites(store)
    provider = TemplateEnvironmentProposalProvider()
    original = provider.propose_environment(
        story_id="STORY-001", source_text="orbit", shot_payload={}, performance_payload={}
    )
    generator = EnvironmentProposalAutomationService(provider, store)
    draft = replace(
        original,
        environment_context=EnvironmentContext.ORBITAL_SPACE,
        weather_state=WeatherState.CLEAR,
    )
    inputs = {"story_id": "STORY-001", "source_revision": "rev-1", "source_text": "orbit"}
    with patch.object(provider, "propose_environment", return_value=draft):
        p = generator.generate(**inputs)[0]
    assert p.payload["atmosphere_state"] == "vacuum" and p.payload["weather_state"] == "none"
    assert p.payload["pressure_kpa"] is None
    with (
        patch.object(provider, "propose_environment", return_value=replace(draft, pressure_kpa=1)),
        pytest.raises(ValueError, match="pressure"),
    ):
        generator.generate(**inputs)
    assert store.proposal(p.proposal_id) == p


def test_explicit_zero_and_full_reconciliation(tmp_path):
    svc, _, _, _ = setup_env(tmp_path, pressure_kpa=0.0)
    legacy(svc)
    result = apply_review(svc, preview(svc, SHOT))
    assert result.pressure_kpa == 0.0 and result.continuity_notes == DATA["continuity_notes"]
    assert svc.plan(SHOT) == result
