"""AP2-MOTION-03 isolated composition and graph verification (no GPU)."""

from __future__ import annotations

import copy
import hashlib
import io
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from tests.unit.test_phase_20_18_2_3_6_4e_1_minimax_h3_comfyui_provider import (
    _execution,
    _slot,
    _write_inputs,
)

from vscs.application.production_execution import ProductionExecutionError
from vscs.infrastructure.production_execution.h3_motion_contract import MOTION_RULE
from vscs.infrastructure.production_execution.h3_trajectory_review import (
    H3TrajectoryReviewService,
    compile_trajectory_proposal,
)
from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
    MiniMaxH3ComfyUIWorkflowCompiler,
    _fingerprint,
)
from vscs.presentation.widgets.h3_trajectory_review_dialog import H3TrajectoryReviewDialog


def make_trajectory(tmp_path):
    project, input_root, files = _write_inputs(tmp_path)
    image = Image.new("RGB", (1280, 720), (180, 180, 180))
    ImageDraw.Draw(image).rounded_rectangle((490, 99, 790, 621), radius=36, fill=(35, 35, 35))
    image.save(files["opening"])
    refs = (
        _slot(1, "master", "CAP-PRP-001", files["james"]),
        _slot(2, "supplementary", "CAP-PRP-001", files["sandra"]),
    )
    ex = replace(
        _execution(files, sequence=1),
        global_through_frame=359,
        governed_frame_count=360,
        provider_frame_count=362,
        reference_slots=refs,
        prompt_validated_rules=(*_execution(files, sequence=1).prompt_validated_rules, MOTION_RULE),
    )
    compiler = MiniMaxH3ComfyUIWorkflowCompiler(project, comfyui_input_directory=input_root)
    baseline = compiler.compile(ex)
    kwargs = {
        "task_id": "TASK",
        "shot_id": "SHOT",
        "package_fingerprint": "package",
        "baseline_plan_fingerprint": "plan",
        "execution": ex,
        "baseline": baseline,
        "opening": files["opening"].read_bytes(),
        "predecessor_links": ({"media_id": "first"}, {"media_id": "corrective"}),
    }
    return SimpleNamespace(
        kwargs=kwargs, compiler=compiler, input_root=input_root, project=project, files=files
    )


@pytest.fixture
def trajectory(tmp_path):
    return make_trajectory(tmp_path)


def test_native_chained_conditioning_is_deterministic_and_isolated(trajectory):
    baseline = trajectory.kwargs["baseline"]
    original = copy.deepcopy(baseline.workflow)
    staged = {
        p.relative_to(trajectory.input_root): p.read_bytes()
        for p in trajectory.input_root.rglob("*")
        if p.is_file()
    }
    proposal = compile_trajectory_proposal(**trajectory.kwargs)
    assert proposal == compile_trajectory_proposal(**trajectory.kwargs)
    assert [a.frame for a in proposal.anchors] == [0, 12, 180, 359]
    assert [a.scale_permille for a in proposal.anchors] == [1000, 1005, 1080, 1160]
    for anchor in proposal.anchors:
        assert hashlib.sha256(anchor.png).hexdigest() == anchor.sha256
        with Image.open(io.BytesIO(anchor.png)) as image:
            assert image.size == (608, 352)
    graph = json.loads(proposal.workflow_json)
    assert set(graph) - set(original) == {"200", "201", "202", "203", "204", "205"}
    assert {k for k in original if original[k] != graph[k]} == {"92", "126"}
    for i, (node, parent) in enumerate(
        zip(("201", "203", "205"), ("144", "201", "203"), strict=True)
    ):
        assert graph[node]["class_type"] == "MiniMaxH3AddGuide"
        assert graph[node]["inputs"] == {
            "positive": [parent, 0],
            "latent": ["136", 1],
            "vae": ["119", 0],
            "frame_idx": proposal.anchors[i + 1].frame,
            "image": [str(int(node) - 1), 0],
        }
    assert graph["126"]["inputs"]["conditioning"] == ["205", 0]
    authority = json.loads(proposal.authority_json)
    assert authority["review_only"] and not authority["gpu_execution_authorized"]
    assert authority["proposed_workflow_fingerprint"] == _fingerprint(graph)
    assert original == baseline.workflow
    assert staged == {
        p.relative_to(trajectory.input_root): p.read_bytes()
        for p in trajectory.input_root.rglob("*")
        if p.is_file()
    }


@pytest.mark.parametrize(
    "mutation", ["source", "fingerprint", "guide", "collision", "different_asset"]
)
def test_scope_and_stale_graph_fail_closed(trajectory, mutation):
    kw = trajectory.kwargs
    baseline = kw["baseline"]
    if mutation == "source":
        kw["opening"] += b"changed"
    elif mutation == "fingerprint":
        kw["baseline"] = replace(baseline, workflow_fingerprint="stale")
    elif mutation == "different_asset":
        execution = kw["execution"]
        kw["execution"] = replace(
            execution,
            reference_slots=(
                execution.reference_slots[0],
                replace(execution.reference_slots[1], asset_id="CAP-PRP-002"),
            ),
        )
    else:
        graph = copy.deepcopy(baseline.workflow)
        if mutation == "guide":
            graph["144"]["inputs"]["frame_idx"] = 1
        else:
            graph["200"] = graph["145"]
        kw["baseline"] = replace(baseline, workflow=graph, workflow_fingerprint=_fingerprint(graph))
    with pytest.raises(ProductionExecutionError):
        compile_trajectory_proposal(**kw)


def test_explicit_review_evidence_and_no_replay(trajectory, monkeypatch, qtbot):
    proposal = compile_trajectory_proposal(**trajectory.kwargs)
    service = H3TrajectoryReviewService(
        SimpleNamespace(
            project_directory=trajectory.project,
            endpoint="local",
            comfyui_output_directory=trajectory.project,
            execution_profile="production",
        ),
        SimpleNamespace(
            project_directory=trajectory.project,
            endpoint="local",
            comfyui_output_directory=trajectory.project,
            _h3_claim_path=lambda task_id, profile: trajectory.project / "claims" / "test.json",
        ),
    )
    monkeypatch.setattr(service, "prepare", lambda task_id: proposal)
    with pytest.raises(ProductionExecutionError, match="Confirm the reviewer"):
        service.record_review(
            proposal,
            reviewer="",
            notes="test",
            reviewed_all_anchors=True,
            accepted_composition=True,
        )
    dialog = H3TrajectoryReviewDialog(service, proposal)
    qtbot.addWidget(dialog)
    dialog.reviewer.setText("Reviewer")
    dialog.notes.setPlainText("Inspected stationary composition proxies; complete coverage.")
    dialog.reviewed.setChecked(True)
    dialog.decision.setCurrentIndex(1)
    dialog._save()
    evidence_root = (
        trajectory.project
        / ".vscs"
        / "production_execution"
        / "ap2_h3_trajectory_review"
        / proposal.fingerprint
    )
    evidence = json.loads((evidence_root / "review.json").read_text())
    assert evidence["decision"] == "composition_proposal_accepted"
    assert evidence["visual_qualification"] == "not_performed"
    assert not evidence["gpu_execution_authorized"] and not evidence["approved_media"]
    assert len(list(evidence_root.glob("*.png"))) == 4
    with pytest.raises(ProductionExecutionError, match="Review changed"):
        service.record_review(
            proposal,
            reviewer="Reviewer",
            notes="test",
            reviewed_all_anchors=True,
            accepted_composition=True,
        )
