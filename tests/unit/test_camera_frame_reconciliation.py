"""Legacy camera reference reconciliation uses reviewed evidence, never the height alone."""

import json
from dataclasses import replace
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QDialog, QPlainTextEdit
from tests.unit.test_governed_camera_planning_service import _service, _shot
from tests.unit.test_phase_19_6_2_accepted_proposal_planner_integration import _proposal

from vscs.application.automation.camera_reference import FrameChoiceRequiredError, resolve_camera
from vscs.application.automation.contracts import (
    AutomationProposalStatus as Status,
)
from vscs.application.automation.contracts import (
    AutomationProposalType as Kind,
)
from vscs.application.automation.orchestration import ProposalAcceptanceService
from vscs.application.automation.plan_reconciliation import apply_review, history, preview
from vscs.application.automation.service import AutomationProposalError, AutomationProposalService
from vscs.domain.camera_height import CameraHeightFrame as Frame
from vscs.presentation.dialogs.automation_proposal_review_dialog import (
    AutomationProposalReviewDialog,
)
from vscs.presentation.widgets.governed_camera_planner import GovernedCameraPlannerDialog
from vscs.presentation.widgets.plan_reconciliation import ProposalComparison

TARGET = "EP-001-SCN-002-SHT-001"
SOURCE = "EP-001-SC-002-SHT-001"
ENV = "AUT-ENVIRONMENT-97E966C1526A"
CAM = "AUT-CAMERA-EC004FC7A559"
NOTES = "Match Arrival's approach direction, relative orientation and scale. The camera height is a local reference value, not an altitude above Xorix."
TRACK = "Track steadily with the carrier for one continuous 15-second shot. Allow the formations to become visible between seconds 4 and 10, then hold the guarded approach through the end."


def setup_camera(path, **values):
    shot = replace(
        _shot(),
        shot_id=TARGET,
        title="Encounter",
        scene_id="EP-001-SCN-002",
        required_action="The Mauritania continues along its established approach as distant Zagkron warship formations become visible ahead, holding a deliberate defensive posture.",
        production_objective="Present the continuing approach and reveal the distant defensive formations in one continuous, closer exterior view.",
    )
    svc, _, assets = _service(path, shot)
    assets.ready = True
    store = AutomationProposalService(svc.projects)
    env = store.save(
        replace(
            _proposal(
                Kind.ENVIRONMENT,
                {
                    "shot_id": SOURCE,
                    "environment_context": "orbital_space",
                    "time_context": "not_applicable",
                    "atmosphere_state": "unknown",
                    "weather_state": "none",
                    "surface_state": "Distant Xorix",
                    "environmental_motion": "Track the approach.",
                },
                proposal_id=ENV,
            ),
            target_id=SOURCE,
        )
    )
    data = {
        "angle": "eye_level",
        "movement": "track",
        "lens_family": "wide",
        "focal_length_mm": 35,
        "camera_height_m": 0.0,
        "composition": "A closer exterior view holds the Mauritania and blue-green Xorix in their established relationship, leaving readable space ahead for the distant defensive formations.",
        "continuity_notes": NOTES,
        "movement_notes": TRACK,
        "screen_direction": "preserve_previous",
        "shot_size": "wide",
        "shot_id": SOURCE,
        "focus_strategy": "Maintain sufficient depth of field for the carrier, planet and distant formations to remain visually readable.",
        **values,
    }
    camera = store.save(
        replace(
            _proposal(Kind.CAMERA, data, proposal_id=CAM),
            target_id=SOURCE,
            metadata={"parent_environment_proposal_id": ENV},
        )
    )
    (path / "automation" / "automation_compilation.json").write_text(
        json.dumps(
            {
                "report": {
                    "story_id": "STORY-001",
                    "source_revision": "rev-current",
                    "authority_map": {SOURCE: TARGET},
                }
            }
        )
    )
    return svc, store, camera, env


