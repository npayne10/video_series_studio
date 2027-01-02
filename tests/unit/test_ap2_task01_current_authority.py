"""Historical READY task must never authorize new production execution."""

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from vscs.application.production_package import ProductionPackage
from vscs.application.production_tasks import (
    ProductionAuthorityType,
    ProductionCapability,
    ProductionResource,
    ProductionScheduleReviewDecision,
    ProductionSchedulingUiError,
    ProductionSchedulingUiService,
    ProductionTask,
    ProductionTaskAuthority,
    ProductionTaskState,
    ProductionTaskType,
)
from vscs.application.production_tasks.current_authority import upd_authority_fingerprint
from vscs.infrastructure.production.schedule_repository import JsonProductionScheduleRepository
from vscs.infrastructure.production.task_repository import JsonProductionTaskRepository

SHOT = "EP-001-SCN-001-SHT-001"
PRODUCTION = "VSCS_AP1_MASTER_QUALIFICATION"


def _package(package_id: str, roles: list[str]) -> ProductionPackage:
    return cast(
        ProductionPackage,
        SimpleNamespace(
            package_id=package_id,
            shot_id=SHOT,
            validation={"universal_description_complete": True, "cross_authority_consistent": True},
            universal_description={
                "production": {
                    "reference_plan": {
                        "status": "passed",
                        "references": [{"role": role} for role in roles],
                    }
                }
            },
        ),
    )


def _task(task_id: str, package: ProductionPackage) -> ProductionTask:
    return ProductionTask(
        task_id=task_id,
        production_id=PRODUCTION,
        episode_id="EP-001",
        scene_id="SCN-001",
        shot_id=SHOT,
        task_type=ProductionTaskType.VIDEO_GENERATION,
        authority=ProductionTaskAuthority(
            authority_type=ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION,
            authority_id=f"UPD-{SHOT}",
            revision=1,
            fingerprint=upd_authority_fingerprint(package.universal_description),
            approved=True,
            approved_by="Neill Payne",
        ),
        capabilities=(ProductionCapability.VIDEO_GENERATION,),
        expected_outputs=("video/shot",),
        state=ProductionTaskState.PLANNED,
        provenance=(("source_package_id", package.package_id),),
    )


def test_current_replacement_and_explicit_supersession_preserve_history(tmp_path: Path) -> None:
    old = _package("PP-OLD", ["prop_reference", "prop_reference"])
    current = _package("PP-NEW", ["prop_reference", "prop_reference", "start_frame_reference"])
    latest = old
    tasks = JsonProductionTaskRepository(tmp_path / "tasks")
    schedules = JsonProductionScheduleRepository(tmp_path / "schedules")
    service = ProductionSchedulingUiService(
        lambda: tasks, lambda: schedules, current_package=lambda _: latest
    )
    service.register_resource(
        ProductionResource(
            resource_id="GPU-01",
            capabilities=frozenset({ProductionCapability.VIDEO_GENERATION}),
        )
    )
    original = _task("PT-OLD", old)
    replacement = _task("PT-NEW", current)
    service.register_compiled_tasks((original,))
    service.refresh_readiness(PRODUCTION)
    old_schedule = service.create_schedule_revision(PRODUCTION)
    ready = tasks.get(original.task_id)
    assert ready is not None and ready.state is ProductionTaskState.READY

    # A new ReferencePlan changes the UPD without changing the numeric revision.
    latest = current
    assert "Obsolete UPD authority" in service.task_authority_blocker(ready)
    for operation in (
        service.refresh_readiness,
        service.production_readiness,
        service.create_schedule_revision,
        service.compile_queue,
    ):
        with pytest.raises(ProductionSchedulingUiError, match="Obsolete UPD authority"):
            operation(PRODUCTION)
    with pytest.raises(ProductionSchedulingUiError, match="Obsolete UPD authority"):
        service.review_current(
            PRODUCTION,
            decision=ProductionScheduleReviewDecision.APPROVED,
            reviewed_by="operator",
            notes="review",
        )
    with pytest.raises(ProductionSchedulingUiError, match="Obsolete UPD authority"):
        service.resolve_previous_shot_dependency(PRODUCTION, SHOT)
    assert tasks.get(original.task_id) == ready

    # Compiling the replacement is idempotent and never silently supersedes.
    service.register_compiled_tasks((replacement,))
    service.register_compiled_tasks((replacement,))
    assert tasks.get(original.task_id) == ready
    assert tasks.get(replacement.task_id) == replacement
    with pytest.raises(ProductionSchedulingUiError, match="Obsolete UPD authority"):
        service.supersede_task(
            replacement.task_id, replacement_task_id=original.task_id, reason="wrong direction"
        )
    superseded = service.supersede_task(
        original.task_id, replacement_task_id=replacement.task_id, reason="current UPD"
    )
    assert superseded.state is ProductionTaskState.SUPERSEDED
    assert superseded.authority == ready.authority
    assert superseded.provenance == ready.provenance
    service.refresh_readiness(PRODUCTION)
    assert tasks.get(replacement.task_id).state is ProductionTaskState.READY
    assert service.resolve_previous_shot_dependency(PRODUCTION, SHOT) == (replacement.task_id,)

    new_schedule = service.create_schedule_revision(PRODUCTION)
    assert new_schedule.revision > old_schedule.revision
    assert [a.task_id for a in new_schedule.schedule.assignments] == [replacement.task_id]
    service.review_current(
        PRODUCTION,
        decision=ProductionScheduleReviewDecision.APPROVED,
        reviewed_by="operator",
        notes="current replacement",
    )
    queue = service.compile_queue(PRODUCTION)
    assert [entry.task_id for entry in queue.entries] == [replacement.task_id]


def test_current_authority_missing_or_incomplete_fails_closed(tmp_path: Path) -> None:
    package = _package("PP-OLD", ["prop_reference"])
    task = _task("PT-OLD", package)
    tasks = JsonProductionTaskRepository(tmp_path / "tasks")
    service = ProductionSchedulingUiService(
        lambda: tasks,
        lambda: JsonProductionScheduleRepository(tmp_path / "schedules"),
        current_package=lambda _: None,
    )
    service.register_compiled_tasks((task,))
    with pytest.raises(ProductionSchedulingUiError, match="authority unavailable"):
        service.refresh_readiness(PRODUCTION)
    assert tasks.get(task.task_id) == task

    service._current_package = lambda _: replace_package_id(package)
    assert service.task_authority_blocker(task) == ""


def replace_package_id(package: ProductionPackage) -> ProductionPackage:
    """A package ID change alone must not invalidate equivalent UPD authority."""
    return cast(
        ProductionPackage,
        SimpleNamespace(
            package_id="PP-SAME-UPD",
            shot_id=package.shot_id,
            validation=package.validation,
            universal_description=package.universal_description,
        ),
    )
