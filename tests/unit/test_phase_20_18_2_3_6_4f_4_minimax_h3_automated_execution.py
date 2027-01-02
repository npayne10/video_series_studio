from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from vscs.application.production_execution import CompiledProductionPackage
from vscs.application.production_tasks import ProductionTask
from vscs.application.production_tasks.current_authority import upd_authority_fingerprint
from vscs.infrastructure.production_execution import (
    MiniMaxH3AutomatedExecutionError,
    MiniMaxH3AutomatedExecutionService,
    default_provider_policy_profile_registry,
)
from vscs.infrastructure.production_execution import minimax_h3_automated_execution as h3
from vscs.infrastructure.production_execution.h3_resolution import H3ResolutionPlan


@pytest.fixture(autouse=True)
def _verified_persisted_authority(monkeypatch: pytest.MonkeyPatch):
    """These historical workflow tests isolate the successful authority boundary.

    Separate H3 freshness tests exercise the real fail-closed gate.
    """
    verified = []

    def check(**kwargs):
        assert kwargs["packages"] is not None
        assert kwargs["original"].task_id == "PT-VIDEO-001"
        verified.append(kwargs["execution"])
        return SimpleNamespace(verified_against_current_loader=True)

    monkeypatch.setattr(h3, "verify_persisted_h3_reference_authority", check)
    yield verified


class _Tasks:
    def __init__(self, task: ProductionTask | None) -> None:
        self.task = task

    def get(self, task_id: str) -> ProductionTask | None:
        if self.task is not None and self.task.task_id == task_id:
            return self.task
        return None


class _Packages:
    def __init__(self, compiled: CompiledProductionPackage) -> None:
        self.compiled = compiled
        self.calls = 0

    def compile_current(
        self,
        task: ProductionTask,
        *,
        profile: str = "production",
    ) -> CompiledProductionPackage:
        assert profile in {"preview", "production", "master"}
        self.calls += 1
        return self.compiled


class _Plans:
    def __init__(self, plan: object) -> None:
        self.plan = plan
        self.calls = 0

    def compile(self, compiled: CompiledProductionPackage):
        self.calls += 1
        return self.plan


class _Workflows:
    def __init__(self, jobs: tuple[object, ...], *, fail: bool = False) -> None:
        self.jobs = tuple(jobs)
        self.fail = fail
        self.calls = 0

    def compile(self, execution: object):
        self.calls += 1
        if self.fail:
            from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
                MiniMaxH3ComfyUIProviderError,
            )

            raise MiniMaxH3ComfyUIProviderError("invalid provider payload")
        return self.jobs[(self.calls - 1) % len(self.jobs)]


class _Orchestrator:
    def __init__(self, result: object) -> None:
        self.result = result
        self.calls = 0
        self.compiled = None

    def run(self, compiled: CompiledProductionPackage, *, output_path: Path | None = None):
        self.calls += 1
        self.compiled = compiled
        return self.result


def _task() -> ProductionTask:
    from datetime import UTC, datetime

    from vscs.application.production_tasks import (
        ProductionAuthorityType,
        ProductionCapability,
        ProductionTaskAuthority,
        ProductionTaskState,
        ProductionTaskType,
    )

    return ProductionTask(
        task_id="PT-VIDEO-001",
        production_id="PROD-001",
        episode_id="EP-001",
        scene_id="SCN-001",
        shot_id="SHT-002",
        task_type=ProductionTaskType.VIDEO_GENERATION,
        authority=ProductionTaskAuthority(
            authority_type=ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION,
            authority_id="SHT-002",
            revision=1,
            fingerprint=upd_authority_fingerprint({"production": {"reference_plan": "current"}}),
            approved=True,
            approved_by="Neill",
        ),
        capabilities=(ProductionCapability.VIDEO_GENERATION,),
        expected_outputs=("production_video",),
        state=ProductionTaskState.READY,
        created_at=datetime(2026, 10, 7, tzinfo=UTC),
    )


def _compiled() -> CompiledProductionPackage:
    return cast(
        CompiledProductionPackage,
        SimpleNamespace(
            task_id="PT-VIDEO-001",
            shot_id="SHT-002",
            package_fingerprint="package-fingerprint",
            width=1280,
            height=720,
            reference_plan={
                "status": "passed",
                "references": [
                    {
                        "reference_id": "REF-1",
                        "role": "environment_reference",
                        "priority": "required",
                        "provider_ready": True,
                    }
                ],
            },
        ),
    )


def _execution(sequence: int):
    return SimpleNamespace(
        job_id=f"H3SPAN-{sequence:03d}",
        resolution=H3ResolutionPlan(1280, 720),
        governed_frame_count=360 if sequence == 1 else 51,
        provider_frame_count=362 if sequence == 1 else 56,
        prompt_fingerprint=f"prompt-{sequence}",
        reference_slot_fingerprint=f"refs-{sequence}",
        guide_image_sha256="test-governed-guide-sha",
        prompt_validation_fingerprint=f"validation-{sequence}",
        provider_id="minimax-h3-ref2va",
        reference_slots=(SimpleNamespace(reference_id="REF-1"),),
        deferred_reference_ids=(),
    )


def _plan():
    return SimpleNamespace(
        plan_id="H3SPANPLAN-SHT-002",
        fingerprint="plan-fingerprint",
        spans=(_execution(1), _execution(2)),
        provider_id="minimax-h3-ref2va",
        provider_profile_id="minimax-h3-ref2va-v1",
        provider_profile_fingerprint=(
            default_provider_policy_profile_registry().require("minimax-h3-ref2va-v1").fingerprint
        ),
        execution_adapter_id="minimax_h3_automated_execution",
    )


