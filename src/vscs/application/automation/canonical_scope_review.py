"""Human-governed canonical scope review for Phase 19.5.12.

Story analysis may detect many production elements. This service deliberately
separates prompt-local and Scene-continuity elements from persistent canonical
assets so the XPD does not become an inventory of incidental nouns.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import ClassVar

from vscs.application.assets import AssetNotFoundError, AssetService
from vscs.domain.assets import Asset, AssetCategory, AssetCreate, AssetStatus

from .canonical_review_state import LOCAL_SCOPES, revise_proposal, scoped_resolution
from .contracts import AutomationProposal, AutomationProposalStatus, AutomationProposalType
from .service import AutomationProposalService


class CanonicalScope(StrEnum):
    PROMPT_ELEMENT = "prompt_element"
    SCENE_CONTINUITY = "scene_continuity"
    PROJECT_CANONICAL = "project_canonical"
    STORY_UNIQUE_CANONICAL = "story_unique_canonical"
    DEFERRED = "deferred"


@dataclass(frozen=True, slots=True)
class CanonicalScopeRecommendation:
    scope: CanonicalScope
    reason: str


@dataclass(frozen=True, slots=True)
class SafeScopeReviewSummary:
    """Counts for one human-authorized bulk safe-scope operation."""

    prompt_elements: int
    scene_continuity: int
    skipped: int

    @property
    def eligible(self) -> int:
        return self.prompt_elements + self.scene_continuity


class CanonicalScopeReviewService:
    """Persist explicit human scope and XPD decisions without auto-approving assets."""

    _PERSISTENT_CATEGORIES: ClassVar[frozenset[str]] = frozenset(
        {"character", "ship", "vehicle", "planet", "uniform"}
    )
    _SAFE_BULK_SCOPES: ClassVar[frozenset[CanonicalScope]] = frozenset(
        {CanonicalScope.PROMPT_ELEMENT, CanonicalScope.SCENE_CONTINUITY}
    )
    _GENERIC_INCIDENTAL_NOUNS: ClassVar[frozenset[str]] = frozenset(
        {
            "road",
            "rock",
            "sandwich",
            "chair",
            "chairs",
            "cabinet",
            "cabinets",
            "rack",
            "racks",
            "case",
            "cases",
            "table",
            "tables",
            "cup",
            "cups",
            "glass",
            "glasses",
            "crate",
            "crates",
            "shelf",
            "shelves",
            "workstation",
            "workstations",
        }
    )
    _GENERIC_INCIDENTAL_MODIFIERS: ClassVar[frozenset[str]] = frozenset(
        {
            "storage",
            "equipment",
            "generic",
            "ordinary",
            "standard",
            "simple",
            "small",
            "large",
            "metal",
            "metallic",
            "nearby",
        }
    )
    _ANONYMOUS_CHARACTER_TERMS: ClassVar[frozenset[str]] = frozenset(
        {
            "unknown",
            "unidentified",
            "figure",
            "figures",
            "people",
            "person",
            "team",
            "group",
            "crew",
        }
    )
    _GENERIC_LOCATION_NOUNS: ClassVar[frozenset[str]] = frozenset(
        {"room", "corridor", "hall", "area", "bay", "platform", "surface"}
    )
    _GENERIC_LOCATION_MODIFIERS: ClassVar[frozenset[str]] = frozenset(
        {
            "operations",
            "operation",
            "control",
            "storage",
            "engineering",
            "briefing",
            "service",
            "maintenance",
            "main",
            "outer",
            "inner",
        }
    )

    def __init__(self, assets: AssetService, proposals: AutomationProposalService) -> None:
        self._assets = assets
        self._proposals = proposals

    def entity_proposal(
        self, story_id: str, source_revision: str, entity_name: str
    ) -> AutomationProposal:
        story = story_id.strip().upper()
        revision = source_revision.strip()
        matches = tuple(
            proposal
            for proposal in self._proposals.list_proposals()
            if proposal.proposal_type is AutomationProposalType.ASSET
            and proposal.provenance.source_story_id == story
            and proposal.provenance.source_revision == revision
            and str(proposal.payload.get("name", "")).casefold() == entity_name.strip().casefold()
        )
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one current asset proposal for {entity_name!r}; found {len(matches)}"
            )
        return matches[0]

    @staticmethod
    def is_resolved_canonical(proposal: AutomationProposal) -> bool:
        payload = proposal.payload
        return bool(
            payload.get("resolution_kind") == "existing_canonical_asset"
            and payload.get("matched_asset_id")
        )

    def recommend(self, proposal: AutomationProposal) -> CanonicalScopeRecommendation:
        payload = proposal.payload
        if self.is_resolved_canonical(proposal):
            return CanonicalScopeRecommendation(
                CanonicalScope.PROJECT_CANONICAL,
                "already resolves to an existing canonical XPD identity",
            )

        category = str(payload.get("expected_asset_category", "")).casefold()
        name = str(payload.get("name", "")).strip()
        tokens = self._tokens(name)

        if self._is_generic_incidental(tokens):
            return CanonicalScopeRecommendation(
                CanonicalScope.PROMPT_ELEMENT,
                "generic set dressing or incidental production detail does not require persistent identity",
            )

        if category == "character" and tokens & self._ANONYMOUS_CHARACTER_TERMS:
            return CanonicalScopeRecommendation(
                CanonicalScope.SCENE_CONTINUITY,
                "anonymous or group character presence should remain local unless human review identifies persistent canon",
            )

        if category in self._PERSISTENT_CATEGORIES:
            return CanonicalScopeRecommendation(
                CanonicalScope.STORY_UNIQUE_CANONICAL,
                "persistent identity category requires canonical review",
            )

        if category == "location":
            if self._is_generic_location(tokens):
                return CanonicalScopeRecommendation(
                    CanonicalScope.SCENE_CONTINUITY,
                    "generic location is local production context unless explicitly promoted to canon",
                )
            if self._looks_named(name):
                return CanonicalScopeRecommendation(
                    CanonicalScope.STORY_UNIQUE_CANONICAL,
                    "specific named location may require persistent Story identity",
                )

        return CanonicalScopeRecommendation(
            CanonicalScope.SCENE_CONTINUITY,
            "retain for local continuity unless a human promotes it to project canon",
        )

    def preview_safe_recommendations(
        self, *, story_id: str, source_revision: str
    ) -> SafeScopeReviewSummary:
        eligible, total = self._safe_recommendations(story_id, source_revision)
        return SafeScopeReviewSummary(
            prompt_elements=sum(
                recommendation.scope is CanonicalScope.PROMPT_ELEMENT
                for _proposal, recommendation in eligible
            ),
            scene_continuity=sum(
                recommendation.scope is CanonicalScope.SCENE_CONTINUITY
                for _proposal, recommendation in eligible
            ),
            skipped=total - len(eligible),
        )

    def accept_safe_recommendations(
        self,
        *,
        story_id: str,
        source_revision: str,
        reviewed_by: str = "VSCS human reviewer",
    ) -> SafeScopeReviewSummary:
        eligible, total = self._safe_recommendations(story_id, source_revision)
        reviewer = reviewed_by.strip() or "VSCS human reviewer"
        prompt_elements = 0
        scene_continuity = 0
        for proposal, recommendation in eligible:
            self._save_scope(proposal, recommendation.scope, reviewer, "human_bulk_safe_review")
            if recommendation.scope is CanonicalScope.PROMPT_ELEMENT:
                prompt_elements += 1
            else:
                scene_continuity += 1
        return SafeScopeReviewSummary(
            prompt_elements=prompt_elements,
            scene_continuity=scene_continuity,
            skipped=total - len(eligible),
        )

    def set_scope(
        self,
        *,
        story_id: str,
        source_revision: str,
        entity_name: str,
        scope: CanonicalScope,
        reviewed_by: str = "VSCS human reviewer",
    ) -> AutomationProposal:
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        if self.is_resolved_canonical(proposal) and scope is not CanonicalScope.PROJECT_CANONICAL:
            raise ValueError(
                f"{entity_name!r} already has a canonical XPD identity. "
                "Use a future explicit Change Canonical Resolution workflow to alter it."
            )
        return self._save_scope(
            proposal, scope, reviewed_by.strip() or "VSCS human reviewer", "human_review"
        )

    def _save_scope(
        self,
        proposal: AutomationProposal,
        scope: CanonicalScope,
        reviewer: str,
        source: str,
    ) -> AutomationProposal:
        if proposal.status is AutomationProposalStatus.REJECTED:
            raise ValueError("Rejected entity proposals cannot be changed")
        payload = dict(proposal.payload)
        payload.update(
            canonical_scope=scope.value,
            canonical_scope_reviewed_by=reviewer,
            canonical_scope_resolution_source=source,
        )
        target_id = proposal.target_id
        metadata = dict(proposal.metadata)
        if scope.value in LOCAL_SCOPES | {"deferred"}:
            target_id = str(payload.get("proposed_asset_id") or target_id)
            for key in ("asset", "cap", "references", "diagnostics", "proposed_asset_id"):
                payload.pop(key, None)
            payload.update(scoped_resolution(scope.value))
            metadata.update(
                canonical_status=str(payload["canonical_status"]), asset_dependency_fingerprint=""
            )
        elif payload.get("resolution_kind") in {"non_global_scope", "deferred"}:
            payload.update(
                resolution_kind="new",
                canonical_status="new_asset_required",
                human_resolution_required=True,
            )
            metadata["canonical_status"] = "new_asset_required"
        return self._proposals.save(
            revise_proposal(
                proposal,
                replace(proposal, target_id=target_id, payload=payload, metadata=metadata),
            )
        )

    def accept_existing(
        self,
        *,
        story_id: str,
        source_revision: str,
        entity_name: str,
        asset_id: str,
        reviewed_by: str = "VSCS human reviewer",
        allow_category_correction: bool = False,
    ) -> AutomationProposal:
        """Bind an existing canonical asset, requiring opt-in for taxonomy correction."""
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        if proposal.status is AutomationProposalStatus.REJECTED:
            raise ValueError("Rejected entity proposals cannot be changed")
        asset = self._assets.get(asset_id)
        if asset.asset_id.upper() in {
            str(value).upper() for value in proposal.payload.get("rejected_canonical_asset_ids", [])
        }:
            raise ValueError("This canonical match was explicitly rejected")
        expected = str(proposal.payload.get("expected_asset_category", ""))
        actual = asset.category.value
        if actual != expected and not allow_category_correction:
            raise ValueError(
                f"Cannot bind {entity_name!r} ({expected}) to {asset.name!r} ({actual}); "
                "canonical categories differ and explicit human category correction was not authorized"
            )
        payload = dict(proposal.payload)
        if actual != expected:
            payload.setdefault("original_detected_asset_category", expected)
            payload["expected_asset_category"] = actual
            payload["asset_category_resolution_source"] = "human_canonical_review"
            payload["asset_category_corrected_by"] = reviewed_by.strip() or "VSCS human reviewer"
        payload.update(
            {
                "resolution_kind": "existing_canonical_asset",
                "matched_asset_id": asset.asset_id,
                "matched_asset_name": asset.name,
                "canonical_scope": CanonicalScope.PROJECT_CANONICAL.value,
                "canonical_scope_reviewed_by": reviewed_by.strip() or "VSCS human reviewer",
                "canonical_resolution_source": "human_review",
            }
        )
        # A new explicit identity selection is not yet a current asset/CAP/reference
        # resolution. Never keep authority from the previous or ambiguous match.
        metadata = dict(proposal.metadata)
        if (
            proposal.payload.get("matched_asset_id") != asset.asset_id
            or proposal.payload.get("resolution_kind") != "existing_canonical_asset"
            or actual != expected
        ):
            for key in ("asset", "cap", "references", "diagnostics", "proposed_asset_id"):
                payload.pop(key, None)
            payload.update(
                match_kind="existing",
                canonical_status="pending_refresh",
                human_resolution_required=True,
            )
            metadata.update(canonical_status="pending_refresh", asset_dependency_fingerprint="")
        return self._proposals.save(
            revise_proposal(
                proposal,
                replace(proposal, target_id=asset.asset_id, payload=payload, metadata=metadata),
            )
        )

    def reject_candidate(
        self,
        *,
        story_id: str,
        source_revision: str,
        entity_name: str,
        asset_id: str,
        reviewed_by: str = "VSCS human reviewer",
    ) -> AutomationProposal:
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        if proposal.status is AutomationProposalStatus.REJECTED:
            raise ValueError("Rejected entity proposals cannot be changed")
        if self.is_resolved_canonical(proposal):
            raise ValueError(
                f"{entity_name!r} is already resolved canonically and cannot reject candidates."
            )
        payload = dict(proposal.payload)
        rejected = [str(item) for item in payload.get("rejected_canonical_asset_ids", [])]
        normalized = asset_id.strip().upper()
        if normalized and normalized not in rejected:
            rejected.append(normalized)
        payload["rejected_canonical_asset_ids"] = rejected
        payload["canonical_scope_reviewed_by"] = reviewed_by.strip() or "VSCS human reviewer"
        return self._proposals.save(revise_proposal(proposal, replace(proposal, payload=payload)))

    def create_story_canonical(
        self,
        *,
        story_id: str,
        source_revision: str,
        entity_name: str,
        reviewed_by: str = "VSCS human reviewer",
    ) -> Asset:
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        if self.is_resolved_canonical(proposal):
            raise ValueError(f"{entity_name!r} already has a canonical XPD identity")
        if proposal.status is AutomationProposalStatus.REJECTED:
            raise ValueError("Rejected entity proposals cannot be changed")
        category = AssetCategory(str(proposal.payload.get("expected_asset_category", "other")))
        digest = (
            hashlib.sha256(
                f"{story_id.strip().upper()}|{source_revision}|{entity_name.casefold()}".encode()
            )
            .hexdigest()[:10]
            .upper()
        )
        prefix = category.value[:3].upper()
        asset_id = f"STORY-{prefix}-{digest}"
        try:
            asset = self._assets.get(asset_id)
        except AssetNotFoundError:
            asset = self._assets.create(
                AssetCreate(
                    asset_id=asset_id,
                    name=entity_name,
                    category=category,
                    description=(
                        f"Story-introduced canonical candidate from {story_id.strip().upper()}. "
                        "Requires CAP/Master Reference review before production approval."
                    ),
                    status=AssetStatus.DRAFT,
                    tags=("story-canonical-candidate", story_id.strip().upper()),
                )
            )
        self.accept_existing(
            story_id=story_id,
            source_revision=source_revision,
            entity_name=entity_name,
            asset_id=asset.asset_id,
            reviewed_by=reviewed_by,
        )
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        payload = dict(proposal.payload)
        payload["canonical_scope"] = CanonicalScope.STORY_UNIQUE_CANONICAL.value
        payload["canonical_resolution_source"] = "human_created_draft"
        self._proposals.save(replace(proposal, payload=payload))
        return asset

    def compatible_assets(
        self,
        *,
        story_id: str,
        source_revision: str,
        entity_name: str,
        category: str | None = None,
    ) -> tuple[Asset, ...]:
        """Return canonical candidates, optionally from a human-selected category."""
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        selected_category = category or str(proposal.payload.get("expected_asset_category", ""))
        rejected = {
            str(item).upper() for item in proposal.payload.get("rejected_canonical_asset_ids", [])
        }
        return tuple(
            asset
            for asset in self._assets.list()
            if asset.category.value == selected_category and asset.asset_id not in rejected
        )

    def available_asset_categories(
        self, *, story_id: str, source_revision: str, entity_name: str
    ) -> tuple[str, ...]:
        """Return available XPD categories with the detected category first."""
        proposal = self.entity_proposal(story_id, source_revision, entity_name)
        detected = str(proposal.payload.get("expected_asset_category", ""))
        available = sorted({asset.category.value for asset in self._assets.list()})
        if detected in available:
            available.remove(detected)
            available.insert(0, detected)
        return tuple(available)

    def _safe_recommendations(
        self, story_id: str, source_revision: str
    ) -> tuple[
        tuple[tuple[AutomationProposal, CanonicalScopeRecommendation], ...],
        int,
    ]:
        story = story_id.strip().upper()
        revision = source_revision.strip()
        proposals = tuple(
            proposal
            for proposal in self._proposals.list_proposals()
            if proposal.proposal_type is AutomationProposalType.ASSET
            and proposal.provenance.source_story_id == story
            and proposal.provenance.source_revision == revision
        )
        eligible: list[tuple[AutomationProposal, CanonicalScopeRecommendation]] = []
        for proposal in proposals:
            payload = proposal.payload
            if (
                self.is_resolved_canonical(proposal)
                or proposal.status is AutomationProposalStatus.REJECTED
            ):
                continue
            if str(payload.get("canonical_scope", "")).strip():
                continue
            if str(payload.get("resolution_kind", "")) != "new":
                continue
            if str(payload.get("matched_asset_id", "")).strip():
                continue
            recommendation = self.recommend(proposal)
            if recommendation.scope not in self._SAFE_BULK_SCOPES:
                continue
            eligible.append((proposal, recommendation))
        return tuple(eligible), len(proposals)

    @classmethod
    def _is_generic_incidental(cls, tokens: frozenset[str]) -> bool:
        if not tokens or not tokens & cls._GENERIC_INCIDENTAL_NOUNS:
            return False
        allowed = cls._GENERIC_INCIDENTAL_NOUNS | cls._GENERIC_INCIDENTAL_MODIFIERS
        return tokens.issubset(allowed)

    @classmethod
    def _is_generic_location(cls, tokens: frozenset[str]) -> bool:
        if not tokens or not tokens & cls._GENERIC_LOCATION_NOUNS:
            return False
        allowed = cls._GENERIC_LOCATION_NOUNS | cls._GENERIC_LOCATION_MODIFIERS
        return tokens.issubset(allowed)

    @staticmethod
    def _tokens(value: str) -> frozenset[str]:
        normalized = "".join(ch if ch.isalnum() else " " for ch in value.casefold())
        return frozenset(normalized.split())

    @staticmethod
    def _looks_named(value: str) -> bool:
        words = value.split()
        return bool(words) and (any(char.isdigit() for char in value) or len(words) >= 2)
