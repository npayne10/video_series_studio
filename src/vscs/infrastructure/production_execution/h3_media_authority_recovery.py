"""AP2-MEDIA-01: recover only a missing, proven multi-anchor media authority binding."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from vscs.application.generated_media import ProductionTaskCompletionReconciliationService
from vscs.application.production_execution import ProductionExecutionError
from vscs.application.production_tasks import ProductionTask, ProductionTaskState
from vscs.domain.generated_media import GeneratedMedia

from .h3_multi_anchor_qualification import RECOVERY_KIND, H3MultiAnchorQualificationService
from .minimax_h3_comfyui_provider import _fingerprint


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ProductionExecutionError(f"AP2-MEDIA-01 authority recovery blocked: {message}")


def _safe_file(project: Path, path: Path) -> Path:
    resolved = path.resolve()
    _require(
        resolved.is_relative_to(project) and resolved.is_file(),
        f"required project evidence is missing or outside project: {path.name}",
    )
    return resolved


def _read(project: Path, path: Path) -> tuple[dict[str, Any], str]:
    data = _safe_file(project, path).read_bytes()
    value = json.loads(data)
    _require(isinstance(value, dict), f"invalid evidence: {path.name}")
    return value, hashlib.sha256(data).hexdigest()


def _sha(project: Path, path: Path) -> str:
    with _safe_file(project, path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _is_hash(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def _verified_binding(
    project: Path, task: ProductionTask, media: GeneratedMedia
) -> tuple[tuple[str, str], ...]:
    """Read immutable evidence; do not infer authority from today's task alone."""
    attrs = dict(media.provenance.attributes)
    meta = dict(media.technical_metadata)
    plan = attrs.get("provider_plan_fingerprint")
    package = attrs.get("package_fingerprint")
    trajectory = meta.get("h3_trajectory_review_fingerprint")
    fingerprint = task.authority.fingerprint
    _require(
        task.authority.approved
        and all(_is_hash(value) for value in (plan, package, trajectory, fingerprint))
        and attrs.get("execution_mode") == "governed_h3_direct_orchestration"
        and attrs.get("execution_profile") == "production"
        and media.provenance.provider_id == "minimax-h3-ref2va"
        and media.provenance.workflow_id == "minimax_h3_automated_execution"
        and media.scope.scene_id == task.scene_id
        and media.scope.shot_id == task.shot_id,
        "selected media lacks exact H3 production provenance",
    )
    stem = hashlib.sha256(f"{task.task_id}|production".encode()).hexdigest()[:24]
    expected_id = (
        "GM-H3-"
        + hashlib.sha256(f"{task.task_id}|production|{plan}".encode()).hexdigest()[:24].upper()
    )
    _require(
        media.media_id == expected_id
        and media.provenance.execution_id == f"H3DIRECT-{str(plan)[:24].upper()}",
        "media identity does not match the original provider plan",
    )
    execution = project / ".vscs" / "production_execution"
    root = execution / "ap2_h3_multi_anchor_qualification" / stem
    claim_path = execution / "h3_multi_anchor_launch_claims" / f"{stem}.json"
    claim, claim_sha = _read(project, claim_path)
    authorized, authorized_sha = _read(project, root / "authorized.json")
    outcome, outcome_sha = _read(project, root / "outcome.json")
    technical, technical_sha = _read(project, root / "technical.json")
    qc, qc_sha = _read(project, root / "temporal_qc.json")
    graph, graph_sha = _read(project, root / "workflow.live-authorized.json")
    report = authorized["report"]
    predecessor = authorized["predecessor"]
    final = technical["final"]
    native = technical["native"]
    provider = technical["provider"]
    _require(
        claim["state"] == "launch_claimed"
        and claim["task_id"] == report["task_id"] == task.task_id
        and claim["execution_profile"] == authorized["execution_profile"] == "production"
        and claim["provider_profile_id"] == report["provider_profile_id"] == "minimax-h3-ref2va-v1"
        and claim["plan_fingerprint"] == report["plan_fingerprint"] == plan
        and claim["package_fingerprint"] == report["package_fingerprint"] == package
        and report["provider_profile_fingerprint"] == attrs.get("provider_profile_fingerprint")
        and authorized["task_authority"] == fingerprint
        and authorized["approved_media"] is False
        and report["shot_id"] == task.shot_id
        and report["provider_id"] == media.provenance.provider_id
        and report["execution_adapter_id"] == media.provenance.workflow_id
        and report["plan_id"] == media.provenance.provider_job_id
        and claim["trajectory_review_fingerprint"]
        == predecessor["trajectory_review_fingerprint"]
        == trajectory
        and claim["predecessor_claim_sha256"]
        == _sha(project, execution / "h3_corrective_launch_claims" / f"{stem}.json"),
        "launch claim or authorization does not match current task and media",
    )
    _require(
        outcome["state"] == "generated_pending_visual_qc"
        and outcome["approved"] is False
        and outcome["media_id"] == media.media_id
        and outcome["technical"] == technical
        and final["sha256"] == media.file.checksum_sha256
        and _is_hash(final["sha256"])
        and final["byte_count"] == media.file.size_bytes
        and [final["frame_count"]] == report["governed_frame_counts"]
        and [native["frame_count"]] == report["native_frame_counts"]
        and str(final["frame_count"])
        == attrs.get("verified_final_frames")
        == meta.get("frame_count")
        and final["frames_per_second"] == native["frames_per_second"] == 24
        and (final["width"], final["height"])
        == (authorized["resolution"]["target_width"], authorized["resolution"]["target_height"])
        and (native["width"], native["height"])
        == (
            authorized["resolution"]["native_width_expected"],
            authorized["resolution"]["native_height_expected"],
        )
        and native["sha256"] == provider["output_sha256"]
        and provider["resolution_plan"] == authorized["resolution"]
        and provider["provider_id"] == media.provenance.provider_id
        and provider["trajectory_review_fingerprint"] == trajectory
        and [provider["job_id"]] == report["span_job_ids"]
        and [provider["workflow_fingerprint"]] == report["workflow_fingerprints"]
        and provider["workflow_fingerprint"] == _fingerprint(graph)
        and [provider["model_config_fingerprint"]] == report["model_config_fingerprints"]
        and [provider["prompt_fingerprint"]] == report["prompt_fingerprints"]
        and [provider["reference_slot_fingerprint"]] == report["reference_slot_fingerprints"]
        and [provider["guide_image_sha256"]] == report["guide_image_sha256s"],
        "technical outcome or provider receipt does not match authorized execution",
    )
    _require(
        qc_sha == meta.get("h3_temporal_qc_sha256")
        and meta.get("h3_temporal_qc") == qc["decision"] == "pass"
        and qc["task_id"] == task.task_id
        and qc["shot_id"] == task.shot_id
        and qc["task_authority"] == authorized["task_authority"]
        and qc["media_id"] == media.media_id
        and qc["media_sha256"] == final["sha256"]
        and qc["plan_fingerprint"] == plan
        and qc["h3_trajectory_review_fingerprint"] == trajectory
        and qc["approved_media"] is False
        and qc["watched_full_clip"] is True
        and isinstance(qc["reviewer"], str)
        and bool(qc["reviewer"].strip())
        and isinstance(qc["notes"], str)
        and bool(qc["notes"].strip())
        and set(qc["checks"])
        == {key for key, _ in H3MultiAnchorQualificationService.temporal_criteria}
        and all(value is True for value in qc["checks"].values()),
        "passed temporal QC is missing, changed or bound to different authority",
    )
    proposal = predecessor["proposal_fingerprint"]
    _require(_is_hash(proposal), "invalid trajectory proposal identity")
    review, review_sha = _read(
        project, execution / "ap2_h3_trajectory_review" / proposal / "review.json"
    )
    _require(
        review_sha == predecessor["review_sha256"]
        and review["decision"] == "composition_proposal_accepted"
        and review["proposal_fingerprint"] == proposal
        and review["reviewed_all_anchors"] is True
        and review["task_id"] == task.task_id
        and review["shot_id"] == task.shot_id
        and _fingerprint(
            {"policy": RECOVERY_KIND, "proposal": proposal, "review_sha256": review_sha}
        )
        == trajectory,
        "approved composition review no longer matches original trajectory",
    )
    _require(
        _sha(project, project / media.file.relative_path)
        == _sha(project, project / final["relative_path"])
        == final["sha256"],
        "managed video or original assembled video bytes changed",
    )
    # Atomically persist the proven original authority and evidence hashes together.
    return (
        ("authority_fingerprint", authorized["task_authority"]),
        ("authority_binding_recovery", "ap2_media_01_multi_anchor_v1"),
        ("authority_binding_claim_sha256", claim_sha),
        ("authority_binding_authorized_sha256", authorized_sha),
        ("authority_binding_technical_sha256", technical_sha),
        ("authority_binding_outcome_sha256", outcome_sha),
        ("authority_binding_temporal_qc_sha256", qc_sha),
        ("authority_binding_workflow_sha256", graph_sha),
        ("authority_binding_trajectory_review_sha256", review_sha),
    )


