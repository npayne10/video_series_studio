"""Offline orbital joins and immutable retry evidence."""

import json
import shutil
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image, ImageDraw, ImageOps

from vscs.infrastructure.production_execution import h3_progressive as stage
from vscs.infrastructure.production_execution import h3_span_spatial as spatial


def orbital(x=870):
    im = Image.new("RGB", (1280, 720))
    draw = ImageDraw.Draw(im)
    draw.rectangle((120, 330, x, 425), fill="gray")
    draw.ellipse((930, 80, 1120, 270), fill="skyblue")
    return im


def execution(path, start=0):
    return SimpleNamespace(
        spatial_attempt="orbital-join-v1/1/test",
        global_start_frame=start,
        governed_frame_count=96 if not start else 264,
        guide_image_sha256=spatial.checksum(path),
        job_id="test",
    )


def graph():
    return {
        "144": {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {
                "frame_idx": 0,
                "positive": ["136", 0],
                "latent": ["136", 1],
                "vae": ["119", 0],
                "image": ["145", 0],
            },
        },
        "126": {"class_type": "BasicGuider", "inputs": {"conditioning": ["144", 0]}},
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {"guider": ["126", 0], "latent_image": ["136", 1]},
        },
    }


@pytest.mark.parametrize(
    ("start", "expected"), [(0, [12, 48, 95]), (96, [12, 48, 96, 144, 192, 240, 263])]
)
def test_local_guides_keep_frame_zero_and_chain(tmp_path, start, expected):
    guide = tmp_path / "guide.png"
    orbital().save(guide)
    e = execution(guide, start)
    workflow = graph()
    names = spatial.bind(workflow, e, guide, tmp_path)
    assert workflow["144"] == graph()["144"]
    node = workflow["126"]["inputs"]["conditioning"][0]
    frames = []
    while node != "144":
        row = workflow[node]["inputs"]
        frames.append(row["frame_idx"])
        assert row["latent"] == ["136", 1]
        node = row["positive"][0]
    assert frames[::-1] == expected
    assert len(set(names)) == len(expected)
    assert spatial.bind(graph(), e, guide, tmp_path) == names
    (tmp_path / names[0]).write_bytes(b"stale")
    with pytest.raises(ValueError, match="changed"):
        spatial.bind(graph(), e, guide, tmp_path)
    guide.write_bytes(b"stale")
    with pytest.raises(ValueError, match="authority"):
        spatial.anchors(e, guide)


def test_formation_clearance_in_both_directions():
    before = orbital()
    after = stage.compose(
        before, Image.new("RGBA", (100, 20), "white"), stage.Formation(x=81, y=76, spacing=6)
    )
    spatial.clearance(before, after, 1)
    spatial.clearance(ImageOps.mirror(before), ImageOps.mirror(after), -1)
    with pytest.raises(ValueError, match="bow"):
        spatial.clearance(
            before,
            stage.compose(before, Image.new("RGBA", (100, 20), "white"), stage.Formation(x=40)),
            1,
        )
    with pytest.raises(ValueError, match="planet"):
        spatial.clearance(
            before,
            stage.compose(
                before, Image.new("RGBA", (100, 20), "white"), stage.Formation(x=80, y=23)
            ),
            1,
        )


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg unavailable")
def test_opening_and_intermediate_drift(tmp_path):
    guide = tmp_path / "guide.png"
    orbital().save(guide)
    output = tmp_path / "prefix.mp4"
    for drift in (False, True):
        for n in range(25):
            orbital(1210 if drift and n == 12 else 870).save(tmp_path / f"{n}.png")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-framerate",
                "24",
                "-i",
                str(tmp_path / "%d.png"),
                "-threads",
                "1",
                "-pix_fmt",
                "yuv420p",
                str(output),
            ],
            check=True,
        )
        if drift:
            with pytest.raises(ValueError, match="frame 12"):
                spatial.screen(output, guide, 1, 25)
        else:
            assert "3 spatial" in spatial.screen(output, guide, 1, 25)


