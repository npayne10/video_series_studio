"""AP3-AUTO-23. All inputs are synthetic and no endpoint is required."""

import hashlib
import io
import json
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from vscs.infrastructure.production_execution.h3_tracking_guides import (
    TRACK_FRAMES,
    TRACK_POLICY,
    tracking_guides,
)


def opening():
    im = Image.new("RGB", (608, 352))
    draw = ImageDraw.Draw(im)
    draw.rectangle((25, 155, 380, 220), fill="grey")
    draw.ellipse((423, 66, 521, 164), fill="skyblue")
    draw.point((240, 20), fill="white")
    return im


def test_track():
    im = opening()
    guides = tracking_guides(im)
    assert tuple(f for f, _, _ in guides) == TRACK_FRAMES == (0, 96, 192, 288, 359)
    assert [m["advance_px"] for _, _, m in guides] == [0, 3, 6, 9, 9]
    assert guides[-1][1].tobytes() == guides[-2][1].tobytes()
    for _, image, m in guides:
        dx = m["advance_px"]
        assert (
            image.crop((25 + dx, 155, 381 + dx, 221)).tobytes()
            == im.crop((25, 155, 381, 221)).tobytes()
        )
        assert image.crop((410, 0, 608, 352)).tobytes() == im.crop((410, 0, 608, 352)).tobytes()
        assert image.getpixel((240, 20)) == (255, 255, 255)
        assert m["gap_px"] >= 6


@pytest.mark.parametrize(
    "box",
    [
        (0, 155, 40, 220),
        (370, 153, 430, 185),
        (550, 20, 580, 60),
        (379, 150, 416, 199),
        (386, 25, 386, 25),
    ],
)
def test_unsafe(box):
    im = opening()
    ImageDraw.Draw(im).rectangle(box, fill="white")
    with pytest.raises(ValueError):
        tracking_guides(im)


