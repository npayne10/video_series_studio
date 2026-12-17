"""AP2-EXEC-01 offline tests: no real provider submission or GPU generation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from tests.test_h3_isolated_live_generation_acceptance import _report
from tests.test_monolithic_h3_output_governance import _backend, _task
from vscs.application.production_execution import ProductionExecutionError
from vscs.application.production_tasks import ProductionTaskState, ProductionTaskType
from vscs.domain.generated_media import GeneratedMediaState
from vscs.infrastructure.configuration.hardware_observation import (
    HardwareObservation,
    parse_comfy_runtime,
)
from vscs.infrastructure.production_execution import h3_controlled_qualification as qualification
from vscs.infrastructure.production_execution.h3_hardware import H3HardwareReadiness
from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
    LiveMiniMaxH3ComfyUISpanProvider,
)
from vscs.presentation.widgets.h3_controlled_qualification_dialog import (
    H3ControlledQualificationDialog,
)


@pytest.fixture
def scope(tmp_path, monkeypatch):
    backend = _backend(tmp_path)
    task = _task()
    task.state = ProductionTaskState.READY
    task.task_type = ProductionTaskType.VIDEO_GENERATION
    task.authority = SimpleNamespace(fingerprint="authority-fp")
    report = replace(_report(task_id=task.task_id), shot_id=task.shot_id)
    endpoint = "http://127.0.0.1:8188"
    source = tmp_path / "source"
    output = tmp_path / "output"
    source.mkdir()
    output.mkdir()
    runtime = parse_comfy_runtime(
        {
            "system": {
                "ram_total": 32 * 1024**3,
                "ram_free": 20 * 1024**3,
                "comfyui_version": "0.48.0",
            },
            "devices": [
                {
                    "name": "RTX 5060 Ti",
                    "type": "cuda",
                    "vram_total": 16 * 1024**3,
                    "vram_free": 14 * 1024**3,
                }
            ],
        }
    )
    hardware = H3HardwareReadiness(
        endpoint, datetime.now(UTC), runtime, ("node",), ("model",), (("project", 1024**3),)
    )
    provider = LiveMiniMaxH3ComfyUISpanProvider(
        tmp_path, endpoint=endpoint, comfyui_input_directory=source, comfyui_output_directory=output
    )
    backend.endpoint = endpoint
    backend.comfyui_output_directory = output
    backend.tasks = SimpleNamespace(get=lambda task_id: task if task_id == task.task_id else None)
    backend.execution_jobs = SimpleNamespace(list_for_task=lambda _: ())
    recorded = []
    backend.provider_production_adoptions.save_readiness = lambda readiness: recorded.append(
        readiness
    )
    backend.provider_production_adoptions.record_generated = lambda *args, **kwargs: (
        recorded.append(kwargs)
    )
    backend.select_provider_policy_profile_for_profile = lambda *args, **kwargs: None
    state = SimpleNamespace(report=report, hardware=hardware, calls=[], fail=False)
    monkeypatch.setattr(
        qualification,
        "observe_hardware",
        lambda _: HardwareObservation(
            endpoint, datetime.now(UTC), runtime.graphics, runtime.graphics, runtime
        ),
    )
    raw = output / "native.mp4"
    final = tmp_path / "final.mp4"

    def execute(task_id, **kwargs):
        state.calls.append(kwargs)
        if state.fail:
            raise RuntimeError("simulated OOM")
        raw.write_bytes(b"fake-raw")
        final.write_bytes(b"fake-final")
        provider.evidence_root.mkdir(parents=True, exist_ok=True)
        receipt = {
            "job_id": report.span_job_ids[0],
            "prompt_id": "PROMPT",
            "workflow_fingerprint": report.workflow_fingerprints[0],
            "model_config_fingerprint": report.model_config_fingerprints[0],
            "endpoint": endpoint,
        }
        (provider.evidence_root / "JOB-0.submission.json").write_text(json.dumps(receipt))
        (provider.evidence_root / "JOB-0.json").write_text(
            json.dumps(
                {
                    **receipt,
                    "output_path": str(raw),
                    "output_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
                    "resolution_plan": report.resolution.to_dict(),
                    "governed_frame_count": 360,
                    "provider_frame_count": 362,
                }
            )
        )
        return SimpleNamespace(
            task_id=task_id,
            shot_id=task.shot_id,
            plan_id=report.plan_id,
            plan_fingerprint=report.plan_fingerprint,
            raw_span_paths=(raw,),
            normalized_span_paths=(final,),
            final_path=final,
        )

    # Independent real FFmpeg validation is covered by AP2-RES-01 and the
    # acceptance-evidence suite; these tests isolate the governance transaction.
    from dataclasses import dataclass

    @dataclass
    class Verified:
        frame_count: int
        sha256: str

    monkeypatch.setattr(
        qualification,
        "validate_h3_acceptance_output",
        lambda path, **kwargs: Verified(
            kwargs["expected_frames"], hashlib.sha256(path.read_bytes()).hexdigest()
        ),
    )
    monkeypatch.setattr(
        qualification.FFmpegMiniMaxH3SpanNormalizer, "require_dimensions", lambda *args: None
    )
    service = SimpleNamespace(
        project_directory=tmp_path,
        endpoint=endpoint,
        comfyui_input_directory=source,
        comfyui_output_directory=output,
        execution_profile="production",
        orchestrator=SimpleNamespace(provider=provider),
        preflight=lambda _: state.report,
        hardware_readiness=lambda: state.hardware,
        execute=execute,
    )
    return qualification.H3ControlledQualificationService(service, backend), state, task, recorded


def test_no_generation_on_review(scope, qtbot):
    service, state, task, _ = scope
    prepared = service.prepare(task.task_id)
    assert not service.backend._h3_claim_path(task.task_id, "production").exists()
    dialog = H3ControlledQualificationDialog(service, prepared)
    qtbot.addWidget(dialog)
    assert not dialog.run_button.isEnabled()
    dialog.phrase_input.setText("wrong")
    assert not dialog.run_button.isEnabled()
    dialog.phrase_input.setText(prepared.phrase)
    assert dialog.run_button.isEnabled()
    dialog.reject()
    assert state.calls == []
    assert not service.backend._h3_claim_path(task.task_id, "production").exists()


def test_wrong_phrase_and_replay_block(scope):
    service, state, task, _ = scope
    prepared = service.prepare(task.task_id)
    for phrase in ("wrong", prepared.phrase):
        with pytest.raises(ProductionExecutionError, match="one-use"):
            service.execute(prepared, phrase)
    assert state.calls == []


@pytest.mark.parametrize("changed", ["workflow", "hardware", "task", "spans"])
def test_stale_or_noncurrent_authority_blocks(scope, changed):
    service, state, task, _ = scope
    prepared = service.prepare(task.task_id)
    if changed == "workflow":
        state.report = replace(state.report, workflow_fingerprints=("changed",))
    elif changed == "hardware":
        state.hardware = replace(state.hardware, model_choices=("changed",))
    elif changed == "task":
        task.authority.fingerprint = "changed"
    else:
        state.report = replace(_report(task_id=task.task_id, spans=2), shot_id=task.shot_id)
    with pytest.raises(ProductionExecutionError):
        service.execute(prepared, prepared.phrase)
    assert state.calls == []
    assert not service.backend._h3_claim_path(task.task_id, "production").exists()


def test_success_generates_only_and_blocks_repeat(scope):
    service, state, task, recorded = scope
    prepared = service.prepare(task.task_id)
    result = service.execute(prepared, prepared.phrase)
    assert len(state.calls) == 1
    assert state.calls[0]["expected_preflight"] == prepared.report
    assert state.calls[0]["operator_authorized"] is True
    media = service.backend.media.get(result.media_id)
    assert media.state is GeneratedMediaState.GENERATED
    assert task.state is ProductionTaskState.READY
    assert recorded[-1]["state"] == "generated_pending_visual_qc"
    outcome = json.loads(result.evidence_path.read_text())
    assert outcome["state"] == "generated_pending_visual_qc"
    assert outcome["approved"] is False
    with pytest.raises(ProductionExecutionError, match="claim"):
        service.prepare(task.task_id)


def test_failure_preserves_claim_and_prohibits_retry(scope):
    service, state, task, _ = scope
    state.fail = True
    prepared = service.prepare(task.task_id)
    with pytest.raises(ProductionExecutionError, match="simulated OOM"):
        service.execute(prepared, prepared.phrase)
    claim = service.backend._h3_claim_path(task.task_id, "production")
    assert claim.exists()
    outcomes = list(claim.parent.parent.glob("ap2_h3_qualification/*/outcome.json"))
    assert len(outcomes) == 1
    assert json.loads(outcomes[0].read_text())["state"] == "failed_or_unresolved"
    assert service.backend.media.list_for_task(task.task_id) == ()
    with pytest.raises(ProductionExecutionError, match="claim"):
        service.prepare(task.task_id)
    assert len(state.calls) == 1


def test_ap2_progress_observer_is_non_authoritative(scope):
    service, state, task, _ = scope
    prepared = service.prepare(task.task_id)
    phases = []

    def observe(phase):
        phases.append(phase)
        # A failed display update cannot cancel or re-authorize production.
        raise RuntimeError("simulated feedback display failure")

    result = service.execute(prepared, prepared.phrase, on_phase=observe)
    assert result.media_id
    assert len(state.calls) == 1
    assert phases == [
        "Revalidating current task, exact workflow and hardware inventory",
        "Persisting exclusive launch claim and authorized evidence",
        "Provider execution and governed normalization — observe actual ComfyUI output",
        "Verifying provider receipt, native and final media",
        "Registering GENERATED media, pending human visual QC",
        "Finalizing sampled hardware and durable execution evidence",
    ]


def test_ap2_progress_dialog_updates_without_fake_percentage(scope, qtbot, monkeypatch, tmp_path):
    import threading

    service, state, task, _ = scope
    prepared = service.prepare(task.task_id)
    released = threading.Event()

    def simulated_execute(prepared_arg, phrase, *, on_phase):
        assert prepared_arg == prepared and phrase == prepared.phrase
        on_phase("Simulated provider execution")
        assert released.wait(5)
        return qualification.H3QualificationResult(
            "MEDIA", tmp_path / "final.mp4", tmp_path / "outcome.json", 1, 1
        )

    monkeypatch.setattr(service, "execute", simulated_execute)
    dialog = H3ControlledQualificationDialog(service, prepared)
    qtbot.addWidget(dialog)
    dialog.show()
    assert not dialog.progress.isVisible()
    dialog.phrase_input.setText(prepared.phrase)
    try:
        dialog.run_button.click()
        qtbot.waitUntil(
            lambda: "Simulated provider execution" in dialog.status.text(), timeout=3000
        )
        assert dialog.progress.isVisible()
        assert dialog.progress.minimum() == dialog.progress.maximum() == 0
        assert "elapsed" in dialog.status.text()
        assert not dialog.cancel_button.isEnabled()
    finally:
        released.set()
        qtbot.waitUntil(lambda: not dialog._running, timeout=5000)
    assert not dialog.progress.isVisible()
    assert dialog.cancel_button.isEnabled()
    assert "GENERATED, pending visual QC" in dialog.status.text()
    assert state.calls == []
