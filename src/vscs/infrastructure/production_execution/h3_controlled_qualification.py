"""AP2-EXEC-01: one governed production-span attempt; never implicit media approval."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from vscs.application.production_execution import (
    ProductionExecutionError,
    ProviderExecutionReadiness,
    ProviderExecutionReadinessState,
)
from vscs.application.production_tasks import (
    ProductionTask,
    ProductionTaskState,
    ProductionTaskType,
)
from vscs.domain.generated_media import GeneratedMediaKind
from vscs.infrastructure.configuration.hardware_observation import observe_hardware

from .h3_hardware import H3HardwareReadiness
from .h3_live_acceptance_evidence import validate_h3_acceptance_output
from .ltx25_keyframe_backend import LocalComfyUIProductionExecutionBackend
from .minimax_h3_automated_execution import (
    MiniMaxH3AutomatedExecutionPreflight,
    MiniMaxH3AutomatedExecutionService,
)
from .minimax_h3_comfyui_provider import LiveMiniMaxH3ComfyUISpanProvider
from .minimax_h3_span_orchestration import FFmpegMiniMaxH3SpanNormalizer


@dataclass(frozen=True, slots=True)
class H3QualificationPreparation:
    task_authority: str
    report: MiniMaxH3AutomatedExecutionPreflight
    hardware: H3HardwareReadiness
    project: Path
    input_directory: Path
    output_directory: Path
    phrase: str
    predecessor: str = ""
    multi_anchor: bool = False

    def label(self) -> str:
        report = self.report
        resolution = report.resolution
        return (
            f"Task: {report.task_id}\nShot: {report.shot_id}\n"
            f"Project: {self.project}\nProvider: {report.provider_profile_id} / production\n"
            f"Package: {report.package_fingerprint}\nPlan: {report.plan_fingerprint}\n"
            f"Workflow: {report.workflow_fingerprints[0]}\n"
            f"Model configuration: {report.model_config_fingerprints[0]}\n"
            f"Span job: {report.span_job_ids[0]}\n"
            f"Prompt fingerprint: {report.prompt_fingerprints[0]}\n"
            f"Reference slot fingerprint: {report.reference_slot_fingerprints[0]}\n"
            f"One span: {report.governed_frame_counts[0]} editorial / "
            f"{report.native_frame_counts[0]} native frames at 24 fps\n"
            f"Expected native {resolution.native_width}x{resolution.native_height}; "
            f"delivery {resolution.target_width}x{resolution.target_height}; "
            f"{resolution.pad_left}px side padding each.\n"
            f"Input: {self.input_directory}\nOutput: {self.output_directory}\n"
            f"{self.hardware.label()}\n\n"
            "One controlled real GPU attempt only. Duration, native workload, reference "
            "authority, models and opening are unchanged. Memory fit is unverified; "
            "failure may leave an active or ambiguous provider job. No automatic retry, "
            "media approval, selection or task completion."
            + (
                "\n\nAP3-AUTO-24B — Continuous rightward tracking through frame 359, five guides. One separate attempt. Confirm travel and coverage in temporal review."
                if self.multi_anchor
                and len(json.loads(self.predecessor or "{}").get("predecessors", [])) == 3
                else "\n\nAP3-AUTO-23 — approved guides at frames 0, 96, 192, 288 and 359. Four additional image encodings. GPU/RAM fit and physical travel remain unverified."
                if self.multi_anchor
                and len(json.loads(self.predecessor or "{}").get("approved_guide_bindings", []))
                == 4
                else "\n\nAP2-MOTION-04: approved guides at frames 0, 12, 180, 359. Three additional image encodings; GPU/RAM fit is NOT established. The stills do not establish a physical 3D trajectory."
                if self.multi_anchor
                else ""
            )
            + (f"\n\nCorrective predecessor:\n{self.predecessor}" if self.predecessor else "")
            + (f"\n\n{report.motion_review}" if report.motion_review else "")
        )


@dataclass(frozen=True, slots=True)
class H3QualificationResult:
    media_id: str
    final_path: Path
    evidence_path: Path
    elapsed_seconds: float
    sample_count: int


def _write_once(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True, default=str)
        stream.write("\n")


class _ResourceSampler:
    """Best-effort sampled observation, never a claimed exact peak or memory reservation."""

    def __init__(self, endpoint: str, path: Path) -> None:
        self.endpoint = endpoint
        self.path = path
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.count = 0
        self.error: str | None = None
        self.local_peak_bytes: int | None = None
        self.endpoint_peak_bytes: int | None = None
        self.ram_peak_bytes: int | None = None

    @staticmethod
    def _peak(previous: int | None, total: int | None, free: int | None) -> int | None:
        if total is None or free is None:
            return previous
        return max(previous or 0, total - free)

    def _run(self) -> None:
        try:
            with self.path.open("x", encoding="utf-8") as stream:
                while not self.stop_event.is_set():
                    observed = observe_hardware(self.endpoint)
                    stream.write(json.dumps(asdict(observed), default=str) + "\n")
                    stream.flush()
                    self.count += 1
                    if len(observed.local.devices) == 1:
                        gpu = observed.local.devices[0]
                        self.local_peak_bytes = self._peak(
                            self.local_peak_bytes, gpu.total_bytes, gpu.free_bytes
                        )
                    if len(observed.comfyui.devices) == 1:
                        gpu = observed.comfyui.devices[0]
                        self.endpoint_peak_bytes = self._peak(
                            self.endpoint_peak_bytes, gpu.total_bytes, gpu.free_bytes
                        )
                    if observed.runtime is not None:
                        self.ram_peak_bytes = self._peak(
                            self.ram_peak_bytes,
                            observed.runtime.ram_total_bytes,
                            observed.runtime.ram_free_bytes,
                        )
                    self.stop_event.wait(2.0)
        except Exception as exc:
            self.error = str(exc)

    def finish(self) -> dict[str, object]:
        self.stop_event.set()
        self.thread.join(timeout=10)
        return {
            "samples": self.count,
            "local_sampled_peak_used_vram_bytes": self.local_peak_bytes,
            "endpoint_sampled_peak_used_vram_bytes": self.endpoint_peak_bytes,
            "endpoint_sampled_peak_used_ram_bytes": self.ram_peak_bytes,
            "sampling_error": self.error,
            "sampling_finished": not self.thread.is_alive(),
            "interpretation": "sampled system/device usage, not exact workload peak",
        }


class H3ControlledQualificationService:
    """Use the qualified H3 service and existing production claim/media stores.

    This first-shot route intentionally does not demand an LTX-specific composition
    keyframe, create a schedule, or impersonate queued execution.
    """

    def __init__(
        self,
        service: MiniMaxH3AutomatedExecutionService,
        backend: LocalComfyUIProductionExecutionBackend,
    ) -> None:
        if (
            service.project_directory != backend.project_directory
            or service.endpoint != backend.endpoint
            or service.comfyui_output_directory != backend.comfyui_output_directory
            or service.execution_profile != "production"
        ):
            raise ProductionExecutionError("H3 qualification service/backend scope differs")
        self.service = service
        self.backend = backend
        self._pending: H3QualificationPreparation | None = None

    def _ready_task(self, task_id: str) -> ProductionTask:
        task = self.backend.tasks.get(task_id)
        if (
            task is None
            or task.state is not ProductionTaskState.READY
            or task.task_type is not ProductionTaskType.VIDEO_GENERATION
        ):
            raise ProductionExecutionError("Select a current READY video ProductionTask")
        return task

    def _task(self, task_id: str) -> ProductionTask:
        task = self._ready_task(task_id)
        if self.backend._h3_claim_path(task_id, "production").exists():
            raise ProductionExecutionError(
                "H3 launch claim already exists; review evidence, never retry"
            )
        if (
            self.backend.provider_production_adoptions.adoption_for(task_id, "production")
            is not None
        ):
            raise ProductionExecutionError("H3 task already has production adoption evidence")
        if self.backend.execution_jobs.list_for_task(task_id) or any(
            media.kind is GeneratedMediaKind.VIDEO
            for media in self.backend.media.list_for_task(task_id)
        ):
            raise ProductionExecutionError(
                "Existing execution or video evidence requires governed review, not a first qualification"
            )
        return task

    def _prepare(self, task_id: str) -> H3QualificationPreparation:
        self.backend.require_scheduled_h3(task_id, "production")
        task = self._task(task_id)
        report = self.service.preflight(task_id)
        if report.span_count != 1 or report.task_id != task_id or report.shot_id != task.shot_id:
            raise ProductionExecutionError("AP2-EXEC-01 qualifies exactly one governed H3 span")
        provider = getattr(self.service.orchestrator, "provider", None)
        if not isinstance(provider, LiveMiniMaxH3ComfyUISpanProvider):
            raise ProductionExecutionError(
                "AP2-EXEC-01 requires the authenticated H3 ComfyUI provider"
            )
        job_id = report.span_job_ids[0]
        if any(
            (provider.evidence_root / f"{job_id}{suffix}").exists()
            for suffix in (".launch.json", ".submission.json", ".json")
        ):
            raise ProductionExecutionError("Existing H3 provider evidence blocks a second attempt")
        hardware = self.service.hardware_readiness()
        return H3QualificationPreparation(
            task.authority.fingerprint,
            report,
            hardware,
            self.service.project_directory,
            self.service.comfyui_input_directory,
            self.service.comfyui_output_directory,
            f"AUTHORIZE ONE H3 GPU RUN {uuid4().hex}",
        )

    def prepare(self, task_id: str) -> H3QualificationPreparation:
        self._pending = None
        prepared = self._prepare(task_id)
        self._pending = prepared
        return prepared

    def _claim(self, task: ProductionTask, readiness: ProviderExecutionReadiness) -> Path:
        return self.backend._claim_h3_direct_execution(task, readiness)

    def _before_provider(self, task: ProductionTask, readiness: ProviderExecutionReadiness) -> None:
        self.backend.provider_production_adoptions.save_readiness(readiness)
        self.backend.select_provider_policy_profile_for_profile(
            task.task_id, profile="production", provider_profile_id=readiness.provider_profile_id
        )

    def _record_generated(
        self, readiness: ProviderExecutionReadiness, final_path: Path, frames: int
    ) -> None:
        self.backend.provider_production_adoptions.record_generated(
            readiness,
            final_path=str(final_path),
            final_frame_count=frames,
            state="generated_pending_visual_qc",
        )

    def _execution_root(self, claim: Path, prepared: H3QualificationPreparation) -> Path:
        return (
            claim.parent.parent
            / (
                "ap2_h3_corrective_qualification"
                if prepared.predecessor
                else "ap2_h3_qualification"
            )
            / claim.stem
        )

    def _recovery_kind(self, prepared: H3QualificationPreparation) -> str | None:
        return "ap2_motion_02_corrective" if prepared.predecessor else None

    def _verify_extension_receipt(
        self,
        prepared: H3QualificationPreparation,
        evidence: dict[str, object],
        submission: dict[str, object],
    ) -> None:
        pass

    def execute(
        self,
        prepared: H3QualificationPreparation,
        phrase: str,
        *,
        on_phase: Callable[[str], None] | None = None,
    ) -> H3QualificationResult:
        def phase(message: str) -> None:
            # Presentation must never affect governed execution authority.
            if on_phase is not None:
                with suppress(Exception):
                    on_phase(message)

        phase("Revalidating current task, exact workflow and hardware inventory")
        pending, self._pending = self._pending, None
        if pending is None or pending != prepared or phrase != pending.phrase:
            raise ProductionExecutionError("Exact one-use H3 execution authorization required")
        fresh = self._prepare(prepared.report.task_id)
        if (
            fresh.report != prepared.report
            or fresh.task_authority != prepared.task_authority
            or fresh.predecessor != prepared.predecessor
            or fresh.multi_anchor != prepared.multi_anchor
            or fresh.project != prepared.project
            or fresh.input_directory != prepared.input_directory
            or fresh.output_directory != prepared.output_directory
            or fresh.hardware.runtime_identity() != prepared.hardware.runtime_identity()
        ):
            raise ProductionExecutionError(
                "H3 qualification authority or runtime identity changed; re-prepare without generation"
            )
        report = fresh.report
        task = self._task(report.task_id)
        if task.authority.fingerprint != fresh.task_authority:
            raise ProductionExecutionError("ProductionTask authority changed before launch")
        readiness = ProviderExecutionReadiness(
            task_id=report.task_id,
            shot_id=report.shot_id,
            execution_profile="production",
            provider_profile_id=report.provider_profile_id,
            provider_profile_fingerprint=report.provider_profile_fingerprint,
            execution_adapter_id=report.execution_adapter_id,
            package_fingerprint=report.package_fingerprint,
            timed_span_state="not_applicable",
            span_count=1,
            requirement_count=0,
            approved_keyframe_count=0,
            state=ProviderExecutionReadinessState.READY,
            provider_plan_id=report.plan_id,
            provider_plan_fingerprint=report.plan_fingerprint,
        )
        # Shared claim prevents the legacy/normal execution route from duplicating
        # this attempt. It survives crashes and failures; never delete on error.
        phase("Persisting exclusive launch claim and authorized evidence")
        self.backend.require_scheduled_h3(task.task_id, "production")
        claim = self._claim(task, readiness)
        root = self._execution_root(claim, fresh)
        root.mkdir(parents=True, exist_ok=False)
        _write_once(
            root / "authorized.json",
            {
                "schema_version": "1.0",
                "authorized_at": datetime.now(UTC).isoformat(),
                "task_authority": fresh.task_authority,
                "report": asdict(report),
                "resolution": report.resolution.to_dict(),
                "hardware": asdict(fresh.hardware),
                "input_directory": str(fresh.input_directory),
                "output_directory": str(fresh.output_directory),
                "confirmation_sha256": hashlib.sha256(phrase.encode()).hexdigest(),
                "execution_profile": "production",
                "claim": str(claim),
                "approved_media": False,
                "predecessor": json.loads(fresh.predecessor) if fresh.predecessor else None,
            },
        )
        start = time.monotonic()
        sampler = _ResourceSampler(fresh.hardware.endpoint, root / "hardware_samples.jsonl")
        sampler.thread.start()
        outcome: dict[str, object] = {"state": "failed_or_unresolved", "approved": False}
        try:
            self._before_provider(task, readiness)
            phase("Provider execution and governed normalization — observe actual ComfyUI output")
            result = self.service.execute(
                task.task_id,
                operator_authorized=True,
                expected_preflight_fingerprint=report.plan_fingerprint,
                expected_preflight=report,
                expected_hardware=fresh.hardware,
            )
            phase("Verifying provider receipt, native and final media")
            if (
                result.task_id != task.task_id
                or result.shot_id != report.shot_id
                or result.plan_id != report.plan_id
                or result.plan_fingerprint != report.plan_fingerprint
                or len(result.raw_span_paths) != 1
                or len(result.normalized_span_paths) != 1
            ):
                raise ProductionExecutionError("H3 result does not match authorized one-span plan")
            provider = getattr(self.service.orchestrator, "provider", None)
            if not isinstance(provider, LiveMiniMaxH3ComfyUISpanProvider):
                raise ProductionExecutionError("H3 provider changed during execution")
            raw = result.raw_span_paths[0]
            evidence = json.loads(
                (provider.evidence_root / f"{report.span_job_ids[0]}.json").read_text(
                    encoding="utf-8"
                )
            )
            submission = json.loads(
                (provider.evidence_root / f"{report.span_job_ids[0]}.submission.json").read_text(
                    encoding="utf-8"
                )
            )
            resolution = report.resolution
            if (
                evidence.get("job_id") != report.span_job_ids[0]
                or evidence.get("workflow_fingerprint") != report.workflow_fingerprints[0]
                or evidence.get("model_config_fingerprint") != report.model_config_fingerprints[0]
                or (
                    fresh.predecessor
                    and (
                        evidence.get("prompt_fingerprint") != report.prompt_fingerprints[0]
                        or evidence.get("reference_slot_fingerprint")
                        != report.reference_slot_fingerprints[0]
                        or report.guide_image_sha256s != (evidence.get("guide_image_sha256"),)
                    )
                )
                or evidence.get("resolution_plan") != resolution.to_dict()
                or evidence.get("governed_frame_count") != report.governed_frame_counts[0]
                or evidence.get("provider_frame_count") != report.native_frame_counts[0]
                or submission.get("job_id") != report.span_job_ids[0]
                or submission.get("workflow_fingerprint") != report.workflow_fingerprints[0]
                or submission.get("model_config_fingerprint") != report.model_config_fingerprints[0]
                or submission.get("endpoint") != fresh.hardware.endpoint
                or not evidence.get("prompt_id")
                or evidence.get("prompt_id") != submission.get("prompt_id")
                or Path(evidence.get("output_path", "")).resolve() != raw.resolve()
            ):
                raise ProductionExecutionError("H3 provider receipt/provenance mismatch")
            self._verify_extension_receipt(fresh, evidence, submission)
            raw_info = validate_h3_acceptance_output(
                raw,
                allowed_root=fresh.output_directory,
                expected_frames=report.native_frame_counts[0],
                expected_fps=24,
            )
            final_info = validate_h3_acceptance_output(
                result.final_path,
                allowed_root=fresh.project,
                expected_frames=report.governed_frame_counts[0],
                expected_fps=24,
            )
            inspector = FFmpegMiniMaxH3SpanNormalizer(fresh.project)
            inspector.require_dimensions(raw, resolution.native_width, resolution.native_height)
            inspector.require_dimensions(
                result.final_path, resolution.target_width, resolution.target_height
            )
            if raw_info.sha256 != evidence.get("output_sha256"):
                raise ProductionExecutionError("H3 raw output checksum changed")
            verified = {
                "provider": evidence,
                "native": asdict(raw_info),
                "final": asdict(final_info),
            }
            _write_once(root / "technical.json", verified)
            # Do not register a technically valid but now stale output as current.
            if self.service.preflight(task.task_id) != report:
                raise ProductionExecutionError(
                    "H3 authority changed during execution; preserve output for review"
                )
            phase("Registering GENERATED media, pending human visual QC")
            record = self.backend._register_h3_monolithic_generated_media(
                task,
                readiness=readiness,
                final_path=result.final_path,
                frame_count=final_info.frame_count,
                recovery_kind=self._recovery_kind(fresh),
            )
            if record.file.checksum_sha256 != final_info.sha256:
                raise ProductionExecutionError(
                    "Managed media checksum differs from independently verified final"
                )
            self._record_generated(readiness, result.final_path, final_info.frame_count)
            outcome.update(
                state="generated_pending_visual_qc", media_id=record.media_id, technical=verified
            )
        except Exception as exc:
            outcome["error"] = str(exc)
            raise ProductionExecutionError(
                f"H3 qualification stopped: {exc}. Launch claim retained; inspect {root}. Do not rerun."
            ) from exc
        finally:
            phase("Finalizing sampled hardware and durable execution evidence")
            samples = sampler.finish()
            elapsed = time.monotonic() - start
            outcome.update(elapsed_seconds=elapsed, hardware_sampling=samples)
            _write_once(root / "outcome.json", outcome)
        return H3QualificationResult(
            record.media_id, result.final_path, root / "outcome.json", elapsed, sampler.count
        )
