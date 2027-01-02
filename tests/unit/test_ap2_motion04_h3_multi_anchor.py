"""AP2-MOTION-04 graph/authority/controlled live-route tests, with no actual GPU."""

from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from tests.unit.test_ap2_motion03_h3_trajectory import make_trajectory
from tests.unit.test_phase_20_18_2_3_6_4e_1_minimax_h3_comfyui_provider import _Transport

from vscs.application.production_execution import ProductionExecutionError
from vscs.infrastructure.production_execution.h3_controlled_qualification import _write_once
from vscs.infrastructure.production_execution.h3_multi_anchor_qualification import (
    MultiAnchorH3PlanCompiler,
    MultiAnchorH3WorkflowCompiler,
    load_approved_trajectory,
)
from vscs.infrastructure.production_execution.h3_trajectory_review import (
    compile_trajectory_proposal,
)
from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
    LiveMiniMaxH3ComfyUISpanProvider,
    MiniMaxH3ComfyUIProviderError,
    _fingerprint,
)
from vscs.infrastructure.production_execution.minimax_h3_span_adapter import (
    MiniMaxH3SpanAdapterCompiler,
    MiniMaxH3SpanExecutionPlan,
)


def persist_approved(project, proposal, *, decision="composition_proposal_accepted"):
    root = (
        project
        / ".vscs"
        / "production_execution"
        / "ap2_h3_trajectory_review"
        / proposal.fingerprint
    )
    root.mkdir(parents=True)
    for anchor in proposal.anchors:
        (root / anchor.filename).write_bytes(anchor.png)
    _write_once(root / "workflow.review-only.json", json.loads(proposal.workflow_json))
    _write_once(
        root / "review.json",
        {
            **json.loads(proposal.authority_json),
            "proposal_fingerprint": proposal.fingerprint,
            "reviewer": "Human",
            "notes": "Inspected all guide margins and occlusion",
            "reviewed_at": "2026-12-20T10:00:00+00:00",
            "reviewed_all_anchors": True,
            "decision": decision,
            "gpu_execution_authorized": False,
            "approved_media": False,
            "visual_qualification": "not_performed",
        },
    )
    return root


@pytest.fixture
def approved_fixture(tmp_path):
    fixture = make_trajectory(tmp_path)
    proposal = compile_trajectory_proposal(**fixture.kwargs)
    root = persist_approved(fixture.project, proposal)
    approved = load_approved_trajectory(fixture.project, proposal)
    execution = replace(
        fixture.kwargs["execution"], trajectory_review_fingerprint=approved.fingerprint
    )
    return fixture, approved, execution, root


def test_exact_live_graph_has_distinct_job_and_verified_guides(approved_fixture):
    fixture, approved, execution, root = approved_fixture
    baseline = fixture.kwargs["baseline"]
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="dedicated"):
        fixture.compiler.compile(execution)
    compiler = MultiAnchorH3WorkflowCompiler(fixture.compiler, approved)
    live = compiler.compile(execution)
    assert live.job_id != baseline.job_id
    assert live.filename_prefix != baseline.filename_prefix
    assert live.model_config_fingerprint == baseline.model_config_fingerprint
    assert live.workflow_fingerprint == _fingerprint(live.workflow)
    assert live.workflow["126"]["inputs"]["conditioning"] == ["205", 0]
    for node, frame in zip(("144", "201", "203", "205"), (0, 12, 180, 359), strict=True):
        assert live.workflow[node]["inputs"]["frame_idx"] == frame
    assert all(
        live.workflow[key] == baseline.workflow[key]
        for key in ("119", "120", "123", "124", "125", "127", "128", "129", "130", "136", "138")
    )
    assert all(
        (fixture.input_root / path).read_bytes() == (root / anchor.filename).read_bytes()
        for path, anchor in zip(
            live.staged_input_names[-3:], approved.proposal.anchors[1:], strict=True
        )
    )
    assert all(execution.job_id in name for name in live.staged_input_names)
    assert all((fixture.input_root / path).is_file() for path in baseline.staged_input_names)
    assert compiler.compile(execution) == live


@pytest.mark.parametrize("alteration", ["reject", "anchor", "graph", "review_authority"])
def test_approval_reload_blocks_modified_evidence(approved_fixture, alteration):
    fixture, approved, _, root = approved_fixture
    if alteration == "anchor":
        (root / approved.proposal.anchors[1].filename).write_bytes(b"changed")
    elif alteration == "graph":
        (root / "workflow.review-only.json").write_text("{}")
    else:
        path = root / "review.json"
        raw = json.loads(path.read_text())
        raw["decision" if alteration == "reject" else "gpu_execution_authorized"] = (
            "composition_proposal_rejected" if alteration == "reject" else True
        )
        path.write_text(json.dumps(raw))
    with pytest.raises(ProductionExecutionError):
        load_approved_trajectory(fixture.project, approved.proposal)


