"""AP2-OPEN-02: read-only still-image intent from reviewed opening authority.

Neither preparation nor a successful technical check approves an opening frame.
The existing Reference Suitability/ReferencePlan remains the approval authority.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from vscs.application.cinematic_reveal import formation_end, opening_intent
from vscs.application.governed_reference_plan_source import GovernedReferencePlanSource
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
    SuitabilityReviewTarget,
)
from vscs.application.production_package import ProductionPackage, ProductionPackageService
from vscs.application.timed_asset_presence import TimedAssetPresencePlan
from vscs.domain.camera_height import relative_height_text

_POLICY = "AP2-OPEN-02-v2"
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


def _prompt_value(value: object) -> str:
    """Render governed values as readable instructions without adding creative intent."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "; ".join(part for item in value if (part := _prompt_value(item)))
    if isinstance(value, dict):
        return "; ".join(
            f"{key.replace('_', ' ')}: {part}"
            for key, item in sorted(value.items())
            if (part := _prompt_value(item))
        )
    return ""


def _prompt_fields(values: dict[str, Any]) -> list[str]:
    return [
        f"- {key.replace('_', ' ').capitalize()}: {rendered}"
        for key, value in values.items()
        if (rendered := _prompt_value(value))
    ]


_SHIP_SECTION = re.compile(
    r"^\s*(Defensive Systems|Dimensions|Hull|Interior Relationships|Markings|Mission Role|"
    r"Propulsion|Registry|Silhouette|Reviewed legacy design intent)\s*:\s*",
    re.IGNORECASE,
)


def _exterior_identity(source: str) -> str:
    """Project labelled CAP sections for a ship exterior without editing the CAP."""
    visible: list[str] = []
    include = True
    for raw in source.splitlines():
        line = raw.strip()
        section = _SHIP_SECTION.match(line)
        if section:
            label = section[1].casefold()
            include = label in {"hull", "markings", "propulsion", "silhouette"}
            line = line[section.end() :].strip()
            if label == "hull":
                line = line.replace("HAdvanced ceramic", "Advanced ceramic")
        if line.casefold() in {"manoeuvring thrusters:", "maneuvering thrusters:", "jump system:"}:
            include = False
        if line.startswith("Verify readable registry markings when required for close-up shots"):
            continue
        if include and line and line not in visible:
            visible.append(line)
    return "\n".join(visible)


def orbital_layout(intent: dict[str, Any], camera: dict[str, Any]) -> list[str]:
    """Resolve only a single named ship approaching a named planet at frame zero."""
    assets = intent["opening_assets"]
    ships = [a for a in assets if a.get("category") == "ship"]
    planets = [a for a in assets if a.get("category") == "planet"]
    guidance = [
        "Preserve hull proportions and the governed orbital attitude. Derive screen placement "
        "from the shot. Never mirror a reference, reverse markings or invent hull lettering."
    ]
    if len(ships) != 1 or len(planets) != 1:
        return guidance
    ship, planet = _text(ships[0].get("name")), _text(planets[0].get("name"))
    state = _text(intent.get("opening_state"))
    composition = _text(camera.get("composition"))
    if (
        not ship
        or not planet
        or not re.search(
            rf"\b{re.escape(ship)}\s+(?:is\s+)?(?:already\s+)?approaching\s+{re.escape(planet)}\b",
            state,
            re.I,
        )
    ):
        return guidance
    ahead = re.search(
        rf"\b(?P<distance>distant\s+)?{re.escape(planet)}\s+ahead\s+(?:on|to)\s+(?:the\s+)?(left|right)\b",
        composition,
        re.I,
    )
    if not ahead:
        if re.search(r"\bahead\b", composition, re.I):
            raise ShotOpeningPreparationError(
                "Ambiguous orbital approach. Review the destination side in Camera composition."
            )
        return guidance
    side = ahead[2].lower()
    aft = "left" if side == "right" else "right"
    direction = _text(camera.get("screen_direction"))
    evidence = " ".join(
        [
            state,
            composition,
            _text(camera.get("continuity_notes")),
            _prompt_value(camera.get("camera_constraints")),
            _prompt_value(intent.get("constraints")),
            _text(_mapping(intent.get("environment")).get("environmental_motion")),
        ]
    )
    if direction != f"{aft}_to_{side}" or re.search(
        rf"\b(?:{re.escape(planet)} ahead (?:on|to) (?:the )?{aft}|{side}[-_ ]to[-_ ]{aft}|"
        rf"(?:bow|nose)\s+(?:(?:points?|faces?|facing|pointing)\s+)?"
        rf"(?:(?:to|on|screen)\s+)?(?:the\s+)?{aft}|stern[- ]first|backwards?|reversing)\b",
        evidence,
        re.I,
    ):
        raise ShotOpeningPreparationError(
            "Unresolved orbital heading. Check opening state, bow direction, destination "
            "and Camera screen direction before generating."
        )
    guidance.append(
        f"Frame zero: {ship} approaches {planet} bow first. Show the bow pointing screen "
        f"{side} toward {planet}, stern and rear engines on the {aft}. Use a true 3D view. "
        "The MASTER supplies hull identity, not the screen heading."
    )
    if (
        ahead["distance"]
        and camera.get("shot_size") in {"wide", "extreme_wide"}
        and not re.search(r"\b(?:crop\w*|partial\w*|occlud\w*|out of frame)\b", evidence, re.I)
    ):
        guidance.append(
            f"Show distant {planet} as a small, clearly legible full disc on the {side}, "
            "with space around its entire limb. Match the planet reference geography and colours."
        )
    return guidance


