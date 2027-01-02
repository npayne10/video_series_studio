"""W2.5.3.6: fail-closed evidence for exact Front-view qualification."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from vscs.application.caps.reference_library import _qualified_cardinal_semantic_pass


def _report(image: Path, reference_id: int) -> dict[str, object]:
    return {
        "decision": "pass",
        "reference_id": reference_id,
        "image_sha256": sha256(image.read_bytes()).hexdigest(),
        "metrics": [{"name": "Prompt adherence", "score": 90, "blocking": False}],
    }


def test_front_requires_current_semantic_pass_for_exact_image(tmp_path: Path) -> None:
    image = tmp_path / "front_qualification_123.png"
    image.write_bytes(b"synthetic image")
    report_path = tmp_path / "front_qualification_123.siee.json"
    assert not _qualified_cardinal_semantic_pass(report_path, image, 7)
    report_path.write_text(json.dumps(_report(image, 7)), encoding="utf-8")
    assert _qualified_cardinal_semantic_pass(report_path, image, 7)
    assert not _qualified_cardinal_semantic_pass(report_path, image, 8)
    image.write_bytes(b"changed image")
    assert not _qualified_cardinal_semantic_pass(report_path, image, 7)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"decision": "regenerate"}, False),
        ({"decision": "review"}, False),
        ({"decision": "pass"}, True),
        ({"metrics": [{"name": "Prompt adherence", "score": 55, "blocking": True}]}, False),
        ({"metrics": [{"name": "Prompt adherence", "score": 79, "blocking": False}]}, False),
        ({"metrics": []}, False),
    ],
)
def test_front_viewpoint_gate_ignores_good_overall_score_when_adherence_fails(
    tmp_path: Path, changes: dict[str, object], expected: bool
) -> None:
    image = tmp_path / "front.png"
    image.write_bytes(b"immutable image")
    report = _report(image, 12)
    report["overall_score"] = 99
    report.update(changes)
    path = tmp_path / "front.siee.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    assert _qualified_cardinal_semantic_pass(path, image, 12) is expected
