import json
from dataclasses import replace
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox
from tests.unit.test_camera_height_frames import NOTE, TARGET, _proposal, _service

from vscs.application.automation import AutomationProposalService
from vscs.application.automation import AutomationProposalStatus as Status
from vscs.application.automation import AutomationProposalType as Type
from vscs.application.automation.plan_reconciliation import apply_review, editable, history, preview
from vscs.application.story.camera_planning import GovernedCameraPlanningError
from vscs.application.story.lighting_planning import (
    GovernedLightingPlanningError,
    GovernedLightingPlanningService,
)
from vscs.presentation.widgets.governed_camera_planner import GovernedCameraPlannerDialog
from vscs.presentation.widgets.governed_lighting_planner import GovernedLightingPlannerDialog
from vscs.presentation.widgets.plan_reconciliation import ProposalComparison

CAMERA = {
    "angle": "eye_level",
    "movement": "track",
    "shot_size": "wide",
    "camera_height_m": 0.0,
    "lens_family": "normal",
    "focal_length_mm": 50,
    "screen_direction": "left_to_right",
    "composition": "Mauritania left of centre and Xorix on the right.",
    "focus_strategy": "Keep the carrier and distant planet legible.",
    "continuity_notes": NOTE,
}
LIGHT = {
    "lighting_intent": "low_key",
    "key_direction": "side",
    "key_quality": "medium",
    "color_temperature_k": 4100,
    "fill_level_percent": 22,
    "exposure_intent": "protect_highlights",
    "source_strategy": "Starlight from the right",
    "shadow_strategy": "Let the dark side fall away",
    "subject_readability": "Keep the ship legible",
}


def setup_plan(path, lighting=False):
    cam, shots, assets = _service(path)
    assets.ready = True
    store = AutomationProposalService(cam.projects)
    if lighting:
        cam.create_default(TARGET)
        cam.mark_ready(TARGET)
        svc = GovernedLightingPlanningService(
            cam.projects, shots, assets, cam, cam.resolver, cam.browser
        )
        prop = _proposal(Type.LIGHTING, LIGHT.copy())
    else:
        svc = cam
        prop = _proposal(Type.CAMERA, CAMERA.copy())
    store.save(replace(prop, status=Status.PROPOSED, accepted_by="", reviewed_by=""))
    report = path / "automation" / "automation_compilation.json"
    data = {
        "story_id": "STORY-001",
        "source_revision": "rev-current",
        "authority_map": {prop.target_id: TARGET},
    }
    report.write_text(json.dumps({"report": data}))
    store.mark_reviewed(prop.proposal_id, reviewed_by="Tester")
    assert preview(svc, TARGET).proposal is None
    saved = store.accept(prop.proposal_id, accepted_by="Tester")
    return svc, store, saved, report


@pytest.mark.parametrize("lighting", [False, True])
@pytest.mark.parametrize("state", ["absent", "draft", "ready"])
def test_transfer(tmp_path, qtbot, lighting, state):
    svc, store, p, _ = setup_plan(tmp_path, lighting)
    ui = GovernedLightingPlannerDialog if lighting else GovernedCameraPlannerDialog
    if state != "absent":
        svc.create_default(TARGET)
        if state == "ready":
            svc.mark_ready(TARGET)
    before = svc.plan(TARGET)
    parent = ui(svc, svc.shots.shot)
    qtbot.addWidget(parent)
    assert parent.proposal_bar.compare.isEnabled()
    assert not parent.suggest_button.isEnabled()
    review = preview(svc, TARGET)
    dialog = ProposalComparison(svc, review, parent)
    dialog.show()
    assert svc.plan(TARGET) == before
    if state == "ready":
        assert not dialog.full.isEnabled()
        with pytest.raises(ValueError, match="protected"):
            apply_review(svc, review)
        assert svc.plan(TARGET) == before
        svc.return_to_draft(TARGET)
        with pytest.raises(ValueError, match="changed"):
            apply_review(svc, review)
        return
    if before:
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            dialog.full.click()
        assert svc.plan(TARGET) == before
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        dialog.full.click()
    saved = svc.plan(TARGET)
    assert saved.status.value == "draft"
    assert saved == review.candidate
    assert history(svc.planning_file)[TARGET][-1]["proposal_id"] == p.proposal_id
    assert store.proposal(p.proposal_id) == p
    svc.mark_ready(TARGET)
    if lighting:
        svc.camera.return_to_draft(TARGET)
        assert not svc.is_production_ready(svc.plan(TARGET))
    else:
        assert saved.camera_height_m == 0 and saved.camera_height_frame.value == "ship_relative"


@pytest.mark.parametrize("lighting", [False, True])
def test_selective_preserves_manual_edits(tmp_path, qtbot, lighting):
    svc, _, p, _ = setup_plan(tmp_path, lighting)
    old = svc.create_default(TARGET)
    values = {key: getattr(old, key) for key in editable(old)}
    values["continuity_notes"] = "Keep my hand-authored scene direction."
    old = svc.update(TARGET, **values)
    field = "color_temperature_k" if lighting else "composition"
    dialog = ProposalComparison(svc, preview(svc, TARGET), None)
    qtbot.addWidget(dialog)
    dialog.rows[field].setCheckState(Qt.CheckState.Checked)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        dialog.partial.click()
    assert svc.plan(TARGET) == replace(old, **{field: p.payload[field]})
    events = history(svc.planning_file)[TARGET]
    assert events[-2]["fields"] == ["continuity_notes"]
    assert events[-1]["fields"] == [field]
    assert events[-1]["previous"][field] == getattr(old, field)
    assert svc.delete(TARGET)
    assert TARGET not in history(svc.planning_file)


