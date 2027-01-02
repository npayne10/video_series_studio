"""AP2-EP-01 reproduces completed-task selection and CPU assembly end to end."""

from dataclasses import dataclass, replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from vscs.application.generated_media import GeneratedMediaSelectionService
from vscs.application.generated_media.review import GeneratedMediaReviewActor
from vscs.application.production_tasks import (
    ProductionAuthorityType,
    ProductionCapability,
    ProductionTask,
    ProductionTaskAuthority,
    ProductionTaskState,
    ProductionTaskType,
)
from vscs.application.production_tasks.current_authority import upd_authority_fingerprint
from vscs.application.story.shot_planning import ShotPlan
from vscs.domain.generated_media import (
    GeneratedMedia,
    GeneratedMediaFile,
    GeneratedMediaKind,
    GeneratedMediaProvenance,
    GeneratedMediaScope,
)
from vscs.infrastructure.episode_output_qualification import (
    EpisodeOutputQualificationService,
    _digest,
    _probe,
    _run,
    _scene_identity_matches,
)


@dataclass
class Episode:
    story_id: str = "STORY"
    production_ready: bool = True


@dataclass
class Scene:
    scene_id: str = "SCN-001"


def _setup(
    tmp_path,
    count=1,
    *,
    real=False,
    planned_scene_id="SCN-001",
    source_scene_id=None,
    duration_seconds=1,
):
    episodes = Mock()
    episodes.plan.return_value = Episode()
    scenes = Mock()
    scenes.list_plans.return_value = (Scene(planned_scene_id),)
    scenes.is_production_ready.return_value = True
    shots = Mock()
    prefix = f"{planned_scene_id}-" if planned_scene_id.startswith("EP-") else ""
    plans = tuple(
        ShotPlan(
            shot_id=f"{prefix}SHT-{i + 1:03}",
            scene_id=planned_scene_id,
            sequence_number=i + 1,
            title=f"Shot {i + 1}",
            narrative_purpose="Inspection",
            production_objective="Show prop",
            target_runtime_seconds=duration_seconds,
            required_action="Static",
            continuity_in="Prop upright",
            continuity_out="Prop upright",
        )
        for i in range(count)
    )
    shots.list_plans.return_value = plans
    shots.plan.side_effect = {plan.shot_id: plan for plan in plans}.get
    shots.is_production_ready.return_value = True
    reviews = Mock()
    reviews.is_production_ready.return_value = True
    packages = {
        plan.shot_id: SimpleNamespace(
            shot_id=plan.shot_id,
            validation={"universal_description_complete": True, "cross_authority_consistent": True},
            universal_description={"shot_id": plan.shot_id},
            dialogue=(),
        )
        for plan in plans
    }
    frame_count = 24 * duration_seconds
    service = EpisodeOutputQualificationService(
        tmp_path,
        (episodes, scenes, shots, reviews),
        packages.get,
        probe=_probe if real else lambda _path: frame_count,
    )
    for i, plan in enumerate(plans):
        fp = upd_authority_fingerprint(packages[plan.shot_id].universal_description)
        task = ProductionTask(
            task_id=f"PT-{i}",
            production_id="PRODUCTION",
            episode_id="EP-001",
            scene_id=source_scene_id if source_scene_id is not None else plan.scene_id,
            shot_id=plan.shot_id,
            task_type=ProductionTaskType.VIDEO_GENERATION,
            authority=ProductionTaskAuthority(
                authority_type=ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION,
                authority_id=f"UPD-{i}",
                revision=1,
                fingerprint=fp,
                approved=True,
                approved_by="human:producer",
            ),
            capabilities=(ProductionCapability.VIDEO_GENERATION,),
            expected_outputs=("video/shot",),
            state=ProductionTaskState.READY,
        )
        service.tasks.save(task)
        path = tmp_path / f"source-{i}.mp4"
        if real:
            _run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c={('red', 'blue')[i]}:s=1280x720:r=24",
                    "-frames:v",
                    str(frame_count),
                    "-c:v",
                    "libx264",
                    "-threads",
                    "2",
                    "-pix_fmt",
                    "yuv420p",
                    str(path),
                ]
            )
        else:
            path.write_bytes(f"test video {i}".encode())
        generated = GeneratedMedia(
            media_id=f"GM-{i}",
            kind=GeneratedMediaKind.VIDEO,
            scope=GeneratedMediaScope(
                "PRODUCTION", "EP-001", task.task_id, task.scene_id, plan.shot_id
            ),
            provenance=GeneratedMediaProvenance(
                "EXEC",
                "provider",
                "JOB",
                attributes=(("authority_fingerprint", fp),),
            ),
            file=GeneratedMediaFile(path.name, _digest(path), path.stat().st_size),
            technical_metadata=(
                ("technical_validation.status", "passed"),
                ("frame_count", str(frame_count)),
            ),
        )
        reviewed = service.media.governance.submit_for_review(
            generated, submitted_by="human:submitter", reason="Ready"
        )
        approved = service.media.governance.approve(
            reviewed, reviewed_by="human:reviewer", reason="Accepted"
        )
        service.media.register(approved)
        GeneratedMediaSelectionService(service.media, service.selections).select(
            approved.media_id,
            selected_by=GeneratedMediaReviewActor("selector", "Selector"),
            reason="Selected approved clip",
        )
        assert service.completion.reconcile(task.task_id).completed
    return service, packages


