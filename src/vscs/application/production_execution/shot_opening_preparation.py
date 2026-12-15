"""AP2-OPEN-02: read-only still-image intent from reviewed opening authority.

Neither preparation nor a successful technical check approves an opening frame.
The existing Reference Suitability/ReferencePlan remains the approval authority.
"""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from vscs.application.governed_reference_plan_source import GovernedReferencePlanSource
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
    SuitabilityReviewTarget,
)
from vscs.application.production_package import ProductionPackage, ProductionPackageService
from vscs.application.timed_asset_presence import TimedAssetPresencePlan

_POLICY = "AP2-OPEN-02-v1"
_FRAME_ROLES = frozenset(
    {
        "start_frame_reference",
        "end_frame_reference",
        "scene_composition_anchor",
        "continuity_anchor",
    }
)
_CANONICAL_CLASSES = frozenset({"canonical_master", "provider_ready_derivative"})
_MAX_BYTES = 40 * 1024 * 1024


class ShotOpeningPreparationError(ValueError):
    """Missing, stale or unsupported authority prevents candidate preparation."""


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def verified_raster(raw: bytes) -> tuple[str, int, int]:
    """Decode the real image, not just a name, extension or provider declaration."""
    if not raw or len(raw) > _MAX_BYTES:
        raise ShotOpeningPreparationError("Empty or oversized opening image")
    try:
        with Image.open(io.BytesIO(raw)) as image:
            kind, width, height = image.format, image.width, image.height
            if (
                kind not in {"PNG", "JPEG", "WEBP"}
                or width * height > 16_777_216
                or getattr(image, "n_frames", 1) != 1
            ):
                raise ValueError("Unsupported image")
            image.verify()
        with Image.open(io.BytesIO(raw)) as image:
            image.load()
    except Exception:
        raise ShotOpeningPreparationError("Invalid or unsupported raster image") from None
    assert kind is not None
    return kind, width, height


def project_file(root: Path, value: str) -> Path:
    raw = Path(value.replace("\\", "/"))
    path = raw if raw.is_absolute() else root / raw
    resolved = path.resolve(strict=False)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ShotOpeningPreparationError(
            "Opening reference must be an existing file inside the active project"
        )
    return resolved


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _production(value: dict[str, Any]) -> dict[str, Any]:
    return _mapping(value.get("production")) or value


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


@dataclass(frozen=True, slots=True)
class OpeningReferenceInput:
    """Immutable identity of one explicitly scoped, reviewed canonical input."""

    reference_id: str
    asset_id: str
    relative_path: str
    sha256: str
    width: int
    height: int

    def read_verified(self, root: Path) -> bytes:
        path = project_file(root, self.relative_path)
        if path.stat().st_size > _MAX_BYTES:
            raise ShotOpeningPreparationError("Opening reference exceeds image size limit")
        raw = path.read_bytes()
        if digest(raw) != self.sha256:
            raise ShotOpeningPreparationError(f"Opening reference changed: {self.reference_id}")
        if verified_raster(raw)[1:] != (self.width, self.height):
            raise ShotOpeningPreparationError(
                f"Opening reference geometry changed: {self.reference_id}"
            )
        return raw


@dataclass(frozen=True, slots=True)
class ShotOpeningRequest:
    """Provider-neutral immutable still-image intent; no backend job or approval."""

    project: str
    shot_id: str
    planning_fingerprint: str
    timing_fingerprint: str
    opening_asset_ids: tuple[str, ...]
    required_asset_ids: tuple[str, ...]
    later_asset_ids: tuple[str, ...]
    references: tuple[OpeningReferenceInput, ...]
    width: int
    height: int
    profile_id: str
    video_provider_id: str
    authority_json: str
    prompt: str

    @property
    def fingerprint(self) -> str:
        return digest(canonical_json([_POLICY, asdict(self)]).encode("utf-8"))