@pytest.mark.parametrize(
    "reason",
    [
        "missing",
        "ambiguous",
        "stale",
        "wrong_shot",
        "malformed",
        "changed",
        "draft",
        "temperature",
        "parent",
    ],
)
def test_blocked_never_writes(tmp_path, reason):
    svc, store, p, report = setup_plan(tmp_path, reason in ("temperature", "parent"))
    svc.create_default(TARGET)
    review = preview(svc, TARGET)
    data = json.loads(report.read_text())
    if reason == "missing":
        report.unlink()
    if reason == "ambiguous":
        data["report"]["authority_map"]["duplicate"] = TARGET
        report.write_text(json.dumps(data))
    if reason == "stale":
        data["report"]["source_revision"] = "different"
        report.write_text(json.dumps(data))
    if reason == "wrong_shot":
        store.save(replace(p, payload={**p.payload, "shot_id": "OTHER"}))
    if reason == "malformed":
        store.save(replace(p, payload={**p.payload, "composition": None}))
    if reason == "changed":
        store.save(replace(p, payload={**p.payload, "composition": "A change."}))
    if reason == "draft":
        svc.mark_ready(TARGET)
    if reason == "temperature":
        store.save(replace(p, payload={**p.payload, "color_temperature_k": 1000}))
    if reason == "parent":
        path = svc.camera.planning_file
        raw = json.loads(path.read_text())
        raw["proposal_history"][TARGET][0]["proposal_id"] = "OTHER"
        path.write_text(json.dumps(raw))
        store.save(replace(p, metadata={"parent_camera_proposal_id": "EXPECTED"}))
    before = svc.planning_file.read_bytes()
    with pytest.raises((ValueError, RuntimeError)):
        apply_review(svc, review)
    assert before == svc.planning_file.read_bytes()
    if reason not in ("changed", "draft"):
        with pytest.raises((GovernedCameraPlanningError, GovernedLightingPlanningError)):
            svc.suggested_plan(TARGET)


def test_height_without_frame_is_invalid(tmp_path):
    svc, _, _, _ = setup_plan(tmp_path)
    old = svc.create_default(TARGET)
    with pytest.raises(ValueError, match="height and frame"):
        apply_review(svc, preview(svc, TARGET), {"camera_height_m"})
    assert svc.plan(TARGET) == old


@pytest.mark.parametrize("lighting", [False, True])
def test_blank_avoids_proposal(tmp_path, qtbot, lighting):
    svc, _, _, _ = setup_plan(tmp_path, lighting)
    ui = GovernedLightingPlannerDialog if lighting else GovernedCameraPlannerDialog
    parent = ui(svc, svc.shots.shot)
    qtbot.addWidget(parent)
    with (
        patch.object(svc, "suggested_plan", side_effect=AssertionError),
        patch("PySide6.QtWidgets.QDialog.exec", return_value=0),
    ):
        parent.new_button.click()
    assert svc.plan(TARGET) is None


def test_compare_live_story_revision(tmp_path):
    from types import SimpleNamespace

    svc, _, _, _ = setup_plan(tmp_path)
    old = svc.create_default(TARGET)
    episodes = SimpleNamespace(
        plan=lambda _: SimpleNamespace(story_id="STORY-001"),
        stories=SimpleNamespace(story=lambda *args, **kwargs: object()),
    )
    svc.shots.scenes = SimpleNamespace(
        plan=lambda _: SimpleNamespace(episode_id="EP-001"), episodes=episodes
    )
    with (
        patch(
            "vscs.application.automation.plan_reconciliation.StorySourceReader.read",
            return_value="story",
        ),
        patch(
            "vscs.application.automation.plan_reconciliation.StoryAnalysisCacheService.revision",
            side_effect=["rev-current", "changed"],
        ),
    ):
        review = preview(svc, TARGET)
        with pytest.raises(ValueError, match="Story revision"):
            apply_review(svc, review)
    assert svc.plan(TARGET) == old


def test_new_camera_invalidates_reviewed_lighting(tmp_path):
    lighting, store, _, _ = setup_plan(tmp_path, True)
    camera = lighting.camera
    lighting.create_suggested(TARGET)
    ready = lighting.mark_ready(TARGET)
    assert lighting.is_production_ready(ready)
    store.save(_proposal(Type.CAMERA, CAMERA.copy()))
    camera.return_to_draft(TARGET)
    apply_review(camera, preview(camera, TARGET))
    camera.mark_ready(TARGET)
    assert not lighting.is_production_ready(ready)
    assert lighting.plan(TARGET) == ready


def test_missing_mapping_disables_fallback(tmp_path, qtbot):
    svc, _, _, report = setup_plan(tmp_path)
    report.unlink()
    ui = GovernedCameraPlannerDialog(svc, svc.shots.shot)
    qtbot.addWidget(ui)
    assert "mapping" in ui.proposal_bar.message.text()
    assert not ui.proposal_bar.compare.isEnabled() and not ui.suggest_button.isEnabled()
    assert ui.new_button.isEnabled()
    with pytest.raises(GovernedCameraPlanningError, match="mapping"):
        svc.create_suggested(TARGET)
    assert svc.plan(TARGET) is None
