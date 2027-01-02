"""Offline H3 progressive joins. No real provider submission."""

import json
import shutil
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image, ImageDraw

from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)
from vscs.infrastructure.production_execution import h3_progressive as stage


def ship():
    master = Image.new("RGB", (400, 200))
    ImageDraw.Draw(master).polygon(
        [(5, 99), (200, 77), (390, 90), (390, 114), (200, 122)], fill="grey"
    )
    return master


def test_proposal():
    before = Image.new("RGB", (1280, 720))
    settings = stage.suggest(before, True)
    assert settings.x > 50 > stage.suggest(before, False).x
    after = stage.compose(before, ship(), settings)
    assert after.getbbox()[0] > 640
    assert before.getbbox() is None
    assert after.tobytes() == stage.compose(before, ship(), settings).tobytes()


@pytest.mark.parametrize(
    "settings",
    [
        stage.Formation(count=1),
        stage.Formation(x=99),
        stage.Formation(y=0),
        stage.Formation(opacity=0),
    ],
)
def test_reject_invalid_layout(settings):
    with pytest.raises(ValueError):
        stage.compose(Image.new("RGB", (1280, 720)), ship(), settings)


def test_blank():
    with pytest.raises(ValueError):
        stage.compose(
            Image.new("RGB", (1280, 720)), Image.new("RGB", (400, 200)), stage.Formation()
        )


@pytest.fixture
def encounter(tmp_path):
    asset = "CAP-SHP-006"
    shot = "EP-001-SCN-002-SHT-001"
    path = tmp_path / "master.png"
    ship().save(path)
    plan = TimedAssetPresencePlan(
        shot,
        24,
        360,
        (
            TimedAssetPresence(
                "CAP-SHP-001", TimedAssetKind.SHIP, 0, 359, canonical_reference_ids=("ref1",)
            ),
            TimedAssetPresence(
                asset,
                TimedAssetKind.SHIP,
                96,
                359,
                AssetPresenceIntroduction.REVEAL,
                canonical_reference_ids=("ref2",),
                notes="Gradual reveal through frame 239 (formation).",
            ),
        ),
    )
    ref = {
        "asset_id": asset,
        "reference_id": "ref2",
        "source_path": path.name,
        "file_checksum": stage.digest(path),
        "role": "group_identity",
        "provider_ready": True,
    }
    c = SimpleNamespace(
        task_id="task",
        shot_id=shot,
        package_fingerprint="pkg",
        frames_per_second=24,
        frame_count=360,
        timed_asset_presence=plan.to_dict(),
        reference_plan={"references": [ref]},
        production_authority={},
    )
    requirement = SimpleNamespace(
        requirement_id="r",
        introduced_asset_ids=(asset,),
        introduced_reference_ids=("ref2",),
        source_global_frame_index=95,
        target_global_frame_index=96,
        source_span_id="first",
        target_through_frame=359,
    )
    first = SimpleNamespace(
        span_id="first",
        job_id="job",
        global_through_frame=95,
        reference_slots=(),
        provider_frame_count=107,
        governed_frame_count=96,
        resolution=None,
    )
    backend = Mock()
    backend.timed_span_acceptance_status_for_profile.return_value = SimpleNamespace(
        span_count=2, assembly_present=False, pending_keyframe_requirement_ids=("r",)
    )
    backend.provider_production_adoptions.adoption_for.return_value = None
    backend._h3_claim_path.return_value = tmp_path / "other"
    service = backend.scheduled_h3_service.return_value
    service.project_directory = tmp_path
    service.comfyui_output_directory = tmp_path
    service._compiled_for_task.return_value = c
    service.plan_compiler._requirements.return_value = SimpleNamespace(requirements=(requirement,))
    service.plan_compiler.compile_execution.return_value = first
    service._preflight_compiled.return_value = SimpleNamespace(
        plan_fingerprint="plan",
        workflow_fingerprints=("workflow",),
        model_config_fingerprints=("model",),
    )
    return stage.FormationStage(backend, "task")


def test_scope(encounter):
    assert encounter.end == 239
    assert not encounter.complete
    with pytest.raises(ValueError):
        encounter.render(None, authorized=False)
    encounter.service.orchestrator.provider.render.assert_not_called()
    encounter.master.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Stale"):
        encounter.reference()


@pytest.mark.parametrize("problem", ["future", "approval", "adoption", "claim", "frame"])
def test_blockers(encounter, problem):
    backend = encounter.backend
    if problem == "future":
        encounter.first.reference_slots = (SimpleNamespace(asset_id="CAP-SHP-006"),)
    if problem == "approval":
        backend.timed_span_acceptance_status_for_profile.return_value.pending_keyframe_requirement_ids = ()
    if problem == "adoption":
        backend.provider_production_adoptions.adoption_for.return_value = True
    if problem == "claim":
        backend._h3_claim_path.return_value.touch()
    if problem == "frame":
        encounter.first.global_through_frame = 94
    with pytest.raises(ValueError):
        encounter.inspect()


def test_ambiguous(encounter):
    encounter.root.mkdir(parents=True)
    (encounter.root / "launch.json").write_text("{}")
    with pytest.raises(ValueError, match="unresolved"):
        stage.FormationStage(encounter.backend, "task")
    encounter.service.orchestrator.provider.render.assert_not_called()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg unavailable")
