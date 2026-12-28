"""AP3-AUTO-07 exercises live XPD, compiled Shot IDs and human visibility decisions."""

from dataclasses import replace

import pytest
from tests.unit.test_governed_asset_resolution_service import _approved_named_asset, _options
from tests.unit.test_proposal_acceptance_orchestration import _provenance, _save_structure

from vscs.application.asset_resolution import AssetResolutionRequest, register_asset_resolution
from vscs.application.assets import AssetService
from vscs.application.automation import (
    AutomationProposal,
    AutomationProposalService,
    AutomationProposalStatus,
    AutomationProposalType,
    ProposalAcceptanceService,
    ProposalAutoCompilationOrchestrator,
)
from vscs.application.automation.canonical_readiness import canonical_finding
from vscs.application.automation.review_gaps import (
    ProposalReviewGapDetectionService,
    ReviewGapSeverity,
)
from vscs.application.automation.service import AutomationProposalError
from vscs.application.projects import ProjectService
from vscs.application.shots import ShotPlanningService
from vscs.application.story import (
    EpisodePlanningService,
    GovernedShotPlanningService,
    ScenePlanningService,
    ShotAssetVisualScope,
    StoryLifecycleService,
    register_governed_asset_resolution,
)
from vscs.bootstrap import build_application_context
from vscs.domain.assets import AssetCategory, AssetCreate, AssetStatus, AssetUpdate

KEY = {"story_id": "STORY-001", "source_revision": "rev-1"}
SYSTEM = "CAP-ENV-011"
SHOT = "EP-001-SCN-001-SHT-001"


@pytest.fixture
def route(tmp_path):
    context = build_application_context(_options(tmp_path))
    try:
        services = context.services
        projects = services.require(ProjectService)
        projects.create(tmp_path / "Demo", name="Demo")
        lifecycle = StoryLifecycleService(projects)
        lifecycle.create_story(title="Xorix")
        episodes = EpisodePlanningService(projects, lifecycle)
        scenes = ScenePlanningService(projects, episodes)
        shots = GovernedShotPlanningService(projects, scenes, services.require(ShotPlanningService))
        services.register(GovernedShotPlanningService, shots)
        register_asset_resolution(services)
        bindings = register_governed_asset_resolution(services)
        store = AutomationProposalService(projects)
        store.governed_assets = bindings
        compiler = ProposalAutoCompilationOrchestrator(projects, store, episodes, scenes, shots)
        _save_structure(store)
        shot = store.proposal("AUT-SHOT-1")
        store.save(
            replace(
                shot,
                payload={
                    **shot.payload,
                    "target_runtime_seconds": 9,
                    "required_action": "The Mauritania continues toward distant Xorix through the Kallambar System. The carrier and planet are both clearly established.",
                },
            )
        )
        store.save(
            replace(
                shot,
                proposal_id="AUT-SHOT-2",
                target_id="EP-001-SC-001-SHT-002",
                payload={
                    **shot.payload,
                    "sequence_number": 2,
                    "target_runtime_seconds": 9,
                    "title": "Encounter",
                    "required_action": "Xorix fills the view.",
                },
            )
        )
        ProposalAcceptanceService(store).accept_eligible_current(**KEY, reviewed_by="Reviewer")
        assert not compiler.compile_current(**KEY, compiled_by="Reviewer").blockers
        services.require(AssetService).create(
            AssetCreate(
                asset_id=SYSTEM,
                name="Kallambar System",
                category=AssetCategory.ENVIRONMENT,
                status=AssetStatus.APPROVED,
                tags=("xpd:cap_status=Locked",),
            )
        )
        _approved_named_asset(
            context, tmp_path, asset_id="CAP-PLN-002", name="Xorix", category=AssetCategory.PLANET
        )
        result = bindings.resolver.resolve(
            AssetResolutionRequest(SYSTEM, expected_category=AssetCategory.ENVIRONMENT)
        )
        assert {d.code for d in result.diagnostics} == {"cap.not_found"}
        asset = store.save(
            AutomationProposal(
                proposal_id="AUT-ASSET-1",
                proposal_type=AutomationProposalType.ASSET,
                target_id=SYSTEM,
                provenance=_provenance(),
                metadata={"asset_dependency_fingerprint": result.fingerprint.checksum},
                payload={
                    "asset": {
                        "asset_id": SYSTEM,
                        "category": "environment",
                        "status": "approved",
                        "checksum": result.asset.checksum,
                        "tags": list(result.asset.tags),
                    },
                    "canonical_status": "partial",
                    "canonical_scope": "project_canonical",
                    "canonical_scope_reviewed_by": "Reviewer",
                    "canonical_resolution_source": "human_review",
                    "matched_asset_id": SYSTEM,
                    "expected_asset_category": "environment",
                    "resolution_kind": "existing_canonical_asset",
                    "diagnostics": [{"code": "cap.not_found"}],
                },
            )
        )
        rows = bindings.apply_inferred_requirements(
            SHOT, bindings.infer_requirements(SHOT, include_ai=False)
        )
        route = next(r for r in rows if r.asset_id == SYSTEM)
        assert not canonical_finding(store, asset).deferred
        bindings.review_visual_scope(
            route.binding_id,
            scope=ShotAssetVisualScope.SETTING_CONTEXT,
            reviewed_by="Reviewer",
            reason="Travel route only. Xorix remains visible.",
        )
        second = "EP-001-SCN-001-SHT-002"
        bindings.create(
            shot_id=second,
            sequence_number=1,
            role="Visible Planet",
            requirement="Show Xorix",
            expected_category=AssetCategory.PLANET,
            asset_id="CAP-PLN-002",
        )
        yield store, compiler, bindings, asset
    finally:
        context.shutdown()


