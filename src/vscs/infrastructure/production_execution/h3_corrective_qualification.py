"""AP2-MOTION-02: a single separately claimed corrective H3 attempt and human temporal QC."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from vscs.application.generated_media.selection import GeneratedMediaSelectionService
from vscs.application.production_execution import (
    ProductionExecutionError,
    ProviderExecutionReadiness,
)
from vscs.application.production_tasks import ProductionTask
from vscs.domain.generated_media import GeneratedMedia, GeneratedMediaKind, GeneratedMediaState
from vscs.infrastructure.generated_media.selection_repository import (
    JsonGeneratedMediaSelectionRepository,
)

from .h3_controlled_qualification import (
    H3ControlledQualificationService,
    H3QualificationPreparation,
    _write_once,
)
from .h3_live_acceptance_evidence import validate_h3_acceptance_output
from .h3_temporal_analysis import ReviewInputs, receipt_inputs
from .minimax_h3_comfyui_provider import LiveMiniMaxH3ComfyUISpanProvider

TEMPORAL_CRITERIA = (
    (
        "opening",
        "Frame zero matches the approved opening guide, governed pose, viewpoint, coverage and margins.",
    ),
    (
        "motion",
        "Continuous camera travel along the reviewed path; no cuts, jumps, orbit or reversal.",
    ),
    (
        "framing",
        "Governed framing and required asset coverage remain consistent, including the closing frame.",
    ),
    (
        "identity",
        "Canonical geometry, materials, markings and identity-critical components remain consistent.",
    ),
    (
        "occlusion",
        "Governed occlusion and visible surfaces are maintained; no invented details or components.",
    ),
    (
        "continuity",
        "Governed physical state, support, lighting and environment remain consistent; no flicker.",
    ),
)


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            return value
    except (OSError, ValueError) as exc:
        raise ProductionExecutionError(f"Unreadable H3 evidence: {path}") from exc
    raise ProductionExecutionError(f"Invalid H3 evidence: {path}")


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class H3CorrectiveQualificationService(H3ControlledQualificationService):
    """Keep the original claim and output; authorize at most one distinct correction."""

    temporal_criteria: tuple[tuple[str, str], ...] = TEMPORAL_CRITERIA
    qualification_stage = "AP2-MOTION-02"

    def _correction_claim(self, task_id: str) -> Path:
        original = self.backend._h3_claim_path(task_id, "production")
        return original.parent.parent / "h3_corrective_launch_claims" / original.name

    def _root(self, task_id: str, *, corrective: bool) -> Path:
        original = self.backend._h3_claim_path(task_id, "production")
        return (
            original.parent.parent
            / ("ap2_h3_corrective_qualification" if corrective else "ap2_h3_qualification")
            / original.stem
        )

    def _media_for_review(
        self, task: ProductionTask, *, corrective: bool
    ) -> tuple[GeneratedMedia, Path, dict[str, Any], dict[str, Any]]:
        root = self._root(task.task_id, corrective=corrective)
        claim_path = (
            self._correction_claim(task.task_id)
            if corrective
            else self.backend._h3_claim_path(task.task_id, "production")
        )
        claim = _read(claim_path)
        authorized = _read(root / "authorized.json")
        technical = _read(root / "technical.json")
        outcome = _read(root / "outcome.json")
        report = authorized.get("report", {})
        final = technical.get("final", {})
        media = self.backend.media.get(str(outcome.get("media_id", "")))
        if (
            claim.get("task_id") != task.task_id
            or claim.get("execution_profile") != "production"
            or claim.get("state") != "launch_claimed"
            or claim.get("plan_fingerprint") != report.get("plan_fingerprint")
            or claim.get("package_fingerprint") != report.get("package_fingerprint")
            or claim.get("provider_profile_id") != report.get("provider_profile_id")
            or authorized.get("task_authority") != task.authority.fingerprint
            or authorized.get("approved_media") is not False
            or report.get("task_id") != task.task_id
            or report.get("shot_id") != task.shot_id
            or outcome.get("state") != "generated_pending_visual_qc"
            or outcome.get("approved") is not False
            or outcome.get("technical") != technical
            or media is None
            or media.kind is not GeneratedMediaKind.VIDEO
            or media.scope.production_task_id != task.task_id
            or media.scope.shot_id != task.shot_id
            or media.provenance.provider_job_id != report.get("plan_id")
            or dict(media.provenance.attributes).get("provider_plan_fingerprint")
            != report.get("plan_fingerprint")
            or media.file.checksum_sha256 != final.get("sha256")
            or media.state
            not in {
                GeneratedMediaState.GENERATED,
                GeneratedMediaState.UNDER_REVIEW,
                GeneratedMediaState.REJECTED,
            }
        ):
            raise ProductionExecutionError(
                "H3 claim, technical outcome and managed media do not establish eligible review authority"
            )
        selections = GeneratedMediaSelectionService(
            self.backend.media,
            JsonGeneratedMediaSelectionRepository(
                self.backend.project_directory / ".vscs" / "generated_media_selections"
            ),
        )
        if selections.get_for_media(media) is not None:
            raise ProductionExecutionError(
                "Existing selected media blocks H3 corrective qualification"
            )
        path = (self.backend.project_directory / media.file.relative_path).resolve()
        if (
            not path.is_relative_to(self.backend.project_directory)
            or not path.is_file()
            or _sha(path) != final.get("sha256")
        ):
            raise ProductionExecutionError(
                "H3 managed review media is missing or its checksum changed"
            )
        # Independently prove the original assembled artifact has not changed either.
        source = (self.backend.project_directory / str(final.get("relative_path", ""))).resolve()
        if (
            not source.is_relative_to(self.backend.project_directory)
            or not source.is_file()
            or _sha(source) != final.get("sha256")
        ):
            raise ProductionExecutionError("H3 original assembled media is missing or changed")
        return media, path, authorized, technical

    def review_target(self, task_id: str) -> tuple[GeneratedMedia, Path, bool]:
        task = self._ready_task(task_id)
        corrective = self._correction_claim(task_id).exists()
        media, path, _, _ = self._media_for_review(task, corrective=corrective)
        if (self._root(task_id, corrective=corrective) / "temporal_qc.json").exists():
            raise ProductionExecutionError(
                "Temporal visual QC decision is already recorded; preserve it"
            )
        if media.state is GeneratedMediaState.REJECTED:
            raise ProductionExecutionError(
                "Media is already rejected; inspect existing review evidence"
            )
        return media, path, corrective

    def screening_inputs(self, task_id: str, media_id: str, checksum: str) -> ReviewInputs:
        task = self._ready_task(task_id)
        corrective = self._correction_claim(task_id).exists()
        media, path, authorized, technical = self._media_for_review(task, corrective=corrective)
        if media.media_id != media_id or media.file.checksum_sha256 != checksum:
            raise ProductionExecutionError("Candidate changed. Reopen temporal review.")
        output = self.service.comfyui_output_directory
        if str(output) != authorized.get("output_directory"):
            raise ProductionExecutionError("H3 output directory changed")
        return receipt_inputs(path, checksum, output, technical, task.authority.approved_by or "")

    def candidate_summary(self, task_id: str) -> str:
        task = self._ready_task(task_id)
        corrective = self._correction_claim(task_id).exists()
        media, _, _, technical = self._media_for_review(task, corrective=corrective)
        record = self._root(task_id, corrective=corrective) / "temporal_qc.json"
        state = "pending human review"
        if record.exists():
            qc = _read(record)
            if (
                qc.get("media_id") != media.media_id
                or qc.get("media_sha256") != media.file.checksum_sha256
                or qc.get("task_authority") != task.authority.fingerprint
                or qc.get("decision") not in ("pass", "fail")
            ):
                raise ProductionExecutionError("Review evidence mismatch")
            state = str(qc["decision"]).upper()
        return f"H3 single span • {media.media_id} • {technical['final']['frame_count']} delivery frames • Temporal QC {state}"

    def _temporal_review_provenance(self) -> dict[str, str]:
        return {}

    def record_visual_qc(
        self,
        task_id: str,
        *,
        media_id: str,
        checksum: str,
        reviewer: str,
        checks: dict[str, bool],
        notes: str,
        watched_full_clip: bool,
    ) -> bool:
        media, path, corrective = self.review_target(task_id)
        if (
            media.media_id != media_id
            or media.file.checksum_sha256 != checksum
            or not reviewer.strip()
            or not notes.strip()
            or watched_full_clip is not True
            or set(checks) != {key for key, _ in self.temporal_criteria}
            or any(type(value) is not bool for value in checks.values())
        ):
            raise ProductionExecutionError(
                "Explicit complete human temporal review, identifying matching media, is required"
            )
        passed = all(checks.values())
        if not corrective and passed:
            raise ProductionExecutionError(
                "Corrective execution requires an actual failed predecessor review"
            )
        task = self._ready_task(task_id)
        _, _, authorized, technical = self._media_for_review(task, corrective=corrective)
        if corrective:
            current = self.service.preflight(task_id)
            if json.loads(json.dumps(asdict(current), default=str)) != authorized.get("report"):
                raise ProductionExecutionError(
                    "Corrective output is no longer current; cannot qualify its motion"
                )
        final = technical["final"]
        validated = validate_h3_acceptance_output(
            path,
            allowed_root=self.backend.project_directory,
            expected_frames=final["frame_count"],
            expected_fps=final["frames_per_second"],
        )
        if (
            validated.sha256 != checksum
            or validated.width != final["width"]
            or validated.height != final["height"]
        ):
            raise ProductionExecutionError(
                "Reviewed media no longer matches technical qualification"
            )
        root = self._root(task_id, corrective=corrective)
        evidence = {
            "schema_version": "1.0",
            "task_id": task_id,
            "shot_id": task.shot_id,
            "task_authority": task.authority.fingerprint,
            "media_id": media_id,
            "media_sha256": checksum,
            "plan_fingerprint": authorized["report"]["plan_fingerprint"],
            "reviewer": reviewer.strip(),
            "reviewed_at": datetime.now(UTC).isoformat(),
            "watched_full_clip": True,
            "checks": checks,
            "notes": notes.strip(),
            "decision": "pass" if passed else "fail",
            "approved_media": False,
            **self._temporal_review_provenance(),
        }
        _write_once(root / "temporal_qc.json", evidence)
        metadata = dict(media.technical_metadata)
        metadata.update(
            {
                "technical_validation.status": "passed",
                "h3_temporal_qc": evidence["decision"],
                "h3_temporal_qc_sha256": _sha(root / "temporal_qc.json"),
                **self._temporal_review_provenance(),
            }
        )
        updated = replace(media, technical_metadata=tuple(sorted(metadata.items())))
        if not passed:
            if updated.state is GeneratedMediaState.GENERATED:
                updated = self.backend.media.governance.submit_for_review(
                    updated, submitted_by=reviewer.strip(), reason="AP2 temporal visual QC"
                )
            updated = self.backend.media.governance.reject(
                updated, reviewed_by=reviewer.strip(), reason=notes.strip()
            )
        self.backend.media.save(updated)
        return passed

    def _task(self, task_id: str) -> ProductionTask:
        task = self._ready_task(task_id)
        if self._correction_claim(task_id).exists():
            raise ProductionExecutionError("Corrective claim already exists; no retry is permitted")
        media, _, _, _ = self._media_for_review(task, corrective=False)
        qc = _read(self._root(task_id, corrective=False) / "temporal_qc.json")
        if (
            media.state is not GeneratedMediaState.REJECTED
            or qc.get("decision") != "fail"
            or qc.get("media_id") != media.media_id
            or qc.get("media_sha256") != media.file.checksum_sha256
            or dict(media.technical_metadata).get("h3_temporal_qc_sha256")
            != _sha(self._root(task_id, corrective=False) / "temporal_qc.json")
            or self.backend.execution_jobs.list_for_task(task_id)
            or tuple(
                item
                for item in self.backend.media.list_for_task(task_id)
                if item.kind is GeneratedMediaKind.VIDEO
            )
            != (media,)
        ):
            raise ProductionExecutionError(
                "Exactly one explicitly rejected, technically qualified first H3 candidate is required"
            )
        return task

    def _prepare(self, task_id: str) -> H3QualificationPreparation:
        prepared = super()._prepare(task_id)
        task = self._task(task_id)
        media, path, authorized, technical = self._media_for_review(task, corrective=False)
        old = authorized["report"]
        report = prepared.report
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
        )
        changed = (
            "plan_id",
            "plan_fingerprint",
            "span_job_ids",
            "prompt_fingerprints",
            "workflow_fingerprints",
        )
        provider = technical["provider"]
        if (
            any(fresh.get(key) != old.get(key) for key in stable)
            or any(fresh.get(key) == old.get(key) for key in changed)
            or authorized.get("resolution") != report.resolution.to_dict()
            or not report.motion_review
            or not provider.get("guide_image_sha256")
            or report.guide_image_sha256s != (provider["guide_image_sha256"],)
            or provider.get("job_id") != old["span_job_ids"][0]
            or provider.get("prompt_fingerprint") != old["prompt_fingerprints"][0]
            or provider.get("reference_slot_fingerprint") != old["reference_slot_fingerprints"][0]
            or provider.get("workflow_fingerprint") != old["workflow_fingerprints"][0]
            or provider.get("model_config_fingerprint") != old["model_config_fingerprints"][0]
            or provider.get("resolution_plan") != authorized["resolution"]
            or authorized.get("input_directory") != str(prepared.input_directory)
            or authorized.get("output_directory") != str(prepared.output_directory)
        ):
            raise ProductionExecutionError(
                "Correction must change compiled motion conditioning only; previous authority, references, guide, model/seed and workload must match"
            )
        live = getattr(self.service.orchestrator, "provider", None)
        if not isinstance(live, LiveMiniMaxH3ComfyUISpanProvider):
            raise ProductionExecutionError(
                "Corrective qualification requires the authenticated H3 provider"
            )
        job_id = old["span_job_ids"][0]
        receipt = _read(live.evidence_root / f"{job_id}.json")
        submission = _read(live.evidence_root / f"{job_id}.submission.json")
        native = technical["native"]
        native_path = (prepared.output_directory / native["relative_path"]).resolve()
        if (
            receipt != provider
            or submission.get("job_id") != job_id
            or not provider.get("prompt_id")
            or submission.get("prompt_id") != provider["prompt_id"]
            or submission.get("workflow_fingerprint") != old["workflow_fingerprints"][0]
            or submission.get("model_config_fingerprint") != old["model_config_fingerprints"][0]
            or submission.get("endpoint") != self.service.endpoint
            or not native_path.is_relative_to(prepared.output_directory)
            or Path(provider.get("output_path", "")).resolve() != native_path
            or not native_path.is_file()
            or _sha(native_path) != native.get("sha256")
            or native.get("sha256") != provider.get("output_sha256")
        ):
            raise ProductionExecutionError(
                "Original authenticated provider receipt or native output changed"
            )
        store = self.backend.provider_production_adoptions
        previous = store.readiness_for(task_id, "production")
        adoption = store.adoption_for(task_id, "production")
        if (
            previous is None
            or adoption is None
            or not previous.ready_to_execute
            or previous.provider_plan_fingerprint != old["plan_fingerprint"]
            or previous.package_fingerprint != old["package_fingerprint"]
            or adoption.readiness_fingerprint != previous.fingerprint
            or adoption.state != "generated_pending_visual_qc"
            or adoption.approved_by is not None
            or not adoption.final_path
            or Path(adoption.final_path).resolve()
            != (self.backend.project_directory / technical["final"]["relative_path"]).resolve()
            or adoption.final_frame_count != report.governed_frame_counts[0]
        ):
            raise ProductionExecutionError(
                "Original readiness and unaccepted adoption must agree with rejected candidate"
            )
        root = self._root(task_id, corrective=False)
        predecessor = {
            "media_id": media.media_id,
            "media_sha256": media.file.checksum_sha256,
            "media_path": str(path),
            "plan_fingerprint": old["plan_fingerprint"],
            "claim_sha256": _sha(self.backend._h3_claim_path(task_id, "production")),
            "authorized_sha256": _sha(root / "authorized.json"),
            "technical_sha256": _sha(root / "technical.json"),
            "outcome_sha256": _sha(root / "outcome.json"),
            "temporal_qc_sha256": _sha(root / "temporal_qc.json"),
            "previous_readiness": previous.to_dict(),
            "previous_adoption": adoption.to_dict(),
            "failed_visual_review": _read(root / "temporal_qc.json"),
        }
        return replace(
            prepared,
            predecessor=json.dumps(predecessor, sort_keys=True),
            phrase=f"AUTHORIZE ONE H3 CORRECTIVE GPU RUN {uuid4().hex}",
        )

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
                    "predecessor_claim_sha256": _sha(
                        self.backend._h3_claim_path(task.task_id, "production")
                    ),
                },
            )
        except FileExistsError as exc:
            raise ProductionExecutionError("Corrective claim already exists; never retry") from exc
        return path

    def _before_provider(self, task: ProductionTask, readiness: ProviderExecutionReadiness) -> None:
        # The original persisted readiness/adoption remain in place during execution.
        # Only verified generated output can advance the adoption pointer.
        pass

    def _record_generated(
        self, readiness: ProviderExecutionReadiness, final_path: Path, frames: int
    ) -> None:
        root = self._root(readiness.task_id, corrective=True)
        predecessor = _read(root / "authorized.json")["predecessor"]
        self.backend.provider_production_adoptions.record_corrective_generated(
            readiness,
            previous_readiness=predecessor["previous_readiness"],
            previous_adoption=predecessor["previous_adoption"],
            final_path=str(final_path),
            final_frame_count=frames,
        )
