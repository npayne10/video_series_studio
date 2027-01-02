"""Application facade used by the Production Scheduling workspace."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from .current_authority import (
    HISTORICAL_TASK_STATES,
    CurrentPackageLookup,
    current_authority_blocker,
)
from .graph import ProductionTaskGraphIntegrationService, ProductionTaskGraphRefreshResult
from .lifecycle import ProductionTaskLifecycleService
from .models import (
    ProductionTask,
    ProductionTaskPriority,
    ProductionTaskState,
    ProductionTaskType,
)
from .production_queue import ProductionQueue, ProductionQueueCompilerService
from .production_readiness import (
    ProductionReadinessAssessment,
    ProductionReadinessIntegrationService,
)
from .repository import ProductionTaskRepository
from .resources import ProductionResource, ProductionResourceCatalog
from .runtime import ProductionQueueRuntimeService, ProductionWorker, ProductionWorkerRegistry
from .schedule_records import (
    ProductionSchedulePersistenceService,
    ProductionScheduleRepository,
    ProductionScheduleReviewDecision,
    ProductionScheduleReviewRecord,
    ProductionScheduleReviewService,
    ProductionScheduleReviewView,
    ProductionScheduleSnapshot,
)
from .scheduler import ProductionSchedulingService
from .scheduling_monitoring import (
    ProductionSchedulingMonitor,
    ProductionSchedulingMonitoringSnapshot,
    ProductionSchedulingRecoveryResult,
    ProductionSchedulingRecoveryService,
)


class ProductionSchedulingUiError(RuntimeError):
    """Raised when the scheduling workspace cannot perform an application command."""


TaskRepositoryFactory = Callable[[], ProductionTaskRepository]
ScheduleRepositoryFactory = Callable[[], ProductionScheduleRepository]


class ProductionSchedulingUiService:
    """Thin application facade for operator-facing scheduling commands and queries.

    Repository factories are supplied by composition so this application layer remains
    independent of concrete persistence. Resources, workers, queues and leases stay
    session scoped until later Phase 19.6 runtime persistence/discovery work.
    """

    def __init__(
        self,
        task_repository_factory: TaskRepositoryFactory,
        schedule_repository_factory: ScheduleRepositoryFactory,
        *,
        current_package: CurrentPackageLookup | None = None,
    ) -> None:
        self._task_repository_factory = task_repository_factory
        self._schedule_repository_factory = schedule_repository_factory
        self._current_package = current_package
        self._resources: dict[str, ProductionResource] = {}
        self._workers: dict[str, ProductionWorker] = {}
        self._worker_registry = ProductionWorkerRegistry()
        self._queues: dict[str, ProductionQueue] = {}
        self._runtime_by_production: dict[str, ProductionQueueRuntimeService] = {}
        self._monitor = ProductionSchedulingMonitor()

    def register_compiled_tasks(
        self, tasks: tuple[ProductionTask, ...]
    ) -> tuple[ProductionTask, ...]:
        """Persist compiler output without changing task lifecycle state."""
        repository = self._task_repository()
        lifecycle = ProductionTaskLifecycleService(repository)
        for task in tasks:
            existing = repository.get(task.task_id)
            if existing is None:
                lifecycle.register(task)
                continue
            if not _same_compiled_contract(existing, task):
                raise ProductionSchedulingUiError(
                    f"ProductionTask already exists with different governed content: {task.task_id}"
                )
        return tasks

    def tasks(self, production_id: str) -> tuple[ProductionTask, ...]:
        return self._task_repository().list_for_production(
            self._require_production_id(production_id)
        )

    def task_authority_blocker(self, task: ProductionTask) -> str:
        """Operational freshness; history remains unchanged."""
        if self._current_package is None:
            return ""
        return current_authority_blocker(task, self._current_package)

    def _require_current_task(self, task: ProductionTask) -> None:
        if blocker := self.task_authority_blocker(task):
            raise ProductionSchedulingUiError(blocker)

    def _require_current_active_tasks(self, production_id: str) -> None:
        for task in self.tasks(production_id):
            if task.state not in HISTORICAL_TASK_STATES:
                self._require_current_task(task)

    def resolve_previous_shot_dependency(
        self,
        production_id: str,
        previous_shot_id: str,
    ) -> tuple[str, ...]:
        """Resolve one active predecessor VIDEO_GENERATION task for Shot continuity.

        Cross-Shot continuity is execution authority, not scheduler preference. A
        successor Shot must therefore depend on the current predecessor task instead
        of competing with it for the same resource as an unrelated READY task.
        """
        normalized = self._require_production_id(production_id)
        previous = previous_shot_id.strip().upper()
        if not previous:
            return ()

        candidates = tuple(
            task
            for task in self._task_repository().list_for_production(normalized)
            if task.shot_id == previous
            and task.task_type is ProductionTaskType.VIDEO_GENERATION
            and task.state
            not in {
                ProductionTaskState.CANCELLED,
                ProductionTaskState.SUPERSEDED,
            }
        )
        if not candidates:
            raise ProductionSchedulingUiError(
                "Previous Shot continuity requires an active VIDEO_GENERATION "
                f"ProductionTask for {previous}. Compile and persist that predecessor first."
            )
        if len(candidates) > 1:
            identities = ", ".join(sorted(task.task_id for task in candidates))
            raise ProductionSchedulingUiError(
                "Previous Shot continuity is ambiguous because multiple active "
                f"VIDEO_GENERATION ProductionTasks exist for {previous}: {identities}. "
                "Supersede obsolete predecessor tasks before compiling the successor."
            )
        self._require_current_task(candidates[0])
        return (candidates[0].task_id,)

    def update_task_priority(
        self,
        task_id: str,
        priority: ProductionTaskPriority,
    ) -> ProductionTask:
        """Persist operator-controlled scheduling priority before task execution.

        Priority is operational scheduling metadata, not compiled UPD authority.
        Existing schedule revisions remain immutable history; operators must create
        and approve a new revision before compiling a replacement execution queue.
        """
        normalized_task_id = task_id.strip()
        if not normalized_task_id:
            raise ProductionSchedulingUiError("task_id cannot be blank")

        repository = self._task_repository()
        task = repository.get(normalized_task_id)
        if task is None:
            raise ProductionSchedulingUiError(f"ProductionTask not found: {normalized_task_id}")
        if task.state not in {
            ProductionTaskState.PLANNED,
            ProductionTaskState.READY,
            ProductionTaskState.BLOCKED,
            ProductionTaskState.FAILED,
        }:
            raise ProductionSchedulingUiError(
                "Scheduling priority cannot be changed for ProductionTask "
                f"{task.task_id} in {task.state.value} state"
            )

        self._require_current_task(task)
        normalized_priority = ProductionTaskPriority(priority)
        if task.priority is normalized_priority:
            return task

        updated = repository.save(replace(task, priority=normalized_priority))

        # A queue compiled before a priority change represents superseded scheduling
        # intent. Keep immutable schedule history, but require an explicit new
        # schedule/review/queue cycle before execution can continue.
        self._queues.pop(updated.production_id, None)
        self._runtime_by_production.pop(updated.production_id, None)
        return updated

    def supersede_task(
        self,
        task_id: str,
        *,
        replacement_task_id: str,
        reason: str,
    ) -> ProductionTask:
        """Supersede obsolete task authority only when a valid replacement is persisted."""
        normalized_task_id = task_id.strip()
        normalized_replacement_id = replacement_task_id.strip()
        if not normalized_task_id or not normalized_replacement_id:
            raise ProductionSchedulingUiError(
                "Task and replacement task identities are required for supersession"
            )
        if normalized_task_id == normalized_replacement_id:
            raise ProductionSchedulingUiError("A ProductionTask cannot supersede itself")

        repository = self._task_repository()
        lifecycle = ProductionTaskLifecycleService(repository)
        obsolete = repository.get(normalized_task_id)
        replacement = repository.get(normalized_replacement_id)
        if obsolete is None:
            raise ProductionSchedulingUiError(f"ProductionTask not found: {normalized_task_id}")
        if replacement is None:
            raise ProductionSchedulingUiError(
                f"Replacement ProductionTask not found: {normalized_replacement_id}"
            )
        if (
            obsolete.production_id != replacement.production_id
            or obsolete.shot_id != replacement.shot_id
            or obsolete.task_type is not replacement.task_type
            or obsolete.authority.authority_id != replacement.authority.authority_id
        ):
            raise ProductionSchedulingUiError(
                "Supersession requires replacement authority for the same production, Shot, "
                "task type and governed UPD identity"
            )
        if (
            obsolete.authority.fingerprint == replacement.authority.fingerprint
            and obsolete.dependencies == replacement.dependencies
        ):
            raise ProductionSchedulingUiError(
                "Supersession requires different UPD authority or a different governed "
                "ProductionTask dependency contract"
            )
        if replacement.state in {
            ProductionTaskState.CANCELLED,
            ProductionTaskState.COMPLETED,
            ProductionTaskState.SUPERSEDED,
        }:
            raise ProductionSchedulingUiError(
                f"Replacement ProductionTask is not active authority: {replacement.state.value}"
            )
        self._require_current_task(replacement)
        if not reason.strip():
            raise ProductionSchedulingUiError("Supersession requires a governed reason")

        try:
            updated, _transition = lifecycle.transition(
                obsolete.task_id,
                ProductionTaskState.SUPERSEDED,
                reason=reason.strip(),
            )
        except ValueError as exc:
            raise ProductionSchedulingUiError(str(exc)) from exc
        return updated

    def register_resource(self, resource: ProductionResource) -> ProductionResource:
        self._resources[resource.resource_id] = resource
        return resource

    def resources(self) -> tuple[ProductionResource, ...]:
        return tuple(self._resources[key] for key in sorted(self._resources))

    def register_worker(self, worker: ProductionWorker) -> ProductionWorker:
        """Register or update one session worker under a stable worker identity."""
        self._workers[worker.worker_id] = worker
        refreshed_registry = ProductionWorkerRegistry()
        for worker_id in sorted(self._workers):
            refreshed_registry.register(self._workers[worker_id])
        self._worker_registry = refreshed_registry
        for runtime in self._runtime_by_production.values():
            runtime.workers = refreshed_registry
        return worker

    def workers(self) -> tuple[ProductionWorker, ...]:
        return tuple(self._workers[key] for key in sorted(self._workers))

    def refresh_readiness(self, production_id: str) -> ProductionTaskGraphRefreshResult:
        normalized = self._require_production_id(production_id)
        self._require_current_active_tasks(normalized)
        repository = self._task_repository()
        return ProductionTaskGraphIntegrationService(
            repository,
            ProductionTaskLifecycleService(repository),
        ).refresh(normalized)

    def production_readiness(self, production_id: str) -> ProductionReadinessAssessment:
        """Return the integrated read-only readiness assessment for one production."""
        normalized = self._require_production_id(production_id)
        self._require_current_active_tasks(normalized)
        return ProductionReadinessIntegrationService(
            self._task_repository(),
            self._schedule_repository(),
        ).assess(
            normalized,
            queue=self._queues.get(normalized),
            resources=self.resources(),
            workers=self.workers(),
        )

    def create_schedule_revision(self, production_id: str) -> ProductionScheduleSnapshot:
        normalized = self._require_production_id(production_id)
        self._require_current_active_tasks(normalized)
        scheduling = ProductionSchedulingService(
            self._task_repository(),
            ProductionResourceCatalog(self.resources()),
        )
        return ProductionSchedulePersistenceService(
            scheduling,
            self._schedule_repository(),
        ).create_revision(normalized)

    def latest_schedule(self, production_id: str) -> ProductionScheduleSnapshot | None:
        return self._schedule_repository().latest_for_production(
            self._require_production_id(production_id)
        )

    def review_view(self, production_id: str) -> ProductionScheduleReviewView | None:
        snapshot = self.latest_schedule(production_id)
        if snapshot is None:
            return None
        return ProductionScheduleReviewService(self._schedule_repository()).view(
            snapshot.schedule_id,
            snapshot.revision,
        )

    def review_current(
        self,
        production_id: str,
        *,
        decision: ProductionScheduleReviewDecision,
        reviewed_by: str,
        notes: str,
    ) -> ProductionScheduleReviewRecord:
        if decision is ProductionScheduleReviewDecision.APPROVED:
            self._require_current_active_tasks(production_id)
        snapshot = self.latest_schedule(production_id)
        if snapshot is None:
            raise ProductionSchedulingUiError("No ProductionSchedule exists for review")
        return ProductionScheduleReviewService(self._schedule_repository()).review(
            snapshot.schedule_id,
            snapshot.revision,
            decision=decision,
            reviewed_by=reviewed_by,
            notes=notes,
        )

    def compile_queue(self, production_id: str) -> ProductionQueue:
        normalized = self._require_production_id(production_id)
        self._require_current_active_tasks(normalized)
        queue = ProductionQueueCompilerService(
            self._schedule_repository(),
            self._task_repository(),
        ).compile(normalized)
        self._queues[normalized] = queue
        self._runtime_by_production[normalized] = ProductionQueueRuntimeService(
            self._task_repository(),
            self._worker_registry,
        )
        return queue

    def queue(self, production_id: str) -> ProductionQueue | None:
        return self._queues.get(self._require_production_id(production_id))

    def monitoring(self, production_id: str) -> ProductionSchedulingMonitoringSnapshot | None:
        normalized = self._require_production_id(production_id)
        queue = self._queues.get(normalized)
        if queue is None:
            return None
        return self._monitor.snapshot(queue, workers=self.workers())

    def recover(self, production_id: str) -> ProductionSchedulingRecoveryResult:
        normalized = self._require_production_id(production_id)
        queue = self._queues.get(normalized)
        if queue is None:
            raise ProductionSchedulingUiError("No ProductionQueue exists for recovery")
        runtime = self._runtime(normalized)
        result = ProductionSchedulingRecoveryService(runtime).recover_expired(queue)
        self._queues[normalized] = result.queue
        return result

    def _runtime(self, production_id: str) -> ProductionQueueRuntimeService:
        runtime = self._runtime_by_production.get(production_id)
        if runtime is None:
            runtime = ProductionQueueRuntimeService(
                self._task_repository(),
                self._worker_registry,
            )
            self._runtime_by_production[production_id] = runtime
        return runtime

    def _task_repository(self) -> ProductionTaskRepository:
        return self._task_repository_factory()

    def _schedule_repository(self) -> ProductionScheduleRepository:
        return self._schedule_repository_factory()

    @staticmethod
    def _require_production_id(production_id: str) -> str:
        normalized = production_id.strip()
        if not normalized:
            raise ProductionSchedulingUiError("production_id cannot be blank")
        return normalized


def _same_compiled_contract(existing: ProductionTask, candidate: ProductionTask) -> bool:
    """Compare immutable compiled authority while ignoring lifecycle state/timestamps."""
    return (
        existing.task_id == candidate.task_id
        and existing.production_id == candidate.production_id
        and existing.episode_id == candidate.episode_id
        and existing.scene_id == candidate.scene_id
        and existing.shot_id == candidate.shot_id
        and existing.task_type is candidate.task_type
        and existing.authority == candidate.authority
        and existing.capabilities == candidate.capabilities
        and existing.expected_outputs == candidate.expected_outputs
        and existing.dependencies == candidate.dependencies
        and existing.required_inputs == candidate.required_inputs
        and existing.attempt_policy == candidate.attempt_policy
        and existing.provenance == candidate.provenance
        and existing.metadata == candidate.metadata
    )
