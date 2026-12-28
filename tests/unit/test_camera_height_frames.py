"""AP3-AUTO-08. Exercise current and pre-frame camera authority through production."""

import json
from dataclasses import asdict, replace
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QMessageBox
from tests.unit.test_governed_camera_planning_service import FakeProjects, _service
from tests.unit.test_phase_19_6_2_accepted_proposal_planner_integration import _proposal

from vscs.application.automation import AutomationProposalService, AutomationProposalType
from vscs.application.automation.camera_lighting import (
    CameraLightingProposalAutomationService,
    CameraProposalDraft,
)
from vscs.application.camera_compiler import CameraCompilerError, CameraCompilerService
from vscs.application.production_execution.provider_prompt import ProductionProviderPromptCompiler
from vscs.application.story.camera_planning import GovernedCameraPlanningError, camera_contract
from vscs.domain.camera_height import CameraHeightFrame as Frame
from vscs.domain.camera_height import checked_height, height_frame
from vscs.presentation.widgets.governed_camera_planner import CameraPlanEditorDialog

NOTE = "Maintain its left-to-right approach and relationship to Xorix into the next shot. Camera height uses a ship-centered framing datum, not a planetary altitude."
TARGET = "EP-001-SCN-001-SHT-001"


@pytest.mark.parametrize(
    ("frame", "height"),
    [
        (Frame.GROUND, 0),
        (Frame.GROUND, 0.049),
        (Frame.SHIP_RELATIVE, -0.01),
        (Frame.ENVIRONMENT_RELATIVE, 100.1),
        (Frame.SHIP_RELATIVE, True),
        (Frame.ENVIRONMENT_RELATIVE, float("nan")),
        (Frame.GROUND, float("inf")),
        ("unknown", 1.6),
    ],
)
def test_invalid_height(frame, height):
    with pytest.raises(ValueError):
        checked_height(height, frame)


@pytest.mark.parametrize("frame", list(Frame))
def test_validation_and_boundaries(tmp_path, frame):
    plan = _service(tmp_path)[0].suggested_plan(TARGET)
    draft = CameraProposalDraft(
        plan.shot_size,
        plan.angle,
        plan.movement,
        plan.lens_family,
        50,
        frame.minimum,
        plan.screen_direction,
        plan.composition,
        plan.focus_strategy,
        camera_height_frame=frame,
    )
    validate = CameraLightingProposalAutomationService._validate_camera
    validate(draft, TARGET)
    validate(replace(draft, camera_height_m=100), TARGET)
    with pytest.raises(ValueError):
        validate(replace(draft, camera_height_m=frame.minimum - 0.001), TARGET)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"continuity_notes": NOTE}, Frame.SHIP_RELATIVE),
        ({"camera_height_frame": "ship_relative"}, Frame.SHIP_RELATIVE),
        ({"camera_height_frame": "environment_relative"}, Frame.ENVIRONMENT_RELATIVE),
    ],
)
def test_accepted_zero_roundtrip(tmp_path, qtbot, fields, expected):
    service, shots, assets = _service(tmp_path)
    assets.ready = True
    store = AutomationProposalService(FakeProjects(tmp_path))
    proposal = store.save(
        _proposal(
            AutomationProposalType.CAMERA,
            {
                "angle": "eye_level",
                "movement": "track",
                "shot_size": "wide",
                "camera_height_m": 0.0,
                "lens_family": "normal",
                "focal_length_mm": 50,
                "screen_direction": "left_to_right",
                "composition": "Mauritania left of centre and Xorix ahead on the right.",
                "focus_strategy": "Keep the carrier and distant planet legible.",
                **fields,
            },
        )
    )
    (tmp_path / "automation" / "automation_compilation.json").write_text(
        json.dumps(
            {
                "report": {
                    "story_id": "STORY-001",
                    "source_revision": "rev-current",
                    "authority_map": {proposal.target_id: TARGET},
                }
            }
        )
    )
    draft = service.create_suggested(TARGET)
    assert draft.camera_height_frame is expected and draft.camera_height_m == 0
    assert service.plan(TARGET) == draft
    dialog = CameraPlanEditorDialog(service, shots.shot, draft)
    qtbot.addWidget(dialog)
    assert dialog.height_spin.value() == 0 and dialog.frame_combo.currentData() == expected.value
    dialog.frame_combo.setCurrentIndex(0)
    with patch.object(QMessageBox, "warning") as warn:
        dialog._accept_if_valid()
        warn.assert_called_once()
    assert dialog.height_spin.value() == 0
    dialog.frame_combo.setCurrentIndex(dialog.frame_combo.findData(expected.value))
    dialog._accept_if_valid()
    assert dialog.result() == dialog.DialogCode.Accepted
    service.update(TARGET, **asdict(dialog.values()))
    ready = service.mark_ready(TARGET)
    assert ready == service.plan(TARGET) and service.is_production_ready(ready)
    assert ready.camera_height_m == 0.0 and ready.camera_height_frame is expected
    assert store.proposal(proposal.proposal_id) == proposal
    contract = camera_contract(ready)
    CameraCompilerService._validate_camera(contract)
    production = CameraCompilerService._compile_camera(contract)["production"]
    assert (
        production["camera_height_m"] == 0 and production["camera_height_frame"] == expected.value
    )
    assert production["screen_direction"] == "left_to_right" and production["focal_length_mm"] == 50
    for composition in (production["composition"], "Long composition " * 300):
        prompt = ProductionProviderPromptCompiler().compile(
            {
                "shot": {"production_objective": "Establish the approach."},
                "camera": {**production, "composition": composition},
            }
        )
        assert expected.label.lower() in prompt.positive_prompt
    with pytest.raises(CameraCompilerError):
        CameraCompilerService._validate_camera({**contract, "camera_height_frame": "ground"})


