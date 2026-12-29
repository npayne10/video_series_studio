"""Governed environment planning for Phase 19.3.7."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any

from vscs.application.projects import ProjectNotOpenError, ProjectService
from vscs.domain.assets import AssetCategory
from vscs.domain.caps import ProductionProjection

from .asset_resolver import GovernedAssetResolutionService
from .camera_planning import CameraPlan, GovernedCameraPlanningService, camera_contract
from .lighting_planning import GovernedLightingPlanningService, LightingPlan
from .scene_planning import ScenePlan, ScenePlanningService
from .shot_planning import GovernedShotPlanningService, ShotPlan


class GovernedEnvironmentPlanningError(RuntimeError):
    """Raised when a governed Environment Plan cannot be processed safely."""


class EnvironmentPlanStatus(StrEnum):
    """Governance state for one Environment Plan."""

    DRAFT = "draft"
    READY = "ready"


class EnvironmentContext(StrEnum):
    """Physical context in which the governed Shot occurs."""

    INTERIOR = "interior"
    EXTERIOR_SURFACE = "exterior_surface"
    ATMOSPHERIC = "atmospheric"
    ORBITAL_SPACE = "orbital_space"
    DEEP_SPACE = "deep_space"
    SUBTERRANEAN = "subterranean"
    UNDERWATER = "underwater"


class TimeContext(StrEnum):
    """Environment time/light-cycle context, not a Lighting Plan instruction."""

    NOT_APPLICABLE = "not_applicable"
    DAWN = "dawn"
    DAY = "day"
    DUSK = "dusk"
    NIGHT = "night"
    ARTIFICIAL_CYCLE = "artificial_cycle"


class AtmosphereState(StrEnum):
    """Physical atmospheric state required by production."""

    UNKNOWN = "unknown"
    CONTROLLED = "controlled"
    BREATHABLE = "breathable"
    THIN = "thin"
    DENSE = "dense"
    TOXIC = "toxic"
    VACUUM = "vacuum"
    SUBMERGED = "submerged"


class WeatherState(StrEnum):
    """World/weather condition without renderer implementation details."""

    NONE = "none"
    CLEAR = "clear"
    CLOUD = "cloud"
    RAIN = "rain"
    SNOW = "snow"
    STORM = "storm"
    DUST = "dust"
    FOG = "fog"
    OTHER = "other"


SPACE_CONTEXTS = (EnvironmentContext.ORBITAL_SPACE, EnvironmentContext.DEEP_SPACE)
PHYSICAL_LIMITS = {
    "gravity_m_s2": (0.0, 100.0),
    "pressure_kpa": (0.0, 10000.0),
    "temperature_c": (-273.15, 5000.0),
    "visibility_m": (0.0, 1_000_000_000.0),
}


def physical_number(key: str, value: object) -> float | None:
    if value is None:
        return None
    low, high = PHYSICAL_LIMITS[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"{key} must be between {low:g} and {high:g} or unknown")
    return float(value)


def resolve_environment_state(
    context: EnvironmentContext,
    atmosphere: AtmosphereState,
    weather: WeatherState,
    pressure: float | None,
) -> tuple[AtmosphereState, WeatherState]:
    """Infer only implied states. Never discard an explicit conflicting condition."""
    required = (
        AtmosphereState.VACUUM
        if context in SPACE_CONTEXTS
        else AtmosphereState.SUBMERGED
        if context is EnvironmentContext.UNDERWATER
        else None
    )
    if required:
        if atmosphere not in (AtmosphereState.UNKNOWN, required):
            raise ValueError(
                f"{context.value} requires {required.value} atmosphere, found {atmosphere.value}"
            )
        atmosphere = required
    if atmosphere is AtmosphereState.VACUUM and pressure not in (None, 0.0):
        raise ValueError("Vacuum environment cannot have non-zero atmospheric pressure")
    if atmosphere in (AtmosphereState.VACUUM, AtmosphereState.SUBMERGED):
        if weather not in (WeatherState.NONE, WeatherState.CLEAR):
            raise ValueError(
                f"{atmosphere.value} cannot have atmospheric weather ({weather.value})"
            )
        weather = WeatherState.NONE
    return atmosphere, weather


@dataclass(frozen=True, slots=True)
class EnvironmentPlan:
    """One authoritative renderer-neutral environment contract for a governed Shot."""

    environment_plan_id: str
    shot_id: str
    environment_context: EnvironmentContext
    time_context: TimeContext
    atmosphere_state: AtmosphereState
    weather_state: WeatherState
    gravity_m_s2: float | None
    pressure_kpa: float | None
    temperature_c: float | None
    visibility_m: float | None
    surface_state: str
    environmental_motion: str
    hazard_notes: str = ""
    continuity_notes: str = ""
    environment_constraints: tuple[str, ...] = ()
    shot_contract_hash: str = ""
    asset_context_hash: str = ""
    camera_context_hash: str = ""
    lighting_context_hash: str = ""
    status: EnvironmentPlanStatus = EnvironmentPlanStatus.DRAFT


@dataclass(frozen=True, slots=True)
class _CanonicalPhysicalDefaults:
    """Merged physical environment authority inherited from current CAP projections."""

    gravity_m_s2: float | None = None
    pressure_kpa: float | None = None
    temperature_c: float | None = None
    visibility_m: float | None = None
    source_asset_ids: tuple[str, ...] = ()


class GovernedEnvironmentPlanningService:
    """Plan physical environment state beneath current governed production authority."""

    FILE_NAME = "environment_plans.json"
    SCHEMA_VERSION = "1.0"

    def __init__(
        self,
        projects: ProjectService,
        scenes: ScenePlanningService,
        shots: GovernedShotPlanningService,
        assets: GovernedAssetResolutionService,
        camera: GovernedCameraPlanningService,
        lighting: GovernedLightingPlanningService,
    ) -> None:
        self.projects = projects
        self.scenes = scenes
        self.shots = shots
        self.assets = assets
        self.camera = camera
        self.lighting = lighting

    @property
    def planning_file(self) -> Path:
        if self.projects.project_directory is None:
            raise ProjectNotOpenError("No VSCS project is currently open")
        return self.projects.project_directory / "planning" / self.FILE_NAME

    def list_plans(self) -> tuple[EnvironmentPlan, ...]:
        path = self.planning_file
        if not path.is_file():
            return ()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            plans = tuple(self._from_dict(item) for item in raw.get("environment_plans", []))
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise GovernedEnvironmentPlanningError(
                f"Unable to load Environment Plans: {exc}"
            ) from exc
        return tuple(sorted(plans, key=lambda plan: plan.shot_id))

    def plan(self, shot_id: str) -> EnvironmentPlan | None:
        normalized = shot_id.strip().upper()
        return next((plan for plan in self.list_plans() if plan.shot_id == normalized), None)

    def suggested_plan(self, shot_id: str) -> EnvironmentPlan:
        from ..automation.plan_reconciliation import preview

        try:
            result = preview(self, shot_id).candidate
        except (ValueError, RuntimeError, OSError) as exc:
            raise GovernedEnvironmentPlanningError(str(exc)) from exc
        assert isinstance(result, EnvironmentPlan)
        return result

    def default_plan(self, shot_id: str) -> EnvironmentPlan:
        """Return deterministic conservative environment defaults without persisting them."""
        shot, scene, camera, lighting = self._require_ready_context(shot_id)
        setting_text = scene.setting_requirement.lower()
        shot_text = " ".join(
            (
                shot.title,
                shot.narrative_purpose,
                shot.production_objective,
                shot.required_action,
                shot.dialogue_requirement,
            )
        ).lower()
        # Positive environment inference uses Scene + Shot narrative authority.
        # Shot constraints are guardrails and may contain negated environmental
        # concepts, so they must not be treated as affirmative state evidence.
        text = " ".join((scene.setting_requirement, shot_text)).lower()
        local_interior = any(
            term in shot_text
            for term in (
                " bridge",
                "bridge ",
                "control station",
                "corridor",
                "cabin",
                "ready room",
                "observation lounge",
                "quarters",
                "medical bay",
                "engineering bay",
                "hangar",
                "interior",
            )
        )

        context = EnvironmentContext.INTERIOR
        time_context = TimeContext.ARTIFICIAL_CYCLE
        atmosphere = AtmosphereState.CONTROLLED
        weather = WeatherState.NONE
        gravity: float | None = None
        pressure: float | None = None
        temperature: float | None = None
        visibility: float | None = None
        surface_state = "stable engineered interior surfaces appropriate to the governed setting"
        motion = "no environmental motion beyond explicitly established story requirements"
        hazards = ""
        constraints = [
            "Do not invent environmental physics, weather or atmospheric properties not established by canon."
        ]

        if local_interior:
            context = EnvironmentContext.INTERIOR
            time_context = TimeContext.ARTIFICIAL_CYCLE
            atmosphere = AtmosphereState.CONTROLLED
            weather = WeatherState.NONE
            surface_state = (
                "stable engineered interior surfaces appropriate to the governed local setting"
            )
            motion = (
                "no environmental motion beyond explicitly established interior, vehicle or "
                "system effects"
            )
            constraints.append(
                "Preserve the Shot-local interior environment even when the wider Scene context "
                "is orbital, atmospheric or exterior."
            )
        elif any(term in setting_text for term in ("orbit", "orbital", "vacuum", "space exterior")):
            context = EnvironmentContext.ORBITAL_SPACE
            time_context = TimeContext.NOT_APPLICABLE
            atmosphere = AtmosphereState.VACUUM
            weather = WeatherState.NONE
            surface_state = "vacuum environment; no atmospheric surface condition applies"
            motion = (
                "motion is governed by spacecraft/orbital dynamics; no atmospheric wind or drag"
            )
            constraints.append(
                "Do not add atmospheric haze, clouds, wind or aerodynamic effects in vacuum."
            )
        elif any(term in setting_text for term in ("deep space", "interstellar", "interplanetary")):
            context = EnvironmentContext.DEEP_SPACE
            time_context = TimeContext.NOT_APPLICABLE
            atmosphere = AtmosphereState.VACUUM
            weather = WeatherState.NONE
            surface_state = "vacuum environment; no planetary surface condition applies"
            motion = (
                "no environmental motion except physically justified particulate or vehicle motion"
            )
            constraints.append(
                "Preserve vacuum conditions and physically plausible relative motion."
            )
        elif any(
            term in setting_text for term in ("descent", "atmosphere", "atmospheric", "cloud layer")
        ):
            context = EnvironmentContext.ATMOSPHERIC
            time_context = self._time_context(text)
            atmosphere = AtmosphereState.UNKNOWN
            weather = self._weather_state(text)
            surface_state = "not applicable during atmospheric flight"
            motion = "airflow, cloud or particulate motion must follow vehicle speed and local atmospheric conditions"
            constraints.append(
                "Atmospheric density/composition remain unspecified unless the governed story establishes them."
            )
        elif any(
            term in setting_text for term in ("underwater", "submerged", "ocean depth", "sea floor")
        ):
            context = EnvironmentContext.UNDERWATER
            time_context = TimeContext.NOT_APPLICABLE
            atmosphere = AtmosphereState.SUBMERGED
            weather = WeatherState.NONE
            visibility = 20.0
            surface_state = (
                "submerged surfaces must reflect local depth, material and sediment conditions"
            )
            motion = (
                "water, suspended particulate and buoyant motion must remain physically coherent"
            )
        elif any(
            term in setting_text
            for term in ("cave", "cavern", "underground", "subterranean", "ruins below")
        ):
            context = EnvironmentContext.SUBTERRANEAN
            time_context = TimeContext.NOT_APPLICABLE
            atmosphere = AtmosphereState.UNKNOWN
            weather = WeatherState.NONE
            surface_state = "subterranean floor/wall condition follows the governed location and established geology"
            motion = (
                "no weather motion; dust or particulate movement only when physically motivated"
            )
        elif any(
            term in setting_text
            for term in (
                "exterior",
                "surface",
                "forest",
                "mountain",
                "lake",
                "river",
                "city",
                "starport",
                "spaceport",
                "planet",
            )
        ):
            context = EnvironmentContext.EXTERIOR_SURFACE
            time_context = self._time_context(text)
            atmosphere = AtmosphereState.UNKNOWN
            weather = self._weather_state(text)
            surface_state = "surface material, terrain and condition must follow the governed location and canonical assets"
            motion = "wind, water, cloud and particulate motion only where supported by the governed setting"

        if "earth" in text and context not in SPACE_CONTEXTS:
            gravity = 9.81
            pressure = 101.325 if atmosphere is not AtmosphereState.VACUUM else 0.0
            temperature = 20.0
            if atmosphere is AtmosphereState.UNKNOWN:
                atmosphere = AtmosphereState.BREATHABLE
            if context is EnvironmentContext.EXTERIOR_SURFACE and weather is WeatherState.NONE:
                weather = WeatherState.CLEAR

        if context not in SPACE_CONTEXTS and context is not EnvironmentContext.UNDERWATER:
            if any(term in text for term in ("toxic", "poisonous atmosphere", "unbreathable")):
                atmosphere = AtmosphereState.TOXIC
                hazards = "atmosphere is hazardous to unprotected personnel"
            elif "breathable" in text:
                atmosphere = AtmosphereState.BREATHABLE

        canonical_defaults = self._canonical_physical_defaults(shot.shot_id, context)
        if canonical_defaults.gravity_m_s2 is not None:
            gravity = canonical_defaults.gravity_m_s2
        if canonical_defaults.pressure_kpa is not None:
            pressure = canonical_defaults.pressure_kpa
        if canonical_defaults.temperature_c is not None:
            temperature = canonical_defaults.temperature_c
        if canonical_defaults.visibility_m is not None:
            visibility = canonical_defaults.visibility_m
        if canonical_defaults.source_asset_ids:
            constraints.append(
                "Physical environment values inherit approved canonical asset authority from "
                + ", ".join(canonical_defaults.source_asset_ids)
                + "."
            )

        plan = EnvironmentPlan(
            environment_plan_id=self._environment_plan_id(shot.shot_id),
            shot_id=shot.shot_id,
            environment_context=context,
            time_context=time_context,
            atmosphere_state=atmosphere,
            weather_state=weather,
            gravity_m_s2=gravity,
            pressure_kpa=pressure,
            temperature_c=temperature,
            visibility_m=visibility,
            surface_state=surface_state,
            environmental_motion=motion,
            hazard_notes=hazards,
            continuity_notes=self._continuity_notes(scene, shot),
            environment_constraints=self._values(tuple(constraints)),
            shot_contract_hash=self._shot_contract_hash(shot),
            asset_context_hash=self._asset_context_hash(shot.shot_id),
            camera_context_hash=self._camera_context_hash(camera),
            lighting_context_hash=self._lighting_context_hash(lighting),
        )

        return self._resolved_plan(plan)

    def create_suggested(self, shot_id: str) -> EnvironmentPlan:
        if self.plan(shot_id) is not None:
            raise GovernedEnvironmentPlanningError(f"Environment Plan already exists for {shot_id}")
        from ..automation.plan_reconciliation import apply_review, preview

        try:
            review = preview(self, shot_id)
            if review.proposal is not None:
                created = apply_review(self, review)
                assert isinstance(created, EnvironmentPlan)
                return created
        except (ValueError, RuntimeError, OSError) as exc:
            raise GovernedEnvironmentPlanningError(str(exc)) from exc
        plan = review.candidate
        assert isinstance(plan, EnvironmentPlan)
        self._write((*self.list_plans(), plan), (plan.shot_id, {"source": "Planner defaults"}))
        return plan

    def create_default(self, shot_id: str) -> EnvironmentPlan:
        plan = self.default_plan(shot_id)
        if self.plan(plan.shot_id) is not None:
            raise GovernedEnvironmentPlanningError("Plan already exists")
        self._write((*self.list_plans(), plan), (plan.shot_id, {"source": "Planner defaults"}))
        return plan

    def create(
        self,
        *,
        shot_id: str,
        environment_context: EnvironmentContext,
        time_context: TimeContext,
        atmosphere_state: AtmosphereState,
        weather_state: WeatherState,
        gravity_m_s2: float | None,
        pressure_kpa: float | None,
        temperature_c: float | None,
        visibility_m: float | None,
        surface_state: str,
        environmental_motion: str,
        hazard_notes: str = "",
        continuity_notes: str = "",
        environment_constraints: tuple[str, ...] = (),
        _receipt: dict[str, Any] | None = None,
    ) -> EnvironmentPlan:
        shot, _scene, camera, lighting = self._require_ready_context(shot_id)
        if self.plan(shot.shot_id) is not None:
            raise GovernedEnvironmentPlanningError(
                f"Environment Plan already exists for {shot.shot_id}"
            )
        plan = EnvironmentPlan(
            environment_plan_id=self._environment_plan_id(shot.shot_id),
            shot_id=shot.shot_id,
            environment_context=environment_context,
            time_context=time_context,
            atmosphere_state=atmosphere_state,
            weather_state=weather_state,
            gravity_m_s2=self._physical_number("gravity_m_s2", gravity_m_s2),
            pressure_kpa=self._physical_number("pressure_kpa", pressure_kpa),
            temperature_c=self._physical_number("temperature_c", temperature_c),
            visibility_m=self._physical_number("visibility_m", visibility_m),
            surface_state=self._required(surface_state, "Surface/environment state"),
            environmental_motion=self._required(environmental_motion, "Environmental motion"),
            hazard_notes=hazard_notes.strip(),
            continuity_notes=continuity_notes.strip(),
            environment_constraints=self._values(environment_constraints),
            shot_contract_hash=self._shot_contract_hash(shot),
            asset_context_hash=self._asset_context_hash(shot.shot_id),
            camera_context_hash=self._camera_context_hash(camera),
            lighting_context_hash=self._lighting_context_hash(lighting),
        )
        plan = self._resolved_plan(plan)
        self._write((*self.list_plans(), plan), (plan.shot_id, _receipt or {"source": "Manual"}))
        return plan

    def update(
        self,
        shot_id: str,
        *,
        environment_context: EnvironmentContext,
        time_context: TimeContext,
        atmosphere_state: AtmosphereState,
        weather_state: WeatherState,
        gravity_m_s2: float | None,
        pressure_kpa: float | None,
        temperature_c: float | None,
        visibility_m: float | None,
        surface_state: str,
        environmental_motion: str,
        hazard_notes: str,
        continuity_notes: str,
        environment_constraints: tuple[str, ...],
        _receipt: dict[str, Any] | None = None,
    ) -> EnvironmentPlan:
        current = self._require_plan(shot_id)
        if current.status is not EnvironmentPlanStatus.DRAFT:
            raise GovernedEnvironmentPlanningError(
                "Ready Environment Plans must return to Draft before editing"
            )
        shot, _scene, camera, lighting = self._require_ready_context(current.shot_id)
        updated = replace(
            current,
            environment_context=environment_context,
            time_context=time_context,
            atmosphere_state=atmosphere_state,
            weather_state=weather_state,
            gravity_m_s2=self._physical_number("gravity_m_s2", gravity_m_s2),
            pressure_kpa=self._physical_number("pressure_kpa", pressure_kpa),
            temperature_c=self._physical_number("temperature_c", temperature_c),
            visibility_m=self._physical_number("visibility_m", visibility_m),
            surface_state=self._required(surface_state, "Surface/environment state"),
            environmental_motion=self._required(environmental_motion, "Environmental motion"),
            hazard_notes=hazard_notes.strip(),
            continuity_notes=continuity_notes.strip(),
            environment_constraints=self._values(environment_constraints),
            shot_contract_hash=self._shot_contract_hash(shot),
            asset_context_hash=self._asset_context_hash(shot.shot_id),
            camera_context_hash=self._camera_context_hash(camera),
            lighting_context_hash=self._lighting_context_hash(lighting),
        )
        updated = self._resolved_plan(updated)
        if _receipt is None:
            from ..automation.plan_reconciliation import changed_fields

            _receipt = {"source": "Manual edit", "fields": changed_fields(current, updated)}
        self._replace(updated, _receipt)
        return updated

    def mark_ready(self, shot_id: str) -> EnvironmentPlan:
        current = self._require_plan(shot_id)
        if current.status is EnvironmentPlanStatus.READY:
            if self.is_production_ready(current):
                return current
            raise GovernedEnvironmentPlanningError(
                "Ready Environment Plan is stale and must return to Draft before re-approval"
            )
        shot, _scene, camera, lighting = self._require_ready_context(current.shot_id)
        if current.shot_contract_hash != self._shot_contract_hash(shot):
            raise GovernedEnvironmentPlanningError(
                "Environment Plan is stale because the Shot contract changed; edit and save it first"
            )
        if not self.assets.shot_ready(current.shot_id):
            raise GovernedEnvironmentPlanningError(
                "Environment Plan cannot become Ready until every declared Shot asset requirement is Ready"
            )
        if current.asset_context_hash != self._asset_context_hash(current.shot_id):
            raise GovernedEnvironmentPlanningError(
                "Environment Plan is stale because the resolved asset context changed; edit and save it first"
            )
        if current.camera_context_hash != self._camera_context_hash(camera):
            raise GovernedEnvironmentPlanningError(
                "Environment Plan is stale because the Camera Plan changed; edit and save it first"
            )
        if current.lighting_context_hash != self._lighting_context_hash(lighting):
            raise GovernedEnvironmentPlanningError(
                "Environment Plan is stale because the Lighting Plan changed; edit and save it first"
            )
        self._validate_physical_consistency(current)
        updated = replace(current, status=EnvironmentPlanStatus.READY)
        self._replace(updated)
        return updated

    def return_to_draft(self, shot_id: str) -> EnvironmentPlan:
        current = self._require_plan(shot_id)
        updated = replace(current, status=EnvironmentPlanStatus.DRAFT)
        self._replace(updated)
        return updated

    def delete(self, shot_id: str) -> bool:
        current = self.plan(shot_id)
        if current is None:
            return False
        if current.status is not EnvironmentPlanStatus.DRAFT:
            raise GovernedEnvironmentPlanningError(
                "Ready Environment Plans must return to Draft before deletion"
            )
        self._write(tuple(plan for plan in self.list_plans() if plan.shot_id != current.shot_id))
        return True

    def is_shot_context_current(self, plan: EnvironmentPlan) -> bool:
        shot = self.shots.plan(plan.shot_id)
        return shot is not None and plan.shot_contract_hash == self._shot_contract_hash(shot)

    def is_asset_context_current(self, plan: EnvironmentPlan) -> bool:
        return plan.asset_context_hash == self._asset_context_hash(plan.shot_id)

    def is_camera_context_current(self, plan: EnvironmentPlan) -> bool:
        camera = self.camera.plan(plan.shot_id)
        return (
            camera is not None
            and self.camera.is_production_ready(camera)
            and plan.camera_context_hash == self._camera_context_hash(camera)
        )

    def is_lighting_context_current(self, plan: EnvironmentPlan) -> bool:
        lighting = self.lighting.plan(plan.shot_id)
        return (
            lighting is not None
            and self.lighting.is_production_ready(lighting)
            and plan.lighting_context_hash == self._lighting_context_hash(lighting)
        )

    def is_production_ready(self, plan: EnvironmentPlan) -> bool:
        try:
            self._validate_physical_consistency(plan)
        except GovernedEnvironmentPlanningError:
            return False
        shot = self.shots.plan(plan.shot_id)
        return (
            plan.status is EnvironmentPlanStatus.READY
            and shot is not None
            and self.shots.is_production_ready(shot)
            and self.assets.shot_ready(plan.shot_id)
            and self.is_shot_context_current(plan)
            and self.is_asset_context_current(plan)
            and self.is_camera_context_current(plan)
            and self.is_lighting_context_current(plan)
        )

    def readiness_summary(self, shot_id: str) -> tuple[str, ...]:
        plan = self.plan(shot_id)
        if plan is None:
            return ("No Environment Plan exists for this Shot.",)
        findings: list[str] = []
        if not self.is_shot_context_current(plan):
            findings.append("Shot contract changed")
        if not self.assets.shot_ready(shot_id):
            findings.append("Shot asset resolution is incomplete or stale")
        elif not self.is_asset_context_current(plan):
            findings.append("Resolved asset context changed")
        if not self.is_camera_context_current(plan):
            findings.append("Camera Plan changed or is no longer production-ready")
        if not self.is_lighting_context_current(plan):
            findings.append("Lighting Plan changed or is no longer production-ready")
        if not findings:
            findings.append("Environment Plan dependencies are current")
        return tuple(findings)

    def setting_requirement(self, shot_id: str) -> str:
        shot = self.shots.plan(shot_id)
        if shot is None:
            return ""
        scene = self.scenes.plan(shot.scene_id)
        return scene.setting_requirement if scene is not None else ""

    def _require_ready_context(
        self, shot_id: str
    ) -> tuple[ShotPlan, ScenePlan, CameraPlan, LightingPlan]:
        shot = self.shots.plan(shot_id)
        if shot is None:
            raise GovernedEnvironmentPlanningError(f"Shot Plan not found: {shot_id}")
        if not self.shots.is_production_ready(shot):
            raise GovernedEnvironmentPlanningError(
                "Environment Planning requires a current Ready governed Shot"
            )
        scene = self.scenes.plan(shot.scene_id)
        if scene is None:
            raise GovernedEnvironmentPlanningError(
                f"Scene Plan not found for governed Shot: {shot.scene_id}"
            )
        camera = self.camera.plan(shot.shot_id)
        if camera is None or not self.camera.is_production_ready(camera):
            raise GovernedEnvironmentPlanningError(
                "Environment Planning requires a current Ready governed Camera Plan"
            )
        lighting = self.lighting.plan(shot.shot_id)
        if lighting is None or not self.lighting.is_production_ready(lighting):
            raise GovernedEnvironmentPlanningError(
                "Environment Planning requires a current Ready governed Lighting Plan"
            )
        return shot, scene, camera, lighting

    def _require_plan(self, shot_id: str) -> EnvironmentPlan:
        plan = self.plan(shot_id)
        if plan is None:
            raise GovernedEnvironmentPlanningError(
                f"Environment Plan not found for Shot: {shot_id}"
            )
        return plan

    def _replace(self, updated: EnvironmentPlan, receipt: dict[str, Any] | None = None) -> None:
        self._write(
            tuple(
                updated if plan.shot_id == updated.shot_id else plan for plan in self.list_plans()
            ),
            (updated.shot_id, receipt) if receipt else None,
        )

    def _write(
        self, plans: tuple[EnvironmentPlan, ...], event: tuple[str, dict[str, Any]] | None = None
    ) -> None:
        path = self.planning_file
        path.parent.mkdir(parents=True, exist_ok=True)
        from ..automation.plan_reconciliation import history_for_write

        payload = {
            "proposal_history": history_for_write(path, plans, event),
            "schema_version": self.SCHEMA_VERSION,
            "environment_plans": [
                self._to_dict(plan) for plan in sorted(plans, key=lambda item: item.shot_id)
            ],
        }
        temporary = path.with_suffix(path.suffix + ".tmp")
        try:
            temporary.write_text(
                json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temporary.replace(path)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            raise GovernedEnvironmentPlanningError(
                f"Unable to save Environment Plans: {exc}"
            ) from exc

    def _canonical_physical_defaults(
        self,
        shot_id: str,
        context: EnvironmentContext,
    ) -> _CanonicalPhysicalDefaults:
        """Merge approved Location/Environment CAP physical values without guessing."""
        projection_for_binding = getattr(self.assets, "production_projection", None)
        if not callable(projection_for_binding):
            return _CanonicalPhysicalDefaults()

        profiles: list[tuple[int, str, dict[str, float | None]]] = []
        for binding in self.assets.list_bindings(shot_id=shot_id):
            if binding.expected_category not in {
                AssetCategory.LOCATION,
                AssetCategory.ENVIRONMENT,
            }:
                continue
            if not self.assets.is_production_ready(binding):
                continue
            projection = projection_for_binding(binding)
            if projection is None:
                continue

            declared_context = self._canonical_environment_context(
                projection,
                binding.asset_id,
            )
            has_values = self._projection_has_environment_physical_values(projection)
            if not has_values:
                continue

            if binding.expected_category is AssetCategory.LOCATION:
                if declared_context is not None and declared_context is not context:
                    raise GovernedEnvironmentPlanningError(
                        "Canonical Location environment context conflicts with the governed "
                        f"Shot environment: {binding.asset_id} declares "
                        f"{declared_context.value}, Shot requires {context.value}"
                    )
                priority = 0
            else:
                # Wider Environment authority may describe orbit/planetary conditions around
                # an interior Location. Consume it only when it explicitly declares the same
                # physical context as the governed Shot.
                if declared_context is None or declared_context is not context:
                    continue
                priority = 1

            profiles.append(
                (
                    priority,
                    binding.asset_id,
                    {
                        "gravity_m_s2": self._canonical_environment_number(
                            projection,
                            binding.asset_id,
                            "environment.gravity_m_s2",
                            minimum=0.0,
                            maximum=100.0,
                            label="Gravity",
                        ),
                        "pressure_kpa": self._canonical_environment_number(
                            projection,
                            binding.asset_id,
                            "environment.pressure_kpa",
                            minimum=0.0,
                            maximum=10000.0,
                            label="Pressure",
                        ),
                        "temperature_c": self._canonical_environment_number(
                            projection,
                            binding.asset_id,
                            "environment.temperature_c",
                            minimum=-273.15,
                            maximum=5000.0,
                            label="Temperature",
                        ),
                        "visibility_m": self._canonical_environment_number(
                            projection,
                            binding.asset_id,
                            "environment.visibility_m",
                            minimum=0.0,
                            maximum=1_000_000_000.0,
                            label="Visibility",
                        ),
                    },
                )
            )

        if not profiles:
            return _CanonicalPhysicalDefaults()

        field_names = (
            "gravity_m_s2",
            "pressure_kpa",
            "temperature_c",
            "visibility_m",
        )
        merged: dict[str, float | None] = dict.fromkeys(field_names)
        sources: list[str] = []
        for priority in (0, 1):
            group = [profile for profile in profiles if profile[0] == priority]
            for field_name in field_names:
                if merged[field_name] is not None:
                    continue
                candidates: list[tuple[str, float]] = []
                for _profile_priority, asset_id, values in group:
                    value = values[field_name]
                    if value is not None:
                        candidates.append((asset_id, value))
                distinct = {value for _asset_id, value in candidates}
                if len(distinct) > 1:
                    detail = ", ".join(f"{asset_id}={value:g}" for asset_id, value in candidates)
                    raise GovernedEnvironmentPlanningError(
                        "Conflicting canonical physical environment values for "
                        f"{field_name}: {detail}"
                    )
                if candidates:
                    asset_id, value = candidates[0]
                    merged[field_name] = value
                    if asset_id not in sources:
                        sources.append(asset_id)

        return _CanonicalPhysicalDefaults(
            gravity_m_s2=merged["gravity_m_s2"],
            pressure_kpa=merged["pressure_kpa"],
            temperature_c=merged["temperature_c"],
            visibility_m=merged["visibility_m"],
            source_asset_ids=tuple(sources),
        )

    def _canonical_environment_context(
        self,
        projection: ProductionProjection,
        asset_id: str,
    ) -> EnvironmentContext | None:
        raw = self._canonical_projection_value(projection, "environment.context")
        if raw is None:
            return None
        normalized = raw.strip().casefold().replace("-", "_").replace(" ", "_")
        try:
            return EnvironmentContext(normalized)
        except ValueError as exc:
            raise GovernedEnvironmentPlanningError(
                f"Canonical environment.context for {asset_id} is invalid: {raw!r}"
            ) from exc

    def _canonical_environment_number(
        self,
        projection: ProductionProjection,
        asset_id: str,
        key: str,
        *,
        minimum: float,
        maximum: float,
        label: str,
    ) -> float | None:
        raw = self._canonical_projection_value(projection, key)
        if raw is None:
            return None
        try:
            value = float(raw)
        except ValueError as exc:
            raise GovernedEnvironmentPlanningError(
                f"Canonical {key} for {asset_id} must be numeric, got {raw!r}"
            ) from exc
        try:
            if not minimum <= value <= maximum:
                raise GovernedEnvironmentPlanningError(
                    f"{label} must be between {minimum:g} and {maximum:g} when specified"
                )
            return round(value, 4)
        except GovernedEnvironmentPlanningError as exc:
            raise GovernedEnvironmentPlanningError(
                f"Canonical {key} for {asset_id} is invalid: {exc}"
            ) from exc

    @classmethod
    def _projection_has_environment_physical_values(
        cls,
        projection: ProductionProjection,
    ) -> bool:
        return any(
            cls._canonical_projection_value(projection, key) is not None
            for key in (
                "environment.gravity_m_s2",
                "environment.pressure_kpa",
                "environment.temperature_c",
                "environment.visibility_m",
            )
        )

    @staticmethod
    def _canonical_projection_value(
        projection: ProductionProjection,
        key: str,
    ) -> str | None:
        normalized_key = key.strip().casefold()
        fact_values = tuple(
            fact.value.strip()
            for fact in projection.facts
            if fact.key.strip().casefold() == normalized_key and fact.value.strip()
        )
        distinct_facts = tuple(dict.fromkeys(fact_values))
        if len(distinct_facts) > 1:
            raise GovernedEnvironmentPlanningError(
                f"Canonical projection {projection.identity.asset_id} contains conflicting "
                f"approved facts for {key}: {', '.join(distinct_facts)}"
            )
        if distinct_facts:
            return distinct_facts[0]

        metadata = {
            str(metadata_key).strip().casefold(): str(value).strip()
            for metadata_key, value in projection.production_metadata.items()
            if str(metadata_key).strip() and str(value).strip()
        }
        return metadata.get(normalized_key)

    def _asset_context_hash(self, shot_id: str) -> str:
        bindings = self.assets.list_bindings(shot_id=shot_id)
        payload = [
            {
                "binding_id": binding.binding_id,
                "sequence_number": binding.sequence_number,
                "role": binding.role,
                "expected_category": binding.expected_category.value,
                "asset_id": binding.asset_id,
                "shot_contract_hash": binding.shot_contract_hash,
                "asset_dependency_hash": binding.asset_dependency_hash,
                "status": binding.status.value,
                "production_ready": self.assets.is_production_ready(binding),
                **(
                    {
                        "visual_scope": binding.visual_scope.value,
                        "scope_shot_hash": binding.scope_shot_hash,
                        "scope_reviewed_by": binding.scope_reviewed_by,
                        "scope_review_reason": binding.scope_review_reason,
                    }
                    if getattr(binding, "scope_reviewed_by", "")
                    else {}
                ),
            }
            for binding in bindings
        ]
        return self._checksum(payload)

    @staticmethod
    def _time_context(text: str) -> TimeContext:
        if any(term in text for term in ("dawn", "sunrise", "early morning")):
            return TimeContext.DAWN
        if any(term in text for term in ("dusk", "sunset", "twilight")):
            return TimeContext.DUSK
        if any(term in text for term in ("night", "midnight")):
            return TimeContext.NIGHT
        return TimeContext.DAY

    @staticmethod
    def _weather_state(text: str) -> WeatherState:
        if any(term in text for term in ("storm", "thunder", "lightning")):
            return WeatherState.STORM
        if "rain" in text:
            return WeatherState.RAIN
        if "snow" in text:
            return WeatherState.SNOW
        if any(term in text for term in ("dust", "sandstorm")):
            return WeatherState.DUST
        if any(term in text for term in ("fog", "mist")):
            return WeatherState.FOG
        if any(term in text for term in ("cloud", "overcast")):
            return WeatherState.CLOUD
        if any(term in text for term in ("clear", "sunny")):
            return WeatherState.CLEAR
        return WeatherState.NONE

    def _continuity_notes(self, scene: ScenePlan, shot: ShotPlan) -> str:
        """Compose Shot-local continuity without leaking future Scene boundary state.

        Scene continuity is boundary authority: continuity_in applies only to the
        first governed Shot and continuity_out only to the last. Every Shot always
        receives its own explicit continuity_in/out values.
        """
        siblings = self.shots.list_plans(scene_id=scene.scene_id)
        ordered = tuple(
            sorted(
                siblings,
                key=lambda item: (item.sequence_number, item.shot_id),
            )
        )
        is_first = not ordered or ordered[0].shot_id == shot.shot_id
        is_last = not ordered or ordered[-1].shot_id == shot.shot_id

        candidates: list[str] = []
        if is_first and scene.continuity_in.strip():
            candidates.append(scene.continuity_in.strip())
        if shot.continuity_in.strip():
            candidates.append(shot.continuity_in.strip())
        if shot.continuity_out.strip():
            candidates.append(shot.continuity_out.strip())
        if is_last and scene.continuity_out.strip():
            candidates.append(scene.continuity_out.strip())

        values = list(dict.fromkeys(candidates))
        if not values:
            return "Preserve physical environment state across adjacent Shots unless the story explicitly changes it."
        return " / ".join(values)

    @staticmethod
    def _environment_plan_id(shot_id: str) -> str:
        return f"{shot_id.strip().upper()}-ENV"

    @staticmethod
    def _required(value: str, label: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise GovernedEnvironmentPlanningError(f"{label} is required")
        return normalized

    @staticmethod
    def _physical_number(key: str, value: float | None) -> float | None:
        try:
            return physical_number(key, value)
        except ValueError as exc:
            raise GovernedEnvironmentPlanningError(str(exc)) from exc

    @staticmethod
    def _values(values: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(value.strip() for value in values if value.strip()))

    @staticmethod
    def _resolved_plan(plan: EnvironmentPlan) -> EnvironmentPlan:
        try:
            for key in PHYSICAL_LIMITS:
                physical_number(key, getattr(plan, key))
            atmosphere, weather = resolve_environment_state(
                plan.environment_context,
                plan.atmosphere_state,
                plan.weather_state,
                plan.pressure_kpa,
            )
        except ValueError as exc:
            raise GovernedEnvironmentPlanningError(str(exc)) from exc
        return replace(plan, atmosphere_state=atmosphere, weather_state=weather)

    @classmethod
    def _validate_physical_consistency(cls, plan: EnvironmentPlan) -> None:
        resolved = cls._resolved_plan(plan)
        if resolved != plan:
            raise GovernedEnvironmentPlanningError(
                f"Compare the accepted proposal or edit and save the Draft first. Required atmosphere {resolved.atmosphere_state.value}, weather {resolved.weather_state.value}."
            )

    @classmethod
    def _shot_contract_hash(cls, shot: ShotPlan) -> str:
        payload = {
            "shot_id": shot.shot_id,
            "scene_id": shot.scene_id,
            "sequence_number": shot.sequence_number,
            "title": shot.title,
            "narrative_purpose": shot.narrative_purpose,
            "production_objective": shot.production_objective,
            "target_runtime_seconds": shot.target_runtime_seconds,
            "required_action": shot.required_action,
            "dialogue_requirement": shot.dialogue_requirement,
            "continuity_in": shot.continuity_in,
            "continuity_out": shot.continuity_out,
            "shot_constraints": list(shot.shot_constraints),
            "scene_contract_hash": shot.scene_contract_hash,
        }
        return cls._checksum(payload)

    @classmethod
    def _camera_context_hash(cls, plan: CameraPlan) -> str:
        payload = camera_contract(plan)
        payload["shot_size"] = plan.shot_size.value
        payload["angle"] = plan.angle.value
        payload["movement"] = plan.movement.value
        payload["lens_family"] = plan.lens_family.value
        payload["screen_direction"] = plan.screen_direction.value
        payload["camera_constraints"] = list(plan.camera_constraints)
        payload["status"] = plan.status.value
        return cls._checksum(payload)

    @classmethod
    def _lighting_context_hash(cls, plan: LightingPlan) -> str:
        payload = asdict(plan)
        payload["lighting_intent"] = plan.lighting_intent.value
        payload["key_direction"] = plan.key_direction.value
        payload["key_quality"] = plan.key_quality.value
        payload["exposure_intent"] = plan.exposure_intent.value
        payload["lighting_constraints"] = list(plan.lighting_constraints)
        payload["status"] = plan.status.value
        return cls._checksum(payload)

    @staticmethod
    def _checksum(value: object) -> str:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _to_dict(plan: EnvironmentPlan) -> dict[str, Any]:
        raw = asdict(plan)
        raw["environment_context"] = plan.environment_context.value
        raw["time_context"] = plan.time_context.value
        raw["atmosphere_state"] = plan.atmosphere_state.value
        raw["weather_state"] = plan.weather_state.value
        raw["environment_constraints"] = list(plan.environment_constraints)
        raw["status"] = plan.status.value
        return raw

    @staticmethod
    def _from_dict(raw: dict[str, Any]) -> EnvironmentPlan:
        return EnvironmentPlan(
            environment_plan_id=str(raw["environment_plan_id"]).strip().upper(),
            shot_id=str(raw["shot_id"]).strip().upper(),
            environment_context=EnvironmentContext(str(raw["environment_context"])),
            time_context=TimeContext(str(raw["time_context"])),
            atmosphere_state=AtmosphereState(str(raw["atmosphere_state"])),
            weather_state=WeatherState(str(raw["weather_state"])),
            gravity_m_s2=GovernedEnvironmentPlanningService._optional_float(
                raw.get("gravity_m_s2")
            ),
            pressure_kpa=GovernedEnvironmentPlanningService._optional_float(
                raw.get("pressure_kpa")
            ),
            temperature_c=GovernedEnvironmentPlanningService._optional_float(
                raw.get("temperature_c")
            ),
            visibility_m=GovernedEnvironmentPlanningService._optional_float(
                raw.get("visibility_m")
            ),
            surface_state=str(raw["surface_state"]),
            environmental_motion=str(raw["environmental_motion"]),
            hazard_notes=str(raw.get("hazard_notes", "")),
            continuity_notes=str(raw.get("continuity_notes", "")),
            environment_constraints=tuple(
                str(value) for value in raw.get("environment_constraints", [])
            ),
            shot_contract_hash=str(raw.get("shot_contract_hash", "")),
            asset_context_hash=str(raw.get("asset_context_hash", "")),
            camera_context_hash=str(raw.get("camera_context_hash", "")),
            lighting_context_hash=str(raw.get("lighting_context_hash", "")),
            status=EnvironmentPlanStatus(str(raw.get("status", EnvironmentPlanStatus.DRAFT.value))),
        )

    @staticmethod
    def _optional_float(value: object) -> float | None:
        if value is None:
            return None
        if isinstance(value, int | float | str):
            return float(value)
        raise TypeError(
            f"Environment numeric value must be int, float, str or null, got {type(value).__name__}"
        )