def test_preserve_original_and_block_unverified_retry(tmp_path, monkeypatch):
    c = SimpleNamespace(task_id="encounter", package_fingerprint="current")
    monkeypatch.setattr(spatial, "direction", lambda _: 1)
    root = stage.directory(tmp_path, c)
    root.mkdir(parents=True)
    (root / "launch.json").write_text("{}")
    assert spatial.attempt(tmp_path, c) is None
    obj = object.__new__(stage.FormationStage)
    obj.service = SimpleNamespace(project_directory=tmp_path)
    obj.compiled = c
    obj.complete = False
    obj.root = root
    obj.verify = Mock()
    with pytest.raises(ValueError):
        obj.reject_opening("operator", "drift")
    obj.complete = True
    (root / "verified.json").write_text("original")
    with pytest.raises(ValueError):
        obj.reject_opening("", "drift")
    obj.reject_opening("operator", "drift")
    record = json.loads((root / "rejected.json").read_text())
    assert record["reviewer"] == "operator" and record["reason"] == "drift"
    assert (root / "verified.json").read_text() == "original"
    assert "retry-" in spatial.attempt(tmp_path, c)
    assert not stage.directory(tmp_path, c).exists()
    with pytest.raises(ValueError):
        obj.reject_opening("operator", "drift")
    (root / "verified.json").write_text("tampered")
    with pytest.raises(ValueError):
        stage.directory(tmp_path, c)