def test_legacy_ground_hash_and_invalid_zero(tmp_path):
    service, _, assets = _service(tmp_path)
    assets.ready = True
    plan = service.create_suggested(TARGET)
    legacy = service._to_dict(plan)
    legacy.pop("camera_height_frame")
    assert service._from_dict(legacy) == plan
    assert "camera_height_frame" not in camera_contract(plan)
    assert height_frame({"continuity_notes": "A ship approaches in orbit."}) is Frame.GROUND
    assert height_frame({"continuity_notes": NOTE, "camera_height_frame": "ground"}) is Frame.GROUND
    bad = service._from_dict({**legacy, "camera_height_m": 0})
    service._replace(bad)
    assert "Camera height" in service.readiness_summary(TARGET)[0]
    with pytest.raises(GovernedCameraPlanningError, match="Camera height"):
        service.mark_ready(TARGET)
    assert not service.is_production_ready(replace(bad, status=type(plan.status).READY))


def test_opening_prompt_and_provider_schema():
    from types import SimpleNamespace

    from vscs.application.production_execution.shot_opening_preparation import _opening_prompt
    from vscs.infrastructure.ai.camera_lighting_provider import _CameraResponse

    schema = _CameraResponse.model_json_schema()
    assert "camera_height_frame" in schema["required"]
    text = _opening_prompt(
        {
            "camera": {"camera_height_m": 0.0, "camera_height_frame": "ship_relative"},
            "opening_state": "Approach",
            "opening_assets": [],
            "reference_evidence": [],
            "lighting": {},
            "environment": {},
            "objective": "Arrival",
            "constraints": [],
        },
        SimpleNamespace(width=1280, height=720),
        (),
        (),
    )
    assert "Position the camera at the ship centre level." in text


def test_frame_change_invalidates_lighting_and_environment(tmp_path):
    from vscs.application.story import (
        GovernedEnvironmentPlanningService,
        GovernedLightingPlanningService,
    )

    plan = _service(tmp_path)[0].suggested_plan(TARGET)
    for service in (GovernedLightingPlanningService, GovernedEnvironmentPlanningService):
        hashes = {
            service._camera_context_hash(replace(plan, camera_height_frame=frame))
            for frame in Frame
        }
        assert len(hashes) == 3
