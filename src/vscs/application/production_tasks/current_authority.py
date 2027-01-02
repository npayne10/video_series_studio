"""Read-only task freshness against the current governed UPD, not task history."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import TYPE_CHECKING

from .models import ProductionAuthorityType, ProductionTask, ProductionTaskState, ProductionTaskType

if TYPE_CHECKING:
    from vscs.application.production_package import ProductionPackage

CurrentPackageLookup = Callable[[str], "ProductionPackage | None"]

HISTORICAL_TASK_STATES = frozenset(
    {ProductionTaskState.CANCELLED, ProductionTaskState.COMPLETED, ProductionTaskState.SUPERSEDED}
)


def upd_authority_fingerprint(value: object) -> str:
    """Stable fingerprint shared by task and execution package compilers."""
    canonical = json.dumps(value, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def current_authority_blocker(task: ProductionTask, lookup: CurrentPackageLookup) -> str:
    """Return an actionable blocker without mutating lifecycle or approved authority.

    Package IDs can change without changing UPD authority; compare the governed
    fingerprint, not the ID or the (possibly still READY) persisted task state.
    """
    if (
        task.task_type is not ProductionTaskType.VIDEO_GENERATION
        or task.authority.authority_type
        is not ProductionAuthorityType.UNIVERSAL_PRODUCTION_DESCRIPTION
    ):
        return ""
    try:
        package = lookup(task.shot_id) if task.shot_id else None
        if (
            package is None
            or package.shot_id != task.shot_id
            or package.validation.get("universal_description_complete") is not True
            or package.validation.get("cross_authority_consistent") is not True
            or not package.universal_description
        ):
            return (
                f"Current READY UPD authority unavailable for {task.task_id} ({task.shot_id}). "
                "Refresh and approve the current UPD before compiling Production Tasks."
            )
        fingerprint = upd_authority_fingerprint(package.universal_description)
    except (OSError, ValueError, RuntimeError, AttributeError, TypeError):
        return (
            f"Unable to verify current UPD authority for {task.task_id} ({task.shot_id}). "
            "Verify the current governed Production Package and retry."
        )
    if fingerprint != task.authority.fingerprint:
        return (
            f"Obsolete UPD authority: {task.task_id} ({task.shot_id}). "
            "Compile Production Tasks from the current READY UPD, select the obsolete task "
            "and Supersede Obsolete Task, then Refresh Task Readiness."
        )
    return ""