def test_spatial_failure_blocks_approval_in_dialog(qtbot, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QWidget

    from vscs.presentation.widgets import h3_formation_review as ui

    widget = QWidget()
    widget.summary = QLabel(widget)
    qtbot.addWidget(widget)
    s = Mock()
    s.boundary = tmp_path / "boundary.png"
    s.master = tmp_path / "ship.png"
    orbital().save(s.boundary)
    Image.new("RGB", (100, 20), "white").save(s.master)
    s.requirement.introduced_asset_ids = ("ship",)
    s.compiled.production_authority = {}
    s.screening.side_effect = ValueError("Spatial review failed")
    monkeypatch.setattr(ui, "operator_name", lambda _: "Reviewer")
    monkeypatch.setattr(spatial, "direction", lambda _: 1)
    monkeypatch.setattr(ui.QInputDialog, "getText", lambda *a, **kw: ("drift", True))

    def decide(d):
        buttons = {b.text(): b for b in d.findChildren(QPushButton)}
        assert not buttons["Approve Introduction Keyframe"].isEnabled()
        buttons["Reject opening / prepare retry"].click()
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(ui.QDialog, "exec", decide)
    ui.review(widget, s)
    s.reject_opening.assert_called_once_with("Reviewer", "drift")
    s.backend.approve_introduction_keyframe_for_profile.assert_not_called()
    s.render.assert_not_called()


def test_legacy_job_survives_upgrade_then_requires_current_retry(tmp_path):
    from vscs.application.timed_asset_presence import (
        AssetPresenceIntroduction,
        TimedAssetKind,
        TimedAssetPresence,
        TimedAssetPresencePlan,
    )

    plan = TimedAssetPresencePlan(
        "EP-001-SCN-002-SHT-001",
        24,
        360,
        (
            TimedAssetPresence(
                "CAP-SHP-001",
                TimedAssetKind.SHIP,
                0,
                359,
                AssetPresenceIntroduction.PRESENT,
                canonical_reference_ids=("lead",),
            ),
            TimedAssetPresence(
                "CAP-SHP-006",
                TimedAssetKind.SHIP,
                96,
                359,
                AssetPresenceIntroduction.REVEAL,
                canonical_reference_ids=("group",),
                notes="Gradual reveal through frame 239 (formation).",
            ),
        ),
    )
    c = SimpleNamespace(
        task_id="encounter",
        package_fingerprint="current",
        production_authority={
            "camera": {
                "movement": "track",
                "camera_height_frame": "ship_relative",
                "screen_direction": "preserve_previous",
            },
            "continuity": {"screen_direction": "left_to_right"},
        },
        timed_asset_presence=plan.to_dict(),
        width=1280,
        height=720,
        frame_count=360,
        frames_per_second=24,
    )
    original = spatial.attempt(tmp_path, c)
    assert original.startswith("orbital-join-v2/1/")
    root = stage.directory(tmp_path, c)
    root.mkdir(parents=True)
    (root / "launch.json").write_text('{"task":"encounter"}')
    assert spatial.attempt(tmp_path, c) is None
    (root / "verified.json").write_text("{}")
    spatial.reject(root, c, "Operator", "Lost planet")
    retry = spatial.attempt(tmp_path, c)
    assert retry != original and retry.endswith(stage.directory(tmp_path, c).name)
    with pytest.raises(ValueError, match="verified H3"):
        stage.check_spatial_approval(
            tmp_path,
            {**vars(c), "profile": "production", "task": {"task_id": c.task_id}},
            root / "boundary.png",
            root / "candidate.png",
        )
    fresh = stage.directory(tmp_path, c)
    fresh.mkdir()
    (fresh / "launch.json").write_text(json.dumps({"spatial": retry}))
    assert spatial.attempt(tmp_path, c) == retry
    old = retry.replace("orbital-join-v2", "orbital-join-v1")
    (fresh / "launch.json").write_text(json.dumps({"spatial": old}))
    assert spatial.attempt(tmp_path, c) == old
    c.production_authority["continuity"]["screen_direction"] = "right_to_left"
    with pytest.raises(ValueError, match="identity"):
        spatial.attempt(tmp_path, c)


@pytest.mark.parametrize("sign", [1, -1])
def test_stern_fragment_is_directional_and_bounded(sign):
    im = Image.new("RGB", (608, 352))
    draw = ImageDraw.Draw(im)
    draw.rectangle((110, 162, 460, 231), fill="white")
    draw.ellipse((444, 40, 548, 144), fill="skyblue")
    draw.rectangle((62, 175, 108, 235), fill="white")

    def inspect():
        return spatial.boxes(im if sign == 1 else ImageOps.mirror(im), sign)

    with pytest.raises(ValueError, match="Detached"):
        inspect()
    draw.rectangle((108, 190, 110, 192), fill="white")
    assert inspect()[0][0] == 16
    draw.rectangle((102, 175, 108, 235), fill="black")
    with pytest.raises(ValueError):
        inspect()


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("start", [0, 96])
def test_differential_guides_preserve_background_and_group(tmp_path, start, sign):
    from io import BytesIO

    im = orbital()
    if start:
        im = stage.compose(
            im, Image.new("RGBA", (200, 40), "white"), stage.Formation(x=81, y=76, spacing=6)
        )
    guide = tmp_path / "guide.png"
    (im if sign == 1 else ImageOps.mirror(im)).save(guide)
    e = execution(guide, start)
    e.spatial_attempt = f"orbital-join-v2/{sign}/test"
    baseline = spatial.native(im)
    previous = 0
    for _frame, data in spatial.anchors(e, guide):
        with Image.open(BytesIO(data)) as image:
            view = image if sign == 1 else ImageOps.mirror(image)
            assert (
                view.crop((450, 0, 608, 352)).tobytes()
                == baseline.crop((450, 0, 608, 352)).tobytes()
            )
            x = view.crop((0, 160, 450, 220)).getbbox()[0]
            assert x >= previous
            previous = x
    assert previous > baseline.crop((0, 160, 450, 220)).getbbox()[0]
    assert spatial.checksum(guide) == e.guide_image_sha256


def test_obstruction_limits_travel():
    view = spatial.native(orbital())
    hull, _ = spatial.boxes(view, 1)
    draw = ImageDraw.Draw(view)
    draw.rectangle((435, 180, 450, 195), fill="white")
    _, travel = spatial._track(view, hull, 24)
    assert 2 <= travel < 24
    draw.rectangle((423, 180, 450, 195), fill="white")
    with pytest.raises(ValueError):
        spatial._track(view, hull, 24)
