"""AP2-MOTION-03: review-only multiframe H3 composition conditioning.

The proposed image anchors are bounded 2D composition proxies, not a recovered
3D trajectory or a guarantee of physical camera travel. There is deliberately
no provider submission, live claim, adoption or execution method here.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from PIL import Image, ImageOps

from vscs.application.production_execution import ProductionExecutionError
from vscs.domain.generated_media import GeneratedMediaKind, GeneratedMediaState

from .h3_adaptive_tracking import (
    ADAPTIVE,
    LEGACY_ADAPTIVE,
    adaptive_guides,
    validate_continuous_close,
)
from .h3_controlled_qualification import _write_once
from .h3_corrective_qualification import H3CorrectiveQualificationService, _read, _sha
from .h3_motion_contract import MOTION_RULE, TRACK_RULE
from .h3_review_history import Decision, append_revision, decision_lock, review_history, review_root
from .h3_tracking_guides import TRACK_POLICY, tracking_guides
from .ltx25_keyframe_backend import LocalComfyUIProductionExecutionBackend
from .minimax_h3_automated_execution import MiniMaxH3AutomatedExecutionService
from .minimax_h3_comfyui_provider import (
    MiniMaxH3ComfyUICompiledJob,
    MiniMaxH3ComfyUIWorkflowCompiler,
    _fingerprint,
)
from .minimax_h3_span_adapter import MiniMaxH3SpanExecution

POLICY = "h3-review-only-fixed-view-composition-proxies-v1"
CLOSING_SCALE_PERMILLE = 1160


@dataclass(frozen=True, slots=True)
class H3TrajectoryAnchor:
    frame: int
    scale_permille: int
    png: bytes
    sha256: str

    @property
    def filename(self) -> str:
        return f"frame-{self.frame:06d}-{self.sha256[:12]}.png"

    def metadata(self) -> dict[str, object]:
        return {
            "frame": self.frame,
            "seconds": self.frame / 24,
            "scale_permille": self.scale_permille,
            "sha256": self.sha256,
            "filename": self.filename,
        }


@dataclass(frozen=True, slots=True)
class H3TrajectoryProposal:
    task_id: str
    authority_json: str
    workflow_json: str
    anchors: tuple[H3TrajectoryAnchor, ...]

    @property
    def fingerprint(self) -> str:
        return _fingerprint(
            {
                "authority": json.loads(self.authority_json),
                "workflow": json.loads(self.workflow_json),
                "anchors": [anchor.metadata() for anchor in self.anchors],
            }
        )

    def label(self) -> str:
        authority = json.loads(self.authority_json)
        moving = authority["policy"] == TRACK_POLICY
        title = (
            "AP3-AUTO-24B"
            if authority["policy"] == ADAPTIVE
            else "AP3-AUTO-24"
            if authority["policy"] == LEGACY_ADAPTIVE
            else "AP3-AUTO-23"
            if moving
            else "AP2-MOTION-03"
        )
        return (
            f"{title} — REVIEW ONLY, no provider execution\n"
            f"Task: {self.task_id} | Shot: {authority['shot_id']}\n"
            f"Proposal: {self.fingerprint}\n"
            f"Current package: {authority['package_fingerprint']}\n"
            f"Rejected corrective plan: {authority['baseline_plan_fingerprint']}\n"
            f"Baseline workflow: {authority['baseline_workflow_fingerprint']}\n"
            f"Proposed workflow: {authority['proposed_workflow_fingerprint']}\n"
            f"Opening SHA-256: {authority['opening_sha256']}\n"
            f"Unchanged model/seed fingerprint: {authority['model_config_fingerprint']}\n"
            f"Unchanged direct reference slots: {authority['reference_slot_fingerprint']}\n"
            f"Editorial/native: {authority['editorial_frames']}/{authority['native_frames']} frames at 24 fps\n"
            f"Guide canvas: {authority['native_width']}x{authority['native_height']} (expected native)\n"
            f"Original opening and all canonical reference inputs remain unchanged. {len(self.anchors) - 1} additional stills "
            "are proposed only as timeline composition constraints; they do not prove physical travel "
            "or eliminate between-anchor drift. GPU memory fit and visual compliance remain unverified.\n"
            "Original and corrective launch claims remain permanent. No media approval or generation."
        )


def _encode_png(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _anchors(
    execution: MiniMaxH3SpanExecution,
    opening: bytes,
    *,
    adaptive: bool = False,
    legacy: bool = False,
    measurements: list[dict[str, object]] | None = None,
) -> tuple[H3TrajectoryAnchor, ...]:
    if hashlib.sha256(opening).hexdigest() != execution.guide_image_sha256:
        raise ProductionExecutionError("Opening guide checksum changed before trajectory proposal")
    moving = TRACK_RULE in execution.prompt_validated_rules
    if moving:
        refs = execution.reference_slots
        prompt = execution.positive_prompt.casefold()
        if (
            MOTION_RULE in execution.prompt_validated_rules
            or len(refs) != 2
            or not refs[0].asset_id.startswith("CAP-PLN-")
            or not refs[1].asset_id.startswith("CAP-SHP-")
            or "bow pointing screen right" not in prompt
            or "track alongside at a steady distance with the entire hull and the distant planet disc inside the wide frame through the closing hold"
            not in prompt
            or (execution.resolution.native_width, execution.resolution.native_height) != (608, 352)
        ):
            raise ProductionExecutionError(
                "Tracking requires a wide rightward parallel hold with planet then ship references at 608 by 352"
            )
    last = execution.governed_frame_count - 1
    if (
        (not moving and MOTION_RULE not in execution.prompt_validated_rules)
        or execution.sequence_number != 1
        or execution.global_start_frame != 0
        or execution.guide_frame_idx != 0
        or execution.guide_source_kind != "shot_opening_authority"
        or execution.governed_frame_count != 360
        or execution.provider_frame_count != 362
        or (execution.resolution.target_width, execution.resolution.target_height) != (1280, 720)
        or (not moving and len({slot.asset_id for slot in execution.reference_slots}) != 1)
        or (
            not moving
            and any(not slot.asset_id.startswith("CAP-PRP-") for slot in execution.reference_slots)
        )
    ):
        raise ProductionExecutionError(
            "Tracking requires one 360/362-frame shot with approved frame zero"
            if moving
            else "AP2-MOTION-03 is limited to the qualified full-shot 360/362-frame push-in"
        )
    width, height = execution.resolution.native_width, execution.resolution.native_height
    try:
        with Image.open(io.BytesIO(opening)) as decoded:
            if decoded.size != (
                execution.resolution.target_width,
                execution.resolution.target_height,
            ):
                raise ProductionExecutionError(
                    "Opening must match approved governed delivery dimensions"
                )
            if getattr(decoded, "n_frames", 1) != 1:
                raise ProductionExecutionError("Opening guide must be a single still")
            native = ImageOps.fit(decoded.convert("RGB"), (width, height), Image.Resampling.BICUBIC)
    except (OSError, ValueError) as exc:
        raise ProductionExecutionError("Cannot decode approved opening still") from exc

    # Frame zero is only a display proxy. Existing production guide stays byte
    # for byte unchanged in the baseline graph. At frame 12 constrain the
    # early drift; use frame 180 and the last editorial frame (not native tail).
    result: list[H3TrajectoryAnchor] = []
    if moving:
        try:
            if adaptive and not legacy:
                validate_continuous_close(execution.positive_prompt)
            guides = adaptive_guides(native, legacy=legacy) if adaptive else tracking_guides(native)
            for frame, still, metrics in guides:
                if measurements is not None:
                    measurements.append(metrics)
                png = _encode_png(still)
                result.append(H3TrajectoryAnchor(frame, 1000, png, hashlib.sha256(png).hexdigest()))
        except ValueError as exc:
            raise ProductionExecutionError(f"Tracking layout blocked — {exc}") from exc
        return tuple(result)
    for frame in (0, 12, 180, last):
        scale = 1000 + round((CLOSING_SCALE_PERMILLE - 1000) * frame / last)
        crop_w, crop_h = width * 1000 / scale, height * 1000 / scale
        left, top = (width - crop_w) / 2, (height - crop_h) / 2
        # Same source pixels, no rotation, mirroring, asset editing, novel
        # visible surfaces or generated content. Review all margins explicitly.
        rendered = native.resize(
            (width, height), Image.Resampling.BICUBIC, box=(left, top, left + crop_w, top + crop_h)
        )
        png = _encode_png(rendered)
        result.append(H3TrajectoryAnchor(frame, scale, png, hashlib.sha256(png).hexdigest()))
    return tuple(result)


def _inputs(workflow: dict[str, Any], node: str, kind: str) -> dict[str, Any]:
    item = workflow.get(node)
    if (
        not isinstance(item, dict)
        or item.get("class_type") != kind
        or not isinstance(item.get("inputs"), dict)
    ):
        raise ProductionExecutionError(f"Unexpected H3 trajectory baseline node {node}")
    return cast(dict[str, Any], item["inputs"])


def compile_trajectory_proposal(
    *,
    task_id: str,
    shot_id: str,
    package_fingerprint: str,
    baseline_plan_fingerprint: str,
    execution: MiniMaxH3SpanExecution,
    baseline: MiniMaxH3ComfyUICompiledJob,
    opening: bytes,
    predecessor_links: tuple[dict[str, str], ...],
    adaptive: bool = False,
    legacy: bool = False,
) -> H3TrajectoryProposal:
    """Compile actual chained native AddGuide wiring, isolated from live execution."""
    measurements: list[dict[str, object]] = []
    anchors = _anchors(
        execution, opening, adaptive=adaptive, legacy=legacy, measurements=measurements
    )
    moving = TRACK_RULE in execution.prompt_validated_rules
    if adaptive and (not moving or len(predecessor_links) != 3):
        raise ProductionExecutionError(
            "Adaptive tracking requires three rejected predecessors and orbital tracking"
        )
    policy = (
        (LEGACY_ADAPTIVE if legacy else ADAPTIVE)
        if adaptive
        else TRACK_POLICY
        if moving
        else POLICY
    )
    if (
        baseline.job_id != execution.job_id
        or _fingerprint(baseline.workflow) != baseline.workflow_fingerprint
    ):
        raise ProductionExecutionError("Stale or mismatched baseline H3 workflow")
    workflow: dict[str, Any] = copy.deepcopy(baseline.workflow)
    reference = _inputs(workflow, "136", "MiniMaxH3ReferenceToVideo")
    guide = _inputs(workflow, "144", "MiniMaxH3AddGuide")
    guider = _inputs(workflow, "126", "BasicGuider")
    sampler = _inputs(workflow, "125", "SamplerCustomAdvanced")
    save = _inputs(workflow, "92", "SaveVideo")
    if (
        guide
        != {
            "frame_idx": 0,
            "positive": ["136", 0],
            "latent": ["136", 1],
            "vae": ["119", 0],
            "image": ["145", 0],
        }
        or guider.get("conditioning") != ["144", 0]
        or sampler.get("guider") != ["126", 0]
        or sampler.get("latent_image") != ["136", 1]
        or reference.get("length") != execution.provider_frame_count
        or reference.get("prompt") != ["138", 0]
        or any(
            isinstance(item, dict) and item.get("class_type") == "MiniMaxH3AddGuide"
            for key, item in workflow.items()
            if key != "144"
        )
    ):
        raise ProductionExecutionError(
            "H3 baseline is not the qualified single-opening-guide sampler route"
        )

    identity = _fingerprint(
        {
            "policy": policy,
            "task": task_id,
            "package": package_fingerprint,
            "baseline_plan": baseline_plan_fingerprint,
            "baseline_workflow": baseline.workflow_fingerprint,
            "opening": execution.guide_image_sha256,
            "predecessors": predecessor_links,
            "anchors": [anchor.metadata() for anchor in anchors],
        }
    )
    previous = "144"
    anchor_bindings = []
    for index, anchor in enumerate(anchors[1:]):
        loader, node = str(200 + index * 2), str(201 + index * 2)
        if loader in workflow or node in workflow:
            raise ProductionExecutionError("Reserved trajectory node IDs conflict with baseline")
        # Review-only path intentionally not staged into the real ComfyUI
        # input directory. Never replay this exported graph as a live job.
        path = f"vscs_h3_trajectory_review/{identity[:24]}/{anchor.filename}"
        workflow[loader] = {"class_type": "LoadImage", "inputs": {"image": path}}
        workflow[node] = {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {
                "frame_idx": anchor.frame,
                "positive": [previous, 0],
                "latent": ["136", 1],
                "vae": ["119", 0],
                "image": [loader, 0],
            },
        }
        anchor_bindings.append(
            {
                **anchor.metadata(),
                "load_image_node": loader,
                "add_guide_node": node,
                "review_only_input": path,
                "previous_conditioning_node": previous,
            }
        )
        previous = node
    guider["conditioning"] = [previous, 0]
    save["filename_prefix"] = f"video/VSCS_H3_REVIEW_ONLY/{identity[:24]}"
    # The production sampler, duration, model/configuration, prompt, direct
    # references and original guide must be exactly the prior baseline graph.
    manifest = {
        "schema_version": "1.0",
        "policy": policy,
        "review_only": True,
        "gpu_execution_authorized": False,
        "approved_media": False,
        "task_id": task_id,
        "shot_id": shot_id,
        "package_fingerprint": package_fingerprint,
        "baseline_plan_fingerprint": baseline_plan_fingerprint,
        "baseline_workflow_fingerprint": baseline.workflow_fingerprint,
        "proposed_workflow_fingerprint": _fingerprint(workflow),
        "model_config_fingerprint": baseline.model_config_fingerprint,
        "reference_slot_fingerprint": execution.reference_slot_fingerprint,
        "direct_references": [slot.to_dict() for slot in execution.reference_slots],
        "prompt_fingerprint": execution.prompt_fingerprint,
        "opening_sha256": execution.guide_image_sha256,
        "editorial_frames": execution.governed_frame_count,
        "native_frames": execution.provider_frame_count,
        "native_width": execution.resolution.native_width,
        "native_height": execution.resolution.native_height,
        "resolution": execution.resolution.to_dict(),
        "predecessors": predecessor_links,
        "review_proxy_frame_zero": anchors[0].metadata(),
        "additional_guide_bindings": anchor_bindings,
        "frames_per_second": 24,
        "final_conditioning_node": previous,
        "construction": "centered bounded 2D composition proxies, not genuine 3D trajectory",
    }
    if moving:
        manifest["tracking"] = measurements
        manifest["construction"] = (
            "Continuous rightward motion through frame 359. Hold wide framing while easing the approach."
            if policy == ADAPTIVE
            else "Constant-scale screen-space tracking proxies with a fixed planet and closing hold"
        )
    return H3TrajectoryProposal(
        task_id,
        json.dumps(manifest, sort_keys=True, ensure_ascii=False),
        json.dumps(workflow, sort_keys=True, ensure_ascii=False),
        anchors,
    )


class MultiAnchorEvidence(H3CorrectiveQualificationService):
    def _correction_claim(self, task_id: str) -> Path:
        original = self.backend._h3_claim_path(task_id, "production")
        return original.parent.parent / "h3_multi_anchor_launch_claims" / original.name

    def _root(self, task_id: str, *, corrective: bool) -> Path:
        if not corrective:
            return super()._root(task_id, corrective=False)
        claim = self._correction_claim(task_id)
        return claim.parent.parent / "ap2_h3_multi_anchor_qualification" / claim.stem


class H3TrajectoryReviewService:
    """Verify both rejected attempts and compile/persist a no-generation proposal."""

    def __init__(
        self,
        service: MiniMaxH3AutomatedExecutionService,
        backend: LocalComfyUIProductionExecutionBackend,
        *,
        adaptive: bool = False,
    ) -> None:
        self.adaptive = adaptive
        self.service = service
        self.backend = backend
        self._previous = H3CorrectiveQualificationService(service, backend)

    def prepare(
        self, task_id: str, *, successor_media_id: str | None = None, legacy: bool = False
    ) -> H3TrajectoryProposal:
        if legacy and (not self.adaptive or not successor_media_id):
            raise ProductionExecutionError(
                "Legacy adaptive timing is available only for existing media review"
            )
        task = self._previous._ready_task(task_id)
        if not task.shot_id:
            raise ProductionExecutionError("Trajectory review requires a governed shot")
        links: list[dict[str, str]] = []
        corrective_report: dict[str, Any] = {}
        for corrective in (False, True):
            media, _, authorized, _ = self._previous._media_for_review(task, corrective=corrective)
            root = self._previous._root(task_id, corrective=corrective)
            qc_path = root / "temporal_qc.json"
            qc = _read(qc_path)
            claim = (
                self._previous._correction_claim(task_id)
                if corrective
                else self.backend._h3_claim_path(task_id, "production")
            )
            if (
                media.state is not GeneratedMediaState.REJECTED
                or qc.get("decision") != "fail"
                or qc.get("media_id") != media.media_id
                or qc.get("media_sha256") != media.file.checksum_sha256
                or qc.get("task_authority") != task.authority.fingerprint
                or qc.get("plan_fingerprint") != authorized["report"]["plan_fingerprint"]
                or qc.get("watched_full_clip") is not True
                or dict(media.technical_metadata).get("h3_temporal_qc_sha256") != _sha(qc_path)
            ):
                raise ProductionExecutionError(
                    "Both earlier H3 candidates require persisted explicit failed temporal QC"
                )
            links.append(
                {
                    "media_id": media.media_id,
                    "media_sha256": str(media.file.checksum_sha256),
                    "claim_sha256": _sha(claim),
                    "authorized_sha256": _sha(root / "authorized.json"),
                    "technical_sha256": _sha(root / "technical.json"),
                    "outcome_sha256": _sha(root / "outcome.json"),
                    "qc_sha256": _sha(qc_path),
                }
            )
            if corrective:
                corrective_report = authorized["report"]
                predecessor = authorized.get("predecessor", {})
                if (
                    any(
                        predecessor.get(key) != links[0][key]
                        for key in (
                            "media_id",
                            "media_sha256",
                            "claim_sha256",
                            "authorized_sha256",
                            "technical_sha256",
                            "outcome_sha256",
                        )
                    )
                    or predecessor.get("temporal_qc_sha256") != links[0]["qc_sha256"]
                ):
                    raise ProductionExecutionError(
                        "Corrective predecessor linkage does not match original evidence"
                    )
        if self.adaptive:
            third = MultiAnchorEvidence(self.service, self.backend)
            root = third._root(task_id, corrective=True)
            qc_path = root / "temporal_qc.json"
            if not qc_path.is_file():
                raise ProductionExecutionError(
                    "Complete Multi-Anchor Temporal QC first. Adaptive review requires a recorded motion failure."
                )
            media, _, third_auth, technical = third._media_for_review(task, corrective=True)
            qc = _read(qc_path)
            claim = third._correction_claim(task_id)
            if (
                media.state is not GeneratedMediaState.REJECTED
                or qc.get("decision") != "fail"
                or qc.get("checks", {}).get("motion") is not False
                or qc.get("media_id") != media.media_id
                or qc.get("media_sha256") != media.file.checksum_sha256
                or qc.get("task_authority") != task.authority.fingerprint
                or qc.get("plan_fingerprint") != third_auth["report"]["plan_fingerprint"]
                or qc.get("watched_full_clip") is not True
                or qc.get("approved_media") is not False
                or dict(media.technical_metadata).get("h3_temporal_qc_sha256") != _sha(qc_path)
                or _read(claim).get("predecessor_claim_sha256") != links[1]["claim_sha256"]
                or third_auth["predecessor"]["predecessors"] != links
            ):
                raise ProductionExecutionError("Verified multi-anchor motion failure required")
            links.append(
                {
                    "media_id": media.media_id,
                    "media_sha256": str(media.file.checksum_sha256),
                    "claim_sha256": _sha(claim),
                    "authorized_sha256": _sha(root / "authorized.json"),
                    "technical_sha256": _sha(root / "technical.json"),
                    "outcome_sha256": _sha(root / "outcome.json"),
                    "qc_sha256": _sha(qc_path),
                }
            )
        videos = {
            media.media_id
            for media in self.backend.media.list_for_task(task_id)
            if media.kind is GeneratedMediaKind.VIDEO
        }
        expected_videos = {link["media_id"] for link in links}
        if len(expected_videos) != len(links):
            raise ProductionExecutionError("Repeated predecessor")
        if successor_media_id is not None:
            if successor_media_id in expected_videos:
                raise ProductionExecutionError(
                    "Successor must be distinct from both rejected candidates"
                )
            expected_videos.add(successor_media_id)
        if videos != expected_videos:
            raise ProductionExecutionError("Unexpected candidate set for trajectory review")
        compiled = self.service._compiled_for_task(task_id)
        # The shadow staging root is temporary and never the real provider's
        # input directory. Reuse the actual compiler and verify fingerprints.
        compiler = self.service.workflow_compiler
        if not isinstance(compiler, MiniMaxH3ComfyUIWorkflowCompiler):
            raise ProductionExecutionError(
                "Trajectory review requires the actual H3 workflow compiler"
            )
        with TemporaryDirectory(prefix="vscs-h3-trajectory-") as staging:
            shadow = MiniMaxH3ComfyUIWorkflowCompiler(
                self.service.project_directory,
                comfyui_input_directory=Path(staging),
                workflow_path=compiler.workflow_path,
                seed=compiler.seed,
            )
            report = self.service._preflight_compiled(compiled, workflow_compiler=shadow)
            if json.loads(json.dumps(asdict(report), default=str)) != corrective_report:
                raise ProductionExecutionError(
                    "Current authority differs from the verified corrective conditioning"
                )
            plan = self.service.plan_compiler.compile(compiled)
            if (
                plan.fingerprint != report.plan_fingerprint
                or len(plan.spans) != 1
                or not report.motion_review
            ):
                raise ProductionExecutionError(
                    "Trajectory review requires the current full-shot AP2-MOTION-01 plan"
                )
            execution = plan.spans[0]
            baseline = shadow.compile(execution)
            if (
                baseline.workflow_fingerprint != report.workflow_fingerprints[0]
                or baseline.model_config_fingerprint != report.model_config_fingerprints[0]
                or (execution.guide_image_sha256,) != report.guide_image_sha256s
                or (execution.job_id,) != report.span_job_ids
                or (execution.prompt_fingerprint,) != report.prompt_fingerprints
                or (execution.reference_slot_fingerprint,) != report.reference_slot_fingerprints
            ):
                raise ProductionExecutionError("Trajectory review baseline changed during compile")
            source = Path(execution.guide_image_path).resolve()
            if not source.is_relative_to(self.service.project_directory) or not source.is_file():
                raise ProductionExecutionError("Approved local opening guide required")
            if self.adaptive:
                from .h3_multi_anchor_qualification import RECOVERY_KIND, load_approved_trajectory

                prior = compile_trajectory_proposal(
                    task_id=task_id,
                    shot_id=task.shot_id,
                    package_fingerprint=report.package_fingerprint,
                    baseline_plan_fingerprint=report.plan_fingerprint,
                    execution=execution,
                    baseline=baseline,
                    opening=source.read_bytes(),
                    predecessor_links=tuple(links[:2]),
                )
                accepted = load_approved_trajectory(self.backend.project_directory, prior)
                if (
                    dict(media.provenance.attributes).get("recovery_kind") != RECOVERY_KIND
                    or third_auth["predecessor"]["trajectory_review_fingerprint"]
                    != accepted.fingerprint
                    or third_auth["predecessor"]["review_sha256"] != accepted.review_sha256
                    or _read(claim).get("trajectory_review_fingerprint") != accepted.fingerprint
                    or qc.get("h3_trajectory_review_fingerprint") != accepted.fingerprint
                    or technical["provider"].get("trajectory_review_fingerprint")
                    != accepted.fingerprint
                    or _fingerprint(_read(root / "workflow.live-authorized.json"))
                    != third_auth["report"]["workflow_fingerprints"][0]
                ):
                    raise ProductionExecutionError(
                        "Multi-anchor review or execution evidence changed"
                    )
            return compile_trajectory_proposal(
                adaptive=self.adaptive,
                legacy=legacy,
                task_id=task_id,
                shot_id=task.shot_id,
                package_fingerprint=report.package_fingerprint,
                baseline_plan_fingerprint=report.plan_fingerprint,
                execution=execution,
                baseline=baseline,
                opening=source.read_bytes(),
                predecessor_links=tuple(links),
            )

    def claim_path(self, task_id: str) -> Path:
        original = self.backend._h3_claim_path(task_id, "production")
        folder = "h3_adaptive_launch_claims" if self.adaptive else "h3_multi_anchor_launch_claims"
        return original.parent.parent / folder / original.name

    def history(self, proposal: H3TrajectoryProposal) -> list[Decision]:
        return review_history(self.service.project_directory, proposal)

    def record_review(
        self,
        proposal: H3TrajectoryProposal,
        *,
        reviewer: str,
        notes: str,
        reviewed_all_anchors: bool,
        accepted_composition: bool,
        previous_digest: str | None = None,
        correction_reason: str = "",
    ) -> Path:
        if (
            not reviewer.strip()
            or not notes.strip()
            or reviewed_all_anchors is not True
            or type(accepted_composition) is not bool
        ):
            raise ProductionExecutionError(
                "Confirm the reviewer, inspect every guide, choose a decision and provide notes."
            )
        with decision_lock(self.claim_path(proposal.task_id)):
            fresh = self.prepare(proposal.task_id)
            if fresh != proposal or fresh.fingerprint != proposal.fingerprint:
                raise ProductionExecutionError(
                    "Trajectory authority changed. Reopen the preview and inspect the new guides."
                )
            root = review_root(self.service.project_directory, proposal)
            history = self.history(proposal)
            if (history[-1].digest if history else None) != previous_digest:
                raise ProductionExecutionError(
                    "Review changed. Reopen the preview to inspect the latest decision."
                )
            evidence: dict[str, Any] = {
                **json.loads(proposal.authority_json),
                "proposal_fingerprint": proposal.fingerprint,
                "reviewer": reviewer.strip(),
                "notes": notes.strip(),
                "reviewed_at": datetime.now(UTC).isoformat(),
                "reviewed_all_anchors": True,
                "decision": "composition_proposal_accepted"
                if accepted_composition
                else "composition_proposal_rejected",
                "gpu_execution_authorized": False,
                "approved_media": False,
                "visual_qualification": "not_performed",
            }
            if history:
                return append_revision(history[-1], evidence, root, correction_reason)
            root.mkdir(parents=True, exist_ok=False)
            for anchor in proposal.anchors:
                if hashlib.sha256(anchor.png).hexdigest() != anchor.sha256:
                    raise ProductionExecutionError("Trajectory anchor bytes changed")
                with (root / anchor.filename).open("xb") as stream:
                    stream.write(anchor.png)
            _write_once(root / "workflow.review-only.json", json.loads(proposal.workflow_json))
            _write_once(root / "review.json", evidence)
            return root / "review.json"
