"""AP2-EP-01: exact selected-media Episode qualification, with no provider execution.

The deliberately limited output policy is full-length silent H.264 720p/24 shots.
The original clip is copied byte-for-byte for a one-shot Episode; multiple
homogeneous shots are stream-copied and verified against every decoded frame.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

from vscs.application.assembly_contracts import AssemblyTimelineRevision
from vscs.application.episode_draft_selection import (
    approval_evidence_reference,
    build_partial_draft,
)
from vscs.application.episode_planning_snapshot import (
    JsonPlanningSnapshotRepository,
    PlanningSnapshot,
    build_planning_snapshot,
)
from vscs.application.episode_shot_set_resolver import (
    EpisodeShotSet,
    initialize_governed_episode_timeline,
    resolve_episode_shots,
)
from vscs.application.generated_media import (
    GeneratedMediaPersistenceService,
    ProductionTaskCompletionReconciliationService,
)
from vscs.application.production_tasks import (
    ProductionAuthorityType,
    ProductionTaskLifecycleService,
    ProductionTaskState,
    ProductionTaskType,
)
from vscs.application.production_tasks.current_authority import (
    CurrentPackageLookup,
    current_authority_blocker,
)
from vscs.domain.generated_media import GeneratedMediaKind
from vscs.infrastructure.assembly_timeline import (
    AssemblyMediaEvidenceValidator,
    JsonAssemblyTimelineRepository,
)
from vscs.infrastructure.generated_media import (
    JsonGeneratedMediaRepository,
    JsonGeneratedMediaSelectionRepository,
)
from vscs.infrastructure.production.task_repository import JsonProductionTaskRepository
from vscs.infrastructure.shot_set_completion import (
    GovernedShotSetCompletion,
    JsonShotSetCompletionRepository,
)

POLICY = "ap2-silent-full-shot-720p24-v1"


def _fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def _scene_identity_matches(
    episode_id: str,
    shot_id: str,
    planned_scene_id: str,
    task_scene_id: str | None,
    media_scene_id: str | None,
) -> bool:
    """Reconcile only the exact episode-relative alias of a governed Scene.

    The task and media must retain identical stored scope. For qualified Scene
    IDs, prove both the Episode and the Shot hierarchy before accepting either
    the full ID or the exact legacy short ID. Preserve exact legacy matches;
    never compare arbitrary suffixes, case-fold identities, or rewrite records.
    """
    if not planned_scene_id or not task_scene_id or task_scene_id != media_scene_id:
        return False
    hierarchy = re.fullmatch(r"(EP-[A-Z0-9]+)-(SCN-[A-Z0-9]+)", planned_scene_id)
    if hierarchy is None:
        return task_scene_id == planned_scene_id
    if (
        hierarchy.group(1) != episode_id
        or re.fullmatch(rf"{re.escape(planned_scene_id)}-SHT-[A-Z0-9]+", shot_id) is None
    ):
        return False
    return task_scene_id in {planned_scene_id, hierarchy.group(2)}


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _run(arguments: list[str], *, cwd: Path | None = None) -> str:
    try:
        result = subprocess.run(
            arguments, cwd=cwd, check=True, capture_output=True, text=True, timeout=300
        )
        if result.stderr.strip():
            raise ValueError(f"Local media tool reported an error: {result.stderr.strip()[:1000]}")
        return result.stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Local media tool failed: {arguments[0]}: {exc}") from exc


def _probe(path: Path) -> int:
    """Decode frame count and refuse audio, other formats or unqualified streams."""
    raw = json.loads(
        _run(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_frames",
                "-show_frames",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,nb_read_frames,pix_fmt,time_base,start_pts,duration_ts:frame=best_effort_timestamp",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    streams = raw.get("streams", [])
    if len(streams) != 1 or streams[0].get("codec_type") != "video":
        raise ValueError(
            "Output policy requires exactly one video stream and no audio/other streams"
        )
    stream = streams[0]
    if (
        stream.get("codec_name") != "h264"
        or (stream.get("width"), stream.get("height")) != (1280, 720)
        or stream.get("pix_fmt") != "yuv420p"
        or Fraction(stream["avg_frame_rate"]) != 24
        or Fraction(stream["r_frame_rate"]) != 24
    ):
        raise ValueError("Output policy requires H.264 yuv420p 1280x720 at 24 fps")
    frames = int(stream["nb_read_frames"])
    if frames <= 0:
        raise ValueError("Decoded video has no frames")
    time_base = Fraction(stream["time_base"])
    timestamps = raw.get("frames", [])
    if (
        stream.get("start_pts") != 0
        or int(stream["duration_ts"]) * time_base != Fraction(frames, 24)
        or len(timestamps) != frames
        or any(
            int(frame["best_effort_timestamp"]) * time_base != Fraction(index, 24)
            for index, frame in enumerate(timestamps)
        )
    ):
        raise ValueError(
            "Video lacks the required continuous zero-based 24 fps presentation timeline"
        )
    return frames


def _frame_hashes(path: Path) -> tuple[str, ...]:
    text = _run(
        [
            "ffmpeg",
            "-xerror",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-an",
            "-fps_mode",
            "passthrough",
            "-f",
            "framemd5",
            "-",
        ]
    )
    return tuple(
        line.rsplit(",", 1)[-1].strip()
        for line in text.splitlines()
        if line and not line.startswith("#")
    )


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError("Qualification evidence must not be a symbolic link")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid qualification evidence: {path.name}")
    return raw


def _write_once(path: Path, payload: dict[str, Any]) -> None:
    """Append-only evidence, allowing only an exact idempotent replay."""
    if path.exists():
        if _read_json(path) != payload:
            raise ValueError(f"Existing qualification evidence differs: {path.name}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class QualifiedShot:
    shot_id: str
    task_id: str
    authority_fingerprint: str
    selection_id: str
    media_id: str
    media_revision: int
    relative_path: str
    sha256: str
    frames: int
    continuity_in: str
    continuity_out: str


@dataclass(frozen=True)
class EpisodeQualification:
    authority: EpisodeShotSet
    snapshot: PlanningSnapshot
    timeline: AssemblyTimelineRevision
    shots: tuple[QualifiedShot, ...]

    @property
    def fingerprint(self) -> str:
        return _fingerprint(
            {
                "policy": POLICY,
                "timeline": self.timeline.fingerprint,
                "shots": [asdict(shot) for shot in self.shots],
            }
        )


class EpisodeOutputQualificationService:
    """Read persisted authority afresh at each step; only explicit actions write."""

    def __init__(
        self,
        directory: Path,
        planning_services: tuple[Any, Any, Any, Any],
        current_package: CurrentPackageLookup,
        *,
        probe: Callable[[Path], int] = _probe,
    ) -> None:
        self.root = directory.resolve()
        self.planning = planning_services
        self.current_package = current_package
        self.probe = probe
        self.tasks = JsonProductionTaskRepository(self.root / "production/scheduling/tasks")
        self.media = GeneratedMediaPersistenceService(
            JsonGeneratedMediaRepository(self.root / ".vscs/generated_media")
        )
        self.selections = JsonGeneratedMediaSelectionRepository(
            self.root / ".vscs/generated_media_selections"
        )
        self.completion = ProductionTaskCompletionReconciliationService(
            ProductionTaskLifecycleService(self.tasks), self.media, self.selections
        )
        self.timelines = JsonAssemblyTimelineRepository(self.root)
        self.snapshots = JsonPlanningSnapshotRepository(self.root)
        self.validator = AssemblyMediaEvidenceValidator(self.root, self.media)
        self.declarations = JsonShotSetCompletionRepository(self.root)
        self.shot_completion = GovernedShotSetCompletion(self.validator, self.declarations)

    def _path(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("Source media is missing or outside the project")
        return path

    def prepare(self, episode_id: str) -> EpisodeQualification:
        """No writes: full planned order, current tasks, selected approvals and exact bytes."""
        authority = resolve_episode_shots(episode_id, *self.planning)
        if not authority.eligible:
            raise ValueError("Episode planning blocked: " + "; ".join(authority.blockers))
        all_tasks = self.tasks.list_all()
        rows: list[QualifiedShot] = []
        selected = []
        production_ids = []
        blockers: list[str] = []
        for shot_id in authority.required_shot_ids:
            try:
                plan = self.planning[2].plan(shot_id)
                package = self.current_package(shot_id)
                if plan is None or package is None:
                    raise ValueError("Current Shot/Production Package unavailable")
                candidates = [
                    task
                    for task in all_tasks
                    if task.episode_id == authority.episode_id
                    and task.shot_id == shot_id
                    and task.task_type is ProductionTaskType.VIDEO_GENERATION
                    and task.state
                    not in {ProductionTaskState.SUPERSEDED, ProductionTaskState.CANCELLED}
                ]
                current = [
                    task
                    for task in candidates
                    if task.authority.authority_type
                    is ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION
                    and not current_authority_blocker(task, self.current_package)
                ]
                if len(current) != 1:
                    raise ValueError("Require exactly one current video ProductionTask")
                task = current[0]
                if any(
                    other.task_id != task.task_id
                    and other.state is not ProductionTaskState.COMPLETED
                    for other in candidates
                ):
                    raise ValueError("An unresolved obsolete video ProductionTask remains")
                if not task.authority.approved or task.state is not ProductionTaskState.COMPLETED:
                    raise ValueError(
                        "Current video task must be COMPLETED under approved authority"
                    )
                assessed = self.completion.assess(task.task_id)
                if not assessed.ready_to_complete or assessed.task != task:
                    raise ValueError(
                        "Current completion evidence failed: "
                        + "; ".join(f.message for f in assessed.findings)
                    )
                videos = [
                    item
                    for item in assessed.evidence
                    if item.media_kind is GeneratedMediaKind.VIDEO
                ]
                if len(videos) != 1 or len(assessed.evidence) != 1:
                    raise ValueError("Require one authoritative video output")
                proof = videos[0]
                metadata = dict(task.metadata)
                if (
                    metadata.get("completion_reconciliation.status") != "completed"
                    or metadata.get("completion_reconciliation.authority_fingerprint")
                    != task.authority.fingerprint
                    or any(
                        metadata.get(f"completion_reconciliation.output.001.{key}") != value
                        for key, value in {
                            "contract": proof.contract,
                            "kind": proof.media_kind.value,
                            "selection_id": proof.selection_id,
                            "media_id": proof.media_id,
                            "revision": str(proof.revision),
                        }.items()
                    )
                ):
                    raise ValueError(
                        "Current selection differs from persisted task completion evidence"
                    )
                record = self.media.get(proof.media_id)
                if record is None:
                    raise ValueError("Selected media record missing")
                if (
                    plan.shot_id != shot_id
                    or task.shot_id != shot_id
                    or record.scope.shot_id != shot_id
                    or task.episode_id != authority.episode_id
                    or record.scope.episode_id != authority.episode_id
                ):
                    raise ValueError(
                        "Selected media Episode/Shot identity mismatch: "
                        f"expected Episode {authority.episode_id!r}, Shot {shot_id!r}; "
                        f"plan Shot {plan.shot_id!r}; "
                        f"task {task.episode_id!r}/{task.shot_id!r}; "
                        f"media {record.scope.episode_id!r}/{record.scope.shot_id!r}"
                    )
                if not _scene_identity_matches(
                    authority.episode_id,
                    shot_id,
                    plan.scene_id,
                    task.scene_id,
                    record.scope.scene_id,
                ):
                    raise ValueError(
                        "Selected media Shot/Scene identity mismatch: "
                        f"Episode {authority.episode_id!r}, Shot {shot_id!r}; "
                        f"planned Scene {plan.scene_id!r}, task Scene {task.scene_id!r}, "
                        f"media Scene {record.scope.scene_id!r}"
                    )
                ref = approval_evidence_reference(record)
                if not record.file.checksum_sha256:
                    raise ValueError("Selected media checksum missing")
                path = self._path(record.file.relative_path)
                if (
                    not ref
                    or path.stat().st_size != record.file.size_bytes
                    or _digest(path) != record.file.checksum_sha256
                ):
                    raise ValueError("Selected media approval or file integrity mismatch")
                dialogue = str(plan.dialogue_requirement or "").strip().casefold().rstrip(".")
                silent_values = {
                    "",
                    "none",
                    "no dialogue",
                    "no dialogue required",
                    "no spoken dialogue",
                    "no spoken dialogue required",
                    "silent",
                    "not applicable",
                }
                if dialogue not in silent_values:
                    raise ValueError(
                        "Dialogue requirement needs separate post-production qualification"
                    )
                if any(
                    str(item.get("spoken_content", "")).strip().casefold().rstrip(".")
                    not in silent_values
                    or "spoken_content" not in item
                    for item in package.dialogue
                ):
                    raise ValueError(
                        "Governed dialogue needs separate post-production qualification"
                    )
                frames = self.probe(path)
                if frames != plan.target_runtime_seconds * 24:
                    raise ValueError("Decoded source length differs from governed Shot duration")
                rows.append(
                    QualifiedShot(
                        shot_id,
                        task.task_id,
                        task.authority.fingerprint,
                        proof.selection_id,
                        record.media_id,
                        record.revision,
                        record.file.relative_path,
                        record.file.checksum_sha256,
                        frames,
                        plan.continuity_in,
                        plan.continuity_out,
                    )
                )
                selected.append((shot_id, record, 0, frames, ref))
                production_ids.append(task.production_id)
            except (
                OSError,
                RuntimeError,
                ValueError,
                KeyError,
                TypeError,
                ZeroDivisionError,
            ) as exc:
                blockers.append(f"{shot_id}: {exc}")
        if blockers:
            raise ValueError("\n".join(blockers))
        snapshot = build_planning_snapshot(
            authority.episode_id, self.planning, tuple(production_ids), "comparison-only"
        )
        if snapshot.shot_ids != authority.required_shot_ids:
            raise ValueError("Planning Shot order changed")
        seed = _fingerprint(
            {"snapshot": snapshot.planning_fingerprint, "shots": [asdict(r) for r in rows]}
        )
        timeline = build_partial_draft(
            authority,
            snapshot.scope,
            f"AP2-{authority.episode_id}",
            "REV-" + seed[:24].upper(),
            tuple(selected),
        )
        verified = self.validator.validate(timeline, final_use=True)
        if not verified.allowed:
            raise ValueError("; ".join(verified.blockers))
        return EpisodeQualification(authority, snapshot, timeline, tuple(rows))

    def output_directory(self, proposal: EpisodeQualification) -> Path:
        directory = (
            self.root / "Media Output" / "episode_qualification" / proposal.fingerprint
        ).resolve()
        if not directory.is_relative_to(self.root):
            raise ValueError("Unsafe qualification output directory")
        return directory

    def _fresh(self, observed: EpisodeQualification) -> EpisodeQualification:
        fresh = self.prepare(observed.authority.episode_id)
        if fresh.fingerprint != observed.fingerprint:
            raise ValueError("Episode authority or selected media changed; review again")
        return fresh

    def _declaration_id(self, proposal: EpisodeQualification) -> str:
        return "DECL-AP2-" + proposal.fingerprint.upper()

    def publish(self, observed: EpisodeQualification, operator: str, continuity_notes: str) -> Path:
        """Explicit complete timeline + Shot-set declaration; no media or task mutation."""
        if not operator.strip() or not continuity_notes.strip():
            raise ValueError("Named operator and full timeline/boundary review notes are required")
        proposal = self._fresh(observed)
        snapshot = build_planning_snapshot(
            proposal.authority.episode_id,
            self.planning,
            (proposal.snapshot.production_id,),
            operator,
        )
        if snapshot.scope != proposal.timeline.scope:
            raise ValueError("Planning snapshot changed")
        persisted = self.snapshots.get(snapshot.episode_id, snapshot.revision_id)
        if persisted is None:
            self.snapshots.create(snapshot)
        elif persisted.scope != snapshot.scope or persisted.shot_ids != snapshot.shot_ids:
            raise ValueError("Existing planning snapshot differs")
        timeline = proposal.timeline
        prior = self.timelines.get(timeline.assembly_id, timeline.revision_id)
        if prior is None:
            initialize_governed_episode_timeline(
                proposal.authority, timeline, self.timelines, self.validator
            )
        elif prior != timeline:
            raise ValueError("Existing timeline differs")
        readiness = self.shot_completion.assess(timeline, proposal.authority.required_shot_ids)
        if not readiness.ready:
            raise ValueError("; ".join(readiness.blockers))
        declaration_id = self._declaration_id(proposal)
        declaration = self.declarations.get(declaration_id)
        if declaration is None:
            self.shot_completion.declare(
                timeline,
                proposal.authority.required_shot_ids,
                declaration_id=declaration_id,
                operator_id=operator.strip(),
                observed_fingerprint=readiness.fingerprint,
            )
        elif (
            declaration.readiness_fingerprint != readiness.fingerprint
            or declaration.operator_id != operator.strip()
        ):
            raise ValueError("Existing Shot-set declaration differs")
        path = self.output_directory(proposal) / "timeline_review.json"
        _write_once(
            path,
            {
                "policy": POLICY,
                "qualification": proposal.fingerprint,
                "timeline_fingerprint": timeline.fingerprint,
                "declaration_id": declaration_id,
                "operator": operator.strip(),
                "continuity_notes": continuity_notes.strip(),
                "shots": [asdict(row) for row in proposal.shots],
            },
        )
        return path

    def _require_review(self, proposal: EpisodeQualification) -> dict[str, Any]:
        timeline = proposal.timeline
        review = _read_json(self.output_directory(proposal) / "timeline_review.json")
        declaration = self.declarations.get(self._declaration_id(proposal))
        snapshot = self.snapshots.get(proposal.snapshot.episode_id, proposal.snapshot.revision_id)
        readiness = self.shot_completion.assess(timeline, proposal.authority.required_shot_ids)
        if (
            review.get("policy") != POLICY
            or review.get("qualification") != proposal.fingerprint
            or review.get("timeline_fingerprint") != timeline.fingerprint
            or review.get("declaration_id") != self._declaration_id(proposal)
            or review.get("shots") != [asdict(row) for row in proposal.shots]
            or not str(review.get("operator", "")).strip()
            or not str(review.get("continuity_notes", "")).strip()
            or self.timelines.get(timeline.assembly_id, timeline.revision_id) != timeline
            or snapshot is None
            or snapshot.scope != timeline.scope
            or snapshot.shot_ids != readiness.expected_shot_ids
            or not readiness.ready
            or declaration is None
            or declaration.scope != timeline.scope
            or declaration.readiness_fingerprint != readiness.fingerprint
            or declaration.operator_id != review["operator"]
            or declaration.expected_shot_ids != readiness.expected_shot_ids
            or declaration.selected_media_ids != tuple(row.media_id for row in proposal.shots)
        ):
            raise ValueError("Persisted timeline, review or Shot-set declaration is not current")
        return review

    def assemble(self, observed: EpisodeQualification) -> Path:
        """Explicit CPU-only assembly, never overwrite an existing output."""
        proposal = self._fresh(observed)
        review = self._require_review(proposal)
        directory = self.output_directory(proposal)
        output = directory / "episode.mp4"
        receipt = directory / "technical.json"
        if output.exists() or receipt.exists():
            return self.verify_output(proposal)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            stage = Path(tmp)
            files = []
            for index, shot in enumerate(proposal.shots):
                target = stage / f"shot{index:05d}.mp4"
                shutil.copyfile(self._path(shot.relative_path), target)
                if _digest(target) != shot.sha256:
                    raise ValueError("Source bytes changed during assembly")
                files.append(target)
            candidate = stage / "candidate.mp4"
            if len(files) == 1:
                shutil.copyfile(files[0], candidate)
                if _digest(candidate) != proposal.shots[0].sha256:
                    raise ValueError("Single-shot assembly is not an exact source copy")
                decoded = None
            else:
                listing = stage / "shots.txt"
                listing.write_text("".join(f"file '{p.name}'\n" for p in files), encoding="utf-8")
                _run(
                    [
                        "ffmpeg",
                        "-xerror",
                        "-v",
                        "error",
                        "-f",
                        "concat",
                        "-safe",
                        "1",
                        "-i",
                        listing.name,
                        "-map",
                        "0:v:0",
                        "-c",
                        "copy",
                        "-movflags",
                        "+faststart",
                        "-n",
                        candidate.name,
                    ],
                    cwd=stage,
                )
                expected = tuple(digest for path in files for digest in _frame_hashes(path))
                actual = _frame_hashes(candidate)
                if actual != expected or len(actual) != proposal.timeline.total_frames:
                    raise ValueError("Assembled decoded frames differ from ordered source frames")
                decoded = _fingerprint(actual)
            if self.probe(candidate) != proposal.timeline.total_frames:
                raise ValueError("Assembled frame count differs from timeline")
            self._fresh(proposal)
            if self._require_review(proposal) != review:
                raise ValueError("Timeline review changed during assembly")
            evidence = {
                "qualification": proposal.fingerprint,
                "policy": POLICY,
                "timeline_review_sha256": _digest(directory / "timeline_review.json"),
                "output_sha256": _digest(candidate),
                "bytes": candidate.stat().st_size,
                "frames": proposal.timeline.total_frames,
                "fps": 24,
                "width": 1280,
                "height": 720,
                "decoded_frame_fingerprint": decoded,
                "status": "generated_pending_final_qc",
            }
            os.link(candidate, output)
            _write_once(receipt, evidence)
        return output

    def verify_output(self, observed: EpisodeQualification) -> Path:
        proposal = self._fresh(observed)
        self._require_review(proposal)
        directory = self.output_directory(proposal)
        path = directory / "episode.mp4"
        if path.is_symlink() or not path.is_file():
            raise ValueError("Episode candidate missing or not a regular managed file")
        evidence = _read_json(directory / "technical.json")
        if (
            evidence.get("qualification") != proposal.fingerprint
            or evidence.get("policy") != POLICY
            or evidence.get("timeline_review_sha256") != _digest(directory / "timeline_review.json")
            or evidence.get("output_sha256") != _digest(path)
            or evidence.get("bytes") != path.stat().st_size
            or evidence.get("frames") != proposal.timeline.total_frames
            or (evidence.get("fps"), evidence.get("width"), evidence.get("height"))
            != (24, 1280, 720)
            or evidence.get("status") != "generated_pending_final_qc"
            or self.probe(path) != proposal.timeline.total_frames
        ):
            raise ValueError("Existing episode candidate technical evidence mismatch")
        if len(proposal.shots) == 1:
            if (
                _digest(path) != proposal.shots[0].sha256
                or evidence.get("decoded_frame_fingerprint") is not None
            ):
                raise ValueError("Single-shot output differs from source bytes")
        else:
            expected = tuple(
                h for shot in proposal.shots for h in _frame_hashes(self._path(shot.relative_path))
            )
            actual = _frame_hashes(path)
            if (
                actual != expected
                or len(actual) != proposal.timeline.total_frames
                or evidence.get("decoded_frame_fingerprint") != _fingerprint(actual)
            ):
                raise ValueError(
                    "Episode decoded frame sequence differs from ordered source frames"
                )
        return path

    def record_final_qc(
        self, observed: EpisodeQualification, operator: str, notes: str, passed: bool
    ) -> Path:
        if not operator.strip() or not notes.strip():
            raise ValueError("Named final reviewer and full-output QC notes are required")
        path = self.verify_output(observed)
        receipt = path.parent / "final_qc.json"
        _write_once(
            receipt,
            {
                "qualification": observed.fingerprint,
                "operator": operator.strip(),
                "notes": notes.strip(),
                "decision": "passed" if passed else "failed",
                "output_sha256": _digest(path),
                "technical_sha256": _digest(path.parent / "technical.json"),
            },
        )
        return receipt

    def verified_source(self, observed: EpisodeQualification, index: int) -> Path:
        proposal = self._fresh(observed)
        if not 0 <= index < len(proposal.shots):
            raise ValueError("Select a verified Shot")
        return self._path(proposal.shots[index].relative_path)

    def inspect_published(self, observed: EpisodeQualification) -> dict[str, Any]:
        return self._require_review(self._fresh(observed))

    def inspect_final_qc(self, observed: EpisodeQualification) -> dict[str, Any] | None:
        output = self.verify_output(observed)
        path = output.parent / "final_qc.json"
        if not path.exists():
            return None
        recorded = _read_json(path)
        if (
            recorded.get("qualification") != observed.fingerprint
            or recorded.get("output_sha256") != _digest(output)
            or recorded.get("technical_sha256") != _digest(output.parent / "technical.json")
            or recorded.get("decision") not in {"passed", "failed"}
            or not str(recorded.get("operator", "")).strip()
            or not str(recorded.get("notes", "")).strip()
        ):
            raise ValueError("Final QC evidence differs from the current output")
        return recorded