def test_recover_exact_frame_without_resubmit(encounter, tmp_path):
    root = encounter.root
    root.mkdir(parents=True)
    raw = tmp_path / "output.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=red:s=320x180:r=24:d=4",
            "-vf",
            "drawbox=0:0:iw:ih:blue:t=fill:enable='eq(n,95)'",
            "-threads",
            "1",
            str(raw),
        ],
        check=True,
    )
    (root / "launch.json").write_text(
        json.dumps({"task": "task", "plan": "plan", "workflow": "workflow"})
    )
    runner = encounter.service.orchestrator
    runner.provider.execution_evidence.return_value = {
        "output_path": str(raw),
        "output_sha256": stage.digest(raw),
        "workflow_fingerprint": "workflow",
        "model_config_fingerprint": "model",
        "job_id": "job",
    }
    runner.normalizer.normalize.side_effect = lambda src, dest, **kw: shutil.copyfile(src, dest)
    encounter.recover()
    encounter.verify()
    assert Image.open(encounter.boundary).getpixel((0, 0))[2] > 220
    assert stage.FormationStage(encounter.backend, "task").complete
    runner.provider.render.assert_not_called()
    encounter.boundary.write_bytes(b"tamper")
    with pytest.raises(ValueError, match="changed"):
        encounter.verify()


def test_no_prefix_on_arrival(tmp_path):
    assert stage.reusable(tmp_path, None, SimpleNamespace(spans=(1,)), None) is None


@pytest.mark.parametrize("accepted", [False, True])
def test_review_keeps_first_span(qtbot, monkeypatch, encounter, accepted):
    from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QWidget

    from vscs.presentation.widgets import h3_formation_review as ui

    widget = QWidget()
    qtbot.addWidget(widget)
    widget.summary = QLabel(widget)
    widget._refresh_timed_span_status = Mock()
    encounter.root.mkdir(parents=True)
    Image.new("RGB", (1280, 720)).save(encounter.boundary)
    encounter.verify = Mock()
    monkeypatch.setattr(ui, "operator_name", lambda _: "Operator")

    def decide(dialog):
        button = next(b for b in dialog.findChildren(QPushButton) if b.text().startswith("Approve"))
        assert button.isEnabled()
        return QDialog.DialogCode.Accepted if accepted else QDialog.DialogCode.Rejected

    monkeypatch.setattr(ui.QDialog, "exec", decide)
    ui.review(widget, encounter)
    approval = encounter.backend.approve_introduction_keyframe_for_profile
    assert approval.call_count == int(accepted)
    if accepted:
        assert approval.call_args.kwargs["source_boundary_image_path"] == encounter.boundary
        assert approval.call_args.kwargs["image_path"].exists()
    encounter.service.orchestrator.provider.render.assert_not_called()


def test_verified_reuse_and_mismatched_join(encounter, monkeypatch):
    from vscs.infrastructure.production_execution import minimax_h3_span_adapter as adapter

    root = encounter.root
    root.mkdir(parents=True)
    raw = root / "raw"
    for path in (raw, encounter.boundary, root / "prefix.mp4"):
        path.write_bytes(b"test")
    record = stage.receipt(root, encounter.compiled, encounter.first, "workflow", raw)
    (root / "verified.json").write_text(json.dumps(record))
    key = SimpleNamespace(
        source_boundary_image_sha256=stage.digest(encounter.boundary), image_sha256="candidate"
    )
    encounter.service.plan_compiler.keyframes.require_approved.return_value = key
    monkeypatch.setattr(
        adapter, "MiniMaxH3SpanAdapterCompiler", lambda _: encounter.service.plan_compiler
    )
    provider = Mock()
    provider.execution_evidence.return_value = {
        "workflow_fingerprint": "workflow",
        "output_sha256": stage.digest(raw),
        "job_id": "job",
    }
    plan = SimpleNamespace(
        spans=(
            encounter.first,
            SimpleNamespace(guide_image_sha256="candidate", global_start_frame=96),
        )
    )
    args = (encounter.service.project_directory, encounter.compiled, plan, provider)
    assert stage.reusable(*args) == (raw, root / "prefix.mp4")
    with pytest.raises(ValueError):
        stage.reusable(*args, workflow="changed")
    key.source_boundary_image_sha256 = "wrong"
    with pytest.raises(ValueError):
        stage.reusable(*args)
    provider.render.assert_not_called()


def test_opening_guard_and_no_retry(encounter, monkeypatch):
    from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
        LiveMiniMaxH3ComfyUISpanProvider,
    )

    provider = Mock(spec=LiveMiniMaxH3ComfyUISpanProvider)
    encounter.service.orchestrator.provider = provider
    hardware = Mock()
    hardware.runtime_identity.return_value = "reviewed"
    provider.probe_readiness.return_value.runtime_identity.return_value = "changed"
    sent = []

    def simulate(execution):
        provider.submission_guard(
            execution,
            SimpleNamespace(
                job_id="job", workflow_fingerprint="workflow", model_config_fingerprint="model"
            ),
        )
        sent.append(execution)
        raise TimeoutError

    provider.render.side_effect = simulate
    with pytest.raises(ValueError, match="runtime"):
        encounter.render(hardware, authorized=True)
    assert not sent
    provider.probe_readiness.return_value = hardware
    with pytest.raises(TimeoutError):
        encounter.render(hardware, authorized=True)
    with pytest.raises(FileExistsError):
        encounter.render(hardware, authorized=True)
    assert sent == [encounter.first]
    assert provider.submission_guard is None