def test_encounter(tmp_path, qtbot):
    svc, store, p, env = setup_camera(tmp_path)
    review = preview(svc, TARGET)
    assert review.camera_reference.environment_id == ENV
    assert review.candidate.camera_height_frame is Frame.SHIP_RELATIVE
    ui = GovernedCameraPlannerDialog(svc, svc.shots.shot)
    qtbot.addWidget(ui)
    assert ui.proposal_bar.compare.isEnabled()
    dialog = ProposalComparison(svc, review, ui)
    dialog.full.click()
    result = svc.plan(TARGET)
    assert result.status.value == "draft" and result.camera_height_m == 0
    assert result.focal_length_mm == 35 and result.screen_direction.value == "preserve_previous"
    assert result.movement_notes == TRACK and result.continuity_notes == NOTES
    assert svc.is_production_ready(svc.mark_ready(TARGET))
    assert store.proposal(CAM) == p and store.proposal(ENV) == env
    receipt = history(svc.planning_file)[TARGET][0]["proposal_resolution"]["camera_height_frame"]
    assert receipt["resolved"] == "ship_relative" and receipt["environment_id"] == ENV
    assert not receipt["operator_choice"]
    with pytest.raises(ValueError, match="protected"):
        apply_review(svc, preview(svc, TARGET))


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        (
            "Camera height uses a ship-centered framing datum, not a planetary altitude.",
            Frame.SHIP_RELATIVE,
        ),
        ("The height is relative to the centre of the carrier.", Frame.SHIP_RELATIVE),
        ("Use a formation-relative height datum.", Frame.ENVIRONMENT_RELATIVE),
        ("Camera height uses an environment-relative datum.", Frame.ENVIRONMENT_RELATIVE),
    ],
)
def test_declarations(tmp_path, description, expected):
    svc, _, _, _ = setup_camera(
        tmp_path, continuity_notes=description, movement_notes="Maintain the framing."
    )
    assert preview(svc, TARGET).candidate.camera_height_frame is expected


@pytest.mark.parametrize("height", [0, 0.049, -1, 101, True, None])
def test_explicit_ground_blocks_acceptance_and_remains_visible(tmp_path, qtbot, height):
    svc, store, p, _ = setup_camera(tmp_path, camera_height_frame="ground", camera_height_m=height)
    ui = GovernedCameraPlannerDialog(svc, svc.shots.shot)
    qtbot.addWidget(ui)
    bar = ui.proposal_bar
    assert not bar.compare.isEnabled() and not ui.suggest_button.isEnabled()
    assert bar.source.isEnabled() and bar.clarify.isHidden()
    with patch.object(QDialog, "exec", return_value=0):
        bar.source.click()
    assert CAM in bar.findChild(QPlainTextEdit).toPlainText()
    store.save(replace(p, status=Status.REVIEWED, accepted_by=""))
    with pytest.raises(AutomationProposalError):
        store.accept(CAM, accepted_by="Tester")
    result = ProposalAcceptanceService(store).accept_eligible_current(
        story_id="STORY-001", source_revision="rev-current", reviewed_by="Tester"
    )
    assert result.blocked == 1 and result.accepted_now == 0 and svc.plan(TARGET) is None


@pytest.mark.parametrize(
    "case",
    [
        "wrong_target",
        "stale",
        "unreviewed",
        "unaccepted",
        "missing",
        "terrestrial",
        "interior",
        "wrong_story",
        "weather",
    ],
)
def test_incompatible_evidence(tmp_path, case):
    svc, store, p, env = setup_camera(tmp_path)
    before = preview(svc, TARGET)
    if case == "missing":
        store.save(replace(p, metadata={"parent_environment_proposal_id": "MISSING"}))
    elif case == "wrong_target":
        store.save(replace(env, target_id="OTHER"))
    elif case == "stale":
        store.save(replace(env, provenance=replace(env.provenance, source_revision="old")))
    elif case == "wrong_story":
        store.save(replace(env, provenance=replace(env.provenance, source_story_id="OTHER")))
    elif case == "unreviewed":
        store.save(replace(env, reviewed_by=""))
    elif case == "unaccepted":
        store.save(replace(env, status=Status.PROPOSED))
    elif case == "terrestrial":
        store.save(replace(env, payload={**env.payload, "environment_context": "exterior_surface"}))
    elif case == "weather":
        store.save(replace(env, payload={**env.payload, "weather_state": "rain"}))
    else:
        svc.shots.shot = replace(svc.shots.shot, required_action="Inside the carrier cockpit.")
    with pytest.raises(ValueError):
        apply_review(svc, before)
    assert svc.plan(TARGET) is None


