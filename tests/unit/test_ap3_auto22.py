"""Synthetic and offscreen checks. No model, project data or provider required."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from vscs.infrastructure.production_execution import h3_temporal_analysis as qc


def solid(level: int) -> bytes:
    return bytes([level]) * (256 * 144 * 3)


def test_discontinuity_and_tail() -> None:
    dark, light = solid(1), solid(90)
    delivery = qc.analyze((dark,) * 192 + (light,) * 168)
    assert delivery.cuts == (192,)
    assert "191 → 192 (8.000s)" in delivery.findings[0].describe()
    raw = qc.analyze((*delivery.frames, dark, dark))
    assert qc.compare(delivery, raw) == "Also present in native output at 192"
    steady = qc.analyze((dark,) * 360)
    assert "Delivery detection only" in qc.compare(delivery, steady)
    assert "Native detection only" in qc.compare(steady, delivery)
    assert not qc.analyze(tuple(solid(i) for i in range(100))).cuts


def test_slow_track_and_coverage() -> None:
    frames = []
    for x in range(125, 225):
        image = Image.new("RGB", qc.SIZE)
        ImageDraw.Draw(image).rectangle((x, 22, x + 45, 90), fill="white")
        frames.append(image.tobytes())
    result = qc.analyze(tuple(frames))
    assert not result.cuts
    assert any("Right margin" in f.reason for f in result.findings)


def test_missing_or_changed_native(tmp_path: Path) -> None:
    raw = tmp_path / "native.mp4"
    info = {"relative_path": raw.name, "sha256": "abc", "frame_count": 362, "frames_per_second": 24}
    evidence = {
        "final": dict(info, frame_count=360),
        "native": info,
        "provider": {"output_path": str(raw), "output_sha256": "abc"},
    }
    assert not qc.receipt_inputs(tmp_path / "f", "abc", tmp_path, evidence).native
    raw.write_bytes(b"changed")
    with pytest.raises(ValueError, match="outside"):
        qc.native_source(tmp_path / "other", str(raw), str(raw), "abc", 362)
    with pytest.raises(ValueError, match="checksum"):
        qc.native_source(tmp_path, raw.name, str(raw), "abc", 362).check()
    with pytest.raises(ValueError, match="receipt"):
        qc.receipt_inputs(tmp_path / "f", "different", tmp_path, evidence)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg unavailable")
def test_decoder(tmp_path: Path) -> None:
    path = tmp_path / "two frames.mkv"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "256x144",
            "-r",
            "24",
            "-i",
            "pipe:0",
            "-c:v",
            "ffv1",
            str(path),
        ],
        input=solid(1) + solid(180),
        check=True,
    )
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    assert qc.analyze(qc.decode(qc.Source(path, sha, 2))).cuts == (1,)
    with pytest.raises(ValueError, match="count"):
        qc.decode(qc.Source(path, sha, 3))


def test_inspector(qtbot, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QWidget

    from vscs.presentation.widgets import h3_temporal_inspector as ui

    scan = qc.analyze((solid(0), solid(100), solid(100)))
    monkeypatch.setattr(ui, "inspect", lambda _: qc.Report(scan, None, "Native unavailable"))
    host = QWidget()
    qtbot.addWidget(host)
    widget = ui.Inspector(qc.ReviewInputs(qc.Source(tmp_path, "", 3), None, ""), host)
    qtbot.waitUntil(lambda: widget.slider.isEnabled())
    assert widget.slider.value() == 1
    widget.slider.setValue(2)
    assert "Delivery 2" in widget.info.text()
    notes = []
    widget.draft.connect(notes.append)
    widget.add.click()
    widget.add.click()
    assert len(notes) == 1 and "0 → 1" in notes[0]
