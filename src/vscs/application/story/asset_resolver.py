"""Governed Shot-to-Asset resolution for Phase 19.3.4."""

from __future__ import annotations

import hashlib
import json
import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from vscs.application.asset_resolution import (
    AssetBrowserFilter,
    AssetBrowserService,
    AssetResolutionRequest,
    AssetResolutionResult,
    AssetResolutionService,
    AssetResolutionStatus,
)
from vscs.application.projects import ProjectNotOpenError, ProjectService
from vscs.domain.assets import AssetCategory, AssetStatus
from vscs.domain.assets.environment_context import associated_planet, transit_assessment
from vscs.domain.caps import ProductionProjection

from .shot_planning import GovernedShotPlanningService, ShotPlan

_VESSEL_WORDS = frozenset(
    word + suffix
    for word in (
        "ship",
        "vessel",
        "warship",
        "battleship",
        "fleet",
        "cruiser",
        "destroyer",
        "frigate",
        "carrier",
    )
    for suffix in ("", "s")
)


class GovernedAssetResolutionError(RuntimeError):
    """Raised when governed Shot asset resolution cannot be processed safely."""


class ShotAssetInferenceSource(StrEnum):
    """Origin of one proposed Shot asset requirement."""

    DETERMINISTIC = "deterministic"
    CANONICAL_MATCH = "canonical_match"
    AI_SEMANTIC = "ai_semantic"


class ShotAssetVisualScope(StrEnum):
    """Human-reviewed relationship between a Shot and a named project asset.

    A suggestion is never authority. Only a separately persisted review of the
    current governed Shot may exempt a nonvisual requirement from image/CAP gates.
    """

    VISIBLE_ASSET = "visible_asset"
    CAMERA_VIEWPOINT = "camera_viewpoint"
    SETTING_CONTEXT = "setting_context"


@dataclass(frozen=True, slots=True)
class ShotAssetScopeReviewRecord:
    """Historical human decision tied to an explicit governed Shot revision."""

    scope: ShotAssetVisualScope
    reviewed_by: str
    reason: str
    source_evidence: str
    shot_contract_hash: str
    scene_contract_hash: str
    reviewed_at_utc: str


@dataclass(frozen=True, slots=True)
class ShotAssetRequirementProposal:
    """Reviewable proposal; never governed binding authority by itself."""

    proposal_id: str
    shot_id: str
    role: str
    requirement: str
    expected_category: AssetCategory
    matched_asset_id: str = ""
    matched_asset_name: str = ""
    confidence: float = 0.0
    source: ShotAssetInferenceSource = ShotAssetInferenceSource.DETERMINISTIC
    rationale: str = ""
    canonical_status: str = "unresolved"
    suggested_scope: ShotAssetVisualScope = ShotAssetVisualScope.VISIBLE_ASSET
    scope_evidence: str = ""
    scope_diagnostic: str = ""

    @property
    def matched(self) -> bool:
        return bool(self.matched_asset_id)