def test_formation_and_height_precedence(tmp_path):
    svc, store, p, env = setup_camera(
        tmp_path, movement_notes="Hold on the formation as the local reference.", movement="static"
    )
    store.save(replace(env, payload={**env.payload, "environment_context": "deep_space"}))
    assert preview(svc, TARGET).candidate.camera_height_frame is Frame.ENVIRONMENT_RELATIVE
    store.save(replace(p, payload={**p.payload, "camera_height_frame": "ship_relative"}))
    assert preview(svc, TARGET).candidate.camera_height_frame is Frame.SHIP_RELATIVE


def test_no_implicit_inference_from_zero(tmp_path):
    _, store, p, _ = setup_camera(tmp_path)
    p = replace(p, metadata={})
    with pytest.raises(ValueError, match="Ground"):
        resolve_camera(store, p)
    assert resolve_camera(store, p, scene_text="Deep space").frame is Frame.SHIP_RELATIVE
    with pytest.raises(ValueError, match="Ground"):
        resolve_camera(store, p, scene_text="Deep space", shot_text="On the bridge")


def test_ambiguous_legacy_choice_requires_confirmation(tmp_path, qtbot):
    svc, store, p, _ = setup_camera(
        tmp_path, movement_notes="Do not track the carrier.", movement="static"
    )
    ui = GovernedCameraPlannerDialog(svc, svc.shots.shot)
    qtbot.addWidget(ui)
    assert not ui.proposal_bar.clarify.isHidden()
    with pytest.raises(FrameChoiceRequiredError):
        preview(svc, TARGET)
    with patch("PySide6.QtWidgets.QInputDialog.getItem", return_value=("Ship centre", False)):
        ui.proposal_bar.clarify.click()
    assert svc.plan(TARGET) is None
    with (
        patch("PySide6.QtWidgets.QInputDialog.getItem", return_value=("Environment datum", True)),
        patch.object(ProposalComparison, "exec", new=lambda win: win.full.click()),
    ):
        ui.proposal_bar.clarify.click()
    assert svc.plan(TARGET).camera_height_frame is Frame.ENVIRONMENT_RELATIVE
    assert history(svc.planning_file)[TARGET][0]["proposal_resolution"]["camera_height_frame"][
        "operator_choice"
    ]
    assert store.proposal(CAM) == p


def test_ambiguous_before_acceptance(tmp_path, qtbot):
    _, store, p, _ = setup_camera(tmp_path, movement_notes="Hold the shot.", movement="static")
    store.save(replace(p, status=Status.PROPOSED, reviewed_by="", accepted_by=""))
    service = ProposalAcceptanceService(store)
    args = {"story_id": "STORY-001", "source_revision": "rev-current"}
    assert service.accept_eligible_current(**args, reviewed_by="Tester").blocked == 1
    ui = AutomationProposalReviewDialog(store, **args, acceptance=service)
    qtbot.addWidget(ui)
    ui.refresh(selected_proposal_id=CAM)
    assert not ui.frame_button.isHidden()
    ui.reviewer_edit.setText("Tester")
    with patch("PySide6.QtWidgets.QInputDialog.getItem", return_value=("Environment datum", True)):
        ui.frame_button.click()
    assert store.proposal(CAM).status is Status.PROPOSED
    assert service.accept_eligible_current(**args, reviewed_by="Tester").accepted_now == 1
    assert resolve_camera(store, store.proposal(CAM)).frame is Frame.ENVIRONMENT_RELATIVE
