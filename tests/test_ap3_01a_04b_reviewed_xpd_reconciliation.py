"""AP3-01A-04B: persisted human scope/identity replay and authority freshness."""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path

import pytest

from vscs.application.asset_resolution import AssetResolutionService
from vscs.application.assets import AssetRepository, AssetService
from vscs.application.automation import (
    AutomationProposal,
    AutomationProposalService,
    AutomationProposalStatus,
    AutomationProposalType,
    AutomationProvenance,
    AutomationSourceKind,
    CanonicalEntityAssetResolutionAutomationService,
    ProposalAcceptanceService,
    ProposalReviewGapDetectionService,
    ShotAssetBindingService,
)
from vscs.application.automation.canonical_scope_review import (
    CanonicalScope,
    CanonicalScopeReviewService,
)
from vscs.application.automation.xpd_binding import CanonicalMatchDiagnosticService
from vscs.application.caps import (
    CanonicalReferenceRepository,
    CanonicalReferenceService,
    CAPRepository,
    CAPService,
)
from vscs.application.projects import ProjectService
from vscs.application.story_analysis.ai_analysis import AssetServiceStoryEntityCatalog
from vscs.domain.assets import AssetCategory, AssetCreate, AssetStatus, AssetUpdate
from vscs.domain.caps import (
    CanonicalReferenceCreate,
    CanonicalReferenceRole,
    CanonicalReferenceType,
    CAPCreate,
    CAPStatus,
    CAPUpdate,
)
from vscs.domain.story_analysis import (
    EntityCandidate,
    EntityResolutionCategory,
    EntityResolutionResult,
)
from vscs.infrastructure.configuration import ConfigurationService
from vscs.infrastructure.database import DatabaseManager

STORY = "STORY-001"
REV = "story-revision"


@dataclass
class Services:
    assets: AssetService
    caps: CAPService
    refs: CanonicalReferenceService
    proposals: AutomationProposalService
    review: CanonicalScopeReviewService
    project: Path

    def refresh(
        self, *candidates: EntityCandidate, revision: str = REV
    ) -> tuple[AutomationProposal, ...]:
        # Reopen the project-backed proposal store to demonstrate persisted decisions.
        store = AutomationProposalService(self.proposals.projects)
        service = CanonicalEntityAssetResolutionAutomationService(
            AssetResolutionService(self.assets, self.caps, self.refs),
            store,
            AssetServiceStoryEntityCatalog(self.assets),
        )
        return service.generate(
            story_id=STORY,
            source_revision=revision,
            entity_resolution=EntityResolutionResult(
                story_id=STORY, source_revision=revision, candidates=candidates
            ),
        )

    def asset(self, asset_id: str, name: str, category: AssetCategory) -> None:
        self.assets.create(
            AssetCreate(
                asset_id=asset_id, name=name, category=category, status=AssetStatus.APPROVED
            )
        )

    def approve_cap_and_reference(self, asset_id: str) -> Path:
        cap = self.caps.create(
            CAPCreate(
                asset_id=asset_id,
                title=asset_id,
                canonical_description="Reviewed canonical identity.",
                status=CAPStatus.APPROVED,
            )
        )
        image = self.project / f"{asset_id}.png"
        image.write_bytes(b"unchanged canonical reference fixture")
        ref = self.refs.create(
            asset_id,
            CanonicalReferenceCreate(
                cap_id=cap.id,
                reference_type=CanonicalReferenceType.IMAGE,
                role=CanonicalReferenceRole.PRIMARY,
                title="Existing approved primary",
                file_path=image,
            ),
        )
        self.refs.mark_candidate(ref.id)
        self.refs.approve(ref.id, "Neill")
        return image


@pytest.fixture
def services(tmp_path: Path) -> Services:
    config = ConfigurationService(tmp_path / "settings.yaml")
    config.load()
    db = DatabaseManager()
    projects = ProjectService(config, db)
    project = tmp_path / "project"
    projects.create(project, name="AP3-01A-04B")
    assets = AssetService(projects, AssetRepository(db))
    caps = CAPService(assets, CAPRepository(db))
    refs = CanonicalReferenceService(caps, CanonicalReferenceRepository(db))
    store = AutomationProposalService(projects)
    return Services(assets, caps, refs, store, CanonicalScopeReviewService(assets, store), project)


