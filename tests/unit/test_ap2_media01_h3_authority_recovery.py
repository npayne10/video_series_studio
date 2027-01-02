"""AP2-MEDIA-01: selected legacy multi-anchor output can be repaired only from evidence."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from vscs.application.generated_media import (
    GeneratedMediaPersistenceService,
    GeneratedMediaSelectionService,
    ProductionTaskCompletionReconciliationService,
)
from vscs.application.generated_media.review import GeneratedMediaReviewActor
from vscs.application.production_execution import ProductionExecutionError
from vscs.application.production_tasks import (
    ProductionAuthorityType,
    ProductionCapability,
    ProductionTask,
    ProductionTaskAuthority,
    ProductionTaskLifecycleService,
    ProductionTaskState,
    ProductionTaskType,
)
from vscs.domain.generated_media import (
    GeneratedMedia,
    GeneratedMediaFile,
    GeneratedMediaKind,
    GeneratedMediaProvenance,
    GeneratedMediaScope,
)
from vscs.infrastructure.generated_media import (
    JsonGeneratedMediaRepository,
    JsonGeneratedMediaSelectionRepository,
)
from vscs.infrastructure.production.task_repository import JsonProductionTaskRepository
from vscs.infrastructure.production_execution.h3_media_authority_recovery import (
    recover_selected_h3_authority,
)
from vscs.infrastructure.production_execution.h3_multi_anchor_qualification import (
    RECOVERY_KIND,
    H3MultiAnchorQualificationService,
)
from vscs.infrastructure.production_execution.h3_resolution import H3ResolutionPlan
from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import _fingerprint

AUTHORITY = "a" * 64
PLAN = "b" * 64
PACKAGE = "c" * 64
PROFILE = "d" * 64
PROPOSAL = "e" * 64
TASK_ID = "PT-TEST-MULTI-ANCHOR"
SHOT = "EP-001-SCN-001-SHT-001"
PLAN_ID = "H3SPANPLAN-TEST"
VIDEO = b"verified original video"
MEDIA_ID = (
    "GM-H3-" + hashlib.sha256(f"{TASK_ID}|production|{PLAN}".encode()).hexdigest()[:24].upper()
)


def _write(path: Path, data: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _setup_case(tmp_path):
    task = ProductionTask(
        task_id=TASK_ID,
        production_id="PRODUCTION",
        episode_id="EP-001",
        scene_id="SCN-001",
        shot_id=SHOT,
        task_type=ProductionTaskType.VIDEO_GENERATION,
        authority=ProductionTaskAuthority(
            authority_type=ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION,
            authority_id="UPD-TEST",
            revision=1,
            fingerprint=AUTHORITY,
            approved=True,
            approved_by="human:producer",
        ),
        capabilities=(ProductionCapability.VIDEO_GENERATION,),
        expected_outputs=("video/shot",),
        state=ProductionTaskState.READY,
    )
    tasks = JsonProductionTaskRepository(tmp_path / "production" / "scheduling" / "tasks")
    tasks.save(task)
    media = GeneratedMediaPersistenceService(
        JsonGeneratedMediaRepository(tmp_path / ".vscs" / "generated_media")
    )
    selections = JsonGeneratedMediaSelectionRepository(
        tmp_path / ".vscs" / "generated_media_selections"
    )
    completion = ProductionTaskCompletionReconciliationService(
        ProductionTaskLifecycleService(tasks), media, selections
    )

    execution = tmp_path / ".vscs" / "production_execution"
    stem = hashlib.sha256(f"{task.task_id}|production".encode()).hexdigest()[:24]
    root = execution / "ap2_h3_multi_anchor_qualification" / stem
    prior_sha = _write(
        execution / "h3_corrective_launch_claims" / f"{stem}.json",
        {"task_id": TASK_ID, "state": "launch_claimed"},
    )
    review_path = execution / "ap2_h3_trajectory_review" / PROPOSAL / "review.json"
    review_sha = _write(
        review_path,
        {
            "task_id": TASK_ID,
            "shot_id": SHOT,
            "proposal_fingerprint": PROPOSAL,
            "decision": "composition_proposal_accepted",
            "reviewed_all_anchors": True,
        },
    )
    trajectory = _fingerprint(
        {"policy": RECOVERY_KIND, "proposal": PROPOSAL, "review_sha256": review_sha}
    )
    claim_path = execution / "h3_multi_anchor_launch_claims" / f"{stem}.json"
    _write(
        claim_path,
        {
            "task_id": TASK_ID,
            "state": "launch_claimed",
            "execution_profile": "production",
            "provider_profile_id": "minimax-h3-ref2va-v1",
            "package_fingerprint": PACKAGE,
            "plan_fingerprint": PLAN,
            "trajectory_review_fingerprint": trajectory,
            "predecessor_claim_sha256": prior_sha,
        },
    )
    graph = {"138": {"inputs": {"text": "governed motion"}}}
    _write(root / "workflow.live-authorized.json", graph)
    graph_fp = _fingerprint(graph)
    resolution = H3ResolutionPlan(1280, 720).to_dict()
    provider = {
        "job_id": "H3SPAN-TEST",
        "provider_id": "minimax-h3-ref2va",
        "trajectory_review_fingerprint": trajectory,
        "workflow_fingerprint": graph_fp,
        "model_config_fingerprint": "1" * 64,
        "prompt_fingerprint": "2" * 64,
        "reference_slot_fingerprint": "3" * 64,
        "guide_image_sha256": "4" * 64,
        "output_sha256": "5" * 64,
        "resolution_plan": resolution,
    }
    authorized = {
        "task_authority": AUTHORITY,
        "execution_profile": "production",
        "approved_media": False,
        "resolution": resolution,
        "predecessor": {
            "trajectory_review_fingerprint": trajectory,
            "proposal_fingerprint": PROPOSAL,
            "review_sha256": review_sha,
        },
        "report": {
            "task_id": TASK_ID,
            "shot_id": SHOT,
            "plan_id": PLAN_ID,
            "plan_fingerprint": PLAN,
            "package_fingerprint": PACKAGE,
            "provider_profile_id": "minimax-h3-ref2va-v1",
            "provider_profile_fingerprint": PROFILE,
            "provider_id": "minimax-h3-ref2va",
            "execution_adapter_id": "minimax_h3_automated_execution",
            "span_job_ids": [provider["job_id"]],
            "workflow_fingerprints": [graph_fp],
            "model_config_fingerprints": [provider["model_config_fingerprint"]],
            "prompt_fingerprints": [provider["prompt_fingerprint"]],
            "reference_slot_fingerprints": [provider["reference_slot_fingerprint"]],
            "guide_image_sha256s": [provider["guide_image_sha256"]],
            "governed_frame_counts": [360],
            "native_frame_counts": [362],
        },
    }
    _write(root / "authorized.json", authorized)
    for path in (tmp_path / "assembled.mp4", tmp_path / "managed.mp4"):
        path.write_bytes(VIDEO)
    sha = hashlib.sha256(VIDEO).hexdigest()
    technical = {
        "final": {
            "relative_path": "assembled.mp4",
            "sha256": sha,
            "byte_count": len(VIDEO),
            "frame_count": 360,
            "frames_per_second": 24,
            "width": 1280,
            "height": 720,
        },
        "native": {
            "sha256": provider["output_sha256"],
            "frame_count": 362,
            "frames_per_second": 24,
            "width": 608,
            "height": 352,
        },
        "provider": provider,
    }
    _write(root / "technical.json", technical)
    _write(
        root / "outcome.json",
        {
            "state": "generated_pending_visual_qc",
            "approved": False,
            "media_id": MEDIA_ID,
            "technical": technical,
        },
    )
    qc_sha = _write(
        root / "temporal_qc.json",
        {
            "decision": "pass",
            "task_id": TASK_ID,
            "shot_id": SHOT,
            "task_authority": AUTHORITY,
            "media_id": MEDIA_ID,
            "media_sha256": sha,
            "plan_fingerprint": PLAN,
            "h3_trajectory_review_fingerprint": trajectory,
            "approved_media": False,
            "watched_full_clip": True,
            "reviewer": "Reviewer",
            "notes": "All checks passed",
            "checks": dict.fromkeys(
                (key for key, _ in H3MultiAnchorQualificationService.temporal_criteria), True
            ),
        },
    )
    generated = GeneratedMedia(
        media_id=MEDIA_ID,
        kind=GeneratedMediaKind.VIDEO,
        scope=GeneratedMediaScope(
            production_id=task.production_id,
            episode_id=task.episode_id,
            production_task_id=task.task_id,
            scene_id=task.scene_id,
            shot_id=task.shot_id,
        ),
        provenance=GeneratedMediaProvenance(
            execution_id=f"H3DIRECT-{PLAN[:24].upper()}",
            provider_id="minimax-h3-ref2va",
            provider_job_id=PLAN_ID,
            workflow_id="minimax_h3_automated_execution",
            attributes=(
                ("execution_mode", "governed_h3_direct_orchestration"),
                ("execution_profile", "production"),
                ("provider_plan_fingerprint", PLAN),
                ("package_fingerprint", PACKAGE),
                ("provider_profile_fingerprint", PROFILE),
                ("verified_final_frames", "360"),
                ("recovery_kind", RECOVERY_KIND),
            ),
        ),
        file=GeneratedMediaFile(
            relative_path="managed.mp4", checksum_sha256=sha, size_bytes=len(VIDEO)
        ),
        revision=3,
        technical_metadata=(
            ("technical_validation.status", "passed"),
            ("frame_count", "360"),
            ("h3_temporal_qc", "pass"),
            ("h3_temporal_qc_sha256", qc_sha),
            ("h3_trajectory_review_fingerprint", trajectory),
        ),
    )
    reviewed = media.governance.submit_for_review(
        generated, submitted_by="human:submitter", reason="Ready"
    )
    approved = media.governance.approve(reviewed, reviewed_by="human:reviewer", reason="Accepted")
    media.register(approved)
    GeneratedMediaSelectionService(media, selections).select(
        approved.media_id,
        selected_by=GeneratedMediaReviewActor("selector", "Selector"),
        reason="Selected approved clip",
    )
    return completion, root, claim_path, review_path


@pytest.fixture
def setup(tmp_path):
    return _setup_case(tmp_path)


def test_proven_missing_binding_recovery_then_completion_is_idempotent(tmp_path, setup):
    completion, root, claim, review = setup
    original = completion.media.get(MEDIA_ID)
    selections = completion.selections.list_for_task(TASK_ID)
    evidence = {path: path.read_bytes() for path in [*root.glob("*.json"), claim, review]}
    assert [finding.code for finding in completion.assess(TASK_ID).findings] == [
        "production-authority-fingerprint-mismatch"
    ]
    assert recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    recovered = completion.media.get(MEDIA_ID)
    assert original is not None and recovered is not None
    attrs = dict(recovered.provenance.attributes)
    assert attrs["authority_fingerprint"] == AUTHORITY
    assert attrs["authority_binding_recovery"] == "ap2_media_01_multi_anchor_v1"
    assert (
        attrs["authority_binding_temporal_qc_sha256"]
        == dict(original.technical_metadata)["h3_temporal_qc_sha256"]
    )
    assert replace(recovered, provenance=original.provenance) == original
    assert completion.selections.list_for_task(TASK_ID) == selections
    assert all(path.read_bytes() == data for path, data in evidence.items())
    assert completion.reconcile(TASK_ID).completed
    assert not recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert completion.reconcile(TASK_ID).already_completed


@pytest.mark.parametrize(
    "target",
    [
        "authorized.json",
        "technical.json",
        "outcome.json",
        "temporal_qc.json",
        "workflow.live-authorized.json",
        "claim",
        "review",
        "managed.mp4",
        "assembled.mp4",
    ],
)
def test_modified_or_missing_evidence_blocks_recovery_without_mutation(tmp_path, setup, target):
    completion, root, claim, review = setup
    original = completion.media.get(MEDIA_ID)
    paths = {"claim": claim, "review": review}
    path = paths.get(target, tmp_path / target if target.endswith(".mp4") else root / target)
    path.write_bytes(b"tampered")
    with pytest.raises(ProductionExecutionError, match="authority recovery blocked"):
        recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert completion.media.get(MEDIA_ID) == original
    assert completion.lifecycle.require(TASK_ID).state is ProductionTaskState.READY


def test_conflicting_binding_is_never_replaced(tmp_path, setup):
    completion, *_ = setup
    media = completion.media.get(MEDIA_ID)
    conflicting = replace(
        media,
        provenance=replace(
            media.provenance,
            attributes=(*media.provenance.attributes, ("authority_fingerprint", "f" * 64)),
        ),
    )
    completion.media.save(conflicting)
    assert not recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert not completion.reconcile(TASK_ID).completed
    assert completion.media.get(MEDIA_ID) == conflicting


def test_changed_current_task_authority_blocks_even_with_unchanged_evidence(tmp_path, setup):
    completion, *_ = setup
    original = completion.media.get(MEDIA_ID)
    task = completion.lifecycle.require(TASK_ID)
    completion.lifecycle.repository.save(
        replace(task, authority=replace(task.authority, fingerprint="f" * 64))
    )
    with pytest.raises(ProductionExecutionError, match="authorization"):
        recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert completion.media.get(MEDIA_ID) == original


def test_non_multi_anchor_media_uses_unchanged_generic_gate(tmp_path, setup):
    completion, *_ = setup
    media = completion.media.get(MEDIA_ID)
    other = replace(
        media,
        provenance=replace(
            media.provenance,
            attributes=tuple(
                (key, value) for key, value in media.provenance.attributes if key != "recovery_kind"
            ),
        ),
    )
    completion.media.save(other)
    assert not recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert not completion.reconcile(TASK_ID).completed
    assert completion.media.get(MEDIA_ID) == other


@pytest.mark.parametrize(
    ("filename", "key", "value"),
    [
        ("authorized.json", "task_authority", "f" * 64),
        ("outcome.json", "media_id", "GM-H3-OTHER"),
        ("temporal_qc.json", "decision", "fail"),
    ],
)
def test_well_formed_but_conflicting_evidence_is_rejected(tmp_path, setup, filename, key, value):
    completion, root, *_ = setup
    original = completion.media.get(MEDIA_ID)
    path = root / filename
    evidence = json.loads(path.read_text(encoding="utf-8"))
    evidence[key] = value
    changed_sha = _write(path, evidence)
    if filename == "temporal_qc.json":
        # Even an updated checksum is insufficient if the explicit QC failed.
        meta = dict(original.technical_metadata)
        meta["h3_temporal_qc_sha256"] = changed_sha
        original = replace(original, technical_metadata=tuple(meta.items()))
        completion.media.save(original)
    with pytest.raises(ProductionExecutionError, match="authority recovery blocked"):
        recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert completion.media.get(MEDIA_ID) == original
    assert completion.lifecycle.require(TASK_ID).state is ProductionTaskState.READY


def test_absent_evidence_is_not_inferred_from_current_task(tmp_path, setup):
    completion, root, *_ = setup
    original = completion.media.get(MEDIA_ID)
    (root / "authorized.json").unlink()
    with pytest.raises(ProductionExecutionError, match="authority recovery blocked"):
        recover_selected_h3_authority(tmp_path, completion, TASK_ID)
    assert completion.media.get(MEDIA_ID) == original
    assert not completion.reconcile(TASK_ID).completed


def test_reconcile_task_button_recovers_and_completes_persisted_media(tmp_path, qtbot, qapp):
    from vscs.application.projects import ProjectService
    from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context

    context = build_application_context(
        BootstrapOptions(
            mode=StartupMode.TEST,
            config_path=tmp_path / "settings.yaml",
            plugin_root=tmp_path / "plugins",
            configure_logging=False,
            discover_plugins=False,
            load_plugins=False,
            validate_environment=False,
        )
    )
    try:
        project = tmp_path / "Project"
        context.services.require(ProjectService).create(project, name="Project")
        completion, *_ = _setup_case(project)
        window = context.create_main_window()
        qtbot.addWidget(window)
        workspace = window.production_package_workspace
        workspace._selected_shot_id = SHOT
        workspace.production_task_production_id.setText("PRODUCTION")
        workspace._refresh_production_tasks()
        workspace.production_task_table.selectRow(0)
        qapp.processEvents()
        assert workspace.production_task_reconcile_completion_button.isEnabled()
        workspace.production_task_reconcile_completion_button.click()
        assert completion.lifecycle.require(TASK_ID).state is ProductionTaskState.COMPLETED
        assert "AP2-MEDIA-01 original H3 authority binding recovered" in (
            workspace.production_task_readiness_status.text()
        )
        media = completion.media.get(MEDIA_ID)
        assert dict(media.provenance.attributes)["authority_fingerprint"] == AUTHORITY
    finally:
        context.shutdown()