def _job(sequence: int):
    return SimpleNamespace(
        workflow_fingerprint=f"workflow-{sequence}",
        model_config_fingerprint=f"model-{sequence}",
    )


def _service(
    tmp_path: Path,
    *,
    workflow_fail: bool = False,
):
    input_dir = tmp_path / "ComfyUI" / "input"
    output_dir = tmp_path / "ComfyUI" / "output"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    workflow = tmp_path / "workflow.json"
    workflow.write_text("{}", encoding="utf-8")

    compiled = _compiled()
    packages = _Packages(compiled)
    plans = _Plans(_plan())
    workflows = _Workflows((_job(1), _job(2)), fail=workflow_fail)
    result = cast(object, SimpleNamespace(task_id="PT-VIDEO-001", shot_id="SHT-002"))
    orchestrator = _Orchestrator(result)
    service = MiniMaxH3AutomatedExecutionService(
        tmp_path,
        endpoint="http://127.0.0.1:8188",
        comfyui_input_directory=input_dir,
        comfyui_output_directory=output_dir,
        workflow_path=workflow,
        task_repository=_Tasks(_task()),
        package_compiler=packages,
        plan_compiler=plans,
        workflow_compiler=workflows,
        orchestrator=orchestrator,
        authority_packages=SimpleNamespace(
            current_package=lambda shot: SimpleNamespace(
                shot_id=shot,
                validation={
                    "universal_description_complete": True,
                    "cross_authority_consistent": True,
                },
                universal_description={"production": {"reference_plan": "current"}},
            ),
        ),
    )
    return service, packages, plans, workflows, orchestrator, result


def test_h3_automated_preflight_wires_all_governed_spans_to_provider_payloads(
    tmp_path: Path,
) -> None:
    service, packages, plans, workflows, orchestrator, _ = _service(tmp_path)

    result = service.preflight("PT-VIDEO-001")

    assert result.task_id == "PT-VIDEO-001"
    assert result.shot_id == "SHT-002"
    assert result.span_count == 2
    assert result.resolution == H3ResolutionPlan(1280, 720)
    assert result.governed_frame_counts == (360, 51)
    assert result.native_frame_counts == (362, 56)
    assert result.span_job_ids == ("H3SPAN-001", "H3SPAN-002")
    assert result.prompt_fingerprints == ("prompt-1", "prompt-2")
    assert result.reference_slot_fingerprints == ("refs-1", "refs-2")
    assert result.prompt_validation_fingerprints == ("validation-1", "validation-2")
    assert result.workflow_fingerprints == ("workflow-1", "workflow-2")
    assert result.model_config_fingerprints == ("model-1", "model-2")
    assert result.provider_profile_id == "minimax-h3-ref2va-v1"
    assert len(result.provider_profile_fingerprint) == 64
    assert result.execution_adapter_id == "minimax_h3_automated_execution"
    assert result.provider_id == "minimax-h3-ref2va"
    assert packages.calls == 1
    assert plans.calls == 1
    assert workflows.calls == 2
    assert orchestrator.calls == 0


def test_h3_automated_execute_preflights_before_orchestration(tmp_path: Path) -> None:
    service, packages, plans, workflows, orchestrator, expected = _service(tmp_path)

    result = service.execute(
        "PT-VIDEO-001",
        operator_authorized=True,
        expected_preflight_fingerprint="plan-fingerprint",
    )

    assert result is expected
    assert packages.calls == 2
    assert plans.calls == 2
    assert workflows.calls == 4
    assert orchestrator.calls == 1
    assert orchestrator.compiled is packages.compiled


def test_h3_automated_execute_fails_before_provider_when_payload_preflight_fails(
    tmp_path: Path,
) -> None:
    service, _, _, workflows, orchestrator, _ = _service(
        tmp_path,
        workflow_fail=True,
    )

    with pytest.raises(
        MiniMaxH3AutomatedExecutionError,
        match="provider payload preflight failed",
    ):
        service.execute(
            "PT-VIDEO-001",
            operator_authorized=True,
            expected_preflight_fingerprint="plan-fingerprint",
        )

    assert workflows.calls == 1
    assert orchestrator.calls == 0


def test_h3_automated_execution_requires_known_task(tmp_path: Path) -> None:
    service, _, _, _, _, _ = _service(tmp_path)
    service.task_repository = _Tasks(None)

    with pytest.raises(
        MiniMaxH3AutomatedExecutionError,
        match="cannot find ProductionTask",
    ):
        service.preflight("PT-UNKNOWN")


def test_h3_obsolete_task_blocks_before_historical_package_compilation(tmp_path: Path) -> None:
    service, packages, plans, workflows, orchestrator, _ = _service(tmp_path)
    service.authority_packages = SimpleNamespace(
        current_package=lambda shot: SimpleNamespace(
            shot_id=shot,
            validation={"universal_description_complete": True, "cross_authority_consistent": True},
            universal_description={"production": {"reference_plan": "new-opening"}},
        ),
    )
    with pytest.raises(MiniMaxH3AutomatedExecutionError, match="Obsolete UPD authority"):
        service.preflight("PT-VIDEO-001")
    assert packages.calls == plans.calls == workflows.calls == orchestrator.calls == 0