@pytest.mark.parametrize("adaptive", [False, True])
def test_offline_chain(tmp_path, monkeypatch, adaptive, qtbot):
    from PySide6.QtWidgets import QLabel, QTabWidget

    from vscs.infrastructure.production_execution import h3_multi_anchor_qualification as multi
    from vscs.infrastructure.production_execution import h3_trajectory_review as review
    from vscs.presentation.widgets.h3_trajectory_review_dialog import (
        H3TrajectoryReviewDialog,
        TrackPreview,
    )

    def node(kind, **inputs):
        return {"class_type": kind, "inputs": inputs}

    graph = {
        "136": node("MiniMaxH3ReferenceToVideo", length=362, prompt=["138", 0]),
        "144": node(
            "MiniMaxH3AddGuide",
            frame_idx=0,
            positive=["136", 0],
            latent=["136", 1],
            vae=["119", 0],
            image=["145", 0],
        ),
        "126": node("BasicGuider", conditioning=["144", 0]),
        "125": node("SamplerCustomAdvanced", guider=["126", 0], latent_image=["136", 1]),
        "92": node("SaveVideo", filename_prefix="video/test"),
    }
    graph["136"]["inputs"].update(
        {"ref_images.ref_image_0": ["137", 0], "ref_images.ref_image_1": ["139", 0]}
    )
    for key in ("127", "128", "119", "120", "123", "124", "115", "130"):
        graph[key] = node("Synthetic")
    original = ("137", "139", "145")
    for key in original:
        graph[key] = node("LoadImage", image=key)
    compiler = review.MiniMaxH3ComfyUIWorkflowCompiler(
        tmp_path, comfyui_input_directory=tmp_path / "input"
    )
    baseline = review.MiniMaxH3ComfyUICompiledJob(
        "job",
        graph,
        review._fingerprint(graph),
        compiler._model_config_fingerprint(graph),
        original,
        "video/test",
    )
    stream = io.BytesIO()
    opening().resize((1280, 720)).save(stream, format="PNG")
    raw = stream.getvalue()
    source = tmp_path / "reference.png"
    source.write_bytes(raw)
    refs = [
        SimpleNamespace(
            asset_id=name,
            to_dict=lambda name=name: {
                "picture_tag": name,
                "reference_id": name,
                "source_path": str(source),
            },
        )
        for name in ("CAP-PLN-002", "CAP-SHP-001")
    ]
    span = SimpleNamespace(
        job_id="job",
        sequence_number=1,
        guide_source_kind="shot_opening_authority",
        global_start_frame=0,
        guide_frame_idx=0,
        guide_image_sha256=hashlib.sha256(raw).hexdigest(),
        resolution=SimpleNamespace(
            native_width=608,
            native_height=352,
            target_width=1280,
            target_height=720,
            to_dict=lambda: {},
        ),
        prompt_validated_rules=(review.TRACK_RULE,),
        reference_slots=refs,
        provider_frame_count=362,
        governed_frame_count=360,
        reference_slot_fingerprint="refs",
        prompt_fingerprint="p",
        positive_prompt="Bow pointing screen right. Track alongside at a steady distance with the entire hull and the distant planet disc inside the wide frame through the closing hold.",
    )

    def proposal():
        return review.compile_trajectory_proposal(
            task_id="t",
            shot_id="s",
            package_fingerprint="pkg",
            baseline_plan_fingerprint="plan",
            execution=span,
            baseline=baseline,
            opening=raw,
            predecessor_links=tuple({"media_id": str(i)} for i in range(3)) if adaptive else (),
            adaptive=adaptive,
        )

    result = proposal()
    authority = json.loads(result.authority_json)
    assert (
        authority["policy"] == (multi.ADAPTIVE if adaptive else TRACK_POLICY)
        and not authority["gpu_execution_authorized"]
    )
    assert len(authority["tracking"]) == 5
    dialog = H3TrajectoryReviewDialog(SimpleNamespace(), result)
    qtbot.addWidget(dialog)
    dialog.show()
    tabs = dialog.findChild(QTabWidget)
    assert tabs.tabText(0) == "Tracking guides"
    labels = [label.text() for label in tabs.widget(0).findChildren(QLabel)]
    for anchor, metrics in zip(result.anchors, authority["tracking"], strict=True):
        expected = (
            f"estimated silhouette clearance ≥{metrics['clearance_floor_px']} px"
            if adaptive
            else f"gap {metrics['gap_px']} px"
        )
        assert any(
            label.startswith(f"Frame {anchor.frame} ·") and label.endswith(expected)
            for label in labels
        )
    preview = dialog.findChild(TrackPreview)
    if adaptive:
        assert tabs.tabText(1) == "Play trajectory"
        tabs.setCurrentIndex(1)
        preview.slider.setValue(359)
        assert "continuous approach" in preview.caption.text()
        assert result.anchors[-1].sha256 != result.anchors[-2].sha256
        assert authority["tracking"][-1]["closing_behaviour"] == "continuous_decelerating_track"
        old_prompt = span.positive_prompt
        span.positive_prompt += " The carrier comes to a full stop."
        with pytest.raises(review.ProductionExecutionError, match="position hold"):
            proposal()
        span.positive_prompt = old_prompt
    else:
        assert preview is None
    dialog.reject()
    workflow = json.loads(result.workflow_json)
    assert graph["126"]["inputs"]["conditioning"] == ["144", 0]
    assert workflow["126"]["inputs"]["conditioning"] == ["207", 0]
    for prev, node_id, frame in zip(
        ("144", "201", "203", "205"), ("201", "203", "205", "207"), TRACK_FRAMES[1:], strict=True
    ):
        inputs = workflow[node_id]["inputs"]
        assert inputs["positive"] == [prev, 0] and inputs["frame_idx"] == frame
    assert result == proposal()
    approved = multi.ApprovedH3Trajectory(result, tmp_path, "review")
    span.trajectory_review_fingerprint = approved.fingerprint
    for anchor in result.anchors:
        (tmp_path / anchor.filename).write_bytes(anchor.png)
    scoped = multi.MultiAnchorH3WorkflowCompiler(compiler, approved)
    monkeypatch.setattr(scoped, "_compile_opening_workflow", lambda execution: baseline)
    staged = scoped.compile(span)
    assert len(staged.staged_input_names) == 7
    for name, anchor in zip(staged.staged_input_names[3:], result.anchors[1:], strict=True):
        assert (tmp_path / "input" / name).read_bytes() == anchor.png
    (tmp_path / result.anchors[-1].filename).write_bytes(b"changed")
    with pytest.raises(review.ProductionExecutionError):
        scoped.compile(span)
    refs.reverse()
    with pytest.raises(review.ProductionExecutionError):
        proposal()
    refs.reverse()
    span.positive_prompt = "Track backwards"
    with pytest.raises(review.ProductionExecutionError):
        proposal()