def candidate(name: str, category: EntityResolutionCategory) -> EntityCandidate:
    return EntityCandidate(
        candidate_id=f"candidate:{category.value}:{name}",
        name=name,
        category=category,
    )


def accept(store: AutomationProposalService, proposal: AutomationProposal) -> AutomationProposal:
    store.mark_reviewed(proposal.proposal_id, reviewed_by="Neill", notes="Reviewed evidence")
    return store.accept(proposal.proposal_id, accepted_by="Neill")


def bind_existing(
    services: Services, name: str, asset_id: str, *, correction: bool = False
) -> None:
    services.review.accept_existing(
        story_id=STORY,
        source_revision=REV,
        entity_name=name,
        asset_id=asset_id,
        reviewed_by="Neill",
        allow_category_correction=correction,
    )


def test_six_entity_reconciliation_preserves_confirmed_xpd_and_guild_scope(
    services: Services,
) -> None:
    entities = (
        candidate("ISG Mauritania", EntityResolutionCategory.SHIP).model_copy(
            update={"aliases": ("Mauritania",)}
        ),
        candidate("Xorix", EntityResolutionCategory.PLANET),
        candidate("Zagkron warship formations", EntityResolutionCategory.SHIP),
        candidate("Kallambar System", EntityResolutionCategory.LOCATION),
        candidate("Orbit above Xorix", EntityResolutionCategory.LOCATION),
        candidate("Guild", EntityResolutionCategory.OTHER),
    )
    for asset_id, name, category in (
        ("CAP-SHP-001", "Mauritania", AssetCategory.SHIP),
        ("CAP-PLN-002", "Xorix", AssetCategory.PLANET),
        ("CAP-SHP-006", "Zagkron Battleship", AssetCategory.SHIP),
        ("CAP-ENV-011", "Kallambar", AssetCategory.ENVIRONMENT),
        ("CAP-ENV-004", "Xorix Orbit", AssetCategory.ENVIRONMENT),
    ):
        services.asset(asset_id, name, category)
    first = services.refresh(*entities)
    assert sum(item.payload["resolution_kind"] == "existing_canonical_asset" for item in first) == 2
    bind_existing(services, entities[2].name, "CAP-SHP-006")
    bind_existing(services, entities[3].name, "CAP-ENV-011", correction=True)
    bind_existing(services, entities[4].name, "CAP-ENV-004", correction=True)
    services.review.set_scope(
        story_id=STORY,
        source_revision=REV,
        entity_name="Guild",
        scope=CanonicalScope.SCENE_CONTINUITY,
        reviewed_by="Neill",
    )
    image = services.approve_cap_and_reference("CAP-SHP-001")
    original_hash = sha256(image.read_bytes()).digest()
    before = services.assets.list()
    refreshed = services.refresh(*entities)
    assert [item.proposal_id for item in refreshed] == [item.proposal_id for item in first]
    assert [item.payload["matched_asset_id"] for item in refreshed] == [
        "CAP-SHP-001",
        "CAP-PLN-002",
        "CAP-SHP-006",
        "CAP-ENV-011",
        "CAP-ENV-004",
        "",
    ]
    assert refreshed[0].payload["canonical_status"] == "resolved"
    assert refreshed[1].payload["canonical_status"] == "partial"
    for item in refreshed[3:5]:
        assert item.payload["expected_asset_category"] == "environment"
        assert item.payload["original_detected_asset_category"] == "location"
        assert item.payload["asset_category_corrected_by"] == "Neill"
        assert item.payload["canonical_resolution_source"] == "human_review"
        assert item.payload["canonical_status"] == "partial"
        assert item.payload["diagnostics"][0]["code"] == "cap.not_found"
    guild = refreshed[-1]
    assert guild.payload["canonical_scope"] == "scene_continuity"
    assert guild.payload["canonical_scope_reviewed_by"] == "Neill"
    assert guild.payload["canonical_status"] == "not_required"
    assert "proposed_asset_id" not in guild.payload
    assert guild.payload["human_resolution_required"] is False
    assert services.assets.list() == before
    assert sha256(image.read_bytes()).digest() == original_hash
    report = CanonicalMatchDiagnosticService(services.assets, services.proposals).review(
        story_id=STORY, source_revision=REV
    )
    assert report.resolved_count == 5
    assert report.scoped_count == 1
    assert services.refresh(*entities) == refreshed
    summary = ProposalAcceptanceService(services.proposals).accept_eligible_current(
        story_id=STORY, source_revision=REV, reviewed_by="Neill"
    )
    assert summary.accepted_now == 2  # Mauritania and the local scope decision only.
    assert summary.blocked == 4
    gaps = ProposalReviewGapDetectionService(services.proposals).review(
        story_id=STORY, source_revision=REV
    )
    assert not any(gap.proposal_id == guild.proposal_id for gap in gaps.gaps)
    assert services.refresh(*entities)[-1].status is AutomationProposalStatus.ACCEPTED