def test_context_is_maintenance_never_canonical_approval(route):
    store, compiler, bindings, asset = route
    before = bindings.planning_file.read_bytes()
    report = ProposalReviewGapDetectionService(store).review(**KEY)
    gap = next(g for g in report.gaps if g.target_id == SYSTEM)
    assert gap.severity is ReviewGapSeverity.INFO, gap
    assert SHOT in gap.evidence and "Locked" in gap.evidence
    summary = ProposalAcceptanceService(store).accept_eligible_current(
        **KEY, reviewed_by="Reviewer"
    )
    assert not summary.blocked and len(summary.maintenance) == 1
    assert asset.proposal_id not in summary.accepted_proposal_ids
    compiled = compiler.compile_current(**KEY, compiled_by="Reviewer")
    assert not compiled.blockers and compiled.maintenance == summary.maintenance
    assert compiler.last_report() == compiled
    assert store.proposal(asset.proposal_id).status is AutomationProposalStatus.PROPOSED
    store.mark_reviewed(asset.proposal_id, reviewed_by="Reviewer")
    with pytest.raises(AutomationProposalError, match="Deferred canonical maintenance"):
        store.accept(asset.proposal_id, accepted_by="Reviewer")
    assert bindings.planning_file.read_bytes() == before


@pytest.mark.parametrize(
    "change",
    ["visible", "mixed", "shot", "fingerprint", "mapping", "proposal", "unavailable", "missing"],
)
def test_missing_or_changed_scope_restores_blocker(route, change):
    store, compiler, bindings, asset = route
    assert canonical_finding(store, asset).deferred
    row = next(r for r in bindings.list_bindings() if r.asset_id == SYSTEM)
    if change == "visible":
        bindings.review_visual_scope(
            row.binding_id,
            scope=ShotAssetVisualScope.VISIBLE_ASSET,
            reviewed_by="Reviewer",
            reason="Depict the entire system.",
        )
    elif change == "mixed":
        bindings.create(
            shot_id=SHOT,
            sequence_number=5,
            role="Visible environment",
            requirement="Show the system",
            expected_category=AssetCategory.ENVIRONMENT,
            asset_id=SYSTEM,
        )
    elif change == "shot":
        bindings.shots.return_to_draft(SHOT)
    elif change == "fingerprint":
        bindings.resolver.assets.update(SYSTEM, AssetUpdate(description="New system specification"))
    elif change == "mapping":
        compiler.report_file.unlink()
    elif change == "unavailable":
        store.governed_assets = None
    elif change == "missing":
        bindings.delete(row.binding_id)
    else:
        shot = store.proposal("AUT-SHOT-1")
        store.save(replace(shot, payload={**shot.payload, "required_action": "Show the system."}))
    finding = canonical_finding(store, asset)
    assert not finding.deferred and "cap.not_found" in finding.evidence
    summary = ProposalAcceptanceService(store).accept_eligible_current(
        **KEY, reviewed_by="Reviewer"
    )
    assert summary.blocked == 1 and not summary.maintenance
    if change in {"visible", "mixed"}:
        report = compiler.compile_current(**KEY, compiled_by="Reviewer")
        assert report.blocked_proposals == 1 and not report.maintenance


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("asset.category_mismatch", "identity"),
        ("asset.not_found", "identity"),
        ("cap.not_approved", "unapproved profile"),
        ("asset.not_approved", "approval"),
        ("reference.approved_missing", "reference coverage"),
        ("unrecognized", "incomplete"),
    ],
)
def test_specific_diagnostics_do_not_waive_other_failures(route, code, expected):
    store, _, _, asset = route
    changed = store.save(replace(asset, payload={**asset.payload, "diagnostics": [{"code": code}]}))
    finding = canonical_finding(store, changed)
    assert not finding.deferred and expected in finding.summary


def test_another_shot_must_have_current_coverage(route):
    store, _, bindings, asset = route
    assert canonical_finding(store, asset).deferred
    bindings.create(
        shot_id="EP-001-SCN-001-SHT-002",
        sequence_number=2,
        role="Wider system",
        requirement="Show the system",
        expected_category=AssetCategory.ENVIRONMENT,
        asset_id=SYSTEM,
    )
    assert not canonical_finding(store, asset).deferred


def test_review_dialog_identifies_deferred_proposal_without_acceptance(route, qtbot):
    from vscs.presentation.dialogs.automation_proposal_review_dialog import (
        AutomationProposalReviewDialog,
    )

    store, compiler, _, asset = route
    dialog = AutomationProposalReviewDialog(
        store, **KEY, acceptance=ProposalAcceptanceService(store), orchestrator=compiler
    )
    qtbot.addWidget(dialog)
    dialog.tree.setCurrentItem(dialog._tree_item_by_id[asset.proposal_id])
    assert "Deferred canonical maintenance" in dialog.details.toPlainText()
    assert "cap.not_found" in dialog.details.toPlainText()
    assert not dialog.accept_selected_button.isEnabled()
    assert store.proposal(asset.proposal_id) == asset
