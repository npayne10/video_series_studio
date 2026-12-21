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
)


@dataclass
class Episode:
    story_id: str = "STORY"
    production_ready: bool = True


@dataclass
class Scene:
    scene_id: str = "SCN-001"


def _setup(tmp_path, count=1, *, real=False):
    episodes = Mock()
    episodes.plan.return_value = Episode()
    scenes = Mock()
    scenes.list_plans.return_value = (Scene(),)
    scenes.is_production_ready.return_value = True
    shots = Mock()
    plans = tuple(
        ShotPlan(
            shot_id=f"SHT-{i + 1:03}",
            scene_id="SCN-001",
            sequence_number=i + 1,
            title=f"Shot {i + 1}",
            narrative_purpose="Inspection",
            production_objective="Show prop",
            target_runtime_seconds=1,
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
    service = EpisodeOutputQualificationService(
        tmp_path,
        (episodes, scenes, shots, reviews),
        packages.get,
        probe=_probe if real else lambda _path: 24,
    )
    for i, plan in enumerate(plans):
        fp = upd_authority_fingerprint(packages[plan.shot_id].universal_description)
        task = ProductionTask(
            task_id=f"PT-{i}",
            production_id="PRODUCTION",
            episode_id="EP-001",
            scene_id=plan.scene_id,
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
                    "24",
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
                "PRODUCTION", "EP-001", task.task_id, plan.scene_id, plan.shot_id
            ),
            provenance=GeneratedMediaProvenance(
                "EXEC",
                "provider",
                "JOB",
                attributes=(("authority_fingerprint", fp),),
            ),
            file=GeneratedMediaFile(path.name, _digest(path), path.stat().st_size),
            technical_metadata=(("technical_validation.status", "passed"), ("frame_count", "24")),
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


def test_real_multi_shot_assembly_preserves_every_decoded_frame(tmp_path):
    import shutil

    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("FFmpeg runtime unavailable")
    service, _ = _setup(tmp_path, 2, real=True)
    proposal = service.prepare("EP-001")
    assert [row.shot_id for row in proposal.shots] == ["SHT-001", "SHT-002"]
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

    service, _ = _setup(tmp_path)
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