@pytest.mark.parametrize(
    "scope",
    [CanonicalScope.PROMPT_ELEMENT, CanonicalScope.SCENE_CONTINUITY, CanonicalScope.DEFERRED],
)
def test_scope_remains_authoritative_even_if_matching_asset_appears(
    services: Services, scope: CanonicalScope
) -> None:
    entity = candidate("Guild", EntityResolutionCategory.OTHER)
    services.refresh(entity)
    services.review.set_scope(
        story_id=STORY,
        source_revision=REV,
        entity_name=entity.name,
        scope=scope,
        reviewed_by="Neill",
    )
    services.asset("CAP-OTH-001", "Guild", AssetCategory.OTHER)
    fresh = services.refresh(entity)[0]
    assert fresh.payload["canonical_scope"] == scope.value
    assert fresh.payload["matched_asset_id"] == ""
    assert "proposed_asset_id" not in fresh.payload
    assert fresh.payload["canonical_status"] == (
        "deferred" if scope is CanonicalScope.DEFERRED else "not_required"
    )
    assert bool(ProposalAcceptanceService._eligibility_blocker(fresh)) == (
        scope is CanonicalScope.DEFERRED
    )


def test_rejected_candidate_never_reinstated_on_refresh(services: Services) -> None:
    entity = candidate("Guild", EntityResolutionCategory.OTHER)
    services.refresh(entity)
    services.asset("CAP-OTH-001", "Guild", AssetCategory.OTHER)
    services.review.reject_candidate(
        story_id=STORY,
        source_revision=REV,
        entity_name=entity.name,
        asset_id="CAP-OTH-001",
        reviewed_by="Neill",
    )
    refreshed = services.refresh(entity)[0]
    assert refreshed.payload["rejected_canonical_asset_ids"] == ["CAP-OTH-001"]
    assert refreshed.payload["matched_asset_id"] == ""
    assert refreshed.payload["human_resolution_required"] is True
    assert refreshed.payload["canonical_status"] == "human_resolution_required"


def test_reviewed_draft_identity_reused_without_duplicate_creation(services: Services) -> None:
    entity = candidate("Listening Post 17", EntityResolutionCategory.LOCATION)
    services.refresh(entity)
    asset = services.review.create_story_canonical(
        story_id=STORY, source_revision=REV, entity_name=entity.name, reviewed_by="Neill"
    )
    refreshed = services.refresh(entity)[0]
    assert refreshed.target_id == asset.asset_id
    assert refreshed.payload["canonical_scope"] == "story_unique_canonical"
    assert refreshed.payload["canonical_resolution_source"] == "human_created_draft"
    assert refreshed.payload["canonical_status"] == "partial"
    assert len(services.assets.list()) == 1
    assert services.refresh(entity)[0] == refreshed