class ShotAssetSemanticInferenceProvider(ABC):
    """Optional AI boundary for requirements deterministic analysis could not establish."""

    provider_name: str
    model_name: str

    @abstractmethod
    def infer_requirements(
        self,
        *,
        shot: ShotPlan,
        scene_text: str,
        deterministic: tuple[ShotAssetRequirementProposal, ...],
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        """Return proposal-only requirements for unresolved semantic coverage gaps."""


class AssetBindingStatus(StrEnum):
    """Governance state for one Shot asset requirement."""

    DRAFT = "draft"
    READY = "ready"


SPECIALIST_CATEGORIES = frozenset(
    {
        AssetCategory.CAMERA,
        AssetCategory.LIGHTING,
        AssetCategory.REFERENCE,
    }
)

_GENERIC_LOCATION_NAMES = frozenset(
    {
        "bridge",
        "command deck",
        "control room",
        "engineering",
        "engineering bay",
        "hangar",
        "hangar bay",
        "laboratory",
        "lab",
        "medical",
        "observation lounge",
        "quarters",
        "ready room",
    }
)
_GENERIC_LOCATION_SCOPE_NOISE = frozenset(
    {
        "approved",
        "asset",
        "bridge",
        "canonical",
        "command",
        "control",
        "deck",
        "engineered",
        "environment",
        "interior",
        "location",
        "production",
        "room",
        "space",
    }
)


@dataclass(frozen=True, slots=True)
class ShotAssetBinding:
    """One governed production requirement bound to an authoritative project asset."""

    binding_id: str
    shot_id: str
    sequence_number: int
    role: str
    requirement: str
    expected_category: AssetCategory
    asset_id: str = ""
    notes: str = ""
    shot_contract_hash: str = ""
    asset_dependency_hash: str = ""
    cinematic_references: bool = False
    inference_source: ShotAssetInferenceSource | None = None
    status: AssetBindingStatus = AssetBindingStatus.DRAFT
    visual_scope: ShotAssetVisualScope = ShotAssetVisualScope.VISIBLE_ASSET
    scope_reviewed_by: str = ""
    scope_review_reason: str = ""
    scope_source_evidence: str = ""
    scope_shot_hash: str = ""
    scope_review_history: tuple[ShotAssetScopeReviewRecord, ...] = ()


class GovernedAssetResolutionService:
    """Bind Ready governed Shots to approved XPD/CAP production assets."""

    FILE_NAME = "asset_resolutions.json"
    SCHEMA_VERSION = "1.0"

    def __init__(
        self,
        projects: ProjectService,
        shots: GovernedShotPlanningService,
        resolver: AssetResolutionService,
        browser: AssetBrowserService,
        semantic_provider: ShotAssetSemanticInferenceProvider | None = None,
    ) -> None:
        self.projects = projects
        self.shots = shots
        self.resolver = resolver
        self.browser = browser
        self.semantic_provider = semantic_provider

    @property
    def planning_file(self) -> Path:
        """Return the active project's authoritative Shot asset-resolution file."""
        if self.projects.project_directory is None:
            raise ProjectNotOpenError("No VSCS project is currently open")
        return self.projects.project_directory / "planning" / self.FILE_NAME

    def list_bindings(self, *, shot_id: str | None = None) -> tuple[ShotAssetBinding, ...]:
        """Load governed asset bindings in deterministic Shot/sequence order."""
        path = self.planning_file
        if not path.is_file():
            return ()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            bindings = tuple(self._from_dict(item) for item in raw.get("bindings", []))
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise GovernedAssetResolutionError(
                f"Unable to load governed asset resolutions: {exc}"
            ) from exc
        if shot_id is not None:
            normalized = shot_id.strip().upper()
            bindings = tuple(binding for binding in bindings if binding.shot_id == normalized)
        return tuple(
            sorted(
                bindings,
                key=lambda binding: (
                    binding.shot_id,
                    binding.sequence_number,
                    binding.binding_id,
                ),
            )
        )

    def binding(self, binding_id: str) -> ShotAssetBinding | None:
        """Return one governed asset binding by stable identity."""
        normalized = binding_id.strip().upper()
        return next(
            (binding for binding in self.list_bindings() if binding.binding_id == normalized),
            None,
        )

    def next_sequence_number(self, shot_id: str) -> int:
        """Return the next requirement sequence number within one Shot."""
        return (
            max(
                (binding.sequence_number for binding in self.list_bindings(shot_id=shot_id)),
                default=0,
            )
            + 1
        )

    def infer_requirements(
        self,
        shot_id: str,
        *,
        include_ai: bool = True,
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        """Infer reviewable Shot asset requirements without creating governed bindings."""
        shot = self._require_ready_shot(shot_id)
        scene = self.shots.scenes.plan(shot.scene_id)
        scene_text = self._scene_shot_text(shot, scene)
        deterministic = self._deterministic_requirements(shot, scene, scene_text)
        proposals = list(deterministic)

        if (
            include_ai
            and self.semantic_provider is not None
            and self._semantic_inference_needed(shot, deterministic)
        ):
            inferred = self.semantic_provider.infer_requirements(
                shot=shot,
                scene_text=scene_text,
                deterministic=deterministic,
            )
            proposals.extend(
                self._canonicalize_ai_proposal(proposal)
                for proposal in inferred
                if proposal.shot_id.strip().upper() == shot.shot_id
            )

        proposals = list(
            self._enforce_shot_local_character_precedence(
                tuple(proposals),
                shot,
                scene,
            )
        )
        classified = tuple(
            self._suggest_visual_scope(
                self._classify_proposal_role(proposal, shot), shot, scene_text
            )
            for proposal in proposals
        )
        deduplicated = self._deduplicate_proposals(classified)
        without_placeholders = self._suppress_story_placeholders(deduplicated)
        return self._collapse_environment_overlaps(without_placeholders)

    def inferred_reconciliation_counts(
        self,
        shot_id: str,
        proposals: tuple[ShotAssetRequirementProposal, ...],
    ) -> tuple[int, int, int]:
        """Preview create/refresh/retire counts for human-approved inferred authority."""
        shot = self._require_ready_shot(shot_id)
        plan = self._inferred_reconciliation_plan(shot, proposals)
        return (
            len(plan["create"]),
            len(plan["refresh"]),
            len(plan["retire"]),
        )

    def apply_inferred_requirements(
        self,
        shot_id: str,
        proposals: tuple[ShotAssetRequirementProposal, ...],
    ) -> tuple[ShotAssetBinding, ...]:
        """Reconcile human-approved inference into current Draft governed bindings."""
        shot = self._require_ready_shot(shot_id)
        plan = self._inferred_reconciliation_plan(shot, proposals)

        all_bindings = self.list_bindings()
        current_ids = {binding.binding_id for binding in self.list_bindings(shot_id=shot.shot_id)}
        retained_other = [
            binding for binding in all_bindings if binding.binding_id not in current_ids
        ]
        manual = list(plan["manual"])
        refreshed: list[ShotAssetBinding] = []
        for binding, proposal in plan["refresh"]:
            selected_asset = proposal.matched_asset_id.strip().upper()
            same_requirement = (
                binding.role == proposal.role
                and binding.requirement == proposal.requirement
                and binding.expected_category is proposal.expected_category
                and binding.asset_id == selected_asset
                and binding.shot_contract_hash == self._shot_contract_hash(shot)
            )
            refreshed.append(
                replace(
                    binding,
                    role=self._required(proposal.role, "Production role"),
                    requirement=self._required(proposal.requirement, "Asset requirement"),
                    expected_category=proposal.expected_category,
                    asset_id=selected_asset,
                    notes=self._inference_notes(proposal),
                    shot_contract_hash=self._shot_contract_hash(shot),
                    asset_dependency_hash=self._dependency_hash(
                        selected_asset,
                        proposal.expected_category,
                    ),
                    inference_source=proposal.source,
                    status=AssetBindingStatus.DRAFT,
                    visual_scope=(
                        binding.visual_scope
                        if same_requirement
                        else ShotAssetVisualScope.VISIBLE_ASSET
                    ),
                    scope_reviewed_by=binding.scope_reviewed_by if same_requirement else "",
                    scope_review_reason=binding.scope_review_reason if same_requirement else "",
                    scope_source_evidence=(
                        binding.scope_source_evidence if same_requirement else ""
                    ),
                    scope_shot_hash=binding.scope_shot_hash if same_requirement else "",
                )
            )

        unchanged = list(plan["unchanged"])
        occupied_sequences = {
            binding.sequence_number for binding in (*manual, *refreshed, *unchanged)
        }
        next_sequence = max(occupied_sequences, default=0) + 1
        created: list[ShotAssetBinding] = []
        for proposal in plan["create"]:
            while next_sequence in occupied_sequences:
                next_sequence += 1
            selected_asset = proposal.matched_asset_id.strip().upper()
            created.append(
                ShotAssetBinding(
                    binding_id=self._binding_id(shot.shot_id, next_sequence),
                    shot_id=shot.shot_id,
                    sequence_number=next_sequence,
                    role=self._required(proposal.role, "Production role"),
                    requirement=self._required(proposal.requirement, "Asset requirement"),
                    expected_category=proposal.expected_category,
                    asset_id=selected_asset,
                    notes=self._inference_notes(proposal),
                    shot_contract_hash=self._shot_contract_hash(shot),
                    asset_dependency_hash=self._dependency_hash(
                        selected_asset,
                        proposal.expected_category,
                    ),
                    inference_source=proposal.source,
                    status=AssetBindingStatus.DRAFT,
                )
            )
            occupied_sequences.add(next_sequence)
            next_sequence += 1

        self._write(
            (
                *retained_other,
                *manual,
                *unchanged,
                *refreshed,
                *created,
            )
        )
        return (*refreshed, *created)

    def _inferred_reconciliation_plan(
        self,
        shot: ShotPlan,
        proposals: tuple[ShotAssetRequirementProposal, ...],
    ) -> dict[str, Any]:
        """Build a deterministic reconciliation plan without mutating binding authority."""
        validated: list[ShotAssetRequirementProposal] = []
        for proposal in proposals:
            if proposal.shot_id.strip().upper() != shot.shot_id:
                raise GovernedAssetResolutionError(
                    "Asset requirement proposal belongs to another Shot"
                )
            self._validate_category(proposal.expected_category)
            validated.append(proposal)

        existing = self.list_bindings(shot_id=shot.shot_id)
        manual = tuple(binding for binding in existing if binding.inference_source is None)
        inferred = [binding for binding in existing if binding.inference_source is not None]

        manual_keys = {
            (
                binding.expected_category,
                binding.asset_id,
                binding.requirement.casefold(),
            )
            for binding in manual
        }
        remaining_proposals = [
            proposal
            for proposal in validated
            if (
                proposal.expected_category,
                proposal.matched_asset_id.strip().upper(),
                proposal.requirement.casefold(),
            )
            not in manual_keys
        ]

        refresh: list[tuple[ShotAssetBinding, ShotAssetRequirementProposal]] = []
        unchanged: list[ShotAssetBinding] = []
        matched_ids: set[str] = set()
        create: list[ShotAssetRequirementProposal] = []

        for proposal in remaining_proposals:
            identity = self._inferred_identity_for_proposal(proposal)
            binding = next(
                (
                    candidate
                    for candidate in inferred
                    if candidate.binding_id not in matched_ids
                    and self._inferred_identity_for_binding(candidate) == identity
                ),
                None,
            )
            if binding is None:
                create.append(proposal)
                continue
            matched_ids.add(binding.binding_id)
            if self._inferred_binding_matches_current(binding, proposal, shot):
                unchanged.append(binding)
            else:
                refresh.append((binding, proposal))

        # A reviewed nonvisual decision is a retained audit record, even if a
        # later inference stops proposing that asset. It becomes stale rather
        # than being silently retired by a new machine proposal set.
        unmatched = tuple(binding for binding in inferred if binding.binding_id not in matched_ids)
        unchanged.extend(binding for binding in unmatched if binding.scope_reviewed_by)
        retire = tuple(binding for binding in unmatched if not binding.scope_reviewed_by)
        return {
            "manual": manual,
            "unchanged": tuple(unchanged),
            "refresh": tuple(refresh),
            "create": tuple(create),
            "retire": retire,
        }

    @staticmethod
    def _inferred_identity_for_proposal(
        proposal: ShotAssetRequirementProposal,
    ) -> tuple[AssetCategory, str, str, str]:
        asset_id = proposal.matched_asset_id.strip().upper()
        return (
            proposal.expected_category,
            asset_id,
            proposal.role.casefold(),
            "" if asset_id else proposal.requirement.casefold(),
        )

    @staticmethod
    def _inferred_identity_for_binding(
        binding: ShotAssetBinding,
    ) -> tuple[AssetCategory, str, str, str]:
        asset_id = binding.asset_id.strip().upper()
        return (
            binding.expected_category,
            asset_id,
            binding.role.casefold(),
            "" if asset_id else binding.requirement.casefold(),
        )

    def _inferred_binding_matches_current(
        self,
        binding: ShotAssetBinding,
        proposal: ShotAssetRequirementProposal,
        shot: ShotPlan,
    ) -> bool:
        selected_asset = proposal.matched_asset_id.strip().upper()
        return (
            binding.role == proposal.role
            and binding.requirement == proposal.requirement
            and binding.expected_category is proposal.expected_category
            and binding.asset_id == selected_asset
            and binding.notes == self._inference_notes(proposal)
            and binding.shot_contract_hash == self._shot_contract_hash(shot)
            and binding.asset_dependency_hash
            == self._dependency_hash(selected_asset, proposal.expected_category)
            and binding.inference_source is proposal.source
        )

    @staticmethod
    def _inference_notes(proposal: ShotAssetRequirementProposal) -> str:
        return (
            f"Inferred via {proposal.source.value}; confidence "
            f"{proposal.confidence:.2f}. {proposal.rationale}"
        ).strip()

    def story_vessel_mentions(self, shot: ShotPlan) -> dict[str, str]:
        """Read current Story vessel wording for an existing governed Shot."""
        return self._story_vessel_mentions(
            self.shots.scenes.plan(shot.scene_id), self._normalize_text(self._shot_only_text(shot))
        )

    def _story_vessel_mentions(self, scene: Any, shot_text: str) -> dict[str, str]:
        """Join exact Shot vessel phrases to current Story IDs, never to Shot proposal IDs."""
        from vscs.application.automation.canonical_review_state import identity_blocked
        from vscs.application.automation.contracts import (
            AutomationProposalStatus,
            AutomationProposalType,
        )
        from vscs.application.automation.service import AutomationProposalService
        from vscs.application.story_analysis.cache import StoryAnalysisCacheService
        from vscs.application.story_analysis.source_reader import (
            StorySourceReader,
            StorySourceReadError,
        )

        if scene is None or _VESSEL_WORDS.isdisjoint(shot_text.split()):
            return {}
        service = AutomationProposalService(self.projects)
        if not service.proposal_file.is_file():
            return {}
        episodes = self.shots.scenes.episodes
        episode = episodes.plan(scene.episode_id)
        if episode is None:
            return {}
        story = episodes.stories.story(episode.story_id, include_archived=False)
        if story is None:
            return {}
        try:
            revision = StoryAnalysisCacheService.revision(story, StorySourceReader().read(story))
        except StorySourceReadError:
            return {}

        matches: dict[str, set[str]] = {}
        for entry in service.list_proposals():
            data = entry.payload
            asset_id = str(data.get("matched_asset_id", "")).strip()
            if (
                entry.proposal_type is not AutomationProposalType.ASSET
                or entry.status is AutomationProposalStatus.REJECTED
                or entry.provenance.source_story_id != story.story_id
                or entry.provenance.source_revision != revision
                or data.get("resolution_kind") != "existing_canonical_asset"
                or data.get("expected_asset_category") != AssetCategory.SHIP.value
                or data.get("canonical_scope", "")
                not in {"", "project_canonical", "story_unique_canonical"}
                or not asset_id
                or asset_id in data.get("rejected_canonical_asset_ids", [])
                or identity_blocked(data)
            ):
                continue
            for label in (data.get("name", ""), *data.get("aliases", [])):
                phrase = self._normalize_text(str(label))
                words = set(phrase.split())
                if (
                    not _VESSEL_WORDS.isdisjoint(words)
                    and words - _VESSEL_WORDS - {"a", "the", "formation", "formations", "of"}
                    and f" {phrase} " in f" {shot_text} "
                ):
                    matches.setdefault(phrase, set()).add(asset_id)
        return {next(iter(ids)): phrase for phrase, ids in matches.items() if len(ids) == 1}

    def _deterministic_requirements(
        self,
        shot: ShotPlan,
        scene: Any,
        scene_text: str,
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        """Extract explicit canonical asset mentions from governed Shot/Scene authority."""
        items = self.browser.assets.list()
        proposals: list[ShotAssetRequirementProposal] = []
        normalized_text = self._normalize_text(scene_text)
        shot_text = self._normalize_text(self._shot_only_text(shot))
        vessels = self._story_vessel_mentions(scene, shot_text)
        for item in items:
            if item.category in SPECIALIST_CATEGORIES:
                continue
            shot_evidence = self._asset_evidence(item, shot_text)
            if (
                item.category is AssetCategory.SHIP
                and item.asset_id in vessels
                and (shot_evidence is None or shot_evidence[0] < 1.0)
            ):
                shot_evidence = (
                    1.0,
                    f"Current Story maps '{vessels[item.asset_id]}' in this Shot to "
                    f"{item.asset_id}. Use the vessel design. Follow Shot direction for layout.",
                )
            scene_evidence = self._asset_evidence(item, normalized_text)
            persistent_scene_evidence = (
                scene_evidence
                if item.category is AssetCategory.CHARACTER
                and self._scene_persistently_requires_asset(item, scene)
                else None
            )
            evidence = (
                shot_evidence
                if item.category is AssetCategory.CHARACTER
                else shot_evidence or scene_evidence
            )
            if item.category is AssetCategory.CHARACTER and evidence is None:
                evidence = persistent_scene_evidence
            if evidence is None:
                continue
            confidence, rationale = evidence
            if shot_evidence is None:
                confidence = min(confidence, 0.88)
                if item.category is AssetCategory.CHARACTER:
                    rationale = (
                        "Explicit Scene persistence constraint requires this character in every "
                        f"Shot. {rationale}"
                    )
                else:
                    rationale = f"Scene-context support only. {rationale}"
            strict = self.resolver.resolve(
                AssetResolutionRequest(
                    item.asset_id,
                    expected_category=item.category,
                    require_approved_asset=True,
                    require_cap=True,
                    require_approved_cap=True,
                    require_approved_references=True,
                )
            )
            canonical_status = strict.status.value
            source = (
                ShotAssetInferenceSource.CANONICAL_MATCH
                if strict.status is AssetResolutionStatus.RESOLVED
                else ShotAssetInferenceSource.DETERMINISTIC
            )
            proposals.append(
                ShotAssetRequirementProposal(
                    proposal_id=self._proposal_id(shot.shot_id, item.asset_id, item.category),
                    shot_id=shot.shot_id,
                    role=self._inferred_role(item, shot, shot_evidence is not None),
                    requirement=(
                        f"{item.name} is required by the governed Shot/Scene contract and "
                        "must remain canonically identifiable where visible."
                    ),
                    expected_category=item.category,
                    matched_asset_id=item.asset_id,
                    matched_asset_name=item.name,
                    confidence=confidence,
                    source=source,
                    rationale=rationale,
                    canonical_status=canonical_status,
                )
            )
        return tuple(proposals)

    @classmethod
    def _enforce_shot_local_character_precedence(
        cls,
        proposals: tuple[ShotAssetRequirementProposal, ...],
        shot: ShotPlan,
        scene: Any,
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        """Reject Scene-only character leakage from deterministic or AI inference."""
        kept: list[ShotAssetRequirementProposal] = []
        for proposal in proposals:
            if proposal.expected_category is not AssetCategory.CHARACTER:
                kept.append(proposal)
                continue
            name = proposal.matched_asset_name.strip()
            if name and cls._character_explicit_in_shot(name, shot):
                kept.append(proposal)
                continue
            if name and cls._scene_persistently_requires_name(name, scene):
                kept.append(proposal)
                continue
            if not name and cls._unresolved_character_supported_by_shot(proposal, shot):
                kept.append(proposal)
        return tuple(kept)

    @classmethod
    def _character_explicit_in_shot(cls, name: str, shot: ShotPlan) -> bool:
        aliases = cls._character_aliases(name)
        shot_text = cls._normalize_text(cls._shot_only_text(shot))
        if (
            " " in cls._normalize_text(name)
            and f" {cls._normalize_text(name)} " in f" {shot_text} "
        ):
            return True
        # A short name modifying a vessel group alone is insufficient cast evidence.
        for alias in aliases:
            for occurrence in re.finditer(rf"\b{re.escape(alias)}\b", shot_text):
                following = shot_text[occurrence.end() :].split()[:3]
                while following and following[0] in {"defensive", "war", "naval", "military"}:
                    following.pop(0)
                if not following or following[0] not in _VESSEL_WORDS | {"formation", "formations"}:
                    return True
        return False

    @classmethod
    def _unresolved_character_supported_by_shot(
        cls,
        proposal: ShotAssetRequirementProposal,
        shot: ShotPlan,
    ) -> bool:
        proposal_text = cls._normalize_text(
            " ".join((proposal.role, proposal.requirement, proposal.rationale))
        )
        shot_text = cls._normalize_text(cls._shot_only_text(shot))
        proposal_tokens = {token for token in proposal_text.split() if len(token) >= 4}
        shot_tokens = {token for token in shot_text.split() if len(token) >= 4}
        return bool(proposal_tokens.intersection(shot_tokens))

    @classmethod
    def _scene_persistently_requires_asset(cls, item: Any, scene: Any) -> bool:
        if scene is None:
            return False
        return cls._scene_persistently_requires_name(item.name, scene) or any(
            cls._persistent_constraint_matches(constraint, item.asset_id)
            for constraint in getattr(scene, "scene_constraints", ())
        )

    @classmethod
    def _scene_persistently_requires_name(cls, name: str, scene: Any) -> bool:
        if scene is None:
            return False
        return any(
            cls._persistent_constraint_matches(constraint, name)
            for constraint in getattr(scene, "scene_constraints", ())
        )

    @classmethod
    def _persistent_constraint_matches(cls, constraint: str, subject: str) -> bool:
        normalized = cls._normalize_text(constraint)
        subject_text = cls._normalize_text(subject)
        prefixes = (
            "persistent character ",
            "persistent asset ",
            "always present character ",
            "always present asset ",
        )
        return bool(subject_text) and any(
            normalized.startswith(prefix) and f" {subject_text} " in f" {normalized} "
            for prefix in prefixes
        )

    @staticmethod
    def _semantic_inference_needed(
        shot: ShotPlan,
        deterministic: tuple[ShotAssetRequirementProposal, ...],
    ) -> bool:
        categories = {proposal.expected_category for proposal in deterministic}
        coverage = getattr(getattr(shot, "coverage_role", None), "value", "")
        if not deterministic:
            return True
        if coverage == "dialogue_delivery" and AssetCategory.CHARACTER not in categories:
            return True
        return coverage == "detail_insert" and not categories.intersection(
            {AssetCategory.PROP, AssetCategory.TECHNOLOGY}
        )

    def _canonicalize_ai_proposal(
        self,
        proposal: ShotAssetRequirementProposal,
    ) -> ShotAssetRequirementProposal:
        """Match an AI proposal against current XPD/CAP truth without inventing canon."""
        if proposal.matched_asset_id:
            return proposal
        query = self._normalize_text(
            " ".join(
                value
                for value in (
                    proposal.matched_asset_name,
                    proposal.requirement,
                    proposal.role,
                )
                if value
            )
        )
        candidates = []
        for item in self.browser.assets.list(category=proposal.expected_category):
            evidence = self._asset_evidence(item, query)
            if evidence is not None:
                candidates.append((evidence[0], item))
        if not candidates:
            return proposal
        candidates.sort(key=lambda pair: (-pair[0], pair[1].asset_id))
        top_score, item = candidates[0]
        if len(candidates) > 1 and candidates[1][0] == top_score:
            return proposal
        strict = self.resolver.resolve(
            AssetResolutionRequest(
                item.asset_id,
                expected_category=item.category,
                require_approved_asset=True,
                require_cap=True,
                require_approved_cap=True,
                require_approved_references=True,
            )
        )
        return replace(
            proposal,
            matched_asset_id=item.asset_id,
            matched_asset_name=item.name,
            canonical_status=strict.status.value,
            rationale=(
                proposal.rationale + f" Canonically matched AI requirement to {item.asset_id}."
            ).strip(),
        )

    @staticmethod
    def _shot_only_text(shot: ShotPlan) -> str:
        return " ".join(
            value
            for value in (
                shot.title,
                shot.narrative_purpose,
                shot.production_objective,
                shot.required_action,
                shot.dialogue_requirement,
                shot.continuity_in,
                shot.continuity_out,
                *shot.shot_constraints,
            )
            if value
        )

    @staticmethod
    def _scene_shot_text(shot: ShotPlan, scene: Any) -> str:
        scene_values: tuple[str, ...] = ()
        if scene is not None:
            scene_values = tuple(
                str(value)
                for value in (
                    getattr(scene, "title", ""),
                    getattr(scene, "story_scope", ""),
                    getattr(scene, "production_objective", ""),
                    getattr(scene, "setting_requirement", ""),
                    *getattr(scene, "required_events", ()),
                    *getattr(scene, "scene_constraints", ()),
                )
                if value
            )
        return " ".join(
            value
            for value in (
                shot.title,
                shot.narrative_purpose,
                shot.production_objective,
                shot.required_action,
                shot.dialogue_requirement,
                shot.continuity_in,
                shot.continuity_out,
                *shot.shot_constraints,
                *scene_values,
            )
            if value
        )

    @staticmethod
    def _normalize_text(value: str) -> str:
        return " ".join(
            "".join(
                character.casefold() if character.isalnum() else " " for character in value
            ).split()
        )

    def _asset_evidence(
        self,
        item: Any,
        normalized_text: str,
    ) -> tuple[float, str] | None:
        name = self._normalize_text(item.name)
        if name and f" {name} " in f" {normalized_text} ":
            generic_location = (
                item.category is AssetCategory.LOCATION and name in _GENERIC_LOCATION_NAMES
            )
            if not generic_location or self._generic_location_scope_matches(item, normalized_text):
                return (
                    1.0,
                    f"Explicit canonical asset name '{item.name}' occurs in governed Shot text.",
                )

        if item.category is AssetCategory.CHARACTER:
            aliases = self._character_aliases(item.name)
            title_free_name = aliases[0] if aliases else ""
            if title_free_name and f" {title_free_name} " in f" {normalized_text} ":
                return (
                    0.97,
                    (
                        f"Governed Shot text matches canonical character '{item.name}' "
                        f"without rank/title as '{title_free_name}'."
                    ),
                )

        significant_tags = tuple(
            tag for tag in (self._normalize_text(value) for value in item.tags) if len(tag) >= 4
        )
        matched_tags = tuple(
            tag for tag in significant_tags if f" {tag} " in f" {normalized_text} "
        )
        if matched_tags:
            return (
                0.82,
                "Governed Shot text matches canonical asset tag(s): " + ", ".join(matched_tags),
            )

        asset_tokens = tuple(
            token
            for token in self._normalize_text(item.asset_id).split()
            if len(token) >= 4 and not token.isdigit()
        )
        if asset_tokens and all(
            f" {token} " in f" {normalized_text} " for token in asset_tokens[-2:]
        ):
            return (0.72, f"Governed Shot text matches canonical asset identity {item.asset_id}.")
        return None

    @classmethod
    def _generic_location_scope_matches(cls, item: Any, normalized_text: str) -> bool:
        """Require owning/context identity before accepting a generic location name."""
        padded_text = f" {normalized_text} "
        scoped_tags: list[str] = []
        for raw_tag in getattr(item, "tags", ()):
            tag = cls._normalize_text(str(raw_tag))
            marker = "xpd subcategory "
            if tag.startswith(marker):
                scope = tag[len(marker) :].strip()
                if scope:
                    scoped_tags.append(scope)
        if any(f" {scope} " in padded_text for scope in scoped_tags):
            return True

        description = cls._normalize_text(str(getattr(item, "description", "") or ""))
        name_tokens = set(cls._normalize_text(str(getattr(item, "name", "") or "")).split())
        scope_tokens = [
            token
            for token in description.split()
            if len(token) >= 4
            and token not in name_tokens
            and token not in _GENERIC_LOCATION_SCOPE_NOISE
        ]
        if not scope_tokens:
            return False
        text_tokens = set(normalized_text.split())
        return all(token in text_tokens for token in scope_tokens[:3])

    @classmethod
    def _inferred_role(
        cls,
        item: Any,
        shot: ShotPlan,
        explicit_in_shot: bool,
    ) -> str:
        category = item.category
        if category is AssetCategory.CHARACTER:
            return (
                "Dialogue Speaker"
                if cls._character_is_dialogue_speaker(item.name, shot)
                else "Supporting Character"
            )
        if category is AssetCategory.LOCATION:
            return "Location"
        if category is AssetCategory.ENVIRONMENT:
            return "Environment Context"
        if category is AssetCategory.PLANET:
            return "Visible Planet" if explicit_in_shot else "Planetary Context"
        if category in {AssetCategory.SHIP, AssetCategory.VEHICLE}:
            return "Vehicle/Ship"
        if category in {AssetCategory.PROP, AssetCategory.TECHNOLOGY}:
            return "Prop/Technology"
        if category is AssetCategory.UNIFORM:
            return "Wardrobe/Uniform"
        if category is AssetCategory.EFFECT:
            return "Effect"
        if category is AssetCategory.AUDIO:
            return "Audio"
        return "Other Production Asset"

    @classmethod
    def _character_is_dialogue_speaker(cls, name: str, shot: ShotPlan) -> bool:
        if not shot.dialogue_requirement.strip():
            return False
        aliases = cls._character_aliases(name)

        speech_verbs = (
            "says",
            "said",
            "asks",
            "asked",
            "reports",
            "reported",
            "states",
            "stated",
            "orders",
            "ordered",
            "replies",
            "replied",
            "answers",
            "answered",
            "tells",
            "told",
            "warns",
            "warned",
            "calls",
            "called",
        )
        action_contains_speech = False
        for sentence in re.split(r"[.!?]+", shot.required_action):
            normalized = cls._normalize_text(sentence)
            if not normalized:
                continue
            words = normalized.split()
            verb_positions = [index for index, word in enumerate(words) if word in speech_verbs]
            if not verb_positions:
                continue
            action_contains_speech = True
            first_verb = min(verb_positions)
            subject_text = " ".join(words[:first_verb])
            if any(f" {alias} " in f" {subject_text} " for alias in aliases):
                return True

        if action_contains_speech:
            return False

        dialogue = cls._normalize_text(shot.dialogue_requirement)
        return any(f" {alias} " in f" {dialogue} " for alias in aliases)

    @classmethod
    def _character_aliases(cls, name: str) -> tuple[str, ...]:
        title_tokens = {"captain", "commander", "major", "doctor", "dr", "ambassador"}
        parts = cls._normalize_text(name).split()
        # A postpositive office (e.g. "Guild Ambassador") qualifies a group.
        # Removing it would turn every mention of that group into a cast member.
        if parts and parts[-1] in title_tokens:
            return (" ".join(parts),)
        tokens = tuple(token for token in parts if token not in title_tokens)
        aliases: list[str] = []
        full = " ".join(tokens)
        if full:
            aliases.append(full)
        for token in tokens:
            if len(token) >= 4 and token not in aliases:
                aliases.append(token)
        return tuple(aliases)

    @staticmethod
    def _proposal_id(
        shot_id: str,
        asset_id: str,
        category: AssetCategory,
    ) -> str:
        digest = hashlib.sha256(f"{shot_id}|{asset_id}|{category.value}".encode()).hexdigest()
        return f"{shot_id}-AIR-{digest[:10].upper()}"

    @staticmethod
    def _deduplicate_proposals(
        proposals: tuple[ShotAssetRequirementProposal, ...],
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        best: dict[tuple[AssetCategory, str, str], ShotAssetRequirementProposal] = {}
        for proposal in proposals:
            key = (
                proposal.expected_category,
                proposal.matched_asset_id.strip().upper(),
                proposal.requirement.casefold(),
            )
            current = best.get(key)
            if current is None or proposal.confidence > current.confidence:
                best[key] = proposal
        return tuple(
            sorted(
                best.values(),
                key=lambda proposal: (
                    proposal.expected_category.value,
                    proposal.matched_asset_name.casefold(),
                    proposal.requirement.casefold(),
                ),
            )
        )

    @classmethod
    def _classify_proposal_role(
        cls,
        proposal: ShotAssetRequirementProposal,
        shot: ShotPlan,
    ) -> ShotAssetRequirementProposal:
        category = proposal.expected_category
        if category is AssetCategory.CHARACTER:
            explicit_speaker = proposal.matched_asset_name and cls._character_is_dialogue_speaker(
                proposal.matched_asset_name, shot
            )
            semantic_speaker = bool(shot.dialogue_requirement.strip()) and any(
                token in proposal.role.casefold() for token in ("speaker", "dialogue", "speaking")
            )
            role = (
                "Dialogue Speaker"
                if explicit_speaker or semantic_speaker
                else "Supporting Character"
            )
        elif category is AssetCategory.LOCATION:
            role = "Location"
        elif category is AssetCategory.ENVIRONMENT:
            role = "Environment Context"
        elif category is AssetCategory.PLANET:
            role = (
                "Visible Planet"
                if proposal.matched_asset_name
                and cls._asset_name_in_shot(proposal.matched_asset_name, shot)
                else "Planetary Context"
            )
        elif category in {AssetCategory.SHIP, AssetCategory.VEHICLE}:
            role = "Vehicle/Ship"
        elif category in {AssetCategory.PROP, AssetCategory.TECHNOLOGY}:
            role = "Prop/Technology"
        elif category is AssetCategory.UNIFORM:
            role = "Wardrobe/Uniform"
        elif category is AssetCategory.EFFECT:
            role = "Effect"
        elif category is AssetCategory.AUDIO:
            role = "Audio"
        else:
            role = "Other Production Asset"
        return replace(proposal, role=role)

    def _transit_planet(
        self, proposal: ShotAssetRequirementProposal, shot: ShotPlan
    ) -> tuple[tuple[str, str] | None, str]:
        if proposal.expected_category not in {AssetCategory.ENVIRONMENT, AssetCategory.LOCATION}:
            return None, ""
        name = self._normalize_text(proposal.matched_asset_name)
        if not name.endswith(" system"):
            return None, ""
        assets = self.browser.assets.list()
        systems = [
            item
            for item in assets
            if self._normalize_text(item.name) == name
            and item.category in {AssetCategory.ENVIRONMENT, AssetCategory.LOCATION}
        ]
        if (
            len(systems) != 1
            or systems[0].asset_id != proposal.matched_asset_id
            or systems[0].category is not proposal.expected_category
            or systems[0].status is AssetStatus.ARCHIVED
        ):
            return (
                None,
                f"Check the registered system identity and category for {proposal.matched_asset_id}. Matches: {len(systems)}.",
            )
        planets = [
            item
            for item in assets
            if item.category is AssetCategory.PLANET and item.status is not AssetStatus.ARCHIVED
        ]
        scene = self.shots.scenes.plan(shot.scene_id)
        if scene is None:
            return None, "The parent Scene is unavailable."
        scene_fields = (
            *(
                ("Scene setting", clause)
                for clause in re.split(r"[,;:()\n]| [\u2014\u2013-] ", scene.setting_requirement)
            ),
            ("Scene title", scene.title),
            ("Scene scope", scene.story_scope),
            ("Scene objective", scene.production_objective),
            ("Scene continuity in", scene.continuity_in),
            ("Scene continuity out", scene.continuity_out),
            *(("Scene event", event) for event in scene.required_events),
            *(("Scene constraint", constraint) for constraint in scene.scene_constraints),
        )
        destination, reason = transit_assessment(
            name,
            self._normalize_text(shot.required_action),
            self._normalize_text(self._shot_only_text(shot)),
            tuple(self._normalize_text(item.name) for item in planets),
            tuple((label, self._normalize_text(value)) for label, value in scene_fields if value),
        )
        if destination is None:
            return None, reason
        for planet in planets:
            if self._normalize_text(planet.name) == destination:
                if planet.status is AssetStatus.APPROVED:
                    return (planet.asset_id, planet.name), ""
                return None, f"Destination {planet.asset_id} is not an approved planet."
        return None, "The destination planet is unavailable."

    def related_orbits(self, binding: ShotAssetBinding) -> tuple[str, ...]:
        """Offer approved orbital references for comparison only, never auto-bind them."""
        from vscs.application.caps.structured_specification import (
            CAPStructuredSpecificationService,
            DependencyRelation,
        )

        shot = self._require_ready_shot(binding.shot_id)
        proposal = self.scope_suggestion_for_binding(binding)
        planet, _ = self._transit_planet(proposal, shot)
        if not planet:
            return ()
        target, name = planet
        results = []
        for item in self.browser.assets.list(
            category=AssetCategory.ENVIRONMENT, status=AssetStatus.APPROVED
        ):
            label = self._normalize_text(item.name)
            if item.asset_id == binding.asset_id or not {"orbit", "orbital"}.intersection(
                label.split()
            ):
                continue
            resolved = self.resolver.resolve(
                AssetResolutionRequest(item.asset_id, expected_category=item.category)
            )
            if not resolved.resolved or not resolved.cap or not resolved.references:
                continue
            try:
                spec = CAPStructuredSpecificationService(self.resolver.caps).get(item.asset_id)
                linked = associated_planet(
                    spec.canonical_attributes.get("geography", "") if spec else "",
                    tuple(
                        dep.target_asset_id
                        for dep in spec.dependency_constraints
                        if dep.relation is DependencyRelation.REFERENCES
                    )
                    if spec
                    else (),
                )
            except ValueError:
                continue
            planet_name = self._normalize_text(name)
            if linked != target and (
                linked
                or label
                not in {
                    f"{planet_name} orbit",
                    f"orbit above {planet_name}",
                    f"orbit of {planet_name}",
                }
            ):
                continue
            refs = ", ".join(
                ref.reference_id
                for ref in resolved.references
                if ref.reference_type.casefold() == "image"
            )
            if refs:
                basis = "planet association" if linked else "name match only"
                results.append(f"{item.asset_id} — {item.name} ({basis}) — {refs}")
        return tuple(sorted(results))

    def _suggest_visual_scope(
        self,
        proposal: ShotAssetRequirementProposal,
        shot: ShotPlan,
        scene_text: str,
    ) -> ShotAssetRequirementProposal:
        """Suggest only narrowly evidenced nonvisual roles; never exempt an asset.

        The governed Shot controls visibility. Scene context may establish where a
        Shot occurs but cannot silently turn camera motion into a visible robot or
        make an exterior vessel silhouette necessary in an interior-only Shot.
        """
        planet, diagnostic = self._transit_planet(proposal, shot)
        if planet:
            return replace(
                proposal,
                suggested_scope=ShotAssetVisualScope.SETTING_CONTEXT,
                scope_evidence=f"{shot.required_action}\nTransit through {proposal.matched_asset_name} toward {planet[1]} ({planet[0]}).",
            )
        name = self._normalize_text(proposal.matched_asset_name)
        shot_fields = (
            shot.required_action,
            shot.production_objective,
            shot.narrative_purpose,
            *shot.shot_constraints,
        )
        shot_text = self._normalize_text(" ".join(shot_fields))
        if proposal.expected_category in {AssetCategory.PROP, AssetCategory.TECHNOLOGY}:
            camera_name = "camera" in name.split()
            camera_motion = (
                "camera advances",
                "camera approaches",
                "camera moves",
                "camera tracks",
                "camera pans",
                "camera tilts",
                "camera dollies",
                "camera pushes",
                "camera pulls",
                "camera settles",
                "camera holds",
                "camera viewpoint",
                "moving viewpoint",
            )
            visible_camera = (
                "visible camera",
                "camera is visible",
                "camera appears",
                "camera enters frame",
                "camera enters the frame",
                "camera comes into view",
                "camera robot",
                "camera unit",
                "camera body",
                "camera housing",
                "camera wheels",
                "show the camera",
            )
            if (
                camera_name
                and any(phrase in shot_text for phrase in camera_motion)
                and not any(phrase in shot_text for phrase in visible_camera)
            ):
                evidence = next(
                    (
                        value.strip()
                        for value in shot_fields
                        if any(phrase in self._normalize_text(value) for phrase in camera_motion)
                    ),
                    "",
                )
                if evidence:
                    return replace(
                        proposal,
                        suggested_scope=ShotAssetVisualScope.CAMERA_VIEWPOINT,
                        scope_evidence=evidence,
                    )

        if proposal.expected_category in {AssetCategory.SHIP, AssetCategory.VEHICLE} and name:
            scene_scope = self._normalize_text(scene_text)
            contextual = any(
                f"{prefix} {name}" in scene_scope
                for prefix in (
                    "aboard a",
                    "aboard the",
                    "aboard",
                    "inside a",
                    "inside the",
                    "onboard a",
                    "onboard the",
                )
            )
            exterior_cues = (
                "exterior view",
                "hull visible",
                "ship crosses",
                "vessel crosses",
                "ship flies",
                "ship enters",
                "spacecraft approaches",
                "view of the ship",
                "outside the ship",
            )
            if contextual and not any(cue in shot_text for cue in exterior_cues):
                return replace(
                    proposal,
                    suggested_scope=ShotAssetVisualScope.SETTING_CONTEXT,
                    scope_evidence=scene_text[:500].strip(),
                )
        return replace(
            proposal,
            suggested_scope=ShotAssetVisualScope.VISIBLE_ASSET,
            scope_evidence="",
            scope_diagnostic=diagnostic,
        )

    def scope_suggestion_for_binding(
        self, binding: ShotAssetBinding
    ) -> ShotAssetRequirementProposal:
        """Inspect the present governed Shot and local asset name without an AI call."""
        shot = self._require_ready_shot(binding.shot_id)
        scene = self.shots.scenes.plan(shot.scene_id)
        matched_name = next(
            (item.name for item in self.browser.assets.list() if item.asset_id == binding.asset_id),
            "",
        )
        proposal = ShotAssetRequirementProposal(
            proposal_id=f"{binding.binding_id}-SCOPE",
            shot_id=shot.shot_id,
            role=binding.role,
            requirement=binding.requirement,
            expected_category=binding.expected_category,
            matched_asset_id=binding.asset_id,
            matched_asset_name=matched_name,
        )
        return self._suggest_visual_scope(proposal, shot, self._scene_shot_text(shot, scene))

    def review_visual_scope(
        self,
        binding_id: str,
        *,
        scope: ShotAssetVisualScope,
        reviewed_by: str,
        reason: str,
    ) -> ShotAssetBinding:
        """Persist an explicit Shot-scoped human decision, never CAP/asset approval."""
        current = self._require_binding(binding_id)
        if current.status is not AssetBindingStatus.DRAFT:
            raise GovernedAssetResolutionError(
                "Return the asset binding to Draft before reviewing its visual scope"
            )
        shot = self._require_ready_shot(current.shot_id)
        fingerprint = self._shot_contract_hash(shot)
        if current.shot_contract_hash != fingerprint:
            raise GovernedAssetResolutionError(
                "The governed Shot changed; refresh the Draft binding before reviewing scope"
            )
        reviewer = self._required(reviewed_by, "Scope reviewer")
        justification = self._required(reason, "Human scope review reason")
        suggested = self.scope_suggestion_for_binding(current)
        if scope is not ShotAssetVisualScope.VISIBLE_ASSET and (
            suggested.suggested_scope is not scope or not suggested.scope_evidence
        ):
            raise GovernedAssetResolutionError(
                "Current governed Shot evidence does not establish this nonvisual scope; "
                "retain the physical requirement or review the Shot contract first"
            )
        reviewed = replace(
            current,
            visual_scope=scope,
            scope_reviewed_by=reviewer,
            scope_review_reason=justification,
            scope_source_evidence=suggested.scope_evidence,
            scope_shot_hash=fingerprint,
            scope_review_history=(
                *current.scope_review_history,
                ShotAssetScopeReviewRecord(
                    scope=scope,
                    reviewed_by=reviewer,
                    reason=justification,
                    source_evidence=suggested.scope_evidence,
                    shot_contract_hash=fingerprint,
                    scene_contract_hash=shot.scene_contract_hash,
                    reviewed_at_utc=datetime.now(UTC).isoformat(),
                ),
            ),
        )
        self._replace(reviewed)
        return reviewed

    def is_scope_exempt(self, binding: ShotAssetBinding) -> bool:
        """Nonvisual requirements remain auditable but do not require image authority."""
        if (
            binding.visual_scope is ShotAssetVisualScope.VISIBLE_ASSET
            or binding.status is not AssetBindingStatus.DRAFT
            or not binding.scope_reviewed_by.strip()
            or not binding.scope_review_reason.strip()
            or not binding.scope_source_evidence.strip()
            or not self.is_upstream_current(binding)
            or binding.scope_shot_hash != binding.shot_contract_hash
        ):
            return False
        try:
            suggestion = self.scope_suggestion_for_binding(binding)
        except GovernedAssetResolutionError:
            return False
        if (
            binding.expected_category in {AssetCategory.ENVIRONMENT, AssetCategory.LOCATION}
            and suggestion.scope_evidence != binding.scope_source_evidence
        ):
            return False
        return suggestion.suggested_scope is binding.visual_scope

    @classmethod
    def _asset_name_in_shot(cls, name: str, shot: ShotPlan) -> bool:
        normalized_name = cls._normalize_text(name)
        normalized_shot = cls._normalize_text(cls._shot_only_text(shot))
        return bool(normalized_name) and f" {normalized_name} " in f" {normalized_shot} "

    @classmethod
    def _suppress_story_placeholders(
        cls,
        proposals: tuple[ShotAssetRequirementProposal, ...],
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        """Drop story-derived placeholders when stronger canonical authority covers the same need."""
        canonical = tuple(
            proposal
            for proposal in proposals
            if proposal.matched_asset_id
            and not cls._is_placeholder_asset_id(proposal.matched_asset_id)
            and proposal.source is ShotAssetInferenceSource.CANONICAL_MATCH
        )
        kept: list[ShotAssetRequirementProposal] = []
        for proposal in proposals:
            if not cls._is_placeholder_asset_id(proposal.matched_asset_id):
                kept.append(proposal)
                continue
            if any(cls._semantically_overlaps(proposal, stronger) for stronger in canonical):
                continue
            kept.append(proposal)
        return tuple(kept)

    @classmethod
    def _collapse_environment_overlaps(
        cls,
        proposals: tuple[ShotAssetRequirementProposal, ...],
    ) -> tuple[ShotAssetRequirementProposal, ...]:
        """Keep the smallest useful location/environment set while preserving distinct production roles."""
        family = {
            AssetCategory.LOCATION,
            AssetCategory.ENVIRONMENT,
            AssetCategory.PLANET,
        }
        non_family = [
            proposal for proposal in proposals if proposal.expected_category not in family
        ]
        family_items = [proposal for proposal in proposals if proposal.expected_category in family]
        selected: list[ShotAssetRequirementProposal] = []

        for proposal in sorted(
            family_items,
            key=lambda item: (
                -cls._proposal_strength(item),
                cls._environment_specificity(item.expected_category),
                item.matched_asset_name.casefold(),
            ),
        ):
            duplicate = next(
                (
                    existing
                    for existing in selected
                    if existing.expected_category is proposal.expected_category
                    and cls._semantically_overlaps(existing, proposal)
                ),
                None,
            )
            if duplicate is None:
                selected.append(proposal)
                continue
            if cls._proposal_strength(proposal) > cls._proposal_strength(duplicate):
                selected.remove(duplicate)
                selected.append(proposal)

        combined = (*non_family, *selected)
        return tuple(
            sorted(
                combined,
                key=lambda proposal: (
                    cls._role_order(proposal.role),
                    proposal.expected_category.value,
                    proposal.matched_asset_name.casefold(),
                    proposal.requirement.casefold(),
                ),
            )
        )

    @staticmethod
    def _environment_specificity(category: AssetCategory) -> int:
        return {
            AssetCategory.LOCATION: 0,
            AssetCategory.ENVIRONMENT: 1,
            AssetCategory.PLANET: 2,
        }.get(category, 9)

    @staticmethod
    def _proposal_strength(proposal: ShotAssetRequirementProposal) -> float:
        status_bonus = 0.25 if proposal.canonical_status == "resolved" else 0.0
        canonical_bonus = (
            0.15 if proposal.source is ShotAssetInferenceSource.CANONICAL_MATCH else 0.0
        )
        placeholder_penalty = (
            0.35
            if GovernedAssetResolutionService._is_placeholder_asset_id(proposal.matched_asset_id)
            else 0.0
        )
        return proposal.confidence + status_bonus + canonical_bonus - placeholder_penalty

    @staticmethod
    def _is_placeholder_asset_id(asset_id: str) -> bool:
        normalized = asset_id.strip().upper()
        return normalized.startswith(("STORY-", "AUTO-", "TEMP-", "TMP-"))

    @classmethod
    def _semantically_overlaps(
        cls,
        left: ShotAssetRequirementProposal,
        right: ShotAssetRequirementProposal,
    ) -> bool:
        left_tokens = cls._semantic_tokens(left.matched_asset_name or left.requirement)
        right_tokens = cls._semantic_tokens(right.matched_asset_name or right.requirement)
        if not left_tokens or not right_tokens:
            return False
        shared = left_tokens.intersection(right_tokens)
        return bool(shared) and (
            len(shared) >= min(len(left_tokens), len(right_tokens))
            or any(len(token) >= 5 for token in shared)
        )

    @classmethod
    def _semantic_tokens(cls, value: str) -> set[str]:
        stopwords = {
            "the",
            "and",
            "for",
            "with",
            "from",
            "shot",
            "scene",
            "required",
            "visible",
            "context",
            "system",
            "orbit",
            "bridge",
            "environment",
            "location",
        }
        return {
            token
            for token in cls._normalize_text(value).split()
            if len(token) >= 4 and token not in stopwords
        }

    @staticmethod
    def _role_order(role: str) -> int:
        order = {
            "Dialogue Speaker": 0,
            "Supporting Character": 1,
            "Location": 2,
            "Environment Context": 3,
            "Visible Planet": 4,
            "Planetary Context": 5,
            "Vehicle/Ship": 6,
            "Prop/Technology": 7,
            "Wardrobe/Uniform": 8,
            "Effect": 9,
            "Audio": 10,
            "Other Production Asset": 11,
        }
        return order.get(role, 99)

    def available_assets(self, category: AssetCategory) -> tuple[tuple[str, str], ...]:
        """Return deterministic project asset choices for one production category."""
        self._validate_category(category)
        result = self.browser.browse(AssetBrowserFilter(categories=frozenset({category})))
        return tuple((item.asset_id, item.name) for item in result.items)

    def resolution(self, binding: ShotAssetBinding) -> AssetResolutionResult | None:
        """Resolve the binding's selected asset against current XPD/CAP truth."""
        if not binding.asset_id:
            return None
        return self.resolver.resolve(
            AssetResolutionRequest(
                binding.asset_id,
                expected_category=binding.expected_category,
                require_approved_asset=True,
                require_cap=True,
                require_approved_cap=True,
                require_approved_references=True,
                cinematic_references=binding.cinematic_references,
            )
        )

    def production_projection(
        self,
        binding: ShotAssetBinding,
    ) -> ProductionProjection | None:
        """Return current structured CAP production authority for one Ready binding."""
        if not self.is_production_ready(binding):
            return None
        projections = self.resolver.production_projections
        if projections is None:
            return None
        return projections.project(binding.asset_id, cinematic=binding.cinematic_references)

    def is_upstream_current(self, binding: ShotAssetBinding) -> bool:
        """Return whether the binding still matches its authoritative Shot contract."""
        shot = self.shots.plan(binding.shot_id)
        return shot is not None and binding.shot_contract_hash == self._shot_contract_hash(shot)

    def is_asset_current(self, binding: ShotAssetBinding) -> bool:
        """Return whether the bound asset/CAP/reference dependency fingerprint is current."""
        resolution = self.resolution(binding)
        return (
            resolution is not None
            and resolution.status is AssetResolutionStatus.RESOLVED
            and resolution.fingerprint is not None
            and binding.asset_dependency_hash == resolution.fingerprint.checksum
        )

    def is_inference_current(
        self,
        binding: ShotAssetBinding,
        *,
        proposals: tuple[ShotAssetRequirementProposal, ...] | None = None,
    ) -> bool:
        """Return whether a machine-inferred binding is still supported by current inference."""
        if binding.inference_source is None:
            return True
        shot = self.shots.plan(binding.shot_id)
        if shot is None or not self.shots.is_production_ready(shot):
            return False
        current_proposals = proposals
        if current_proposals is None:
            current_proposals = self.infer_requirements(
                binding.shot_id,
                include_ai=binding.inference_source is ShotAssetInferenceSource.AI_SEMANTIC,
            )
        return any(
            proposal.expected_category is binding.expected_category
            and proposal.matched_asset_id.strip().upper() == binding.asset_id
            and proposal.role == binding.role
            for proposal in current_proposals
        )

    def is_production_ready(
        self,
        binding: ShotAssetBinding,
        *,
        proposals: tuple[ShotAssetRequirementProposal, ...] | None = None,
    ) -> bool:
        """Return whether downstream specialist planners may consume this binding."""
        shot = self.shots.plan(binding.shot_id)
        return (
            binding.visual_scope is ShotAssetVisualScope.VISIBLE_ASSET
            and binding.status is AssetBindingStatus.READY
            and shot is not None
            and self.shots.is_production_ready(shot)
            and self.is_upstream_current(binding)
            and self.is_asset_current(binding)
            and self.is_inference_current(binding, proposals=proposals)
        )

    def create(
        self,
        *,
        shot_id: str,
        sequence_number: int,
        role: str,
        requirement: str,
        expected_category: AssetCategory,
        asset_id: str = "",
        notes: str = "",
        cinematic_references: bool = False,
        inference_source: ShotAssetInferenceSource | None = None,
    ) -> ShotAssetBinding:
        """Create one Draft asset requirement beneath a current Ready Shot."""
        shot = self._require_ready_shot(shot_id)
        if sequence_number < 1:
            raise GovernedAssetResolutionError("Asset requirement sequence must be at least 1")
        self._validate_category(expected_category)
        binding_id = self._binding_id(shot.shot_id, sequence_number)
        if self.binding(binding_id) is not None:
            raise GovernedAssetResolutionError(f"Asset binding already exists: {binding_id}")
        selected_asset = asset_id.strip().upper()
        binding = ShotAssetBinding(
            binding_id=binding_id,
            shot_id=shot.shot_id,
            sequence_number=sequence_number,
            role=self._required(role, "Production role"),
            requirement=self._required(requirement, "Asset requirement"),
            expected_category=expected_category,
            asset_id=selected_asset,
            notes=notes.strip(),
            shot_contract_hash=self._shot_contract_hash(shot),
            asset_dependency_hash=self._dependency_hash(
                selected_asset, expected_category, cinematic_references=cinematic_references
            ),
            cinematic_references=cinematic_references,
            inference_source=inference_source,
        )
        self._write((*self.list_bindings(), binding))
        return binding

    def update(
        self,
        binding_id: str,
        *,
        role: str,
        requirement: str,
        expected_category: AssetCategory,
        asset_id: str,
        notes: str,
        cinematic_references: bool | None = None,
    ) -> ShotAssetBinding:
        """Update a Draft binding and refresh both upstream fingerprints."""
        current = self._require_binding(binding_id)
        if current.status is not AssetBindingStatus.DRAFT:
            raise GovernedAssetResolutionError(
                "Ready asset bindings must return to Draft before editing"
            )
        shot = self._require_ready_shot(current.shot_id)
        self._validate_category(expected_category)
        selected_asset = asset_id.strip().upper()
        use_cinematic = (
            current.cinematic_references if cinematic_references is None else cinematic_references
        )
        same_requirement = (
            current.role == role.strip()
            and current.requirement == requirement.strip()
            and current.expected_category is expected_category
            and current.asset_id == selected_asset
            and current.shot_contract_hash == self._shot_contract_hash(shot)
        )
        updated = replace(
            current,
            role=self._required(role, "Production role"),
            requirement=self._required(requirement, "Asset requirement"),
            expected_category=expected_category,
            asset_id=selected_asset,
            notes=notes.strip(),
            shot_contract_hash=self._shot_contract_hash(shot),
            asset_dependency_hash=self._dependency_hash(
                selected_asset, expected_category, cinematic_references=use_cinematic
            ),
            cinematic_references=use_cinematic,
            inference_source=None,
            visual_scope=(
                current.visual_scope if same_requirement else ShotAssetVisualScope.VISIBLE_ASSET
            ),
            scope_reviewed_by=current.scope_reviewed_by if same_requirement else "",
            scope_review_reason=current.scope_review_reason if same_requirement else "",
            scope_source_evidence=current.scope_source_evidence if same_requirement else "",
            scope_shot_hash=current.scope_shot_hash if same_requirement else "",
        )
        self._replace(updated)
        return updated

    def mark_ready(self, binding_id: str) -> ShotAssetBinding:
        """Approve one current fully resolved Shot asset binding for production."""
        current = self._require_binding(binding_id)
        if current.status is AssetBindingStatus.READY:
            if self.is_production_ready(current):
                return current
            raise GovernedAssetResolutionError(
                "Ready asset bindings must return to Draft before re-approval"
            )
        if current.visual_scope is not ShotAssetVisualScope.VISIBLE_ASSET:
            raise GovernedAssetResolutionError(
                "Camera viewpoint/setting context is not a visible production asset. "
                "Re-review its scope as a visible asset before marking Ready"
            )
        shot = self._require_ready_shot(current.shot_id)
        if current.shot_contract_hash != self._shot_contract_hash(shot):
            raise GovernedAssetResolutionError(
                "Asset binding is stale because the Shot contract changed; edit and save it before marking Ready"
            )
        if not self.is_inference_current(current):
            raise GovernedAssetResolutionError(
                "Inferred asset binding is stale against current governed requirement inference; "
                "edit and save it before marking Ready"
            )
        if not current.asset_id:
            raise GovernedAssetResolutionError(
                "A project asset must be selected before marking Ready"
            )
        resolution = self.resolution(current)
        if resolution is None or resolution.status is not AssetResolutionStatus.RESOLVED:
            message = self._resolution_message(resolution)
            raise GovernedAssetResolutionError(f"Selected asset is not production-ready: {message}")
        if resolution.fingerprint is None:
            raise GovernedAssetResolutionError(
                "Selected asset has no dependency fingerprint and cannot be approved"
            )
        updated = replace(
            current,
            asset_dependency_hash=resolution.fingerprint.checksum,
            status=AssetBindingStatus.READY,
        )
        self._replace(updated)
        return updated

    def return_to_draft(self, binding_id: str) -> ShotAssetBinding:
        """Return a Ready asset binding to editable Draft state."""
        current = self._require_binding(binding_id)
        updated = replace(current, status=AssetBindingStatus.DRAFT)
        self._replace(updated)
        return updated

    def delete(self, binding_id: str) -> bool:
        """Delete only a Draft governed asset binding."""
        current = self.binding(binding_id)
        if current is None:
            return False
        if current.status is not AssetBindingStatus.DRAFT:
            raise GovernedAssetResolutionError(
                "Ready asset bindings must return to Draft before deletion"
            )
        remaining = tuple(
            binding for binding in self.list_bindings() if binding.binding_id != current.binding_id
        )
        self._write(remaining)
        return True

    def reorder_shot(
        self,
        shot_id: str,
        ordered_binding_ids: tuple[str, ...],
    ) -> tuple[ShotAssetBinding, ...]:
        """Persist explicit asset-requirement order within one Shot."""
        current = self.list_bindings(shot_id=shot_id)
        by_id = {binding.binding_id: binding for binding in current}
        if len(ordered_binding_ids) != len(by_id) or set(ordered_binding_ids) != set(by_id):
            raise GovernedAssetResolutionError(
                "Reorder must include every governed asset binding in the Shot exactly once"
            )
        replacements = {
            binding_id: replace(by_id[binding_id], sequence_number=index)
            for index, binding_id in enumerate(ordered_binding_ids, start=1)
        }
        all_bindings = tuple(
            replacements.get(binding.binding_id, binding) for binding in self.list_bindings()
        )
        self._write(all_bindings)
        return self.list_bindings(shot_id=shot_id)

    def shot_ready(self, shot_id: str) -> bool:
        """Return whether every declared asset requirement for a Shot is production-ready."""
        shot = self.shots.plan(shot_id)
        if shot is None or not self.shots.is_production_ready(shot):
            return False

        bindings = self.list_bindings(shot_id=shot_id)
        if not bindings:
            return False
        physical = tuple(binding for binding in bindings if not self.is_scope_exempt(binding))
        if not physical:
            return False
        inferred = tuple(binding for binding in physical if binding.inference_source is not None)
        proposals: tuple[ShotAssetRequirementProposal, ...] | None = None
        if inferred:
            proposals = self.infer_requirements(
                shot_id,
                include_ai=any(
                    binding.inference_source is ShotAssetInferenceSource.AI_SEMANTIC
                    for binding in inferred
                ),
            )
        return all(self.is_production_ready(binding, proposals=proposals) for binding in physical)

    def _dependency_hash(
        self, asset_id: str, category: AssetCategory, *, cinematic_references: bool = False
    ) -> str:
        if not asset_id:
            return ""
        result = self.resolver.resolve(
            AssetResolutionRequest(
                asset_id,
                expected_category=category,
                require_approved_asset=True,
                require_cap=True,
                require_approved_cap=True,
                require_approved_references=True,
                cinematic_references=cinematic_references,
            )
        )
        return result.fingerprint.checksum if result.fingerprint is not None else ""

    def _require_ready_shot(self, shot_id: str) -> ShotPlan:
        shot = self.shots.plan(shot_id)
        if shot is None:
            raise GovernedAssetResolutionError(f"Shot Plan not found: {shot_id}")
        if not self.shots.is_production_ready(shot):
            raise GovernedAssetResolutionError(
                "Asset Resolution requires a current Ready governed Shot Plan"
            )
        return shot

    def _require_binding(self, binding_id: str) -> ShotAssetBinding:
        binding = self.binding(binding_id)
        if binding is None:
            raise GovernedAssetResolutionError(f"Asset binding not found: {binding_id}")
        return binding

    def _replace(self, updated: ShotAssetBinding) -> None:
        bindings = tuple(
            updated if binding.binding_id == updated.binding_id else binding
            for binding in self.list_bindings()
        )
        self._write(bindings)

    def _write(self, bindings: tuple[ShotAssetBinding, ...]) -> None:
        path = self.planning_file
        path.parent.mkdir(parents=True, exist_ok=True)
        ordered = sorted(
            bindings,
            key=lambda binding: (
                binding.shot_id,
                binding.sequence_number,
                binding.binding_id,
            ),
        )
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "bindings": [self._to_dict(binding) for binding in ordered],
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
            raise GovernedAssetResolutionError(
                f"Unable to save governed asset resolutions: {exc}"
            ) from exc

    @staticmethod
    def _to_dict(binding: ShotAssetBinding) -> dict[str, Any]:
        raw = asdict(binding)
        raw["expected_category"] = binding.expected_category.value
        raw["status"] = binding.status.value
        raw["inference_source"] = (
            binding.inference_source.value if binding.inference_source is not None else ""
        )
        raw["visual_scope"] = binding.visual_scope.value
        raw["scope_review_history"] = [
            {**asdict(record), "scope": record.scope.value}
            for record in binding.scope_review_history
        ]
        return raw

    @staticmethod
    def _from_dict(raw: dict[str, Any]) -> ShotAssetBinding:
        notes = str(raw.get("notes", ""))
        inference_value = str(raw.get("inference_source", "")).strip()
        if "inference_source" not in raw:
            legacy_match = re.match(r"^Inferred via ([a-z_]+);", notes)
            inference_value = legacy_match.group(1) if legacy_match is not None else ""
        return ShotAssetBinding(
            binding_id=str(raw["binding_id"]).strip().upper(),
            shot_id=str(raw["shot_id"]).strip().upper(),
            sequence_number=int(raw["sequence_number"]),
            role=str(raw["role"]),
            requirement=str(raw["requirement"]),
            expected_category=AssetCategory(str(raw["expected_category"])),
            asset_id=str(raw.get("asset_id", "")).strip().upper(),
            notes=notes,
            shot_contract_hash=str(raw.get("shot_contract_hash", "")),
            asset_dependency_hash=str(raw.get("asset_dependency_hash", "")),
            cinematic_references=bool(raw.get("cinematic_references", False)),
            inference_source=(
                ShotAssetInferenceSource(inference_value) if inference_value else None
            ),
            status=AssetBindingStatus(str(raw.get("status", AssetBindingStatus.DRAFT.value))),
            visual_scope=ShotAssetVisualScope(
                str(raw.get("visual_scope", ShotAssetVisualScope.VISIBLE_ASSET.value))
            ),
            scope_reviewed_by=str(raw.get("scope_reviewed_by", "")),
            scope_review_reason=str(raw.get("scope_review_reason", "")),
            scope_source_evidence=str(raw.get("scope_source_evidence", "")),
            scope_shot_hash=str(raw.get("scope_shot_hash", "")),
            scope_review_history=tuple(
                ShotAssetScopeReviewRecord(
                    scope=ShotAssetVisualScope(str(event["scope"])),
                    reviewed_by=str(event["reviewed_by"]),
                    reason=str(event["reason"]),
                    source_evidence=str(event.get("source_evidence", "")),
                    shot_contract_hash=str(event["shot_contract_hash"]),
                    scene_contract_hash=str(event.get("scene_contract_hash", "")),
                    reviewed_at_utc=str(event.get("reviewed_at_utc", "")),
                )
                for event in raw.get("scope_review_history", ())
            ),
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
            "coverage_role": shot.coverage_role.value,
            "dialogue_requirement": shot.dialogue_requirement,
            "continuity_in": shot.continuity_in,
            "continuity_out": shot.continuity_out,
            "shot_constraints": list(shot.shot_constraints),
            "scene_contract_hash": shot.scene_contract_hash,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _binding_id(shot_id: str, sequence_number: int) -> str:
        return f"{shot_id}-AST-{sequence_number:03d}"

    @staticmethod
    def _required(value: str, label: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise GovernedAssetResolutionError(f"{label} is required")
        return normalized

    @staticmethod
    def _validate_category(category: AssetCategory) -> None:
        if category in SPECIALIST_CATEGORIES:
            owner = {
                AssetCategory.CAMERA: "Phase 19.3.5 Camera Planner",
                AssetCategory.LIGHTING: "Phase 19.3.6 Lighting Planner",
                AssetCategory.REFERENCE: "canonical-reference resolution",
            }[category]
            raise GovernedAssetResolutionError(
                f"{category.value.title()} assets are not authored by Phase 19.3.4; use {owner}"
            )

    @staticmethod
    def _resolution_message(result: AssetResolutionResult | None) -> str:
        if result is None:
            return "no asset is selected"
        if not result.diagnostics:
            return result.status.value
        return "; ".join(diagnostic.message for diagnostic in result.diagnostics)
