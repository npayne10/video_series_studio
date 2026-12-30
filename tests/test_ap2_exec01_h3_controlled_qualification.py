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
from vscs.application.production_tasks import ProductionTaskState, ProductionTaskType
from vscs.domain.generated_media import GeneratedMediaState
from vscs.infrastructure.configuration.hardware_observation import (
    HardwareObservation,
    parse_comfy_runtime,
)
from vscs.infrastructure.production_execution.h3_hardware import H3HardwareReadiness
from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
    LiveMiniMaxH3ComfyUISpanProvider,
)
from vscs.presentation.widgets.h3_controlled_qualification_dialog import (
    H3ControlledQualificationDialog,
)

from vscs.application.production_execution import ProductionExecutionError
from vscs.infrastructure.production_execution import h3_controlled_qualification as qualification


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
    backend.require_scheduled_h3 = lambda *_: None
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

    def execute(task_id, **kwargs):
        state.calls.append(kwargs)
        if state.fail:
            raise RuntimeError("simulated OOM")
        report = state.report
        raw = output / f"{report.span_job_ids[0]}-native.mp4"
        final = tmp_path / f"{report.plan_id}-final.mp4"
        raw.write_bytes(f"fake-raw-{report.plan_id}".encode())
        final.write_bytes(f"fake-final-{report.plan_id}".encode())
        provider.evidence_root.mkdir(parents=True, exist_ok=True)
        receipt = {
            "job_id": report.span_job_ids[0],
            "prompt_id": "PROMPT",
            "workflow_fingerprint": report.workflow_fingerprints[0],
            "model_config_fingerprint": report.model_config_fingerprints[0],
            "endpoint": endpoint,
            "prompt_fingerprint": report.prompt_fingerprints[0],
            "reference_slot_fingerprint": report.reference_slot_fingerprints[0],
            "guide_image_sha256": report.guide_image_sha256s[0]
            if report.guide_image_sha256s
            else "guide-sha",
        }
        (provider.evidence_root / f"{report.span_job_ids[0]}.submission.json").write_text(
            json.dumps(receipt)
        )
        (provider.evidence_root / f"{report.span_job_ids[0]}.json").write_text(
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
        relative_path: str
        frames_per_second: int
        width: int
        height: int

    monkeypatch.setattr(
        qualification,
        "validate_h3_acceptance_output",
        lambda path, **kwargs: Verified(
            kwargs["expected_frames"],
            hashlib.sha256(path.read_bytes()).hexdigest(),
            path.relative_to(kwargs["allowed_root"]).as_posix(),
            24,
            608 if kwargs["expected_frames"] == 362 else 1280,
            352 if kwargs["expected_frames"] == 362 else 720,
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


@pytest.fixture
def corrective_scope(scope, monkeypatch):
    from vscs.infrastructure.production_execution.provider_production_adoption_store import (
        ProviderProductionAdoptionStore,
    )

    from vscs.infrastructure.production_execution import h3_corrective_qualification as correction

    first, state, task, _ = scope
    first.backend.provider_production_adoptions = ProviderProductionAdoptionStore(
        first.backend.project_directory
    )
    monkeypatch.setattr(
        correction, "validate_h3_acceptance_output", qualification.validate_h3_acceptance_output
    )
    prepared = first.prepare(task.task_id)
    initial = first.execute(prepared, prepared.phrase)
    state.report = replace(
        state.report,
        plan_id="CORRECTIVE-PLAN",
        plan_fingerprint="corrective-plan-fp",
        prompt_fingerprints=("corrected-prompt",),
        workflow_fingerprints=("corrected-workflow",),
        span_job_ids=("CORRECTIVE-JOB",),
        motion_review="AP2-MOTION-01 reviewed exact conditioning",
        guide_image_sha256s=("guide-sha",),
    )
    return (
        correction.H3CorrectiveQualificationService(first.service, first.backend),
        first,
        state,
        task,
        initial,
    )


def _review(service, task, *, passed):
    from vscs.infrastructure.production_execution.h3_corrective_qualification import (
        TEMPORAL_CRITERIA,
    )

    media, _, _ = service.review_target(task.task_id)
    checks = {key: passed or key != "motion" for key, _ in TEMPORAL_CRITERIA}
    return service.record_visual_qc(
        task.task_id,
        media_id=media.media_id,
        checksum=media.file.checksum_sha256,
        reviewer="Human reviewer",
        checks=checks,
        notes="Full clip inspected; motion failure at 11.7s"
        if not passed
        else "Full clip compliant",
        watched_full_clip=True,
    )


def test_corrective_requires_rejection_and_separate_consent(corrective_scope):
    corrective, first, state, task, initial = corrective_scope
    old_claim = first.backend._h3_claim_path(task.task_id, "production")
    original_claim = old_claim.read_bytes()
    initial_bytes = initial.final_path.read_bytes()
    with pytest.raises(ProductionExecutionError):
        corrective.prepare(task.task_id)
    assert len(state.calls) == 1
    assert not _review(corrective, task, passed=False)
    assert first.backend.media.get(initial.media_id).state is GeneratedMediaState.REJECTED
    prepared = corrective.prepare(task.task_id)
    assert prepared.phrase.startswith("AUTHORIZE ONE H3 CORRECTIVE GPU RUN ")
    assert not corrective._correction_claim(task.task_id).exists()
    assert len(state.calls) == 1
    with pytest.raises(ProductionExecutionError, match="one-use"):
        corrective.execute(prepared, "AUTHORIZE ONE H3 GPU RUN wrong")
    assert not corrective._correction_claim(task.task_id).exists()
    prepared = corrective.prepare(task.task_id)
    outcome = corrective.execute(prepared, prepared.phrase)
    assert len(state.calls) == 2
    assert old_claim.read_bytes() == original_claim
    assert initial.final_path.read_bytes() == initial_bytes
    assert outcome.media_id != initial.media_id
    assert first.backend.media.get(outcome.media_id).state is GeneratedMediaState.GENERATED
    assert task.state is ProductionTaskState.READY
    with pytest.raises(ProductionExecutionError, match="claim"):
        corrective.prepare(task.task_id)
    authorized = json.loads((outcome.evidence_path.parent / "authorized.json").read_text())
    assert authorized["predecessor"]["media_id"] == initial.media_id
    assert authorized["predecessor"]["previous_adoption"]["final_path"] == str(initial.final_path)
    current = first.backend.provider_production_adoptions.adoption_for(task.task_id, "production")
    assert current.final_path == str(outcome.final_path)
    # An ordinary governance approval cannot bypass pending temporal QC.
    media = first.backend.media.get(outcome.media_id)
    reviewing = first.backend.media.governance.submit_for_review(media, submitted_by="Human")
    with pytest.raises(ValueError, match="temporal visual QC"):
        first.backend.media.governance.approve(reviewing, reviewed_by="Human", reason="Test")
    assert _review(corrective, task, passed=True)
    media = first.backend.media.get(outcome.media_id)
    assert media.state is GeneratedMediaState.GENERATED
    assert dict(media.technical_metadata)["h3_temporal_qc"] == "pass"
    assert task.state is ProductionTaskState.READY
    reviewing = first.backend.media.governance.submit_for_review(media, submitted_by="Human")
    assert (
        first.backend.media.governance.approve(reviewing, reviewed_by="Human", reason="Test").state
        is GeneratedMediaState.APPROVED
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("model_config_fingerprints", ("changed",)),
        ("guide_image_sha256s", ("changed",)),
        ("reference_slot_fingerprints", ("changed",)),
        ("governed_frame_counts", (100,)),
        ("workflow_fingerprints", ("workflow-0",)),
        ("package_fingerprint", "different"),
    ],
)
def test_corrective_blocks_changed_non_motion_authority(corrective_scope, field, value):
    corrective, _, state, task, _ = corrective_scope
    _review(corrective, task, passed=False)
    state.report = replace(state.report, **{field: value})
    with pytest.raises(ProductionExecutionError):
        corrective.prepare(task.task_id)
    assert len(state.calls) == 1


def test_corrective_failure_is_not_retryable(corrective_scope):
    corrective, first, state, task, initial = corrective_scope
    _review(corrective, task, passed=False)
    prepared = corrective.prepare(task.task_id)
    state.fail = True
    with pytest.raises(ProductionExecutionError, match="simulated OOM"):
        corrective.execute(prepared, prepared.phrase)
    assert corrective._correction_claim(task.task_id).exists()
    with pytest.raises(ProductionExecutionError, match="claim"):
        corrective.prepare(task.task_id)
    assert first.backend.media.get(initial.media_id).state is GeneratedMediaState.REJECTED
    assert len(state.calls) == 2


def test_corrective_qc_rejects_incomplete_or_tampered_candidate(corrective_scope, qtbot):
    from vscs.presentation.widgets.h3_temporal_qc_dialog import H3TemporalQCDialog

    corrective, _, state, task, initial = corrective_scope
    dialog = H3TemporalQCDialog(corrective, task.task_id)
    qtbot.addWidget(dialog)
    dialog._save()
    assert "Review every criterion" in dialog.status.text()
    dialog.reject()
    initial.final_path.write_bytes(b"tampered")
    with pytest.raises(ProductionExecutionError, match="assembled"):
        corrective.review_target(task.task_id)
    assert len(state.calls) == 1


def test_trajectory_review_requires_both_rejected_candidates_and_preserves_claims(
    scope, monkeypatch
):
    from tests.unit.test_ap2_motion03_h3_trajectory import make_trajectory
    from vscs.infrastructure.production_execution.h3_trajectory_review import (
        H3TrajectoryReviewService,
    )
    from vscs.infrastructure.production_execution.provider_production_adoption_store import (
        ProviderProductionAdoptionStore,
    )

    from vscs.infrastructure.production_execution import h3_corrective_qualification as correction

    first, state, task, _ = scope
    root = first.service.project_directory / "trajectory-fixture"
    root.mkdir()
    fixture = make_trajectory(root)
    execution = fixture.kwargs["execution"]
    baseline = fixture.kwargs["baseline"]
    first.backend.provider_production_adoptions = ProviderProductionAdoptionStore(
        first.backend.project_directory
    )
    monkeypatch.setattr(
        correction, "validate_h3_acceptance_output", qualification.validate_h3_acceptance_output
    )
    state.report = replace(
        state.report,
        guide_image_sha256s=(execution.guide_image_sha256,),
        model_config_fingerprints=(baseline.model_config_fingerprint,),
        reference_slot_fingerprints=(execution.reference_slot_fingerprint,),
    )
    prepared = first.prepare(task.task_id)
    original = first.execute(prepared, prepared.phrase)
    corrective = correction.H3CorrectiveQualificationService(first.service, first.backend)
    assert not _review(corrective, task, passed=False)
    state.report = replace(
        state.report,
        plan_id="CORRECTIVE-PLAN",
        plan_fingerprint="corrective-plan-fp",
        prompt_fingerprints=(execution.prompt_fingerprint,),
        workflow_fingerprints=(baseline.workflow_fingerprint,),
        span_job_ids=(execution.job_id,),
        motion_review="qualified motion",
    )
    prepared = corrective.prepare(task.task_id)
    second = corrective.execute(prepared, prepared.phrase)
    service = H3TrajectoryReviewService(first.service, first.backend)
    with pytest.raises(ProductionExecutionError):
        service.prepare(task.task_id)
    assert not _review(corrective, task, passed=False)
    first.service.workflow_compiler = fixture.compiler
    first.service._compiled_for_task = lambda _: object()
    first.service.plan_compiler = SimpleNamespace(
        compile=lambda _: SimpleNamespace(
            fingerprint=state.report.plan_fingerprint, spans=(execution,)
        )
    )

    def preflight(compiled, *, workflow_compiler):
        assert workflow_compiler.comfyui_input_directory != first.service.comfyui_input_directory
        assert (
            workflow_compiler.compile(execution).workflow_fingerprint
            == baseline.workflow_fingerprint
        )
        return state.report

    first.service._preflight_compiled = preflight
    claims = [
        first.backend._h3_claim_path(task.task_id, "production"),
        corrective._correction_claim(task.task_id),
    ]
    previous = [p.read_bytes() for p in claims]
    actual = service.prepare(task.task_id)
    path = service.record_review(
        actual,
        reviewer="Human",
        notes="Guide proposal reviewed",
        reviewed_all_anchors=True,
        accepted_composition=True,
    )
    assert len(state.calls) == 2
    assert previous == [p.read_bytes() for p in claims]
    assert all(
        first.backend.media.get(x.media_id).state is GeneratedMediaState.REJECTED
        for x in (original, second)
    )
    assert task.state is ProductionTaskState.READY
    assert not json.loads(path.read_text())["approved_media"]
    qc_path = corrective._root(task.task_id, corrective=False) / "temporal_qc.json"
    qc_path.write_text(qc_path.read_text() + " ")
    with pytest.raises(ProductionExecutionError, match="failed temporal QC"):
        service.prepare(task.task_id)


@pytest.mark.parametrize("mode", ["pass", "fail_qc", "stale_review", "provider_error"])
def test_multi_anchor_third_attempt_with_real_orchestration_and_fake_provider(
    scope, monkeypatch, mode, qtbot
):
    """Exercise approval, exclusive third claim, actual submitted graph, receipt and QC.
    Persisted package compilation/freshness and media probing are isolated here;
    their existing dedicated suites cover the full real authorities.
    """
    from tests.unit.test_ap2_motion03_h3_trajectory import make_trajectory
    from tests.unit.test_ap2_motion04_h3_multi_anchor import PrefixTransport
    from vscs.infrastructure.production_execution.h3_multi_anchor_qualification import (
        H3MultiAnchorQualificationService,
    )
    from vscs.infrastructure.production_execution.h3_trajectory_review import (
        H3TrajectoryReviewService,
    )
    from vscs.infrastructure.production_execution.minimax_h3_span_adapter import (
        MiniMaxH3SpanAdapterCompiler,
        MiniMaxH3SpanExecutionPlan,
    )
    from vscs.infrastructure.production_execution.provider_production_adoption_store import (
        ProviderProductionAdoptionStore,
    )
    from vscs.presentation.widgets.h3_temporal_qc_dialog import H3TemporalQCDialog

    from vscs.infrastructure.production_execution import (
        h3_corrective_qualification as correction,
    )
    from vscs.infrastructure.production_execution import (
        minimax_h3_automated_execution as automated,
    )
    from vscs.infrastructure.production_execution import (
        minimax_h3_span_orchestration as orchestration,
    )

    first, state, task, _ = scope
    project = first.service.project_directory
    root = project / "multi-anchor-fixture"
    root.mkdir()
    fixture = make_trajectory(root)
    execution = fixture.kwargs["execution"]
    policy = automated.default_provider_policy_profile_registry().require("minimax-h3-ref2va-v1")
    plan = MiniMaxH3SpanExecutionPlan(
        task.shot_id,
        "package-fp",
        execution.source_span_input_plan_fingerprint,
        (execution,),
        policy.profile_id,
        policy.fingerprint,
        policy.execution_adapter_id,
    )
    compiled = SimpleNamespace(
        task_id=task.task_id,
        shot_id=task.shot_id,
        package_fingerprint=plan.source_package_fingerprint,
        width=1280,
        height=720,
        frame_count=360,
        frames_per_second=24,
        reference_plan={
            "status": "passed",
            "references": [
                {
                    "reference_id": slot.reference_id,
                    "role": "prop_reference",
                    "priority": "required",
                    "provider_ready": True,
                }
                for slot in execution.reference_slots
            ],
        },
    )
    monkeypatch.setattr(MiniMaxH3SpanAdapterCompiler, "compile", lambda self, package: plan)
    checks = []
    monkeypatch.setattr(
        automated,
        "verify_persisted_h3_reference_authority",
        lambda **kw: checks.append(kw["execution"]),
    )
    monkeypatch.setattr(
        correction, "validate_h3_acceptance_output", qualification.validate_h3_acceptance_output
    )
    transport = PrefixTransport(first.service.comfyui_output_directory)
    live = LiveMiniMaxH3ComfyUISpanProvider(
        project,
        endpoint=first.service.endpoint,
        comfyui_input_directory=first.service.comfyui_input_directory,
        comfyui_output_directory=first.service.comfyui_output_directory,
        workflow_path=fixture.compiler.workflow_path,
        transport=transport,
    )
    monkeypatch.setattr(
        LiveMiniMaxH3ComfyUISpanProvider, "probe_readiness", lambda self: state.hardware
    )

    def normalize(raw, dest, **kwargs):
        assert kwargs["provider_frame_count"] == 362 and kwargs["governed_frame_count"] == 360
        dest.write_bytes(b"simulated-normalized-output")
        return dest

    monkeypatch.setattr(
        orchestration.FFmpegMiniMaxH3SpanNormalizer, "_frame_count", lambda *args: 360
    )
    orchestrator = orchestration.GovernedMiniMaxH3SpanOrchestrationService(
        project, provider=live, normalizer=SimpleNamespace(normalize=normalize)
    )
    actual_service = automated.MiniMaxH3AutomatedExecutionService(
        project,
        endpoint=first.service.endpoint,
        comfyui_input_directory=first.service.comfyui_input_directory,
        comfyui_output_directory=first.service.comfyui_output_directory,
        workflow_path=fixture.compiler.workflow_path,
        orchestrator=orchestrator,
        authority_packages=SimpleNamespace(),
    )
    monkeypatch.setattr(actual_service, "_compiled_for_task", lambda task_id: compiled)
    current = actual_service.preflight(task.task_id)

    # Earlier two runs are synthetic receipts produced by the existing first/corrective fixture.
    first.backend.provider_production_adoptions = ProviderProductionAdoptionStore(project)
    state.report = replace(
        current,
        plan_id="original-plan",
        plan_fingerprint="original-plan-fp",
        span_job_ids=("ORIGINAL-JOB",),
        prompt_fingerprints=("original-prompt",),
        workflow_fingerprints=("original-workflow",),
        motion_review="",
    )
    prepared = first.prepare(task.task_id)
    initial = first.execute(prepared, prepared.phrase)
    corrective = correction.H3CorrectiveQualificationService(first.service, first.backend)
    assert not _review(corrective, task, passed=False)
    state.report = current
    prepared = corrective.prepare(task.task_id)
    second = corrective.execute(prepared, prepared.phrase)
    assert not _review(corrective, task, passed=False)
    trajectory = H3TrajectoryReviewService(actual_service, first.backend)
    proposal = trajectory.prepare(task.task_id)
    with pytest.raises(ProductionExecutionError, match="Unreadable H3 evidence"):
        H3MultiAnchorQualificationService(actual_service, first.backend, task.task_id)
    review = trajectory.record_review(
        proposal,
        reviewer="Human",
        notes="All compositions checked",
        reviewed_all_anchors=True,
        accepted_composition=True,
    )
    previous_claims = [
        first.backend._h3_claim_path(task.task_id, "production"),
        corrective._correction_claim(task.task_id),
    ]
    previous_bytes = [path.read_bytes() for path in previous_claims]
    first_files = [initial.final_path, second.final_path, review]
    source_bytes = [path.read_bytes() for path in first_files]
    multi = H3MultiAnchorQualificationService(actual_service, first.backend, task.task_id)
    prepared = multi.prepare(task.task_id)
    assert prepared.multi_anchor
    assert prepared.phrase.startswith("AUTHORIZE ONE H3 MULTI-ANCHOR GPU RUN ")
    assert prepared.report.plan_fingerprint != current.plan_fingerprint
    assert not multi._correction_claim(task.task_id).exists()
    assert not transport.calls
    dialog = H3ControlledQualificationDialog(multi, prepared)
    qtbot.addWidget(dialog)
    assert "AP2-MOTION-04" in dialog.windowTitle()
    assert not dialog.run_button.isEnabled()
    with pytest.raises(ProductionExecutionError, match="one-use"):
        multi.execute(prepared, "bad phrase")
    assert not transport.calls
    prepared = multi.prepare(task.task_id)
    if mode == "stale_review":
        raw = json.loads(review.read_text())
        raw["notes"] += " changed after consent"
        review.write_text(json.dumps(raw))
        with pytest.raises(ProductionExecutionError, match="changed"):
            multi.execute(prepared, prepared.phrase)
        assert not multi._correction_claim(task.task_id).exists()
        assert not transport.calls
        return
    if mode == "provider_error":
        request = transport.request

        def fail(method, path, payload=None):
            if (method, path) == ("POST", "/prompt"):
                transport.calls.append((method, path, payload))
                raise RuntimeError("simulated ambiguous provider failure")
            return request(method, path, payload)

        monkeypatch.setattr(transport, "request", fail)
        with pytest.raises(ProductionExecutionError, match="Launch claim retained"):
            multi.execute(prepared, prepared.phrase)
        assert multi._correction_claim(task.task_id).exists()
        assert previous_bytes == [path.read_bytes() for path in previous_claims]
        assert source_bytes == [path.read_bytes() for path in first_files]
        with pytest.raises(ProductionExecutionError):
            multi.prepare(task.task_id)
        assert (
            len([1 for method, path, _ in transport.calls if (method, path) == ("POST", "/prompt")])
            == 1
        )
        return

    result = multi.execute(prepared, prepared.phrase)
    assert task.state is ProductionTaskState.READY
    assert previous_bytes == [path.read_bytes() for path in previous_claims]
    assert source_bytes == [path.read_bytes() for path in first_files]
    assert len(state.calls) == 2
    posts = [
        payload
        for method, path, payload in transport.calls
        if (method, path) == ("POST", "/prompt")
    ]
    assert len(posts) == 1
    assert posts[0]["prompt"] == json.loads(
        (result.evidence_path.parent / "workflow.live-authorized.json").read_text()
    )
    assert posts[0]["prompt"]["126"]["inputs"]["conditioning"] == ["205", 0]
    assert actual_service.preflight(task.task_id) == current
    assert any(
        check.trajectory_review_fingerprint == multi.approved.fingerprint for check in checks
    )
    assert all(
        first.backend.media.get(r.media_id).state is GeneratedMediaState.REJECTED
        for r in (initial, second)
    )
    media = first.backend.media.get(result.media_id)
    assert media.state is GeneratedMediaState.GENERATED
    assert dict(media.provenance.attributes)["recovery_kind"] == "ap2_motion_04_multi_anchor"
    with pytest.raises(ProductionExecutionError, match="no retry"):
        multi.prepare(task.task_id)
    review_service = H3MultiAnchorQualificationService(actual_service, first.backend, task.task_id)
    qc = H3TemporalQCDialog(review_service, task.task_id)
    qtbot.addWidget(qc)
    assert "trajectory_anchors" in qc.criteria
    reviewing = first.backend.media.governance.submit_for_review(media, submitted_by="Human")
    with pytest.raises(ValueError, match="temporal visual QC"):
        first.backend.media.governance.approve(
            reviewing, reviewed_by="Human", reason="Not reviewed"
        )
    criteria = {
        key: mode == "pass" or key != "trajectory_anchors"
        for key, _ in review_service.temporal_criteria
    }
    passed = review_service.record_visual_qc(
        task.task_id,
        media_id=media.media_id,
        checksum=media.file.checksum_sha256,
        reviewer="Human",
        checks=criteria,
        notes="Watched entire clip and inspected all anchors",
        watched_full_clip=True,
    )
    assert passed == (mode == "pass")
    media = first.backend.media.get(result.media_id)
    assert task.state is ProductionTaskState.READY
    evidence = json.loads((result.evidence_path.parent / "temporal_qc.json").read_text())
    assert evidence["h3_trajectory_review_fingerprint"] == multi.approved.fingerprint
    assert not evidence["approved_media"]
    if passed:
        assert media.state is GeneratedMediaState.GENERATED
        reviewing = first.backend.media.governance.submit_for_review(media, submitted_by="Human")
        assert (
            first.backend.media.governance.approve(
                reviewing, reviewed_by="Human", reason="Separate approval"
            ).state
            is GeneratedMediaState.APPROVED
        )
    else:
        assert media.state is GeneratedMediaState.REJECTED


def test_schedule_withdrawal_blocks_claim(scope):
    service, state, task, _ = scope
    prepared = service.prepare(task.task_id)

    def withdrawn(*args):
        raise ProductionExecutionError("schedule withdrawn")

    service.backend.require_scheduled_h3 = withdrawn
    with pytest.raises(ProductionExecutionError, match="schedule withdrawn"):
        service.execute(prepared, prepared.phrase)
    assert not state.calls
    assert not service.backend._h3_claim_path(task.task_id, "production").exists()
