"""Read-only H3 diagnostics. The only decision owner is the human QC service."""

from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageStat

SIZE = (256, 144)
FPS = 24
LIMIT = 480


@dataclass(frozen=True)
class Source:
    path: Path
    checksum: str
    count: int

    def check(self) -> None:
        if not 2 <= self.count <= LIMIT:
            raise ValueError("Unsupported H3 review length")
        with self.path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != self.checksum:
                raise ValueError("Review source checksum mismatch")


@dataclass(frozen=True)
class Finding:
    frame: int
    reason: str

    def describe(self) -> str:
        return f"{self.frame - 1} → {self.frame} ({self.frame / FPS:.3f}s) {self.reason}"


@dataclass(frozen=True)
class Analysis:
    frames: tuple[bytes, ...]
    cuts: tuple[int, ...]
    findings: tuple[Finding, ...]


def decode(source: Source) -> tuple[bytes, ...]:
    source.check()
    stride = SIZE[0] * SIZE[1] * 3
    result = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(source.path),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            "scale=256:144:flags=area",
            "-fps_mode",
            "passthrough",
            "-frames:v",
            str(source.count + 1),
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        capture_output=True,
        timeout=60,
        check=True,
    )
    if len(result.stdout) != stride * source.count:
        raise ValueError("Decoded frame count differs from the technical receipt")
    source.check()
    return tuple(result.stdout[i : i + stride] for i in range(0, len(result.stdout), stride))


def analyze(frames: tuple[bytes, ...]) -> Analysis:
    if not 2 <= len(frames) <= LIMIT:
        raise ValueError("Invalid number of review frames")
    changes = [0.0]
    previous = None
    edge = []
    for pixels in frames:
        current = Image.frombytes("RGB", SIZE, pixels)
        if previous is not None:
            diff = ImageChops.difference(current, previous)
            changes.append(sum(ImageStat.Stat(diff).mean) / 3)
        previous = current
        # A bright subject touching the inner right margin can indicate loss of
        # lead room on a dark wide shot. This is not object recognition.
        gray = current.convert("L")

        def occupancy(box: tuple[int, int, int, int], image: Image.Image = gray) -> float:
            area = image.crop(box)
            return sum(area.histogram()[48:]) / (area.width * area.height)

        edge.append(
            (occupancy((8, 0, 248, 144)), occupancy((244, 0, 250, 144)), occupancy((6, 0, 12, 144)))
        )
    findings = []
    cuts = []
    for i, d in enumerate(changes[1:], 1):
        nearby = changes[max(1, i - 12) : i] + changes[i + 1 : i + 13]
        if d >= 12 and d >= 5 * median(nearby or [0.0]):
            cuts.append(i)
            findings.append(Finding(i, f"Possible cut or flash (mean RGB change {d:.1f}/255)"))
    # Report only sustained departures from the opening, once per metric.
    for column, label in enumerate(
        ("Bright area grew substantially", "Right margin occupied", "Left margin occupied")
    ):
        initial = edge[0][column]
        if initial > (0.35 if column == 0 else 0.08):
            continue
        threshold = max(initial * 1.6, initial + 0.10) if column == 0 else 0.16
        run = 0
        for index, row in enumerate(edge):
            run = run + 1 if row[column] >= threshold else 0
            if run == 8:
                findings.append(Finding(index - 7, label + " — check framing and coverage"))
                break
    return Analysis(frames, tuple(cuts), tuple(sorted(findings, key=lambda f: f.frame)))


def compare(final: Analysis, native: Analysis) -> str:
    shared = [i for i in final.cuts if i in native.cuts]
    only = [i for i in final.cuts if i not in native.cuts]
    earlier = [i for i in native.cuts if i < len(final.frames) and i not in final.cuts]
    if not (shared or only or earlier):
        return "No abrupt change flagged in the common interval. Watch both views."
    return " • ".join(
        f"{label} {', '.join(map(str, indices))}"
        for label, indices in (
            ("Also present in native output at", shared),
            ("Delivery detection only at", only),
            ("Native detection only at", earlier),
        )
        if indices
    )


def native_source(
    root: Path, relative: str, receipt_path: str, checksum: str, count: int
) -> Source:
    root = root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or path != Path(receipt_path).resolve() or not path.is_file():
        raise ValueError("Native output missing or outside the verified output directory")
    return Source(path, checksum, count)


@dataclass(frozen=True)
class ReviewInputs:
    final: Source
    native: Source | None
    reviewer: str
    unavailable: str = ""
    travel: int | None = None
    continuous: bool = False


@dataclass(frozen=True)
class Report:
    final: Analysis
    native: Analysis | None
    comparison: str

    def draft(self) -> str:
        lines = [f"Automated screening at {FPS} fps, zero-based. Confirm visually."]
        lines.extend(f.describe() for f in self.final.findings[:12])
        if len(self.final.findings) > 12:
            lines.append("More events in the inspector.")
        if not self.final.cuts:
            lines.append("No abrupt change flagged. Continuous motion remains unverified.")
        return "\n".join([*lines, self.comparison])


def inspect(inputs: ReviewInputs) -> Report:
    final = analyze(decode(inputs.final))
    native = None
    detail = inputs.unavailable
    if inputs.native:
        try:
            native = analyze(decode(inputs.native))
            detail = compare(final, native)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            detail = str(exc)
    if not native:
        detail = f"Native comparison unavailable. {detail}"
    if inputs.travel is not None:
        from .h3_adaptive_tracking import compare_motion

        detail += " " + compare_motion(final.frames, inputs.travel, continuous=inputs.continuous)
    return Report(final, native, detail)


def receipt_inputs(
    final: Path, checksum: str, root: Path, technical: dict[str, object], reviewer: str = ""
) -> ReviewInputs:
    delivery = technical.get("final")
    if (
        not isinstance(delivery, dict)
        or delivery.get("sha256") != checksum
        or delivery.get("frames_per_second") != FPS
    ):
        raise ValueError("Delivery does not match the H3 receipt")
    source = Source(final, checksum, int(delivery["frame_count"]))
    try:
        provider = technical["provider"]
        raw = technical["native"]
        if (
            not isinstance(raw, dict)
            or not isinstance(provider, dict)
            or raw.get("frames_per_second") != FPS
            or raw["sha256"] != provider["output_sha256"]
            or int(raw["frame_count"]) < source.count
        ):
            raise ValueError("Inconsistent native receipt")
        native = native_source(
            root,
            raw["relative_path"],
            provider["output_path"],
            raw["sha256"],
            int(raw["frame_count"]),
        )
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return ReviewInputs(source, None, reviewer, str(exc))
    return ReviewInputs(source, native, reviewer)


def main() -> None:
    """Inspect archived or rejected candidates without reopening a decision."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("technical", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    evidence = json.loads(args.technical.read_text(encoding="utf-8"))
    record = evidence["final"]
    path = (args.project / record["relative_path"]).resolve()
    if not path.is_relative_to(args.project.resolve()):
        parser.error("Delivery outside project")
    inputs = receipt_inputs(path, record["sha256"], args.output, evidence)
    print("Delivery SHA-256", inputs.final.checksum)
    print(inspect(inputs).draft())


if __name__ == "__main__":
    main()