def test_exact_single_shot_full_workflow(tmp_path):
    service, _ = _setup(tmp_path)
    proposal = service.prepare("EP-001")
    assert not service.output_directory(proposal).exists()
    assert proposal.timeline.total_frames == 24
    with pytest.raises(OSError):
        service.assemble(proposal)
    task = service.tasks.get("PT-0")
    original = service.media.get("GM-0")
    selection = service.selections.list_for_task("PT-0")
    service.publish(proposal, "Neill", "Complete source; no shot boundaries")
    assert service.inspect_published(proposal)["operator"] == "Neill"
    output = service.assemble(proposal)
    assert output.read_bytes() == (tmp_path / "source-0.mp4").read_bytes()
    assert service.inspect_final_qc(proposal) is None
    service.record_final_qc(proposal, "Neill", "Entire clip visually passed", True)
    assert service.inspect_final_qc(proposal)["decision"] == "passed"
    assert service.assemble(proposal) == output
    with pytest.raises(ValueError, match="Existing qualification evidence differs"):
        service.record_final_qc(proposal, "Neill", "Change decision", False)
    assert service.tasks.get("PT-0") == task
    assert service.media.get("GM-0") == original
    assert service.selections.list_for_task("PT-0") == selection


@pytest.mark.parametrize("stored_scene_id", ["SCN-001", "EP-001-SCN-001"])
def test_governed_scene_reconciliation_preserves_exact_evidence(tmp_path, stored_scene_id):
    # Reproduce the actual 15-second Windows ID hierarchy, including its short
    # ProductionTask/Generated Media Scene ID. Never migrate stored identities.
    service, _ = _setup(
        tmp_path,
        planned_scene_id="EP-001-SCN-001",
        source_scene_id=stored_scene_id,
        duration_seconds=15,
    )
    original_files = {
        path: path.read_bytes() for path in tmp_path.rglob("*.json") if path.is_file()
    }
    task = service.tasks.get("PT-0")
    media = service.media.get("GM-0")
    selection = service.selections.list_for_task("PT-0")
    proposal = service.prepare("EP-001")
    assert proposal.authority.required_shot_ids == ("EP-001-SCN-001-SHT-001",)
    assert proposal.timeline.total_frames == 360
    assert proposal.timeline.selections[0].scene_id == stored_scene_id
    assert not service.output_directory(proposal).exists()
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.json")} == original_files
    service.publish(proposal, "Neill", "Exact selected source reviewed")
    output = service.assemble(proposal)
    assert output.read_bytes() == (tmp_path / "source-0.mp4").read_bytes()
    service.record_final_qc(proposal, "Neill", "Whole source reviewed", True)
    assert service.inspect_final_qc(proposal)["decision"] == "passed"
    assert service.tasks.get("PT-0") == task
    assert service.media.get("GM-0") == media
    assert service.selections.list_for_task("PT-0") == selection
    assert {path: path.read_bytes() for path in original_files} == original_files


@pytest.mark.parametrize(
    ("planned_scene_id", "stored_scene_id"),
    [
        ("EP-001-SCN-001", "SCN-002"),
        ("EP-001-SCN-001", "EP-002-SCN-001"),
        ("EP-001-SCN-001", "OTHER-SCN-001"),
        ("EP-002-SCN-001", "SCN-001"),
        ("EP-002-SCN-001", "EP-002-SCN-001"),
    ],
)
def test_scene_reconciliation_rejects_wrong_scope(tmp_path, planned_scene_id, stored_scene_id):
    service, _ = _setup(
        tmp_path, planned_scene_id=planned_scene_id, source_scene_id=stored_scene_id
    )
    with pytest.raises(ValueError, match="Selected media Shot/Scene identity mismatch") as exc:
        service.prepare("EP-001")
    assert f"planned Scene {planned_scene_id!r}" in str(exc.value)
    assert f"task Scene {stored_scene_id!r}" in str(exc.value)
    assert f"media Scene {stored_scene_id!r}" in str(exc.value)
    assert not (tmp_path / "Media Output").exists()


def test_scene_reconciliation_rejects_different_stored_task_and_media_scope(tmp_path):
    service, _ = _setup(tmp_path, planned_scene_id="EP-001-SCN-001", source_scene_id="SCN-001")
    task = service.tasks.get("PT-0")
    service.tasks.save(replace(task, scene_id="EP-001-SCN-001"))
    with pytest.raises(ValueError, match="Selected media Shot/Scene identity mismatch"):
        service.prepare("EP-001")


