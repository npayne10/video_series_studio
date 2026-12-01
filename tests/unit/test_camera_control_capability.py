"""W2.5.3.7A offline camera-conditioning capability contract."""

from __future__ import annotations

from copy import deepcopy

import pytest
from tests.unit.test_multiple_angle_binding import _prepare

from vscs.application.caps.camera_control_capability import (
    inspect_compiled_camera_conditioning,
)
from vscs.application.caps.multiple_angle_binding import MultipleAngleOfflineCompiler
from vscs.domain.caps import CanonicalReferenceView


def test_classifier_records_prompt_guided_not_geometric_camera(tmp_path) -> None:
    context, _root, service = _prepare(tmp_path)
    report = MultipleAngleOfflineCompiler(service).compile(
        "CAP-PRP-999", CanonicalReferenceView.FRONT, seed=17
    )
    capability = report.camera_control
    assert capability.verified
    assert capability.mode == "prompt_guided_image_edit"
    assert not capability.geometric_transform
    assert capability.horizontal_degrees == 0
    assert capability.vertical_degrees == 0
    assert capability.zoom == 5
    assert report.queue_payload["jobs"][0]["camera_control"] == capability.as_dict()
    context.shutdown()


@pytest.mark.parametrize(
    "node_id,field,value",
    [
        ("219:151", "prompt", "no camera instructions"),
        ("219:148", "conditioning", ["219:149", 0]),
        ("219:169", "positive", ["219:147", 0]),
        ("219:160", "image", ["999", 0]),
        ("219:220", "lora_name", "not-a-camera-lora"),
        ("221", "horizontal_angle", 45),
    ],
)
def test_classifier_rejects_broken_conditioning_paths(tmp_path, node_id, field, value) -> None:
    context, _root, service = _prepare(tmp_path)
    plan = MultipleAngleOfflineCompiler(service).compile(
        "CAP-PRP-999", CanonicalReferenceView.FRONT, seed=17
    )
    graph = deepcopy(plan.compiled_graph)
    graph[node_id]["inputs"][field] = value
    capability = inspect_compiled_camera_conditioning(
        graph,
        horizontal_degrees=0,
        vertical_degrees=0,
        prompt_fragment=MultipleAngleOfflineCompiler.CAMERA_DESCRIPTIONS[
            CanonicalReferenceView.FRONT
        ],
    )
    assert not capability.verified
    assert capability.failures
    assert not capability.geometric_transform
    context.shutdown()