@pytest.mark.parametrize("change", ["cap", "category", "missing"])
def test_changed_authority_requires_new_acceptance_but_preserves_identity(
    services: Services, change: str
) -> None:
    entity = candidate("Named region", EntityResolutionCategory.LOCATION)
    services.asset("CAP-ENV-001", "Different XPD name", AssetCategory.ENVIRONMENT)
    services.refresh(entity)
    bind_existing(services, entity.name, "CAP-ENV-001", correction=True)
    pending = services.review.entity_proposal(STORY, REV, entity.name)
    assert pending.target_id == "CAP-ENV-001"
    assert pending.payload["canonical_status"] == "pending_refresh"
    assert ProposalAcceptanceService._eligibility_blocker(pending)
    services.approve_cap_and_reference("CAP-ENV-001")
    accepted = accept(services.proposals, services.refresh(entity)[0])
    assert accepted.status is AutomationProposalStatus.ACCEPTED
    assert services.refresh(entity)[0] == accepted
    if change == "cap":
        services.caps.update("CAP-ENV-001", CAPUpdate(status=CAPStatus.DRAFT))
    elif change == "category":
        services.assets.update("CAP-ENV-001", AssetUpdate(category=AssetCategory.PROP))
    else:
        services.caps.delete("CAP-ENV-001")
        services.assets.delete("CAP-ENV-001")
    # Another candidate now has an exact name; it must not take over the human binding.
    services.asset("CAP-LOC-002", "Named region", AssetCategory.LOCATION)
    refreshed = services.refresh(entity)[0]
    assert refreshed.target_id == accepted.target_id
    assert refreshed.payload["canonical_resolution_source"] == "human_review"
    assert refreshed.payload["asset_category_corrected_by"] == "Neill"
    assert refreshed.status is AutomationProposalStatus.PROPOSED
    assert refreshed.accepted_by == ""
    assert refreshed.provenance.proposal_version == accepted.provenance.proposal_version + 1
    assert "Neill" in refreshed.metadata["superseded_human_review"]
    assert refreshed.payload["canonical_status"] != "resolved"
    assert ProposalAcceptanceService._eligibility_blocker(refreshed)
    assert services.refresh(entity)[0] == refreshed
    if change != "cap":
        shot = AutomationProposal(
            proposal_id="SHOT-PROP-1",
            proposal_type=AutomationProposalType.SHOT,
            target_id="SHOT-1",
            payload={"description": "Named region"},
            provenance=AutomationProvenance(
                source_kind=AutomationSourceKind.STORY,
                source_story_id=STORY,
                source_revision=REV,
                source_scope="shot",
            ),
        )
        services.proposals.save(shot)
        report = ShotAssetBindingService(services.proposals).bind(
            story_id=STORY, source_revision=REV
        )
        assert report.binding_count == 0
        assert report.unresolved_entity_count == 1


def test_rejected_proposal_and_unrelated_planning_remain_unchanged(services: Services) -> None:
    entity = candidate("Unknown ship", EntityResolutionCategory.SHIP)
    old = services.refresh(entity)[0]
    rejected = services.proposals.reject(old.proposal_id, rejected_by="Neill", notes="Not canon")
    plan = replace(
        rejected,
        proposal_id="PLAN-1",
        proposal_type=AutomationProposalType.EPISODE,
        target_id="EP-001",
        status=AutomationProposalStatus.ACCEPTED,
        accepted_by="Neill",
        rejected_by="",
        payload={"title": "Episode"},
    )
    services.proposals.save(plan)
    services.asset("CAP-SHP-009", "Unknown ship", AssetCategory.SHIP)
    assert services.refresh(entity)[0] == rejected
    assert services.proposals.proposal(plan.proposal_id) == plan
    new_revision = services.refresh(entity, revision="second-revision")[0]
    assert new_revision.proposal_id != rejected.proposal_id
    assert new_revision.status is AutomationProposalStatus.PROPOSED
    assert services.proposals.proposal(rejected.proposal_id) == rejected