@pytest.mark.parametrize(
    ("scope_field", "value", "message"),
    [
        ("shot_id", "EP-001-SCN-001-SHT-002", "Episode/Shot identity mismatch"),
        ("episode_id", "EP-002", "Current completion evidence failed"),
    ],
)
def test_scene_reconciliation_does_not_bypass_media_identity(tmp_path, scope_field, value, message):
    service, _ = _setup(tmp_path, planned_scene_id="EP-001-SCN-001", source_scene_id="SCN-001")
    media = service.media.get("GM-0")
    # Inject a contradictory persisted record only in the isolated fixture.
    service.media.repository.save(
        replace(media, scope=replace(media.scope, **{scope_field: value}))
    )
    with pytest.raises(ValueError, match=message):
        service.prepare("EP-001")


@pytest.mark.parametrize(
    "shot_id",
    ["EP-001-SCN-002-SHT-001", "EP-002-SCN-001-SHT-001", "SCN-001-SHT-001"],
)
def test_relative_scene_alias_requires_exact_qualified_shot_hierarchy(shot_id):
    assert not _scene_identity_matches("EP-001", shot_id, "EP-001-SCN-001", "SCN-001", "SCN-001")


def test_blocks_incomplete_planned_shot_and_stale_authority(tmp_path):
    service, packages = _setup(tmp_path, 2)
    task = service.tasks.get("PT-1")
    service.tasks.save(replace(task, state=ProductionTaskState.READY))
    with pytest.raises(ValueError, match=r"SHT-002.*COMPLETED"):
        service.prepare("EP-001")
    service.tasks.save(task)
    packages["SHT-002"].universal_description = {"changed": True}
    with pytest.raises(ValueError, match=r"SHT-002.*exactly one current"):
        service.prepare("EP-001")
    assert not (tmp_path / "Media Output").exists()


def test_completed_task_cannot_be_rebound_by_changing_evidence(tmp_path):
    service, _ = _setup(tmp_path)
    task = service.tasks.get("PT-0")
    metadata = dict(task.metadata)
    metadata["completion_reconciliation.output.001.media_id"] = "GM-other"
    service.tasks.save(replace(task, metadata=tuple(metadata.items())))
    with pytest.raises(ValueError, match="persisted task completion evidence"):
        service.prepare("EP-001")


def test_tampered_media_blocks_published_qualification(tmp_path):
    service, _ = _setup(tmp_path)
    proposal = service.prepare("EP-001")
    service.publish(proposal, "Neill", "Reviewed")
    (tmp_path / "source-0.mp4").write_bytes(b"altered")
    with pytest.raises(ValueError, match="integrity mismatch"):
        service.assemble(proposal)
    assert not (service.output_directory(proposal) / "episode.mp4").exists()


@pytest.mark.parametrize("qualified", [False, True])
def test_real_multi_shot_assembly_preserves_every_decoded_frame(tmp_path, qualified):
    import shutil

    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("FFmpeg runtime unavailable")
    service, _ = _setup(
        tmp_path,
        2,
        real=True,
        planned_scene_id="EP-001-SCN-001" if qualified else "SCN-001",
        source_scene_id="SCN-001",
    )
    proposal = service.prepare("EP-001")
    prefix = "EP-001-SCN-001-" if qualified else ""
    assert [row.shot_id for row in proposal.shots] == [f"{prefix}SHT-001", f"{prefix}SHT-002"]
    service.publish(proposal, "Neill", "Reviewed both shots and boundary")
    output = service.assemble(proposal)
    assert _probe(output) == 48
    service.record_final_qc(proposal, "Neill", "Both clips and transition reviewed", True)
    assert service.inspect_final_qc(proposal)["decision"] == "passed"


def test_dialog_readiness_and_explicit_actions(tmp_path, qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from vscs.presentation.widgets.episode_output_qualification_dialog import (
        EpisodeOutputQualificationDialog,
    )

    service, _ = _setup(tmp_path, planned_scene_id="EP-001-SCN-001", source_scene_id="SCN-001")
    dialog = EpisodeOutputQualificationDialog(service, "EP-001")
    qtbot.addWidget(dialog)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    assert not dialog.publish_button.isEnabled()
    dialog.refresh_readiness()
    assert dialog.publish_button.isEnabled()
    assert not dialog.assemble_button.isEnabled()
    dialog.publish()
    assert "Confirm full source" in dialog.status.text()
    dialog.operator.setText("Neill")
    dialog.continuity.setPlainText("Complete clip reviewed")
    dialog.reviewed.setChecked(True)
    dialog.publish()
    assert dialog.assemble_button.isEnabled(), dialog.status.text()
    dialog.assemble()
    assert dialog.final_button.isEnabled(), dialog.status.text()
    dialog.final_reviewer.setText("Neill")
    dialog.final_notes.setPlainText("Full output reviewed")
    dialog.watched.setChecked(True)
    dialog.decision.setCurrentIndex(1)
    dialog.record_qc()
    assert "Final qualification PASSED" in dialog.status.text()
    assert not dialog.final_button.isEnabled()