def test_staged_guide_tamper_blocks_without_overwrite(approved_fixture):
    fixture, approved, execution, _ = approved_fixture
    compiler = MultiAnchorH3WorkflowCompiler(fixture.compiler, approved)
    job = compiler.compile(execution)
    target = fixture.input_root / job.staged_input_names[-1]
    target.write_bytes(b"tampered")
    with pytest.raises(ProductionExecutionError, match="do not overwrite"):
        compiler.compile(execution)
    assert target.read_bytes() == b"tampered"


def test_new_plan_identity_binds_review_and_current_baseline(tmp_path, monkeypatch):
    fixture = make_trajectory(tmp_path)
    execution = fixture.kwargs["execution"]
    plan = MiniMaxH3SpanExecutionPlan(
        "SHOT",
        "package",
        execution.source_span_input_plan_fingerprint,
        (execution,),
        "minimax-h3-ref2va-v1",
        "profile-fp",
        "minimax_h3_automated_execution",
    )
    fixture.kwargs["baseline_plan_fingerprint"] = plan.fingerprint
    proposal = compile_trajectory_proposal(**fixture.kwargs)
    root = persist_approved(fixture.project, proposal)
    approved = load_approved_trajectory(fixture.project, proposal)
    monkeypatch.setattr(MiniMaxH3SpanAdapterCompiler, "compile", lambda self, compiled: plan)
    compiler = MultiAnchorH3PlanCompiler(
        fixture.project, approved, lambda: load_approved_trajectory(fixture.project, proposal)
    )
    compiled = SimpleNamespace(task_id="TASK", package_fingerprint="package")
    new = compiler.compile(compiled)
    assert new.fingerprint != plan.fingerprint
    assert new.spans[0].job_id != execution.job_id
    assert replace(new.spans[0], trajectory_review_fingerprint=None) == execution
    # Changing only the review notes still changes its authorized identity.
    path = root / "review.json"
    changed = json.loads(path.read_text())
    changed["notes"] += " changed"
    path.write_text(json.dumps(changed))
    with pytest.raises(ProductionExecutionError, match="changed"):
        compiler.compile(compiled)


class PrefixTransport(_Transport):
    """A fake ComfyUI transport recording exactly the submitted graph."""

    def request(self, method, path, payload=None):
        if method == "POST" and path == "/prompt":
            self.calls.append((method, path, payload))
            self.filename = payload["prompt"]["92"]["inputs"]["filename_prefix"] + "_00001_.mp4"
            out = self.output_root / self.filename
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"fake-native")
            return {"prompt_id": self.prompt_id}
        if method == "GET" and path == f"/history/{self.prompt_id}":
            from pathlib import PurePosixPath

            self.calls.append((method, path, payload))
            name = PurePosixPath(self.filename)
            return {
                self.prompt_id: {
                    "status": {"status_str": "success", "completed": True},
                    "outputs": {
                        "92": {
                            "gifs": [
                                {
                                    "filename": name.name,
                                    "subfolder": str(name.parent),
                                    "type": "output",
                                }
                            ]
                        }
                    },
                }
            }
        return super().request(method, path, payload)


def test_provider_repeated_guide_nodes_and_receipts_reach_actual_post(approved_fixture, tmp_path):
    fixture, approved, execution, _ = approved_fixture
    compiler = MultiAnchorH3WorkflowCompiler(fixture.compiler, approved)
    output = tmp_path / "output"
    output.mkdir()
    transport = PrefixTransport(output)
    provider = LiveMiniMaxH3ComfyUISpanProvider(
        fixture.project,
        endpoint="http://127.0.0.1:8188",
        comfyui_input_directory=fixture.input_root,
        comfyui_output_directory=output,
        transport=transport,
    )
    provider.compiler = compiler
    expected = compiler.compile(execution)
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="payload guard"):
        provider.render(execution)
    assert not transport.calls
    provider.submission_guard = lambda span, job: (
        pytest.fail("unexpected job") if job != expected or span != execution else None
    )
    result = provider.render(execution)
    assert result.is_file()
    receipt = provider.execution_evidence(execution)
    assert receipt["trajectory_review_fingerprint"] == approved.fingerprint
    assert receipt["workflow_fingerprint"] == expected.workflow_fingerprint
    posts = [
        payload
        for method, path, payload in transport.calls
        if (method, path) == ("POST", "/prompt")
    ]
    assert len(posts) == 1
    assert posts[0]["prompt"] == expected.workflow
    with pytest.raises(MiniMaxH3ComfyUIProviderError, match="durable evidence"):
        provider.render(execution)
    assert (
        len([1 for method, path, _ in transport.calls if (method, path) == ("POST", "/prompt")])
        == 1
    )
