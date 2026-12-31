"""AP2-MOTION-04: one separately claimed execution of an approved trajectory proposal.

The existing H3 preflight, payload guard, renderer, normalization, resource
sampling and media lifecycle are reused. The ordinary single-guide compiler
cannot execute this authority and older launch/evidence files remain immutable.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from vscs.application.production_execution import (
    ProductionExecutionError,
    ProviderExecutionReadiness,
)
from vscs.application.production_execution.package_compilation import CompiledProductionPackage
from vscs.application.production_tasks import ProductionTask
from vscs.domain.generated_media import GeneratedMedia

from .h3_adaptive_tracking import ADAPTIVE, LEGACY_ADAPTIVE
from .h3_controlled_qualification import (
    H3ControlledQualificationService,
    H3QualificationPreparation,
    H3QualificationResult,
    _write_once,
)
from .h3_corrective_qualification import (
    TEMPORAL_CRITERIA,
    H3CorrectiveQualificationService,
    _read,
    _sha,
)
from .h3_motion_contract import TRACK_RULE
from .h3_temporal_analysis import ReviewInputs
from .h3_tracking_guides import TRACK_FRAMES, TRACK_POLICY
from .h3_trajectory_review import (
    POLICY,
    H3TrajectoryProposal,
    H3TrajectoryReviewService,
    MultiAnchorEvidence,
)
from .ltx25_keyframe_backend import LocalComfyUIProductionExecutionBackend
from .minimax_h3_automated_execution import MiniMaxH3AutomatedExecutionService
from .minimax_h3_comfyui_provider import (
    LiveMiniMaxH3ComfyUISpanProvider,
    MiniMaxH3ComfyUICompiledJob,
    MiniMaxH3ComfyUIWorkflowCompiler,
    _fingerprint,
)
from .minimax_h3_span_adapter import (
    MiniMaxH3SpanAdapterCompiler,
    MiniMaxH3SpanExecution,
    MiniMaxH3SpanExecutionPlan,
)
from .minimax_h3_span_orchestration import GovernedMiniMaxH3SpanOrchestrationService

RECOVERY_KIND = "ap2_motion_04_multi_anchor"


@dataclass(frozen=True, slots=True)
class ApprovedH3Trajectory:
    proposal: H3TrajectoryProposal
    root: Path
    review_sha256: str

    @property
    def fingerprint(self) -> str:
        return _fingerprint(
            {
                "policy": RECOVERY_KIND,
                "proposal": self.proposal.fingerprint,
                "review_sha256": self.review_sha256,
            }
        )

    @property
    def authority(self) -> dict[str, Any]:
        return cast(dict[str, Any], json.loads(self.proposal.authority_json))


def load_approved_trajectory(project: Path, proposal: H3TrajectoryProposal) -> ApprovedH3Trajectory:
    root = (
        project
        / ".vscs"
        / "production_execution"
        / "ap2_h3_trajectory_review"
        / proposal.fingerprint
    )
    if not root.resolve().is_relative_to(project.resolve()):
        raise ProductionExecutionError("Trajectory review escapes the current project")
    path = root / "review.json"
    review = _read(path)
    authority = json.loads(proposal.authority_json)
    if (
        any(review.get(key) != value for key, value in authority.items())
        or review.get("proposal_fingerprint") != proposal.fingerprint
        or review.get("decision") != "composition_proposal_accepted"
        or review.get("reviewed_all_anchors") is not True
        or review.get("gpu_execution_authorized") is not False
        or review.get("approved_media") is not False
        or review.get("visual_qualification") != "not_performed"
        or not str(review.get("reviewer") or "").strip()
        or not str(review.get("notes") or "").strip()
        or not str(review.get("reviewed_at") or "").strip()
        or _read(root / "workflow.review-only.json") != json.loads(proposal.workflow_json)
    ):
        raise ProductionExecutionError("Matching explicit accepted composition review is required")
    for anchor in proposal.anchors:
        source = root / anchor.filename
        if (
            not source.resolve().is_relative_to(root.resolve())
            or not source.is_file()
            or _sha(source) != anchor.sha256
            or source.read_bytes() != anchor.png
        ):
            raise ProductionExecutionError(f"Approved guide frame {anchor.frame} changed")
    return ApprovedH3Trajectory(proposal, root, _sha(path))


class MultiAnchorH3PlanCompiler(MiniMaxH3SpanAdapterCompiler):
    def __init__(
        self,
        project_directory: Path,
        approved: ApprovedH3Trajectory,
        verify: Callable[[], ApprovedH3Trajectory],
    ) -> None:
        super().__init__(project_directory)
        self.approved = approved
        self.verify = verify

    def compile(self, compiled: CompiledProductionPackage) -> MiniMaxH3SpanExecutionPlan:
        if self.verify() != self.approved:
            raise ProductionExecutionError("Approved trajectory review or predecessors changed")
        plan = super().compile(compiled)
        authority = self.approved.authority
        if (
            compiled.task_id != self.approved.proposal.task_id
            or compiled.package_fingerprint != authority["package_fingerprint"]
            or plan.fingerprint != authority["baseline_plan_fingerprint"]
            or len(plan.spans) != 1
        ):
            raise ProductionExecutionError(
                "Current H3 plan differs from accepted trajectory source"
            )
        return replace(
            plan,
            spans=(
                replace(plan.spans[0], trajectory_review_fingerprint=self.approved.fingerprint),
            ),
        )


class MultiAnchorH3WorkflowCompiler(MiniMaxH3ComfyUIWorkflowCompiler):
    """Translate ONLY the reviewed graph's image locations/output namespace."""

    def __init__(self, baseline: MiniMaxH3ComfyUIWorkflowCompiler, approved: ApprovedH3Trajectory):
        super().__init__(
            baseline.project_directory,
            comfyui_input_directory=baseline.comfyui_input_directory,
            workflow_path=baseline.workflow_path,
            seed=baseline.seed,
        )
        self.approved = approved

    def _stage(self, source: Path, job_id: str, filename: str) -> str:
        # Do not overwrite even a stale input in the distinct successor namespace.
        from .minimax_h3_comfyui_provider import _safe_filename

        target = self.comfyui_input_directory / "vscs_h3" / job_id / _safe_filename(filename)
        if not target.resolve().is_relative_to(self.comfyui_input_directory.resolve()):
            raise ProductionExecutionError("Multi-anchor staging escapes provider input directory")
        if target.exists() and _sha(target) != _sha(source):
            raise ProductionExecutionError(
                "Existing multi-anchor staged input differs; do not overwrite"
            )
        return super()._stage(source, job_id, filename)

    def compile(self, execution: MiniMaxH3SpanExecution) -> MiniMaxH3ComfyUICompiledJob:
        authority = self.approved.authority
        if (
            execution.trajectory_review_fingerprint != self.approved.fingerprint
            or execution.prompt_fingerprint != authority["prompt_fingerprint"]
            or execution.reference_slot_fingerprint != authority["reference_slot_fingerprint"]
            or execution.guide_image_sha256 != authority["opening_sha256"]
            or execution.resolution.to_dict() != authority["resolution"]
            or execution.governed_frame_count != authority["editorial_frames"]
            or execution.provider_frame_count != authority["native_frames"]
        ):
            raise ProductionExecutionError(
                "Multi-anchor workflow has stale/unapproved execution authority"
            )
        baseline = self._compile_opening_workflow(execution)
        reviewed = json.loads(self.approved.proposal.workflow_json)
        if (
            _fingerprint(reviewed) != authority["proposed_workflow_fingerprint"]
            or baseline.model_config_fingerprint != authority["model_config_fingerprint"]
        ):
            raise ProductionExecutionError("Review graph or H3 model configuration changed")
        # Baseline new-job graph must be identical to the reviewed base graph
        # after translating only the original image paths, conditioning and save path.
        comparison = copy.deepcopy(reviewed)
        additional = authority["additional_guide_bindings"]
        moving = TRACK_RULE in execution.prompt_validated_rules
        frames = TRACK_FRAMES if moving else (0, 12, 180, 359)
        if (
            authority["policy"]
            not in ((TRACK_POLICY, ADAPTIVE, LEGACY_ADAPTIVE) if moving else (POLICY,))
            or tuple(a.frame for a in self.approved.proposal.anchors) != frames
            or tuple(row["frame"] for row in additional) != frames[1:]
        ):
            raise ProductionExecutionError("Unexpected approved H3 guide frames")
        for row in additional:
            comparison.pop(row["load_image_node"])
            comparison.pop(row["add_guide_node"])
        comparison["126"]["inputs"]["conditioning"] = ["144", 0]
        comparison["92"]["inputs"]["filename_prefix"] = baseline.filename_prefix
        for node, item in baseline.workflow.items():
            if isinstance(item, dict) and item.get("class_type") == "LoadImage":
                original = comparison[node]["inputs"]["image"]
                new = item["inputs"]["image"]
                # Namespace change only, preserve exact original leaf names.
                if Path(original).name != Path(new).name:
                    raise ProductionExecutionError(
                        "Approved reference or opening input name changed"
                    )
                comparison[node]["inputs"]["image"] = new
        if comparison != baseline.workflow:
            raise ProductionExecutionError(
                "Live baseline differs from reviewed sampler, prompt or wiring"
            )

        workflow = copy.deepcopy(reviewed)
        workflow["92"]["inputs"]["filename_prefix"] = baseline.filename_prefix
        for node, item in baseline.workflow.items():
            if isinstance(item, dict) and item.get("class_type") == "LoadImage":
                workflow[node]["inputs"]["image"] = item["inputs"]["image"]
        staged = list(baseline.staged_input_names)
        for row, anchor in zip(additional, self.approved.proposal.anchors[1:], strict=True):
            source = self.approved.root / anchor.filename
            if (
                _sha(source) != anchor.sha256
                or source.read_bytes() != anchor.png
                or row["sha256"] != anchor.sha256
                or row["frame"] != anchor.frame
            ):
                raise ProductionExecutionError(
                    "Accepted timeline guide bytes changed before staging"
                )
            name = self._stage(source, execution.job_id, anchor.filename)
            staged.append(name)
            workflow[row["load_image_node"]]["inputs"]["image"] = name
        self._require_isolated_payload(workflow, execution, tuple(staged))
        if self._model_config_fingerprint(workflow) != baseline.model_config_fingerprint:
            raise ProductionExecutionError(
                "Multi-anchor payload changed model/sampler configuration"
            )
        return replace(
            baseline,
            workflow=workflow,
            workflow_fingerprint=_fingerprint(workflow),
            staged_input_names=tuple(staged),
        )


