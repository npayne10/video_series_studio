"""MASTER-conditioned derived production-reference generation."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Protocol

from vscs.application.caps.reference_library import ReferenceLibraryService
from vscs.application.caps.reference_service import CanonicalReferenceService
from vscs.application.caps.reference_templates import CategoryReferenceTemplateService
from vscs.domain.caps import (
    CanonicalReference,
    CanonicalReferenceCreate,
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    CanonicalReferenceType,
    CanonicalReferenceView,
    ReferenceCoverage,
)
from vscs.domain.caps.reference_library import ReferenceLibraryEntry


class DerivedReferenceGenerationError(RuntimeError):
    """Raised when a governed derived reference cannot be generated."""


@dataclass(frozen=True, slots=True)
class DerivedReferenceRequest:
    """One provider-neutral, MASTER-conditioned generation request."""

    asset_id: str
    title: str
    view: CanonicalReferenceView
    master_path: Path
    prompt: str
    negative_prompt: str
    width: int = 1280
    height: int = 720
    seed: int = 0
    project_directory: Path | None = None
    progress_callback: Callable[[str], None] | None = None
    orientation: str = ""


@dataclass(frozen=True, slots=True)
class GeneratedDerivedReference:
    """One generated image payload returned by a provider plugin."""

    filename: str
    content: bytes
    media_type: str
    provider_name: str
    model: str = ""
    seed: int = 0
    provenance: dict[str, object] = field(default_factory=dict)


class DerivedReferenceGenerator(Protocol):
    """Provider contract; implementations must use request.master_path as visual authority."""

    @property
    def name(self) -> str:
        """Human-readable provider name."""

    @property
    def production_capable(self) -> bool:
        """Whether outputs may be considered production-generation candidates."""

    def generate(self, request: DerivedReferenceRequest) -> GeneratedDerivedReference:
        """Generate one requested view using the MASTER reference as input."""


class DerivedReferenceGeneratorRegistry:
    """Small plugin-style registry for replaceable image-generation providers."""

    def __init__(self) -> None:
        self._providers: dict[str, DerivedReferenceGenerator] = {}

    def register(self, provider: DerivedReferenceGenerator) -> None:
        name = provider.name.strip()
        if not name:
            raise ValueError("Derived reference provider name is required")
        self._providers[name] = provider

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))

    def require(self, name: str) -> DerivedReferenceGenerator:
        try:
            return self._providers[name]
        except KeyError as exc:
            raise DerivedReferenceGenerationError(
                f"Derived reference generator is not registered: {name}"
            ) from exc


class DerivedReferenceGenerationService:
    """Generate governed Candidate views that trace directly to the locked MASTER."""

    def __init__(
        self,
        references: CanonicalReferenceService,
        library: ReferenceLibraryService,
        providers: DerivedReferenceGeneratorRegistry,
        templates: CategoryReferenceTemplateService | None = None,
    ) -> None:
        self.references = references
        self.library = library
        self.providers = providers
        self.templates = templates or CategoryReferenceTemplateService(references, library)

    def coverage(self, asset_id: str) -> ReferenceCoverage:
        """Return category-template coverage for the active CAP reference set."""
        return self.templates.coverage(asset_id)

    def master_authority_state(self, asset_id: str) -> tuple[bool, str]:
        """Read-only UI gate; never invoke a provider to determine MASTER status."""
        try:
            self._resolve_locked_master(asset_id)
        except DerivedReferenceGenerationError as exc:
            return False, str(exc)
        return True, "Approved, locked MASTER and reference record agree"

    def _resolve_locked_master(
        self, asset_id: str
    ) -> tuple[
        Path,
        tuple[ReferenceLibraryEntry, ...],
        ReferenceLibraryEntry,
        CanonicalReference,
        Path,
    ]:
        project = self.references.caps.assets.projects.project_directory
        if project is None:
            raise DerivedReferenceGenerationError("Open a project before generating references")
        project = project.resolve(strict=False)
        entries = self.library.list_for_cap(asset_id)
        master = next(
            (
                entry
                for entry in entries
                if entry.family is CanonicalReferenceFamily.MASTER
                and entry.lifecycle is CanonicalReferenceLifecycle.LOCKED
            ),
            None,
        )
        if master is None:
            raise DerivedReferenceGenerationError(
                "A locked MASTER is required before derived references can be generated"
            )
        master_record = self.references.get(master.reference_record_id)
        if (
            master_record.status is not CanonicalReferenceStatus.APPROVED
            or not master_record.locked
            or master_record.role is not CanonicalReferenceRole.PRIMARY
        ):
            raise DerivedReferenceGenerationError(
                "Locked MASTER authority mismatch between the reference library and the "
                "canonical reference record; review the MASTER in Assets before generation"
            )
        master_path = (project / master_record.file_path).resolve(strict=False)
        if not master_path.exists() or not master_path.is_file():
            raise DerivedReferenceGenerationError(
                f"MASTER reference file does not exist: {master_record.file_path}"
            )
        if (
            master.source_sha256
            and sha256(master_path.read_bytes()).hexdigest() != master.source_sha256
        ):
            raise DerivedReferenceGenerationError("Locked MASTER source hash mismatch")
        return project, entries, master, master_record, master_path

    def generate_missing_required(
        self,
        asset_id: str,
        *,
        provider_name: str,
        actor: str = "Derived Reference Generation",
        width: int = 1280,
        height: int = 720,
        seed: int = 0,
        progress_callback: Callable[[str], None] | None = None,
    ) -> tuple[int, ...]:
        """Generate every currently missing required derived view for the asset category."""
        coverage = self.coverage(asset_id)
        if CanonicalReferenceView.MASTER in coverage.missing_required:
            raise DerivedReferenceGenerationError(
                "The category template requires a MASTER reference. Attach and lock the approved "
                "ChatGPT MASTER before generating derived views."
            )
        views = self.templates.missing_required_views(asset_id)
        if not views:
            return ()
        return self.generate(
            asset_id,
            views,
            provider_name=provider_name,
            actor=actor,
            width=width,
            height=height,
            seed=seed,
            progress_callback=progress_callback,
        )

    def generate(
        self,
        asset_id: str,
        views: tuple[CanonicalReferenceView, ...],
        *,
        provider_name: str,
        actor: str = "Derived Reference Generation",
        width: int = 1280,
        height: int = 720,
        seed: int = 0,
        progress_callback: Callable[[str], None] | None = None,
        orientation: str = "",
        expected_master: tuple[str, str] | None = None,
        assert_source_current: Callable[[], None] | None = None,
        shot_scope: tuple[str, str] | None = None,
    ) -> tuple[int, ...]:
        """Generate selected views and register every output as a derived Candidate."""
        normalized_views = tuple(dict.fromkeys(views))
        if not normalized_views:
            raise DerivedReferenceGenerationError("Select at least one production reference view")
        if CanonicalReferenceView.MASTER in normalized_views:
            raise DerivedReferenceGenerationError("MASTER cannot be generated as a derived view")

        if orientation:
            if normalized_views != (CanonicalReferenceView.PRIMARY_THREE_QUARTER,):
                raise DerivedReferenceGenerationError(
                    "Select one three-quarter view for orientation"
                )
            self._orientation_prompt(orientation)
            if expected_master is None or assert_source_current is None or shot_scope is None:
                raise DerivedReferenceGenerationError(
                    "Oriented generation requires reviewed shot evidence"
                )
            if not all(shot_scope):
                raise DerivedReferenceGenerationError(
                    "Shot identity and evidence fingerprint required"
                )
            assert_source_current()
        provider = self.providers.require(provider_name)
        if orientation and not provider.production_capable:
            raise DerivedReferenceGenerationError(
                "Oriented production view requires a real image provider"
            )
        cap = self.references.caps.get(asset_id)
        project, entries, master, master_record, master_path = self._resolve_locked_master(asset_id)

        master_hash = sha256(master_path.read_bytes()).hexdigest() if orientation else ""
        if expected_master is not None and expected_master != (master.reference_id, master_hash):
            raise DerivedReferenceGenerationError("Reviewed MASTER changed before generation")

        existing_views = {
            entry.view
            for entry in entries
            if (not orientation or entry.orientation == orientation)
            and entry.lifecycle
            not in {
                CanonicalReferenceLifecycle.ARCHIVED,
                CanonicalReferenceLifecycle.REJECTED,
            }
        }
        duplicates = tuple(view for view in normalized_views if view in existing_views)
        if duplicates:
            labels = ", ".join(view.value for view in duplicates)
            raise DerivedReferenceGenerationError(
                f"Active derived references already exist for: {labels}. Archive or reject them first."
            )

        image_root = project / "Canonical Assets" / asset_id.upper() / "Images" / "Derived"
        image_root.mkdir(parents=True, exist_ok=True)
        created_ids: list[int] = []
        for offset, view in enumerate(normalized_views):
            previous = [
                entry
                for entry in entries
                if entry.view is view
                and entry.orientation == orientation
                and entry.lifecycle
                in {
                    CanonicalReferenceLifecycle.REJECTED,
                    CanonicalReferenceLifecycle.ARCHIVED,
                }
            ]
            predecessor = previous[-1] if previous else None
            predecessor_hash = ""
            if predecessor is not None:
                prior_record = self.references.get(predecessor.reference_record_id)
                prior_file = (project / prior_record.file_path).resolve(strict=False)
                if prior_file.is_file():
                    predecessor_hash = sha256(prior_file.read_bytes()).hexdigest()
            isolated_description, excluded_context = self._isolated_description(
                cap.canonical_description
            )
            isolated_visual, excluded_visual = self._isolated_description(cap.visual_identity)
            request = DerivedReferenceRequest(
                asset_id=asset_id.upper(),
                title=cap.title,
                view=view,
                master_path=master_path,
                prompt=self._prompt(isolated_description, isolated_visual, view, orientation),
                negative_prompt=self._negative_prompt(),
                width=width,
                height=height,
                seed=seed + offset,
                project_directory=project,
                progress_callback=progress_callback,
                orientation=orientation,
            )
            if progress_callback is not None:
                progress_callback(f"Starting {view.value} with {provider.name}")
            generated = provider.generate(request)
            if orientation:
                from vscs.application.caps.openai_master_candidates import image_format

                if image_format(generated.content) != "PNG":
                    raise DerivedReferenceGenerationError("Oriented output must be a valid PNG")
                if assert_source_current is not None:
                    assert_source_current()
                _, current_entries, current_master, _, current_path = self._resolve_locked_master(
                    asset_id
                )
                if (
                    current_master.reference_id != master.reference_id
                    or sha256(current_path.read_bytes()).hexdigest() != master_hash
                    or any(
                        entry.view is view
                        and entry.orientation == orientation
                        and entry.lifecycle
                        not in {
                            CanonicalReferenceLifecycle.ARCHIVED,
                            CanonicalReferenceLifecycle.REJECTED,
                        }
                        for entry in current_entries
                    )
                ):
                    raise DerivedReferenceGenerationError(
                        "Source or target changed during generation"
                    )
            suffix = Path(generated.filename).suffix or ".png"
            destination = self._destination(image_root, view, suffix)
            destination.write_bytes(generated.content)
            relative_path = destination.relative_to(project)
            family = self._family(view)
            reference = self.references.create(
                asset_id,
                CanonicalReferenceCreate(
                    cap_id=cap.id,
                    reference_type=CanonicalReferenceType.IMAGE,
                    role=CanonicalReferenceRole.SUPPLEMENTARY,
                    title=f"{cap.title} — {orientation.title() or self._label(view)}",
                    file_path=relative_path,
                    description=request.prompt,
                    notes=(
                        "VSCS derived production reference\n"
                        f"Provider: {generated.provider_name}\n"
                        f"Model: {generated.model or 'unspecified'}\n"
                        f"MASTER: {master.reference_id}\n"
                        f"View: {view.value}\n"
                        f"Requested orientation: {orientation or 'unspecified'}\n"
                        f"MASTER SHA-256: {master_hash or 'not recorded'}\n"
                        f"Shot scope: {shot_scope[0] if shot_scope else 'category template'}\n"
                        f"Reviewed evidence: {shot_scope[1] if shot_scope else 'not applicable'}\n"
                        f"Supersedes reference: {predecessor.reference_id if predecessor else 'none'}\n"
                        f"Previous image SHA-256: {predecessor_hash or 'none'}\n"
                        f"Seed: {generated.seed}\n"
                        "Prompt scope: isolated asset, context excluded from provider input\n"
                        "Excluded scene context: "
                        f"{' | '.join((*excluded_context, *excluded_visual)) or 'none'}\n"
                        f"Production capable provider: {provider.production_capable}"
                        f"\nProvider provenance: {json.dumps(generated.provenance, sort_keys=True)}"
                    ),
                    version=master_record.version,
                ),
            )
            self.references.mark_candidate(reference.id)
            self.library.register_derived(
                asset_id,
                reference.id,
                family=family,
                view=view,
                generator=generated.provider_name,
                orientation=orientation,
                actor=actor,
                note=(
                    f"Generated {orientation or view.value} from locked MASTER {master.reference_id}"
                ),
            )
            created_ids.append(reference.id)
            if progress_callback is not None:
                progress_callback(f"Registered {view.value} Candidate {reference.id}")
        return tuple(created_ids)

    def register_qualified_candidate(
        self,
        asset_id: str,
        view: CanonicalReferenceView,
        *,
        output_path: Path,
        master_reference_id: str,
        master_sha256: str,
        qualification_id: str,
        provider_name: str,
        seed: int,
        sampling_mode: str = "fast",
        actor: str = "Multiple-angle qualification",
    ) -> int:
        """Adopt a reconciled output as Candidate, never as an approved reference.

        The caller must first verify the provider result and create its durable
        audit record. This method rechecks MASTER and view authority at commit.
        """
        cap = self.references.caps.get(asset_id)
        project, entries, master, master_record, master_path = self._resolve_locked_master(asset_id)
        if (
            master.reference_id != master_reference_id
            or sha256(master_path.read_bytes()).hexdigest() != master_sha256
        ):
            raise DerivedReferenceGenerationError("MASTER changed before Candidate registration")
        if any(
            entry.view is view
            and entry.lifecycle
            not in {CanonicalReferenceLifecycle.REJECTED, CanonicalReferenceLifecycle.ARCHIVED}
            for entry in entries
        ):
            raise DerivedReferenceGenerationError(
                "Active production view blocks Candidate registration"
            )
        image_root = (
            project / "Canonical Assets" / asset_id.upper() / "Images" / "Derived"
        ).resolve()
        path = output_path.resolve(strict=True)
        if not path.is_relative_to(image_root) or path.suffix.lower() != ".png":
            raise DerivedReferenceGenerationError(
                "Qualified output is outside managed Derived images"
            )
        if not path.is_file() or not path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
            raise DerivedReferenceGenerationError("Qualified output is not a PNG image")
        if (
            not qualification_id
            or path.name != f"{view.value}_qualification_{qualification_id}.png"
        ):
            raise DerivedReferenceGenerationError(
                "Qualification output filename does not match view"
            )
        reference = self.references.create(
            asset_id,
            CanonicalReferenceCreate(
                cap_id=cap.id,
                reference_type=CanonicalReferenceType.IMAGE,
                role=CanonicalReferenceRole.SUPPLEMENTARY,
                title=f"{cap.title} — {self._label(view)}",
                file_path=path.relative_to(project),
                description=self._prompt(
                    self._isolated_description(cap.canonical_description)[0],
                    self._isolated_description(cap.visual_identity)[0],
                    view,
                ),
                notes=(
                    f"VSCS multiple-angle qualified Candidate\nProvider: {provider_name}\n"
                    f"MASTER: {master_reference_id}\nMASTER SHA-256: {master_sha256}\n"
                    f"Qualification: {qualification_id}\nOutput SHA-256: {sha256(path.read_bytes()).hexdigest()}\n"
                    f"View: {view.value}\nSeed: {seed}\nSampling mode: {sampling_mode}\n"
                    "Human QC and approval required"
                ),
                version=master_record.version,
            ),
        )
        self.references.mark_candidate(reference.id)
        self.library.register_derived(
            asset_id,
            reference.id,
            family=self._family(view),
            view=view,
            generator=provider_name,
            actor=actor,
            note=f"Qualified {qualification_id} from locked MASTER {master_reference_id}; Candidate only",
        )
        return reference.id

    @staticmethod
    def _isolated_description(description: str) -> tuple[str, tuple[str, ...]]:
        """Exclude explicit scene relationships without modifying the persisted CAP.

        The exclusion is sentence-based and audit-visible, not an AI rewrite.
        No removed content is sent to the provider as a negative prompt either.
        """
        contextual = re.compile(
            r"\b(?:beside|alongside|next to|adjacent to|nearby|opposite|"
            r"surrounded by|located in|located within|aboard|"
            r"physically separate from|in the same room)\b",
            flags=re.IGNORECASE,
        )
        external = re.compile(
            r"\b(?:workstation|inspection bay|vessel|spaceship|room|"
            r"surroundings|environment|scene|background)\b",
            flags=re.IGNORECASE,
        )
        sentences = tuple(
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", description.strip())
            if sentence.strip()
        )
        excluded = tuple(
            sentence
            for sentence in sentences
            if contextual.search(sentence) and external.search(sentence)
        )
        kept = tuple(sentence for sentence in sentences if sentence not in excluded)
        return (
            " ".join(kept) or "Preserve the canonical asset visible in the MASTER image.",
            excluded,
        )

    @staticmethod
    def _orientation_prompt(orientation: str) -> str:
        sides = {
            "front-left": ("front", "left", "right"),
            "front-right": ("front", "right", "left"),
            "rear-left": ("rear", "left", "right"),
            "rear-right": ("rear", "right", "left"),
        }
        if orientation not in sides:
            raise DerivedReferenceGenerationError("Unsupported explicit three-quarter orientation")
        face, side, opposite = sides[orientation]
        return (
            f"Three-quarter {orientation} view: show the {face} face and the asset's own "
            f"{side} side together, not the {opposite} side. Camera at roughly 45 degrees "
            "to the visible main face, horizontal optical axis. Do not mirror the asset "
            "or relocate components to make hidden features visible. Preserve all reviewed "
            "features; do not invent unreviewed details on newly visible surfaces."
        )

    @staticmethod
    def _prompt(
        description: str, visual_identity: str, view: CanonicalReferenceView, orientation: str = ""
    ) -> str:
        label = DerivedReferenceGenerationService._label(view)
        visual = (
            visual_identity.strip() or "Preserve every visible canonical feature from the MASTER."
        )
        viewpoints = {
            CanonicalReferenceView.FRONT: (
                "Strict straight-on frontal elevation, camera centred on the front face, "
                "perpendicular to its plane, optical axis horizontal and camera height "
                "aligned with the front worktop edge (not elevated above it). "
                "Do not tilt the camera downward. Show the worktop as a thin horizontal "
                "edge, not a broad top plane. No overhead perspective, no three-quarter "
                "angle, visible side face or visible upper worktop surface."
            ),
            CanonicalReferenceView.REAR: (
                "Strict straight-on rear elevation, centred and perpendicular to the back; "
                "no front face, three-quarter angle or visible top surface."
            ),
            CanonicalReferenceView.LEFT: (
                "Strict straight-on view of the asset's own left side, perpendicular to "
                "that side; no front or rear three-quarter angle."
            ),
            CanonicalReferenceView.RIGHT: (
                "Strict straight-on view of the asset's own right side, perpendicular to "
                "that side; no front or rear three-quarter angle."
            ),
        }
        camera = (
            DerivedReferenceGenerationService._orientation_prompt(orientation)
            if orientation
            else viewpoints.get(view, f"Show only the specified {label} viewpoint.")
        )
        return (
            f"Using the supplied MASTER image as the absolute visual identity authority, create a "
            f"canonical {label} production reference of the exact same asset. Do not redesign, "
            f"restyle, add, remove, or reinterpret canonical features. Preserve geometry, "
            f"proportions, materials, colours, markings and identity exactly. Asset canon: "
            f"{description.strip()} Visual identity: {visual} Requested viewpoint only: {label}. "
            f"Camera and orientation requirement: {camera} "
            f"Neutral production-reference presentation, no dramatic action or scene context."
        )

    @staticmethod
    def _negative_prompt() -> str:
        return (
            "redesign, alternate asset, changed proportions, changed colours, changed markings, "
            "extra components, missing components, text overlays, cinematic action, identity drift"
        )

    @staticmethod
    def _label(view: CanonicalReferenceView) -> str:
        return view.value.replace("_", " ").title()

    @staticmethod
    def _family(view: CanonicalReferenceView) -> CanonicalReferenceFamily:
        if view is CanonicalReferenceView.DETAIL:
            return CanonicalReferenceFamily.DETAIL
        if view is CanonicalReferenceView.INTERIOR:
            return CanonicalReferenceFamily.INTERIOR
        if view is CanonicalReferenceView.VARIANT:
            return CanonicalReferenceFamily.VARIANT
        return CanonicalReferenceFamily.PRODUCTION_VIEW

    @staticmethod
    def _destination(root: Path, view: CanonicalReferenceView, suffix: str) -> Path:
        base = root / f"{view.value}{suffix.lower()}"
        if not base.exists():
            return base
        counter = 2
        while True:
            candidate = root / f"{view.value}_{counter}{suffix.lower()}"
            if not candidate.exists():
                return candidate
            counter += 1