def recover_selected_h3_authority(
    project: Path, completion: ProductionTaskCompletionReconciliationService, task_id: str
) -> bool:
    """Only invoked by explicit Reconcile Task Completion; no generation or approval.

    Normal reconciliation re-assesses after this repair. Existing nonempty or
    conflicting bindings, other providers, non-eligible tasks and incomplete
    selections remain blocked by the unchanged generic completion gate.
    """
    assessment = completion.assess(task_id)
    task = assessment.task
    if (
        task.state not in {ProductionTaskState.READY, ProductionTaskState.RUNNING}
        or len(assessment.requirements) != 1
        or len(assessment.findings) != 1
        or assessment.findings[0].code != "production-authority-fingerprint-mismatch"
    ):
        return False
    selections = completion.selections.list_for_task(task_id)
    if len(selections) != 1:
        return False
    selection = selections[0]
    media = completion.media.get(selection.selected_media_id)
    if media is None:
        return False
    attrs = dict(media.provenance.attributes)
    if "authority_fingerprint" in attrs or attrs.get("recovery_kind") != RECOVERY_KIND:
        return False
    try:
        binding = _verified_binding(project.resolve(), task, media)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ProductionExecutionError(
            "AP2-MEDIA-01 authority recovery blocked: missing or invalid persisted evidence"
        ) from exc
    _require(
        not set(attrs).intersection(key for key, _ in binding),
        "existing recovery provenance cannot be overwritten",
    )
    _require(
        completion.lifecycle.require(task_id) == task
        and completion.media.get(media.media_id) == media
        and completion.selections.list_for_task(task_id) == selections,
        "task, media or selection changed during verification",
    )
    completion.media.save(
        replace(
            media,
            provenance=replace(
                media.provenance, attributes=(*media.provenance.attributes, *binding)
            ),
        )
    )
    return True