class H3MultiAnchorQualificationService(MultiAnchorEvidence):
    """Separate one-use claims for the original and adaptive trajectory attempts."""

    temporal_criteria = (
        *TEMPORAL_CRITERIA,
        (
            "trajectory_anchors",
            "Approved frame 0, 12, 180 and 359 compositions and between-anchor continuity match; no connector exposure or viewpoint drift.",
        ),
    )
    qualification_stage = "AP2-MOTION-04"

    def __init__(
        self,
        service: MiniMaxH3AutomatedExecutionService,
        backend: LocalComfyUIProductionExecutionBackend,
        task_id: str,
        *,
        adaptive: bool = False,
    ) -> None:
        super().__init__(service, backend)
        self.task_id = task_id
        self._baseline = service
        self.adaptive = adaptive
        self.kind = "ap3_auto24_adaptive" if adaptive else RECOVERY_KIND
        self._prior = (MultiAnchorEvidence if adaptive else H3CorrectiveQualificationService)(
            service, backend
        )
        self._trajectory = H3TrajectoryReviewService(service, backend, adaptive=adaptive)
        self._active = False
        self.approved = self._load_approval()
        if self.approved.authority["policy"] in (TRACK_POLICY, ADAPTIVE, LEGACY_ADAPTIVE):
            self.temporal_criteria = (
                *TEMPORAL_CRITERIA,
                (
                    "trajectory_anchors",
                    "Check frames 0, 96, 192, 288 and 359 and every interval. Maintain scale and separation. Confirm visible rightward movement through the final three seconds without a freeze."
                    if self.approved.authority["policy"] == ADAPTIVE
                    else "Compare frames 0, 96, 192, 288 and 359 and all intervals. Entire hull and planet remain separate at steady scale, with rightward tracking and a closing hold.",
                ),
            )
        original_provider = getattr(service.orchestrator, "provider", None)
        if (
            not isinstance(service.orchestrator, GovernedMiniMaxH3SpanOrchestrationService)
            or not isinstance(original_provider, LiveMiniMaxH3ComfyUISpanProvider)
            or not isinstance(service.workflow_compiler, MiniMaxH3ComfyUIWorkflowCompiler)
        ):
            raise ProductionExecutionError(
                "Multi-anchor execution requires the existing authenticated H3 route"
            )
        # Scope the new compilers and guards to this qualification. The normal
        # provider route remains single-guide and still sees the original claim.
        scoped = copy.copy(service)
        orchestrator = copy.copy(service.orchestrator)
        provider = copy.copy(original_provider)
        adapter = MultiAnchorH3PlanCompiler(
            service.project_directory, self.approved, self._load_approval
        )
        compiler = MultiAnchorH3WorkflowCompiler(service.workflow_compiler, self.approved)
        provider.compiler = compiler
        provider.submission_guard = None
        provider._terminal_provider_job = False
        orchestrator.provider = provider
        orchestrator.adapter = adapter
        orchestrator.submission_guard = None
        scoped.plan_compiler = adapter
        scoped.workflow_compiler = compiler
        scoped.orchestrator = orchestrator
        self.service = scoped

    def _correction_claim(self, task_id: str) -> Path:
        if not self.adaptive:
            return super()._correction_claim(task_id)
        original = self.backend._h3_claim_path(task_id, "production")
        return original.parent.parent / "h3_adaptive_launch_claims" / original.name

    def _root(self, task_id: str, *, corrective: bool) -> Path:
        if not corrective or not self.adaptive:
            return super()._root(task_id, corrective=corrective)
        claim = self._correction_claim(task_id)
        return claim.parent.parent / "ap3_h3_adaptive_qualification" / claim.stem

    def _load_approval(self) -> ApprovedH3Trajectory:
        task = self._ready_task(self.task_id)
        successor_media_id = None
        claim = self._correction_claim(task.task_id)
        if claim.exists():
            outcome = self._root(task.task_id, corrective=True) / "outcome.json"
            if outcome.exists():
                successor, _, authorized, successor_technical = self._media_for_review(
                    task, corrective=True
                )
                if dict(successor.provenance.attributes).get("recovery_kind") != self.kind:
                    raise ProductionExecutionError(
                        "Trajectory candidate has incorrect multi-anchor provenance"
                    )
                successor_media_id = successor.media_id
            elif not self._active:
                raise ProductionExecutionError(
                    "Multi-anchor launch is unresolved; inspect evidence, never retry"
                )
        # Only previously launched media may use the old stationary close.
        legacy = False
        if self.adaptive and successor_media_id is not None:
            bindings = authorized.get("predecessor", {}).get("approved_guide_bindings", [])
            if len(bindings) != 4 or not all(
                isinstance(row, dict) and row.get("sha256") for row in bindings
            ):
                raise ProductionExecutionError("Missing adaptive guide identity")
            legacy = bindings[-1]["sha256"] == bindings[-2]["sha256"]
        proposal = self._trajectory.prepare(
            task.task_id, successor_media_id=successor_media_id, legacy=legacy
        )
        approved = load_approved_trajectory(self.backend.project_directory, proposal)
        if successor_media_id is not None:
            predecessor = authorized.get("predecessor", {})
            if (
                predecessor.get("trajectory_review_fingerprint") != approved.fingerprint
                or predecessor.get("review_sha256") != approved.review_sha256
                or _read(claim).get("trajectory_review_fingerprint") != approved.fingerprint
                or _read(claim).get("predecessor_claim_sha256")
                != _sha(self._prior._correction_claim(task.task_id))
                or successor_technical.get("provider", {}).get("trajectory_review_fingerprint")
                != approved.fingerprint
                or _fingerprint(
                    _read(
                        self._root(task.task_id, corrective=True) / "workflow.live-authorized.json"
                    )
                )
                != authorized["report"]["workflow_fingerprints"][0]
            ):
                raise ProductionExecutionError(
                    "Trajectory candidate no longer matches accepted trajectory evidence"
                )
        return approved

    def _task(self, task_id: str) -> ProductionTask:
        if task_id != self.task_id or self._correction_claim(task_id).exists():
            raise ProductionExecutionError(
                "Multi-anchor launch claim already exists or task changed; no retry"
            )
        task = self._ready_task(task_id)
        if self.backend.execution_jobs.list_for_task(task_id):
            raise ProductionExecutionError(
                "Other provider execution evidence blocks multi-anchor launch"
            )
        return task

    def _prepare(self, task_id: str) -> H3QualificationPreparation:
        prepared = H3ControlledQualificationService._prepare(self, task_id)
        task = self._task(task_id)
        approved = self._load_approval()
        if approved != self.approved:
            raise ProductionExecutionError("Accepted composition review changed")
        report = prepared.report
        _, _, prior_auth, technical = self._prior._media_for_review(task, corrective=True)
        provider = getattr(self._baseline.orchestrator, "provider", None)
        if not isinstance(provider, LiveMiniMaxH3ComfyUISpanProvider):
            raise ProductionExecutionError("Authenticated H3 provider receipt required")
        original = H3CorrectiveQualificationService(self._baseline, self.backend)
        sources = [(original, False), (original, True)]
        if self.adaptive:
            sources.append((self._prior, True))
        for reader, corrective in sources:
            _, _, prior_authorized, prior_technical = reader._media_for_review(
                task, corrective=corrective
            )
            receipt = prior_technical["provider"]
            prior_job = prior_authorized["report"]["span_job_ids"][0]
            native = (
                prepared.output_directory / prior_technical["native"]["relative_path"]
            ).resolve()
            submission = _read(provider.evidence_root / f"{prior_job}.submission.json")
            if (
                receipt != _read(provider.evidence_root / f"{prior_job}.json")
                or submission.get("job_id") != prior_job
                or not receipt.get("prompt_id")
                or submission.get("prompt_id") != receipt["prompt_id"]
                or submission.get("endpoint") != self.service.endpoint
                or submission.get("workflow_fingerprint") != receipt.get("workflow_fingerprint")
                or not native.is_relative_to(prepared.output_directory)
                or Path(receipt.get("output_path", "")).resolve() != native
                or not native.is_file()
                or _sha(native) != prior_technical["native"]["sha256"]
                or receipt.get("output_sha256") != prior_technical["native"]["sha256"]
            ):
                raise ProductionExecutionError(
                    "Earlier authenticated H3 provider receipt or native output changed"
                )

        old = prior_auth["report"]
        fresh = json.loads(json.dumps(asdict(report), default=str))
        stable = (
            "task_id",
            "shot_id",
            "package_fingerprint",
            "reference_slot_fingerprints",
            "model_config_fingerprints",
            "provider_profile_id",
            "provider_profile_fingerprint",
            "execution_adapter_id",
            "governed_frame_counts",
            "native_frame_counts",
            "provider_id",
            "prompt_fingerprints",
            "prompt_validation_fingerprints",
            "guide_image_sha256s",
        )
        if (
            any(fresh.get(key) != old.get(key) for key in stable)
            or any(
                fresh.get(key) == old.get(key)
                for key in ("plan_id", "plan_fingerprint", "span_job_ids", "workflow_fingerprints")
            )
            or prior_auth["resolution"] != report.resolution.to_dict()
        ):
            raise ProductionExecutionError(
                "Multi-anchor run must change only authorized conditioning and attempt identity"
            )
        store = self.backend.provider_production_adoptions
        previous = store.readiness_for(task_id, "production")
        adoption = store.adoption_for(task_id, "production")
        if (
            previous is None
            or adoption is None
            or not previous.ready_to_execute
            or previous.provider_plan_fingerprint != old["plan_fingerprint"]
            or previous.package_fingerprint != report.package_fingerprint
            or adoption.readiness_fingerprint != previous.fingerprint
            or adoption.state != "generated_pending_visual_qc"
            or adoption.approved_by is not None
            or not adoption.final_path
            or Path(adoption.final_path).resolve()
            != (self.backend.project_directory / technical["final"]["relative_path"]).resolve()
            or adoption.final_frame_count != report.governed_frame_counts[0]
        ):
            raise ProductionExecutionError(
                "Current corrective predecessor adoption is not eligible"
            )
        binding = {
            "trajectory_review_fingerprint": approved.fingerprint,
            "proposal_fingerprint": approved.proposal.fingerprint,
            "review_path": str(approved.root / "review.json"),
            "review_sha256": approved.review_sha256,
            "approved_guide_bindings": approved.authority["additional_guide_bindings"],
            "predecessors": approved.authority["predecessors"],
            "previous_readiness": previous.to_dict(),
            "previous_adoption": adoption.to_dict(),
        }
        return replace(
            prepared,
            predecessor=json.dumps(binding, sort_keys=True),
            phrase=f"AUTHORIZE ONE H3 ADAPTIVE GPU RUN {uuid4().hex}"
            if self.adaptive
            else f"AUTHORIZE ONE H3 MULTI-ANCHOR GPU RUN {uuid4().hex}",
            multi_anchor=True,
        )

    def screening_inputs(self, task_id: str, media_id: str, checksum: str) -> ReviewInputs:
        inputs = super().screening_inputs(task_id, media_id, checksum)
        if self.approved.authority["policy"] in (TRACK_POLICY, ADAPTIVE, LEGACY_ADAPTIVE):
            return replace(
                inputs,
                continuous=self.approved.authority["policy"] == ADAPTIVE,
                travel=self.approved.authority["tracking"][-1]["advance_px"],
            )
        return inputs

    def _claim(self, task: ProductionTask, readiness: ProviderExecutionReadiness) -> Path:
        path = self._correction_claim(task.task_id)
        try:
            _write_once(
                path,
                {
                    "schema_version": "1.0",
                    "task_id": task.task_id,
                    "execution_profile": "production",
                    "provider_profile_id": readiness.provider_profile_id,
                    "package_fingerprint": readiness.package_fingerprint,
                    "plan_fingerprint": readiness.provider_plan_fingerprint,
                    "state": "launch_claimed",
                    "trajectory_review_fingerprint": self.approved.fingerprint,
                    "predecessor_claim_sha256": _sha(self._prior._correction_claim(task.task_id)),
                },
            )
        except FileExistsError as exc:
            raise ProductionExecutionError(
                "Multi-anchor claim already exists; never retry"
            ) from exc
        self._active = True
        return path

    def _execution_root(self, claim: Path, prepared: H3QualificationPreparation) -> Path:
        return self._root(prepared.report.task_id, corrective=True)

    def _before_provider(self, task: ProductionTask, readiness: ProviderExecutionReadiness) -> None:
        root = self._root(task.task_id, corrective=True)
        authorized = _read(root / "authorized.json")
        compiled = self.service._compiled_for_task(task.task_id)
        plan = self.service.plan_compiler.compile(compiled)
        if plan.fingerprint != readiness.provider_plan_fingerprint or len(plan.spans) != 1:
            raise ProductionExecutionError("Authorized multi-anchor plan changed before submission")
        job = self.service.workflow_compiler.compile(plan.spans[0])
        if (
            job.workflow_fingerprint != authorized["report"]["workflow_fingerprints"][0]
            or job.model_config_fingerprint != authorized["report"]["model_config_fingerprints"][0]
            or job.job_id != authorized["report"]["span_job_ids"][0]
        ):
            raise ProductionExecutionError("Authorized live graph changed before submission")
        _write_once(root / "workflow.live-authorized.json", job.workflow)

    def _temporal_review_provenance(self) -> dict[str, str]:
        return {"h3_trajectory_review_fingerprint": self.approved.fingerprint}

    def _recovery_kind(self, prepared: H3QualificationPreparation) -> str:
        return self.kind

    def _verify_extension_receipt(
        self,
        prepared: H3QualificationPreparation,
        evidence: dict[str, object],
        submission: dict[str, object],
    ) -> None:
        if (
            evidence.get("trajectory_review_fingerprint") != self.approved.fingerprint
            or submission.get("trajectory_review_fingerprint") != self.approved.fingerprint
        ):
            raise ProductionExecutionError(
                "Provider receipt lacks the authorized trajectory review binding"
            )
        graph = _read(
            self._root(prepared.report.task_id, corrective=True) / "workflow.live-authorized.json"
        )
        if _fingerprint(graph) != prepared.report.workflow_fingerprints[0]:
            raise ProductionExecutionError("Authorized live workflow evidence changed")
        names = evidence.get("staged_input_names")
        if not isinstance(names, list) or tuple(
            Path(str(i)).name for i in names[-len(self.approved.proposal.anchors) + 1 :]
        ) != tuple(anchor.filename for anchor in self.approved.proposal.anchors[1:]):
            raise ProductionExecutionError("Provider receipt lacks exact approved timeline inputs")

    def execute(
        self,
        prepared: H3QualificationPreparation,
        phrase: str,
        *,
        on_phase: Callable[[str], None] | None = None,
    ) -> H3QualificationResult:
        try:
            return super().execute(prepared, phrase, on_phase=on_phase)
        finally:
            self._active = False

    def review_target(self, task_id: str) -> tuple[GeneratedMedia, Path, bool]:
        if task_id != self.task_id or not self._correction_claim(task_id).exists():
            raise ProductionExecutionError("No multi-anchor candidate exists for temporal review")
        if self._load_approval() != self.approved:
            raise ProductionExecutionError("Multi-anchor review authority changed")
        return super().review_target(task_id)
