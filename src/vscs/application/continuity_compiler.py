"""Provider-neutral Continuity compilation for Phase 19.4.6."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any

from vscs.application.cinematic_continuity import reconcile
from vscs.application.production_package import (
    ProductionPackage,
    ProductionPackageService,
    ProductionPackageStatus,
)
from vscs.application.projects import ProjectNotOpenError, ProjectService
from vscs.application.timed_asset_presence import (
    AssetPresenceRemoval,
    TimedAssetPresenceError,
    TimedAssetPresencePlan,
)


class ContinuityCompilerError(RuntimeError):
    """Raised when production Continuity authority cannot be processed safely."""


class ContinuityCompilationStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"


@dataclass(frozen=True, slots=True)
class ContinuityCompilationDraft:
    shot_id: str
    source_package_id: str
    dependency_fingerprint: str
    previous_shot_id: str = ""
    continuity: dict[str, Any] | None = None
    production_notes: str = ""
    asset_state_governance_version: str = ""
    status: ContinuityCompilationStatus = ContinuityCompilationStatus.DRAFT

    def continuity_value(self) -> dict[str, Any]:
        return dict(self.continuity or {})


class ContinuityCompilerService:
    """Resolve inherited Shot state and compile canonical Continuity authority."""

    FILE_NAME = "continuity_compilation.json"
    SCHEMA_VERSION = "1.1"
    ASSET_STATE_GOVERNANCE_VERSION = "1.0"
    _PRESERVATION_PHRASES = (
        "same as previous shot",
        "same as the previous shot",
        "same as in previous shot",
        "same as in the previous shot",
        "continues from previous shot",
        "continues from the previous shot",
        "continue from previous shot",
        "continue from the previous shot",
        "continue directly from",
        "continues directly from",
        "unchanged from previous shot",
        "unchanged from the previous shot",
        "preserve previous",
        "preserve the previous",
        "as previous shot",
        "as the previous shot",
    )

    def __init__(self, projects: ProjectService, packages: ProductionPackageService) -> None:
        self.projects = projects
        self.packages = packages

    @property
    def draft_file(self) -> Path:
        if self.projects.project_directory is None:
            raise ProjectNotOpenError("No VSCS project is currently open")
        return self.projects.project_directory / "production" / self.FILE_NAME

    def list_drafts(self) -> tuple[ContinuityCompilationDraft, ...]:
        if not self.draft_file.is_file():
            return ()
        try:
            raw = json.loads(self.draft_file.read_text(encoding="utf-8"))
            drafts = tuple(self._from_dict(item) for item in raw.get("continuity_compilation", []))
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise ContinuityCompilerError(
                f"Unable to load Continuity Compiler drafts: {exc}"
            ) from exc
        return tuple(sorted(drafts, key=lambda item: item.shot_id))

    def draft(self, shot_id: str) -> ContinuityCompilationDraft | None:
        normalized = shot_id.strip().upper()
        return next((item for item in self.list_drafts() if item.shot_id == normalized), None)

    def create_from_current_package(self, shot_id: str) -> ContinuityCompilationDraft:
        normalized = shot_id.strip().upper()
        if self.draft(normalized) is not None:
            raise ContinuityCompilerError(f"Continuity compilation already exists for {normalized}")
        package = self.packages.current_package(normalized) or self.packages.materialize(normalized)
        previous_id = self._referenced_previous_shot_id(package)
        previous = self._previous_package(normalized, referenced_shot_id=previous_id)
        resolved_previous_id = previous.shot_id if previous else previous_id
        draft = ContinuityCompilationDraft(
            shot_id=normalized,
            source_package_id=package.package_id,
            dependency_fingerprint=self._dependency_fingerprint(
                package,
                previous,
                referenced_previous_shot_id=resolved_previous_id,
            ),
            previous_shot_id=resolved_previous_id,
            continuity=self._resolve_review(package, previous),
            asset_state_governance_version=self.ASSET_STATE_GOVERNANCE_VERSION,
        )
        self._write((*self.list_drafts(), draft))
        return draft

    def _resolve_review(
        self, package: ProductionPackage, previous: ProductionPackage | None, choice: str = "auto"
    ) -> dict[str, Any]:
        declared = self._referenced_previous_shot_id(package)
        base = self._build_continuity(
            package,
            previous,
            referenced_previous_shot_id=previous.shot_id if previous else declared,
        )
        try:
            return reconcile(
                base, package, previous, self.draft_file.parent.parent, choice, declared
            )
        except (ValueError, OSError) as exc:
            raise ContinuityCompilerError(f"Unable to assess opening continuity. {exc}") from exc

    def rebase_to_current_package(
        self, shot_id: str, *, choice: str = "auto", notes: str | None = None
    ) -> ContinuityCompilationDraft:
        current = self._require_draft(shot_id)
        if current.status is ContinuityCompilationStatus.READY:
            raise ContinuityCompilerError(
                "Ready Continuity compilation must return to Draft before refreshing its source"
            )
        package = self.packages.require_current_package(current.shot_id)
        previous_id = self._referenced_previous_shot_id(package)
        previous = self._previous_package(current.shot_id, referenced_shot_id=previous_id)
        resolved_previous_id = previous.shot_id if previous else previous_id
        fingerprint = self._dependency_fingerprint(
            package,
            previous,
            referenced_previous_shot_id=resolved_previous_id,
        )
        review = self._resolve_review(package, previous, choice)
        updated = replace(
            current,
            source_package_id=package.package_id,
            dependency_fingerprint=fingerprint,
            previous_shot_id=resolved_previous_id,
            continuity=review,
            production_notes=current.production_notes if notes is None else notes.strip(),
            asset_state_governance_version=self.ASSET_STATE_GOVERNANCE_VERSION,
        )
        self._replace(updated)
        return updated

    def save_notes(self, shot_id: str, production_notes: str) -> ContinuityCompilationDraft:
        current = self._require_draft(shot_id)
        if current.status is ContinuityCompilationStatus.READY:
            raise ContinuityCompilerError(
                "Ready Continuity compilation must return to Draft before editing"
            )
        if not self.is_current(current):
            raise ContinuityCompilerError(
                "Continuity compilation is stale against current inherited production state"
            )
        updated = replace(current, production_notes=production_notes.strip())
        self._replace(updated)
        return updated

    def mark_ready(self, shot_id: str) -> ContinuityCompilationDraft:
        current = self._require_draft(shot_id)
        if not self.is_current(current):
            raise ContinuityCompilerError(
                "Continuity compilation is stale against current inherited production state"
            )
        self._validate(current.continuity_value())
        ready = replace(current, status=ContinuityCompilationStatus.READY)
        self._replace(ready)
        self.compile(ready.shot_id)
        return ready

    def return_to_draft(self, shot_id: str) -> ContinuityCompilationDraft:
        draft = replace(self._require_draft(shot_id), status=ContinuityCompilationStatus.DRAFT)
        self._replace(draft)
        return draft

    def is_current(self, draft: ContinuityCompilationDraft) -> bool:
        package = self.packages.current_package(draft.shot_id)
        if package is None:
            return False
        referenced_previous_id = self._referenced_previous_shot_id(package)
        previous = self._previous_package(
            draft.shot_id,
            referenced_shot_id=referenced_previous_id,
        )
        resolved_previous_id = previous.shot_id if previous else referenced_previous_id
        if draft.asset_state_governance_version != self.ASSET_STATE_GOVERNANCE_VERSION:
            if draft.status is not ContinuityCompilationStatus.READY:
                return False
            return draft.dependency_fingerprint == self._legacy_dependency_fingerprint(
                package,
                previous,
                referenced_previous_shot_id=resolved_previous_id,
            )
        shown = draft.continuity_value()
        if "boundary_choice" in shown or (
            draft.status is ContinuityCompilationStatus.DRAFT and resolved_previous_id
        ):
            relevant = self._resolve_review(
                package, previous, str(shown.get("boundary_choice", "auto"))
            )
            if ("boundary_choice" in relevant or "boundary_choice" in shown) and shown != relevant:
                return False
        return draft.dependency_fingerprint == self._dependency_fingerprint(
            package,
            previous,
            referenced_previous_shot_id=resolved_previous_id,
        )

    def compile(self, shot_id: str) -> ProductionPackage:
        draft = self._require_draft(shot_id)
        if draft.status is not ContinuityCompilationStatus.READY:
            raise ContinuityCompilerError("Only Ready Continuity compilation may be compiled")
        if not self.is_current(draft):
            raise ContinuityCompilerError("Continuity compilation is stale and cannot be compiled")
        continuity = draft.continuity_value()
        self._validate(continuity)
        return self._derive(
            draft.shot_id,
            self._compile_continuity(continuity),
            production_notes=draft.production_notes,
        )

    def _derive(
        self, shot_id: str, compiled: dict[str, Any], *, production_notes: str = ""
    ) -> ProductionPackage:
        current = self.packages.require_current_package(shot_id)
        if current.continuity == compiled and current.validation.get("continuity_complete") is True:
            return current
        data = asdict(current)
        data.pop("package_id", None)
        data.pop("package_fingerprint", None)
        data["continuity"] = dict(compiled)
        validation = dict(current.validation)
        validation["continuity_complete"] = True
        if production_notes.strip():
            validation["continuity_review_notes"] = production_notes.strip()
        else:
            validation.pop("continuity_review_notes", None)
        data["validation"] = validation
        data["status"] = ProductionPackageStatus.COMPILING.value
        append_derived: Any = self.packages._append_derived
        derived: ProductionPackage = append_derived(current, data)
        return derived

    @classmethod
    def _build_continuity(
        cls,
        package: ProductionPackage,
        previous: ProductionPackage | None,
        *,
        referenced_previous_shot_id: str = "",
    ) -> dict[str, Any]:
        opening = (
            cls._action_value(package, "opening_state")
            or str(package.shot.get("continuity_in", "")).strip()
        )
        closing = (
            cls._action_value(package, "closing_state")
            or str(package.shot.get("continuity_out", "")).strip()
        )
        previous_closing = cls._previous_closing(previous)
        preservation_directive = cls._is_preservation_directive(opening)
        if preservation_directive and previous_closing:
            effective_opening = previous_closing
            opening_resolution = "preserve-previous-directive"
        elif opening:
            effective_opening = opening
            opening_resolution = "explicit-opening-state"
        elif previous_closing:
            effective_opening = previous_closing
            opening_resolution = "inherited-previous-closing-state"
        else:
            effective_opening = ""
            opening_resolution = "series-entry"

        conflicts: list[str] = []
        if referenced_previous_shot_id and previous is None:
            conflicts.append(
                f"Explicit previous Shot {referenced_previous_shot_id} has no current Production "
                "Package; inherited closing state cannot yet be verified."
            )
        if (
            opening
            and previous_closing
            and not preservation_directive
            and opening != previous_closing
        ):
            conflicts.append(
                "Current opening state differs from the previous Shot closing state; user review required."
            )
        previous_shot_id = previous.shot_id if previous else referenced_previous_shot_id
        inherited_opening = bool(previous_shot_id and preservation_directive)
        shot_boundary_mode = "continuous" if inherited_opening else "new_composition"
        source_shot_id = previous_shot_id if inherited_opening else ""

        previous_asset_ids = list(cls._asset_ids(previous)) if previous else []
        current_asset_ids = list(cls._asset_ids(package))
        previous_final_active_asset_ids = (
            list(cls._final_active_asset_ids(previous)) if previous else []
        )
        previous_boundary_exit_asset_ids = (
            list(cls._boundary_exit_asset_ids(previous)) if previous else []
        )
        current_opening_active_asset_ids = list(cls._opening_active_asset_ids(package))
        carry_forward_required_asset_ids = (
            [
                asset_id
                for asset_id in previous_final_active_asset_ids
                if asset_id not in previous_boundary_exit_asset_ids
            ]
            if inherited_opening
            else []
        )
        missing_carried_asset_ids = [
            asset_id
            for asset_id in carry_forward_required_asset_ids
            if asset_id not in current_opening_active_asset_ids
        ]
        blocking_conflicts: list[str] = []
        if missing_carried_asset_ids:
            message = (
                "Continuous Shot boundary drops previously active asset(s) without explicit "
                "EXIT/HIDE/DISAPPEAR authority at the previous Shot boundary: "
                + ", ".join(missing_carried_asset_ids)
                + ". Carry them into current governed Asset + Timed Asset Presence authority, "
                "or explicitly govern their removal at the previous boundary."
            )
            conflicts.append(message)
            blocking_conflicts.append(message)

        return {
            "current_shot_id": package.shot_id,
            "previous_shot_id": previous_shot_id,
            "shot_boundary_mode": shot_boundary_mode,
            "source_shot_id": source_shot_id,
            "previous_closing_state": previous_closing,
            "current_opening_state": opening,
            "effective_opening_state": effective_opening,
            "opening_resolution": opening_resolution,
            "current_closing_state": closing,
            "previous_asset_ids": previous_asset_ids,
            "current_asset_ids": current_asset_ids,
            "previous_final_active_asset_ids": previous_final_active_asset_ids,
            "previous_boundary_exit_asset_ids": previous_boundary_exit_asset_ids,
            "current_opening_active_asset_ids": current_opening_active_asset_ids,
            "carry_forward_required_asset_ids": carry_forward_required_asset_ids,
            "missing_carried_asset_ids": missing_carried_asset_ids,
            "previous_screen_direction": cls._section_value(previous.camera, "screen_direction")
            if previous
            else "",
            "current_screen_direction": cls._section_value(package.camera, "screen_direction"),
            "previous_lighting_continuity": cls._section_value(
                previous.lighting, "continuity_notes"
            )
            if previous
            else "",
            "current_lighting_continuity": cls._section_value(package.lighting, "continuity_notes"),
            "environment": cls._detached(package.environment),
            "continuity_conflicts": conflicts,
            "blocking_continuity_conflicts": blocking_conflicts,
            "inheritance_mode": (
                "previous-shot-closing-state"
                if previous
                else (
                    "explicit-previous-shot-unavailable"
                    if referenced_previous_shot_id
                    else "series-entry"
                )
            ),
        }

    @classmethod
    def _compile_continuity(cls, continuity: dict[str, Any]) -> dict[str, Any]:
        governed = cls._detached(continuity)
        return {
            "governed": governed,
            "production": {
                "previous_shot_id": governed.get("previous_shot_id", ""),
                "shot_boundary_mode": governed.get(
                    "shot_boundary_mode",
                    "new_composition",
                ),
                "source_shot_id": governed.get("source_shot_id", ""),
                "opening_state": governed.get("effective_opening_state", ""),
                "opening_resolution": governed.get("opening_resolution", ""),
                "closing_state": governed.get("current_closing_state", ""),
                "asset_ids": governed.get("current_asset_ids", []),
                "previous_asset_ids": governed.get("previous_asset_ids", []),
                "previous_final_active_asset_ids": governed.get(
                    "previous_final_active_asset_ids", []
                ),
                "previous_boundary_exit_asset_ids": governed.get(
                    "previous_boundary_exit_asset_ids", []
                ),
                "current_opening_active_asset_ids": governed.get(
                    "current_opening_active_asset_ids", []
                ),
                "carry_forward_required_asset_ids": governed.get(
                    "carry_forward_required_asset_ids", []
                ),
                "missing_carried_asset_ids": governed.get("missing_carried_asset_ids", []),
                **(
                    {"boundary_evidence": governed["boundary_evidence"]}
                    if "boundary_evidence" in governed
                    else {}
                ),
                "screen_direction": governed.get(
                    "resolved_screen_direction", governed.get("current_screen_direction", "")
                ),
                "previous_screen_direction": governed.get("previous_screen_direction", ""),
                "lighting_continuity": governed.get("current_lighting_continuity", ""),
                "previous_lighting_continuity": governed.get("previous_lighting_continuity", ""),
                "environment": governed.get("environment", {}),
                "conflicts": governed.get("continuity_conflicts", []),
                "blocking_conflicts": governed.get("blocking_continuity_conflicts", []),
                "inheritance_mode": governed.get("inheritance_mode", ""),
                "provider_neutral": True,
            },
        }

    @staticmethod
    def _validate(value: dict[str, Any]) -> None:
        if not str(value.get("current_shot_id", "")).strip():
            raise ContinuityCompilerError(
                "Continuity authority is missing the current Shot identity"
            )
        if "effective_opening_state" not in value or "current_closing_state" not in value:
            raise ContinuityCompilerError("Continuity authority is incomplete")
        blocking = value.get("blocking_continuity_conflicts", [])
        if isinstance(blocking, list) and blocking:
            raise ContinuityCompilerError(
                "Continuity authority has unresolved blocking asset-state conflict(s): "
                + " | ".join(str(item) for item in blocking)
            )

    def reveal_predecessor(
        self, package: ProductionPackage
    ) -> tuple[ProductionPackage | None, set[str]]:
        """Use the same current predecessor and boundary removals as continuity compilation."""
        source = str(
            package.continuity.get("source_shot_id")
            or package.continuity.get("previous_shot_id")
            or self._referenced_previous_shot_id(package)
        )
        previous = self._previous_package(package.shot_id, referenced_shot_id=source)
        if source and (
            previous is None
            or previous.shot_id.upper() != source.upper()
            or previous.shot_id == package.shot_id
        ):
            raise ContinuityCompilerError("The declared previous Shot is unavailable or invalid.")
        if previous is None or (
            not source and previous.shot_id.split("-SCN-")[0] != package.shot_id.split("-SCN-")[0]
        ):
            return None, set()
        return previous, set(self._final_active_asset_ids(previous)).difference(
            self._boundary_exit_asset_ids(previous)
        )

    def _previous_package(
        self,
        shot_id: str,
        *,
        referenced_shot_id: str = "",
    ) -> ProductionPackage | None:
        if referenced_shot_id:
            referenced = self.packages.current_package(referenced_shot_id)
            if referenced is not None:
                return referenced
        planning = self.packages.planning
        normalized = shot_id.strip().upper()
        # Preserve the historical is_current(package) governance contract while
        # excluding future shots and stopping at the nearest current predecessor.
        candidates: dict[str, list[Any]] = {}
        for item in planning.list_packages():
            if item.shot_id <= normalized:
                candidates.setdefault(item.shot_id, []).append(item)
        selected = candidates.get(normalized, ())
        if not any(planning.is_current(item) for item in selected):
            return None
        for candidate_id in sorted(
            (shot for shot in candidates if shot < normalized), reverse=True
        ):
            if any(planning.is_current(item) for item in candidates[candidate_id]):
                return self.packages.current_package(candidate_id)
        return None

    @classmethod
    def _referenced_previous_shot_id(cls, package: ProductionPackage) -> str:
        opening = (
            cls._action_value(package, "opening_state")
            or str(package.shot.get("continuity_in", "")).strip()
        )
        match = re.search(r"\b(?:[A-Z0-9]+-)*SHT-\d+\b", opening, flags=re.IGNORECASE)
        return match.group(0).upper() if match else ""

    @classmethod
    def _dependency_fingerprint(
        cls,
        package: ProductionPackage,
        previous: ProductionPackage | None,
        *,
        referenced_previous_shot_id: str = "",
    ) -> str:
        payload = {
            "compiler_schema_version": cls.SCHEMA_VERSION,
            "asset_state_governance_version": cls.ASSET_STATE_GOVERNANCE_VERSION,
            "current": cls._dependency_payload(package, include_timed_presence=True),
            "previous": (
                cls._dependency_payload(previous, include_timed_presence=True) if previous else None
            ),
            "referenced_previous_shot_id": referenced_previous_shot_id,
        }
        canonical = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @classmethod
    def _legacy_dependency_fingerprint(
        cls,
        package: ProductionPackage,
        previous: ProductionPackage | None,
        *,
        referenced_previous_shot_id: str = "",
    ) -> str:
        payload = {
            "compiler_schema_version": cls.SCHEMA_VERSION,
            "current": cls._dependency_payload(package, include_timed_presence=False),
            "previous": (
                cls._dependency_payload(previous, include_timed_presence=False)
                if previous
                else None
            ),
            "referenced_previous_shot_id": referenced_previous_shot_id,
        }
        canonical = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @classmethod
    def _dependency_payload(
        cls,
        package: ProductionPackage,
        *,
        include_timed_presence: bool,
    ) -> dict[str, Any]:
        payload = {
            "shot_id": package.shot_id,
            "shot": cls._detached(package.shot),
            "assets": cls._detached_list(package.assets),
            "camera": cls._detached(package.camera),
            "lighting": cls._detached(package.lighting),
            "environment": cls._detached(package.environment),
            "action_performance": cls._detached(package.action_performance),
        }
        if include_timed_presence:
            payload["timed_asset_presence"] = cls._detached(package.timed_asset_presence)
        return payload

    @classmethod
    def _timed_presence_plan(
        cls,
        package: ProductionPackage | None,
    ) -> TimedAssetPresencePlan | None:
        if package is None or not package.timed_asset_presence:
            return None
        try:
            return TimedAssetPresencePlan.from_dict(package.timed_asset_presence)
        except TimedAssetPresenceError as exc:
            raise ContinuityCompilerError(
                f"Timed Asset Presence authority for {package.shot_id} is invalid: {exc}"
            ) from exc

    @classmethod
    def _final_active_asset_ids(cls, package: ProductionPackage) -> tuple[str, ...]:
        plan = cls._timed_presence_plan(package)
        if plan is None:
            return cls._asset_ids(package)
        final_frame = plan.frame_count - 1
        return tuple(dict.fromkeys(item.asset_id for item in plan.active_at(final_frame)))

    @classmethod
    def _boundary_exit_asset_ids(cls, package: ProductionPackage) -> tuple[str, ...]:
        plan = cls._timed_presence_plan(package)
        if plan is None:
            return ()
        final_frame = plan.frame_count - 1
        return tuple(
            dict.fromkeys(
                item.asset_id
                for item in plan.presences
                if item.through_frame == final_frame
                and item.removal is not AssetPresenceRemoval.THROUGH_SHOT
            )
        )

    @classmethod
    def _opening_active_asset_ids(cls, package: ProductionPackage) -> tuple[str, ...]:
        plan = cls._timed_presence_plan(package)
        if plan is None:
            return cls._asset_ids(package)
        return tuple(dict.fromkeys(item.asset_id for item in plan.active_at(0)))

    @classmethod
    def _previous_closing(cls, package: ProductionPackage | None) -> str:
        if package is None:
            return ""
        production = package.continuity.get("production")
        if isinstance(production, dict):
            value = str(production.get("closing_state", "")).strip()
            if value:
                return value
        return (
            cls._action_value(package, "closing_state")
            or str(package.shot.get("continuity_out", "")).strip()
        )

    @classmethod
    def _is_preservation_directive(cls, value: str) -> bool:
        normalized = re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()
        if not normalized:
            return False
        if normalized in {"unchanged", "same", "preserve previous"}:
            return True
        return any(phrase in normalized for phrase in cls._PRESERVATION_PHRASES)

    @staticmethod
    def _section_value(section: dict[str, Any], key: str) -> str:
        for name in ("production", "governed"):
            nested = section.get(name)
            if isinstance(nested, dict) and nested.get(key) not in (None, ""):
                return str(nested.get(key, "")).strip()
        return str(section.get(key, "")).strip()

    @staticmethod
    def _action_value(package: ProductionPackage, key: str) -> str:
        return str(package.action_performance.get(key, "")).strip()

    @staticmethod
    def _asset_ids(package: ProductionPackage) -> tuple[str, ...]:
        values: list[str] = []
        for item in package.assets:
            asset_id = ""
            for name in ("production", "resolution", "binding"):
                nested = item.get(name)
                if isinstance(nested, dict):
                    asset_id = str(nested.get("asset_id", "")).strip()
                    if asset_id:
                        break
            if asset_id and asset_id not in values:
                values.append(asset_id)
        return tuple(values)

    @staticmethod
    def _detached(value: dict[str, Any]) -> dict[str, Any]:
        decoded = json.loads(json.dumps(value, sort_keys=True, default=str))
        if not isinstance(decoded, dict):
            raise ContinuityCompilerError("Continuity Compiler value is not a JSON object")
        return dict(decoded)

    @staticmethod
    def _detached_list(value: tuple[dict[str, Any], ...]) -> list[dict[str, Any]]:
        decoded = json.loads(json.dumps(list(value), sort_keys=True, default=str))
        if not isinstance(decoded, list) or not all(isinstance(item, dict) for item in decoded):
            raise ContinuityCompilerError("Continuity Compiler asset value is not an object list")
        return [dict(item) for item in decoded]

    def _require_draft(self, shot_id: str) -> ContinuityCompilationDraft:
        draft = self.draft(shot_id)
        if draft is None:
            raise ContinuityCompilerError(
                f"No Continuity compilation exists for {shot_id.strip().upper()}"
            )
        return draft

    def _replace(self, updated: ContinuityCompilationDraft) -> None:
        self._write(
            tuple(
                updated if item.shot_id == updated.shot_id else item for item in self.list_drafts()
            )
        )

    def _write(self, drafts: tuple[ContinuityCompilationDraft, ...]) -> None:
        self.draft_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "continuity_compilation": [self._to_dict(item) for item in drafts],
        }
        temporary = self.draft_file.with_suffix(self.draft_file.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.draft_file)

    @staticmethod
    def _to_dict(draft: ContinuityCompilationDraft) -> dict[str, Any]:
        data = asdict(draft)
        data["status"] = draft.status.value
        return data

    @staticmethod
    def _from_dict(data: dict[str, Any]) -> ContinuityCompilationDraft:
        continuity = data.get("continuity", {})
        if not isinstance(continuity, dict):
            raise ContinuityCompilerError("Continuity Compiler draft payload is invalid")
        return ContinuityCompilationDraft(
            shot_id=str(data["shot_id"]),
            source_package_id=str(data["source_package_id"]),
            dependency_fingerprint=str(data["dependency_fingerprint"]),
            previous_shot_id=str(data.get("previous_shot_id", "")),
            continuity=dict(continuity),
            production_notes=str(data.get("production_notes", "")),
            asset_state_governance_version=str(data.get("asset_state_governance_version", "")),
            status=ContinuityCompilationStatus(str(data.get("status", "draft"))),
        )
