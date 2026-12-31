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


def test_offline_chain():
    from vscs.infrastructure.production_execution import h3_trajectory_review as review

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
    stream = io.BytesIO()
    opening().resize((1280, 720)).save(stream, format="PNG")
    raw = stream.getvalue()
    refs = [
        SimpleNamespace(asset_id=name, to_dict=lambda: {})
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
            baseline=SimpleNamespace(
                job_id="job",
                workflow=graph,
                workflow_fingerprint=review._fingerprint(graph),
                model_config_fingerprint="m",
            ),
            opening=raw,
            predecessor_links=(),
        )

    result = proposal()
    authority = json.loads(result.authority_json)
    assert authority["policy"] == TRACK_POLICY and not authority["gpu_execution_authorized"]
    assert len(authority["tracking"]) == 5
    workflow = json.loads(result.workflow_json)
    assert graph["126"]["inputs"]["conditioning"] == ["144", 0]
    assert workflow["126"]["inputs"]["conditioning"] == ["207", 0]
    for prev, node_id, frame in zip(
        ("144", "201", "203", "205"), ("201", "203", "205", "207"), TRACK_FRAMES[1:], strict=True
    ):
        inputs = workflow[node_id]["inputs"]
        assert inputs["positive"] == [prev, 0] and inputs["frame_idx"] == frame
    assert result == proposal()
    refs.reverse()
    with pytest.raises(review.ProductionExecutionError):
        proposal()
    refs.reverse()
    span.positive_prompt = "Track backwards"
    with pytest.raises(review.ProductionExecutionError):
        proposal()