def _opening_prompt(
    intent: dict[str, Any],
    target: SuitabilityReviewTarget,
    opening_ids: tuple[str, ...],
    later_ids: tuple[str, ...],
) -> str:
    """Keep physical state, camera viewpoint and reference functions distinct."""
    camera = _mapping(intent["camera"])
    relative = relative_height_text(camera)
    orbital = any(a.get("category") == "ship" for a in intent["opening_assets"]) and _mapping(
        intent["environment"]
    ).get("environment_context") in {
        "orbital_space",
        "deep_space",
    }
    physical = (
        orbital_layout(intent, camera)
        if orbital
        else [
            "Preserve the reviewed subject orientation, support/contact with the surface and "
            "physical state. If the Shot does not explicitly change the subject pose, preserve "
            "the support pose consistently shown by its approved canonical references. "
            "Do not reorient a subject solely to achieve a camera angle.",
        ]
    )
    lines = [
        f"Create ONE cinematic still of the exact frame-zero composition, "
        f"{target.width}x{target.height}.",
        "GOVERNED FRAME-ZERO PHYSICAL STATE:",
        f"- Opening state: {intent['opening_state']}",
        *physical,
        "GOVERNED CAMERA COMPOSITION:",
        *([f"Position the camera {relative}."] if relative else []),
        *_prompt_fields(
            {
                key: camera[key]
                for key in ("composition", "camera_constraints", "continuity_notes")
                if key in camera
            }
        ),
        "The specific governed composition and viewpoint instructions take precedence over "
        "coarse shot-size/angle labels. Position the camera relative to the subject; do not "
        "rotate, tilt, lay down or stand up the subject to simulate that viewpoint. "
        "Keep the governed framing and required margins. Do not change viewpoint merely "
        "to expose an occluded component.",
        *_prompt_fields(
            {
                key: value
                for key, value in camera.items()
                if key not in {"composition", "camera_constraints", "continuity_notes"}
            }
        ),
        "PRESERVE CANONICAL ASSET IDENTITY:",
        "Use references as identity and reviewed appearance evidence, not as a replacement "
        "for the governed Shot composition. Preserve dimensions, geometry, materials, colours, "
        "markings and component placement. Features naturally occluded by the governed "
        "viewpoint stay occluded; do not relocate them or redesign the asset.",
        f"- Present asset IDs: {', '.join(opening_ids)}.",
    ]
    for asset in intent["opening_assets"]:
        if orbital and asset.get("category") == "ship":
            asset = {
                **asset,
                "visual_identity": _exterior_identity(_text(asset.get("visual_identity"))),
            }
        lines.extend(_prompt_fields(asset))
    lines.append("REFERENCE INPUT ORDER (as supplied to the image model):")
    for index, reference in enumerate(intent["reference_evidence"], start=1):
        purpose = (
            "canonical MASTER: authoritative asset identity"
            if reference["reference_class"] == "canonical_master"
            else "approved derivative: supporting appearance and reviewed framing evidence "
            "where consistent with the governed camera composition"
        )
        framing = reference["framing_type"]
        lines.append(
            f"- Image {index} = {reference['asset_id']} ({reference['reference_id']}): "
            f"{purpose}" + (f"; reviewed framing: {framing}." if framing else ".")
        )
    lines.extend(
        [
            "GOVERNED LIGHTING:",
            *_prompt_fields(_mapping(intent["lighting"])),
            "GOVERNED ENVIRONMENT:",
            *_prompt_fields(_mapping(intent["environment"])),
            "GOVERNED SHOT INTENT AND CONSTRAINTS (frame zero only):",
            *_prompt_fields(
                {"objective": intent["objective"], "constraints": intent["constraints"]}
            ),
            f"Excluded later asset IDs: {', '.join(later_ids) or 'none'}.",
            "Show only the opening state. Do not depict later motion or events, invent people, "
            "props, text, environmental details or screen content.",
        ]
    )
    return "\n".join(lines)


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
        asset_records = {
            _text(_production(asset).get("asset_id")).upper(): asset for asset in package.assets
        }
        views = {asset_id: _production(asset) for asset_id, asset in asset_records.items()}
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
        opening_state = (
            _text(continuity.get("opening_state"))
            or _text(continuity.get("effective_opening_state"))
            or _text(_production(package.action_performance).get("opening_state"))
            or _text(package.action_performance.get("opening_state"))
        )
        if not opening_state:
            raise ShotOpeningPreparationError("Reviewed opening state is required")
        camera = _production(package.camera)
        lighting = _production(package.lighting)
        environment = _production(package.environment)

        reviewed = {
            _text(record.get("reference_id")): record
            for record in plan["references"]
            if isinstance(record, dict)
        }
        opening_assets = []
        for asset_id in opening_ids:
            resolution = _mapping(asset_records[asset_id].get("resolution"))
            asset = _mapping(resolution.get("asset"))
            cap = _mapping(resolution.get("cap"))
            opening_assets.append(
                {
                    "asset_id": asset_id,
                    "name": _text(asset.get("name")),
                    "category": _text(views[asset_id].get("category")),
                    "role": _text(views[asset_id].get("role")),
                    "requirement": _text(views[asset_id].get("requirement")),
                    "canonical_description": _text(cap.get("canonical_description")),
                    "visual_identity": _text(cap.get("visual_identity")),
                }
            )

        # Capture relevant source content, not the whole derived package ID:
        # approving a start frame/UPD must not self-invalidate a candidate.
        intent: dict[str, Any] = {
            "objective": _text(package.shot.get("production_objective")),
            "opening_state": opening_state,
            "opening_assets": opening_assets,
            "reference_evidence": [
                {
                    "reference_id": ref.reference_id,
                    "asset_id": ref.asset_id,
                    "reference_class": reviewed[ref.reference_id]["reference_class"],
                    "framing_type": _text(
                        _mapping(reviewed[ref.reference_id].get("coverage")).get("framing_type")
                    ),
                    "coverage": _mapping(reviewed[ref.reference_id].get("coverage")),
                }
                for ref in references
            ],
            "camera": {
                key: camera[key]
                for key in (
                    "shot_size",
                    "angle",
                    "lens_family",
                    "focal_length_mm",
                    "camera_height_m",
                    "camera_height_frame",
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
        try:
            intent = opening_intent(intent, timed, package.assets)
        except ValueError as exc:
            raise ShotOpeningPreparationError(str(exc)) from exc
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
        hidden_groups = {
            row.asset_id.upper() for row in timed.presences if formation_end(row) is not None
        }
        prompt = _opening_prompt(
            intent, target, opening_ids, tuple(key for key in later_ids if key not in hidden_groups)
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
