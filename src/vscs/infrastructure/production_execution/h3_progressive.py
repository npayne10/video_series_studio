"""A single governed formation join. Never treat a prefix as a finished shot."""

from __future__ import annotations

import hashlib
import json
import subprocess
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageFilter, ImageStat

from vscs.application.cinematic_reveal import formation_end, reviewed_reveal_plan

from . import h3_span_spatial as spatial


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def directory(project: Path, compiled: Any) -> Path:
    return spatial.current(project.resolve(), compiled)


def extract(video: Path, index: int, target: Path) -> None:
    if index < 0:
        raise ValueError("Missing preceding frame.")
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(video),
            "-vf",
            f"select=eq(n\\,{index})",
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-",
        ],
        capture_output=True,
        timeout=120,
    )
    if result.returncode or not result.stdout:
        raise ValueError(f"Cannot extract normalized boundary frame {index}.")
    target.write_bytes(result.stdout)


@dataclass(frozen=True)
class Formation:
    count: int = 3
    width: int = 4
    x: int = 73
    y: int = 34
    spacing: int = 8
    opacity: int = 65


def compose(boundary: Image.Image, master: Image.Image, layout: Formation) -> Image.Image:
    """Propose a distant staggered formation using the canonical broadside."""
    from PIL import ImageOps

    image = boundary.convert("RGB")
    w, h = image.size
    if not (
        2 <= layout.count <= 7
        and 2 <= layout.width <= 9
        and 3 <= layout.spacing <= 20
        and 20 <= layout.opacity <= 100
    ):
        raise ValueError("Review formation count, size, spacing and visibility.")
    source = master.convert("RGBA")
    if source.getchannel("A").tobytes().count(b"\xff") == source.width * source.height:
        # Dark space masters: keep the connected hull, discard isolated stars.
        mask = source.convert("L").point(lambda v: 255 if v > 20 else 0)
        mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(11))
        mask = mask.filter(ImageFilter.GaussianBlur(2))
        source.putalpha(mask)
    box = source.getchannel("A").getbbox()
    if not box:
        raise ValueError("No visible ship in this master. Review its background.")
    source = source.crop(box)
    if source.width < source.height * 2:
        raise ValueError("Use a reviewed broadside with a transparent or dark space background.")
    width = round(w * layout.width / 100)
    ship = ImageOps.contain(source, (width, max(1, width // 2)), Image.Resampling.LANCZOS)
    ship.putalpha(ship.getchannel("A").point(lambda v: round(v * layout.opacity / 100)))
    for i in range(layout.count):
        row = (i + 1) // 2
        x = round(w * (layout.x + row * layout.spacing * 0.65) / 100) - ship.width // 2
        y = (
            round(h * (layout.y + (-1 if i % 2 else 1) * row * layout.spacing) / 100)
            - ship.height // 2
        )
        if (
            min(x, y) < 0
            or x + ship.width > w
            or y + ship.height > h
            or h * layout.spacing / 100 <= ship.height
        ):
            raise ValueError("Formation overlaps or leaves the frame. Adjust spacing or position.")
        image.paste(ship, (x, y), ship)
    if ImageChops.difference(image, boundary.convert("RGB")).getbbox() is None:
        raise ValueError("Formation is invisible. Review the source and composition.")
    return image


def suggest(image: Image.Image, rightward: bool) -> Formation:
    # Prefer open space ahead, avoiding bright or highly textured regions.
    def score(point: tuple[int, int]) -> float:
        x, y = point
        area = image.convert("L").crop(
            (
                image.width * (x - 6) // 100,
                image.height * (y - 13) // 100,
                image.width * (x + 12) // 100,
                image.height * (y + 13) // 100,
            )
        )
        stats = ImageStat.Stat(area)
        return float(stats.mean[0] + 3 * stats.stddev[0])

    x, y = min(
        ((x, y) for x in ((70, 80, 60) if rightward else (20, 30, 15)) for y in (36, 60, 23, 76)),
        key=score,
    )
    return Formation(x=x, y=y)


def verify_prefix(root: Path, compiled: Any, execution: Any, workflow: str) -> tuple[Path, Path]:
    saved = json.loads((root / "verified.json").read_text(encoding="utf8"))
    raw = Path(saved["raw"])
    normalized = root / "prefix.mp4"
    if saved != receipt(root, compiled, execution, workflow, raw):
        raise ValueError("Saved first span or its authority changed. Inspect recovery evidence.")
    return raw, normalized


def receipt(
    root: Path, compiled: Any, execution: Any, workflow: str, raw: Path
) -> dict[str, object]:
    return {
        "task": compiled.task_id,
        "package": compiled.package_fingerprint,
        "job": execution.job_id,
        "workflow": workflow,
        "last": execution.global_through_frame,
        "raw": str(raw),
        "raw_sha256": digest(raw),
        "normalized": digest(root / "prefix.mp4"),
        "boundary": digest(root / "boundary.png"),
    }


def reusable(
    project: Path, compiled: Any, plan: Any, provider: Any, workflow: str | None = None
) -> tuple[Path, Path] | None:
    if len(plan.spans) != 2:
        return None
    root = directory(project, compiled)
    if not root.exists():
        if spatial.direction(compiled):
            raise ValueError("Prepare and verify the orbital opening before continuation.")
        return None
    from .minimax_h3_span_adapter import MiniMaxH3SpanAdapterCompiler

    first, second = plan.spans
    adapter = MiniMaxH3SpanAdapterCompiler(project)
    (requirement,) = adapter._requirements(compiled).requirements
    key = adapter.keyframes.require_approved(requirement)
    evidence = provider.execution_evidence(first)
    raw, normalized = verify_prefix(root, compiled, first, str(evidence["workflow_fingerprint"]))
    if (
        (workflow is not None and evidence["workflow_fingerprint"] != workflow)
        or key.source_boundary_image_sha256 != digest(root / "boundary.png")
        or key.image_sha256 != second.guide_image_sha256
        or evidence["output_sha256"] != digest(raw)
        or evidence["job_id"] != first.job_id
        or second.global_start_frame != first.global_through_frame + 1
    ):
        raise ValueError("H3 introduction does not match the verified first span.")
    sign = spatial.direction(compiled)
    if sign:
        spatial.screen(
            normalized, project / first.guide_image_path, sign, first.governed_frame_count
        )
        with (
            Image.open(root / "boundary.png") as before,
            Image.open(project / second.guide_image_path) as after,
        ):
            spatial.clearance(before, after, sign)
    return raw, normalized


class FormationStage:
    def __init__(self, backend: Any, task: str) -> None:
        self.backend = backend
        self.task = task
        self.service = backend.scheduled_h3_service(task, "production", spans=True)
        self.compiled = self.service._compiled_for_task(task)
        self.root = directory(self.service.project_directory, self.compiled)
        self.boundary = self.root / "boundary.png"
        self.complete = (self.root / "verified.json").is_file()
        (self.requirement,) = self.service.plan_compiler._requirements(self.compiled).requirements
        self.report, self.first = self.inspect()
        if (
            (self.root / "launch.json").exists()
            and not self.complete
            and not (
                self.service.project_directory
                / ".vscs"
                / "h3_provider_jobs"
                / f"{self.first.job_id}.json"
            ).exists()
        ):
            raise ValueError(
                "Opening launch unresolved. Inspect ComfyUI history. No automatic retry."
            )
        self.master = self.reference()
        if not self.complete and (self.root / "launch.json").exists():
            self.recover()
        if self.complete:
            self.verify()

    def reference(self) -> Path:
        r = self.requirement
        (asset,) = r.introduced_asset_ids
        plan = reviewed_reveal_plan(self.compiled.timed_asset_presence)
        if plan is None:
            raise ValueError("Review and save formation timing first.")
        (row,) = (p for p in plan.presences if p.asset_id == asset)
        end = formation_end(row)
        if (
            end is None
            or row.from_frame != r.target_global_frame_index
            or row.through_frame != self.compiled.frame_count - 1
        ):
            raise ValueError("A single reviewed ship formation through the shot is required.")
        self.end = end
        refs = tuple(
            item
            for item in self.compiled.reference_plan["references"]
            if item.get("asset_id") == asset
            and item["reference_id"] in r.introduced_reference_ids
            and item["role"] == "group_identity"
            and item["provider_ready"] is True
        )
        if len(refs) != 1:
            raise ValueError(
                "Select one provider-ready group identity for the introduced ship in Reference Suitability."
            )
        ref = refs[0]
        path = (self.service.project_directory / ref["source_path"]).resolve()
        if (
            not path.is_relative_to(self.service.project_directory)
            or digest(path) != ref["file_checksum"]
        ):
            raise ValueError("Stale or external group master. Review reference suitability.")
        with Image.open(path) as image:
            image.verify()
        return Path(path)

    def inspect(self) -> tuple[Any, Any]:
        self.backend.require_scheduled_h3(self.task, "production")
        status = self.backend.timed_span_acceptance_status_for_profile(
            self.task, profile="production"
        )
        r = self.requirement
        if (
            status.span_count != 2
            or status.assembly_present
            or tuple(status.pending_keyframe_requirement_ids) != (r.requirement_id,)
            or self.backend._h3_claim_path(self.task, "production").exists()
            or self.backend.provider_production_adoptions.adoption_for(self.task, "production")
            is not None
        ):
            raise ValueError(
                "Expected one outstanding H3 introduction and no final launch or adoption."
            )
        c = self.service._compiled_for_task(self.task)
        if c.package_fingerprint != self.compiled.package_fingerprint or c.frames_per_second != 24:
            raise ValueError("H3 production package changed or unsupported frame rate.")
        adapter = self.service.plan_compiler
        first = adapter.compile_execution(c, sequence_number=1)
        if (
            first.global_through_frame != r.source_global_frame_index
            or first.global_through_frame + 1 != r.target_global_frame_index
            or first.span_id != r.source_span_id
            or r.target_through_frame != c.frame_count - 1
            or any(s.asset_id in r.introduced_asset_ids for s in first.reference_slots)
        ):
            raise ValueError("Inconsistent formation boundary or future reference in the opening.")
        return self.service._preflight_compiled(c, opening_only=True), first

    def verify(self) -> None:
        if self.inspect() != (self.report, self.first) or self.reference() != self.master:
            raise ValueError("H3 introduction authority changed.")
        verify_prefix(self.root, self.compiled, self.first, self.report.workflow_fingerprints[0])

    def screening(self) -> str:
        sign = spatial.direction(self.compiled)
        if not sign:
            return ""
        self.verify()
        return spatial.screen(
            self.root / "prefix.mp4",
            self.service.project_directory / self.first.guide_image_path,
            sign,
            self.first.governed_frame_count,
        )

    def reject_opening(self, actor: str, reason: str) -> None:
        if (
            not self.complete
            or not spatial.direction(self.compiled)
            or directory(self.service.project_directory, self.compiled) != self.root
        ):
            raise ValueError("Select the current completed orbital opening")
        self.verify()
        spatial.reject(self.root, self.compiled, actor, reason)

    def claim(self, workflow: str) -> dict[str, Any]:
        data = {"task": self.task, "plan": self.report.plan_fingerprint, "workflow": workflow}
        if getattr(self.first, "spatial_attempt", None):
            data["spatial"] = self.first.spatial_attempt
        return data

    def render(self, hardware: Any, *, authorized: bool) -> Any:
        if authorized is not True or self.complete or self.inspect() != (self.report, self.first):
            raise ValueError("A fresh opening-only authorisation is required.")
        from .minimax_h3_comfyui_provider import LiveMiniMaxH3ComfyUISpanProvider

        runner = self.service.orchestrator
        provider = runner.provider
        if not isinstance(provider, LiveMiniMaxH3ComfyUISpanProvider):
            raise ValueError("H3 live provider required.")
        workflow = self.report.workflow_fingerprints[0]

        def guard(execution: Any, job: Any) -> None:
            if (
                execution != self.first
                or job.job_id != execution.job_id
                or job.workflow_fingerprint != workflow
                or job.model_config_fingerprint != self.report.model_config_fingerprints[0]
                or self.inspect() != (self.report, self.first)
                or self.reference() != self.master
                or provider.probe_readiness().runtime_identity() != hardware.runtime_identity()
            ):
                raise ValueError("Opening payload or runtime changed. No submission.")

            self.root.mkdir(parents=True, exist_ok=True)
            with (self.root / "launch.json").open("x", encoding="utf8") as stream:
                json.dump(
                    self.claim(workflow),
                    stream,
                )

        provider.submission_guard = guard
        try:
            provider.render(self.first)
        finally:
            provider.submission_guard = None
            with suppress(Exception):
                provider.free_models_and_memory()
        self.recover()
        return self.backend.timed_span_acceptance_status_for_profile(
            self.task, profile="production"
        )

    def recover(self) -> None:
        """Resume normalization only with matching durable terminal evidence."""
        runner = self.service.orchestrator
        provider = runner.provider
        workflow = self.report.workflow_fingerprints[0]
        claim = json.loads((self.root / "launch.json").read_text(encoding="utf8"))
        if claim != self.claim(workflow):
            raise ValueError("Opening claim is stale. Inspect the original run.")
        try:
            evidence = provider.execution_evidence(self.first)
        except (RuntimeError, OSError, ValueError) as exc:
            raise ValueError(
                "Opening launch unresolved. Inspect ComfyUI history. No automatic retry."
            ) from exc
        raw = Path(evidence["output_path"]).resolve()
        if (
            not raw.is_relative_to(self.service.comfyui_output_directory)
            or evidence["job_id"] != self.first.job_id
            or evidence["workflow_fingerprint"] != workflow
            or evidence["model_config_fingerprint"] != self.report.model_config_fingerprints[0]
            or evidence["output_sha256"] != digest(raw)
        ):
            raise ValueError("H3 raw output changed.")
        normalized = runner.normalizer.normalize(
            raw,
            self.root / "prefix.mp4",
            provider_frame_count=self.first.provider_frame_count,
            governed_frame_count=self.first.governed_frame_count,
            frames_per_second=self.compiled.frames_per_second,
            resolution=self.first.resolution,
        )
        extract(normalized, self.first.global_through_frame, self.boundary)
        with (self.root / "verified.json").open("x", encoding="utf8") as stream:
            json.dump(receipt(self.root, self.compiled, self.first, workflow, raw), stream)
        self.complete = True


def check_spatial_approval(
    project: Path, package: dict[str, Any], source: Path, image: Path
) -> None:
    """Recheck the active prefix on both manual and automated keyframe approval."""
    from types import SimpleNamespace

    from .minimax_h3_span_adapter import MiniMaxH3SpanAdapterCompiler

    task = (package.get("task") or {}).get("task_id")
    if (
        not task
        or package.get("profile") != "production"
        or not package.get("timed_asset_presence")
    ):
        return
    c: Any = SimpleNamespace(
        **{
            **package,
            **package["task"],
            **(package.get("render") or {}),
            **(package.get("prompt") or {}),
            **(package.get("continuity") or {}),
        }
    )
    sign = spatial.direction(c)
    if not sign:
        return
    root = directory(project, c)
    if not root.exists() and not root.name.startswith("retry-"):
        return  # No H3 progressive attempt for this task.
    if source != root / "boundary.png" or not (root / "verified.json").exists():
        raise ValueError("Use the current verified H3 formation boundary.")
    first = MiniMaxH3SpanAdapterCompiler(project).compile_execution(c, sequence_number=1)
    claim = json.loads((root / "launch.json").read_text(encoding="utf8"))
    _, video = verify_prefix(root, c, first, claim["workflow"])
    spatial.screen(video, project / first.guide_image_path, sign, first.governed_frame_count)
    with Image.open(source) as before, Image.open(image) as after:
        spatial.clearance(before, after, sign)