class ShotOpeningPreparationService:
    """Read current planning, explicit timing and already-reviewed supporting references.

    A supporting-only ReferencePlan can pass before AP2-OPEN-01's execution gate.
    Therefore there is no need for a second timing draft store, a final UPD or
    ProductionTask, nor an invented frame-zero default.
    """

    def __init__(
        self,
        packages: ProductionPackageService | None,
        reference_source: GovernedReferencePlanSource,
        reference_authoring: GovernedReferenceSuitabilityAuthoringService,
    ) -> None:
        self.packages = packages
        self.reference_source = reference_source
        self.reference_authoring = reference_authoring

    def prepare(self, shot_id: str, target: SuitabilityReviewTarget) -> ShotOpeningRequest:
        if self.packages is None:
            raise ShotOpeningPreparationError("Current Production Package service is required")
        return self.prepare_for_package(self.packages.require_current_package(shot_id), target)

    def prepare_for_package(
        self, package: ProductionPackage, target: SuitabilityReviewTarget
    ) -> ShotOpeningRequest:
        """Reconstruct intent at a governed approval/compilation gate holding the current package."""
        root = self.reference_authoring.project_directory.resolve(strict=True)
        continuity = _production(package.continuity)
        mode = _text(continuity.get("shot_boundary_mode")).casefold()
        inheritance = _text(continuity.get("inheritance_mode")).casefold()
        # Deliberately match the already implemented AP2-OPEN-01 H3 routing.
        # Do not reinterpret other boundary modes or generate over inherited frames.
        if not (mode == "new_composition" or (not mode and inheritance == "series-entry")):
            raise ShotOpeningPreparationError(
                "Opening generation is only for a governed new composition or series entry; "
                "resolve the existing Shot boundary instead"
            )
        for key in (
            "action_performance_complete",
            "assets_complete",
            "camera_complete",
            "lighting_complete",
            "continuity_complete",
            "timed_asset_presence_complete",
        ):
            if package.validation.get(key) is not True:
                raise ShotOpeningPreparationError(
                    f"Complete current governed production authority first: {key}"
                )
        if not package.environment:
            raise ShotOpeningPreparationError("Current governed Environment authority is required")
        if not package.source_fingerprint:
            raise ShotOpeningPreparationError("Missing current Planning Integration fingerprint")
        if not package.timed_asset_presence:
            raise ShotOpeningPreparationError("Save explicitly reviewed Timed Asset Presence first")
        timed = TimedAssetPresencePlan.from_dict(package.timed_asset_presence)
        if timed.shot_id != package.shot_id:
            raise ShotOpeningPreparationError("Timed presence belongs to another Shot")
        active = timed.active_at(0)
        if not active:
            raise ShotOpeningPreparationError(
                "No explicit frame-zero reference-conditioned assets; text-only creation is unsupported"
            )
        views = {
            _text(_production(asset).get("asset_id")).upper(): _production(asset)
            for asset in package.assets
        }
        timed.require_governed_assets(set(views))
        opening_ids = tuple(sorted({item.asset_id.upper() for item in active}))
        required_ids = tuple(sorted({item.asset_id.upper() for item in active if item.required}))
        later_ids = tuple(
            sorted({item.asset_id.upper() for item in timed.presences} - set(opening_ids))
        )
        plan = self.reference_source.reference_plan_for_shot(package.shot_id)
        if not isinstance(plan, dict) or plan.get("status") != "passed":
            raise ShotOpeningPreparationError("Approve a governed supporting ReferencePlan first")
        if (
            target.width <= 0
            or target.height <= 0
            or not target.profile_id.strip()
            or not target.provider_id
        ):
            raise ShotOpeningPreparationError("Current video target profile is required")
        actual_target = _mapping(plan.get("target"))
        if any(
            actual_target.get(key) != value
            for key, value in (
                ("width", target.width),
                ("height", target.height),
                ("profile_id", target.profile_id),
                ("provider_id", target.provider_id),
            )
        ):
            raise ShotOpeningPreparationError(
                "Supporting ReferencePlan target changed; review first"
            )
        references = self._reference_inputs(package, root, timed, plan, target)
        self._require_current_explicit_review(package, root, plan, references)
        opening_state = _text(continuity.get("opening_state")) or _text(
            package.action_performance.get("opening_state")
        )
        if not opening_state:
            raise ShotOpeningPreparationError("Reviewed opening state is required")
        camera = _production(package.camera)
        lighting = _production(package.lighting)
        environment = _production(package.environment)

        # Capture relevant source content, not the whole derived package ID:
        # approving a start frame/UPD must not self-invalidate a candidate.
        intent: dict[str, Any] = {
            "objective": _text(package.shot.get("production_objective")),
            "opening_state": opening_state,
            "opening_assets": [
                {
                    "asset_id": asset_id,
                    "category": _text(views[asset_id].get("category")),
                    "role": _text(views[asset_id].get("role")),
                    "requirement": _text(views[asset_id].get("requirement")),
                }
                for asset_id in opening_ids
            ],
            "camera": {
                key: camera[key]
                for key in (
                    "shot_size",
                    "angle",
                    "lens_family",
                    "focal_length_mm",
                    "camera_height_m",
                    "screen_direction",
                    "composition",
                    "focus_strategy",
                    "continuity_notes",
                    "camera_constraints",
                )
                if key in camera
            },
            "lighting": {
                key: lighting[key]
                for key in (
                    "lighting_intent",
                    "key_direction",
                    "key_quality",
                    "color_temperature_k",
                    "fill_level_percent",
                    "exposure_intent",
                    "source_strategy",
                    "shadow_strategy",
                    "subject_readability",
                    "separation_strategy",
                    "continuity_notes",
                    "lighting_constraints",
                )
                if key in lighting
            },
            "environment": {
                key: environment[key]
                for key in (
                    "environment_context",
                    "setting_context",
                    "time_context",
                    "atmosphere_state",
                    "weather_state",
                    "gravity_m_s2",
                    "pressure_kpa",
                    "temperature_c",
                    "visibility_m",
                    "surface_state",
                    "surface_environment_state",
                    "environment_state",
                    "environmental_motion",
                    "hazard_notes",
                    "environment_constraints",
                    "continuity_notes",
                )
                if key in environment
            },
            "constraints": package.shot.get("shot_constraints", []),
        }
        # Hash full specialist content as freshness evidence, but only transmit
        # the opening-relevant intent above, without path-bearing source records.
        authority = {
            "intent": intent,
            "shot": package.shot,
            "asset_authority": [views[item] for item in opening_ids],
            "camera": camera,
            "lighting": lighting,
            "environment": environment,
            "opening_state": opening_state,
            "boundary_mode": mode or inheritance,
        }
        prompt = (
            "Create ONE cinematic still of the exact frame-zero composition, "
            f"{target.width}x{target.height}. Use the supplied canonical photographs only as "
            "identity references, not as the whole shot. Preserve canonical identity, dimensions, "
            "materials, geometry and component placement. Do not display later shot events or "
            "invent people, props, text, environment details or screen content. "
            "Respect the reviewed opening state, framing and lighting.\n"
            f"Opening intent: {canonical_json(intent)}\n"
            f"Present asset IDs: {', '.join(opening_ids)}.\n"
            f"Excluded later asset IDs: {', '.join(later_ids) or 'none'}.\n"
            "Reference order: "
            + "; ".join(
                f"image {index} = {ref.asset_id} ({ref.reference_id})"
                for index, ref in enumerate(references, start=1)
            )
        )
        return ShotOpeningRequest(
            str(root),
            package.shot_id,
            package.source_fingerprint,
            timed.fingerprint,
            opening_ids,
            required_ids,
            later_ids,
            references,
            target.width,
            target.height,
            target.profile_id,
            target.provider_id,
            canonical_json(authority),
            prompt,
        )

    def _require_current_explicit_review(
        self,
        package: ProductionPackage,
        root: Path,
        plan: dict[str, Any],
        references: tuple[OpeningReferenceInput, ...],
    ) -> None:
        """Do not consume an older passing plan after an active review was edited."""
        review = self.reference_authoring.load_review(package.shot_id)
        if review is None:
            return
        if (
            review.get("shot_id") != package.shot_id
            or review.get("target") != plan.get("target")
            or not isinstance(review.get("references"), list)
        ):
            raise ShotOpeningPreparationError(
                "Explicit reference review changed; approve the supporting ReferencePlan again"
            )
        plan_records = {
            _text(row.get("reference_id")): row
            for row in plan["references"]
            if isinstance(row, dict)
        }
        reviewed_records = {
            _text(row.get("reference_id")): row
            for row in review["references"]
            if isinstance(row, dict)
        }
        for reference in references:
            current = reviewed_records.get(reference.reference_id, {})
            persisted = plan_records[reference.reference_id]
            if any(
                current.get(key) != persisted.get(key)
                for key in (
                    "asset_id",
                    "canonical_source_id",
                    "role",
                    "reference_class",
                    "priority",
                    "provider_ready",
                    "provider_profiles",
                    "coverage",
                    "file_checksum",
                    "width",
                    "height",
                )
            ) or project_file(root, _text(current.get("source_path"))) != project_file(
                root, reference.relative_path
            ):
                raise ShotOpeningPreparationError(
                    "Explicit frame-zero reference review changed; approve the supporting "
                    "ReferencePlan again"
                )

    def _reference_inputs(
        self,
        package: ProductionPackage,
        root: Path,
        timed: TimedAssetPresencePlan,
        plan: dict[str, Any],
        target: SuitabilityReviewTarget,
    ) -> tuple[OpeningReferenceInput, ...]:
        raw = plan.get("references")
        if not isinstance(raw, list):
            raise ShotOpeningPreparationError("Invalid supporting ReferencePlan")
        by_id: dict[str, dict[str, Any]] = {}
        for item in raw:
            record = _mapping(item)
            identity = _text(record.get("reference_id"))
            if not identity or identity in by_id:
                raise ShotOpeningPreparationError(
                    "Invalid or duplicate governed reference identity"
                )
            by_id[identity] = record
        # Use current package canonical resolutions, not arbitrary images from
        # an old ReferencePlan or an opening candidate relabelled as canonical.
        candidates = {
            (candidate.asset_id.upper(), Path(candidate.source_path).resolve()): candidate
            for candidate in self.reference_authoring.candidates_for_package(package)
        }
        result: dict[str, OpeningReferenceInput] = {}
        for presence in timed.active_at(0):
            asset_id = presence.asset_id.upper()
            if not presence.canonical_reference_ids:
                raise ShotOpeningPreparationError(
                    f"Assign reviewed canonical reference IDs to frame-zero asset {asset_id}"
                )
            for identity in presence.canonical_reference_ids:
                record = by_id.get(identity, {})
                if (
                    _text(record.get("asset_id")).upper() != asset_id
                    or _text(record.get("canonical_source_id")).upper() != asset_id
                    or record.get("role") in _FRAME_ROLES
                    or record.get("reference_class") not in _CANONICAL_CLASSES
                    or record.get("provider_ready") is not True
                    or target.profile_id not in (record.get("provider_profiles") or ())
                ):
                    raise ShotOpeningPreparationError(
                        f"Frame-zero asset {asset_id} lacks reviewed canonical input {identity}"
                    )
                path = project_file(root, _text(record.get("source_path")))
                candidate = candidates.get((asset_id, path))
                checksum = _text(record.get("file_checksum")).lower()
                if candidate is None or not checksum or candidate.file_checksum != checksum:
                    raise ShotOpeningPreparationError(
                        f"Canonical reference is changed or no longer governed: {identity}"
                    )
                width, height = record.get("width"), record.get("height")
                if type(width) is not int or type(height) is not int or width <= 0 or height <= 0:
                    raise ShotOpeningPreparationError("Invalid reviewed reference geometry")
                ref = OpeningReferenceInput(
                    identity, asset_id, path.relative_to(root).as_posix(), checksum, width, height
                )
                ref.read_verified(root)
                result[identity] = ref
        return tuple(sorted(result.values(), key=lambda item: (item.asset_id, item.reference_id)))
