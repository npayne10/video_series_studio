"""AP2-RES-01: offline native/output spatial authority and genuine CPU media probes."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from vscs.infrastructure.production_execution.h3_resolution import (
    H3ResolutionError,
    H3ResolutionPlan,
)
from vscs.infrastructure.production_execution.minimax_h3_span_orchestration import (
    FFmpegMiniMaxH3SpanNormalizer,
    MiniMaxH3SpanOrchestrationError,
)

MEDIA_TOOLS = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def test_current_governed_resolution_plan_preserves_full_native_raster():
    plan = H3ResolutionPlan(1280, 720)
    assert (plan.native_width, plan.native_height) == (608, 352)
    assert plan.selector_inputs() == {
        "aspect_ratio": "16:9 (Widescreen)",
        "megapixels": 0.2,
        "multiple": 32,
    }
    assert (plan.fit_width, plan.pad_left) == (1244, 18)
    assert plan.fit_width + 2 * plan.pad_left == plan.target_width
    assert abs(plan.fit_width - 608 * 720 / 352) <= 2
    assert (
        plan.to_dict()["native_dimensions_evidence"]
        == "historical-observation; verify decoded output"
    )
    assert "crop" not in plan.spatial_filter


@pytest.mark.parametrize("width,height", [(1280, 721), (1024, 1024), (0, 0), (1281, 720)])
def test_unsupported_target_is_blocked(width: int, height: int):
    with pytest.raises(H3ResolutionError, match="16:9"):
        H3ResolutionPlan(width, height)


def _video(path: Path, *, width: int = 608, height: int = 352, sar: str = "1") -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=red:s={width}x{height}:r=24",
            "-vf",
            f"drawbox=x=iw/2:y=0:w=iw/2:h=ih:c=blue:t=fill,setsar={sar}",
            "-frames:v",
            "5",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


@pytest.mark.skipif(not MEDIA_TOOLS, reason="FFmpeg and ffprobe required for CPU media test")
def test_actual_cpu_normalization_preserves_content_and_exact_output(tmp_path: Path):
    source = tmp_path / "native.mp4"
    _video(source)
    source_bytes = source.read_bytes()
    inspector = FFmpegMiniMaxH3SpanNormalizer(tmp_path)
    final = inspector.normalize(
        source,
        tmp_path / "normalized.mp4",
        provider_frame_count=5,
        governed_frame_count=3,
        frames_per_second=24,
        resolution=H3ResolutionPlan(1280, 720),
    )
    assert source.read_bytes() == source_bytes
    inspector.require_dimensions(final, 1280, 720)
    assert inspector._frame_count(final) == 3
    still = tmp_path / "frame.png"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(final),
            "-frames:v",
            "1",
            "-threads",
            "1",
            str(still),
        ],
        check=True,
        capture_output=True,
    )
    with Image.open(still) as image:
        rgb = image.convert("RGB")
        assert rgb.size == (1280, 720)
        assert max(rgb.getpixel((8, 360))) < 20
        assert max(rgb.getpixel((1272, 360))) < 20
        red = rgb.getpixel((100, 360))
        blue = rgb.getpixel((1180, 360))
        assert red[0] > 200 and red[2] < 30
        assert blue[2] > 200 and blue[0] < 30


@pytest.mark.parametrize("width,height,sar", [(640, 352, "1"), (608, 352, "2")])
@pytest.mark.skipif(not MEDIA_TOOLS, reason="FFmpeg and ffprobe required for CPU media test")
def test_unexpected_native_geometry_blocks_before_normalization(
    tmp_path: Path, width: int, height: int, sar: str
):
    source = tmp_path / "native.mp4"
    _video(source, width=width, height=height, sar=sar)
    destination = tmp_path / "normalized.mp4"
    with pytest.raises(MiniMaxH3SpanOrchestrationError, match="spatial authority mismatch"):
        FFmpegMiniMaxH3SpanNormalizer(tmp_path).normalize(
            source,
            destination,
            provider_frame_count=5,
            governed_frame_count=3,
            frames_per_second=24,
            resolution=H3ResolutionPlan(1280, 720),
        )
    assert not destination.exists()
