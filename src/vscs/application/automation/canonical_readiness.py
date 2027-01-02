"""Read-only Story diagnostics. A scoped deferral never grants canonical authority."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vscs.application.asset_resolution import AssetResolutionRequest
from vscs.domain.assets import AssetCategory, AssetStatus

from .canonical_review_state import reviewed_local_scope
from .contracts import AutomationProposal, AutomationProposalStatus, AutomationProposalType

if TYPE_CHECKING:
    from vscs.application.story.asset_resolver import GovernedAssetResolutionService

    from .service import AutomationProposalService


@dataclass(frozen=True)
class CanonicalFinding:
    summary: str
    evidence: str
    repair: str
    deferred: bool = False

    @property
    def message(self) -> str:
        return f"{self.summary} {self.evidence} {self.repair}"


class _ScopeUnavailableError(Exception):
    """Current project evidence cannot establish exclusively nonvisual use."""


def _scope_evidence(
    store: AutomationProposalService,
    proposal: AutomationProposal,
    bindings: GovernedAssetResolutionService,
    checksum: str,
    codes: set[str],
    authority: dict[str, str] | None,
) -> str:
    from .accepted_proposal_integration import _compiled_report

    origin = proposal.provenance
    if bindings.projects is not store.projects:
        raise _ScopeUnavailableError("Project mismatch.")
    if authority is None:
        report = _compiled_report(store)
        if (report.get("story_id"), report.get("source_revision")) != (
            origin.source_story_id,
            origin.source_revision,
        ):
            raise _ScopeUnavailableError("No compilation for this Story revision.")
        authority = report.get("authority_map")
    if not isinstance(authority, dict):
        raise _ScopeUnavailableError("Missing compiled Shot mapping.")
    current = [
        p
        for p in store.list_proposals()
        if p.provenance.source_story_id == origin.source_story_id
        and p.provenance.source_revision == origin.source_revision
    ]
    if proposal not in current:
        raise _ScopeUnavailableError("Proposal changed. Refresh the review.")
    proposed = [p for p in current if p.proposal_type is AutomationProposalType.SHOT]
    mapped = {authority.get(p.target_id) for p in proposed}
    if not proposed or len(mapped) != len(proposed) or not all(p.consumable for p in proposed):
        raise _ScopeUnavailableError("Incomplete accepted Shot set.")
    shots = bindings.shots
    episodes = shots.scenes.episodes.list_plans(story_id=origin.source_story_id)
    plans = [
        shot
        for episode in episodes
        for scene in shots.scenes.list_plans(episode_id=episode.episode_id)
        for shot in shots.list_plans(scene_id=scene.scene_id)
    ]
    if mapped != {s.shot_id for s in plans}:
        raise _ScopeUnavailableError("Compiled Shot coverage differs from the Story.")
    # The map alone is insufficient after a Shot proposal has been replaced.
    sources = {authority[p.target_id]: p.payload for p in proposed}
    for plan in plans:
        source = sources[plan.shot_id]
        if (
            authority.get(source.get("scene_id", "")) != plan.scene_id
            or source.get("sequence_number") != plan.sequence_number
        ):
            raise _ScopeUnavailableError(f"Changed Shot mapping for {plan.shot_id}.")
        if any(
            str(source.get(key, "")).strip() != getattr(plan, key)
            for key in (
                "title",
                "narrative_purpose",
                "required_action",
                "production_objective",
                "dialogue_requirement",
                "continuity_in",
                "continuity_out",
            )
        ):
            raise _ScopeUnavailableError(f"Changed Shot content for {plan.shot_id}.")
        if tuple(source.get("shot_constraints", ())) != plan.shot_constraints:
            raise _ScopeUnavailableError(f"Changed Shot constraints for {plan.shot_id}.")
    asset_id = proposal.target_id
    category = AssetCategory(proposal.payload["expected_asset_category"])
    result = bindings.resolver.resolve(AssetResolutionRequest(asset_id, expected_category=category))
    asset = result.asset
    if (
        asset is None
        or asset.asset_id != asset_id
        or asset.category is not category
        or asset.status is not AssetStatus.APPROVED
        or asset.checksum != checksum
        or result.fingerprint is None
        or result.fingerprint.checksum != proposal.metadata.get("asset_dependency_fingerprint")
        or {d.code for d in result.diagnostics} != codes
    ):
        raise _ScopeUnavailableError("Asset or profile evidence changed. Refresh Story entities.")
    names = [asset.name, asset_id, *proposal.payload.get("aliases", [])]
    if not asset.name.strip():
        raise _ScopeUnavailableError("Missing asset name.")
    evidence = []
    for shot in plans:
        if not shots.is_production_ready(shot):
            raise _ScopeUnavailableError(f"{shot.shot_id} is not Ready and current.")
        rows = bindings.list_bindings(shot_id=shot.shot_id)
        if not rows:
            raise _ScopeUnavailableError(f"No bindings for {shot.shot_id}.")
        uses = [r for r in rows if r.asset_id == asset_id]
        if not uses:
            # Never infer an exemption from a missing binding. Check unbound mentions
            # and the deterministic preview, without invoking a semantic provider.
            if any(bindings._asset_name_in_shot(name, shot) for name in names if name) or any(
                item.matched_asset_id == asset_id
                for item in bindings.infer_requirements(shot.shot_id, include_ai=False)
            ):
                raise _ScopeUnavailableError(f"Unbound use in {shot.shot_id}.")
            continue
        for row in uses:
            if (
                row.shot_id != shot.shot_id
                or row.expected_category is not category
                or row.asset_dependency_hash != result.fingerprint.checksum
                or not bindings.is_scope_exempt(row)
            ):
                raise _ScopeUnavailableError(
                    f"{row.binding_id} is visible, stale or lacks a valid scope review."
                )
            evidence.append(f"{shot.shot_id} ({row.visual_scope.value}, {row.scope_reviewed_by})")
    if not evidence:
        raise _ScopeUnavailableError("No reviewed binding found.")
    return ", ".join(evidence)


def canonical_finding(
    store: AutomationProposalService | None,
    proposal: AutomationProposal,
    authority: dict[str, str] | None = None,
) -> CanonicalFinding | None:
    if proposal.proposal_type is not AutomationProposalType.ASSET or reviewed_local_scope(proposal):
        return None
    data = proposal.payload
    status = data.get("canonical_status")
    human = data.get("human_resolution_required")
    diagnostics = data.get("diagnostics") or []
    if not isinstance(diagnostics, (tuple, list)):
        diagnostics = [{"code": "invalid diagnostics"}]
    codes = {str(d.get("code", "")) if isinstance(d, dict) else "" for d in diagnostics}
    if status == "resolved" and not human and not codes:
        return None
    asset = data.get("asset")
    asset_id = proposal.target_id
    category = data.get("expected_asset_category")
    evidence = f"{asset_id} — {', '.join(sorted(codes)) or data.get('resolution_note') or status or 'unknown'}."
    if (
        not isinstance(asset, dict)
        or not asset_id
        or not category
        or data.get("resolution_kind") != "existing_canonical_asset"
        or data.get("matched_asset_id") != asset_id
        or asset.get("asset_id") != asset_id
        or category != asset.get("category")
        or codes & {"asset.category_mismatch", "asset.not_found"}
    ):
        return CanonicalFinding(
            "Canonical asset identity is unresolved.",
            evidence,
            "Review the identity and category in Review XPD Matches.",
        )
    if human or asset.get("status") != "approved" or "asset.not_approved" in codes:
        return CanonicalFinding(
            "Asset requires human review or approval.",
            evidence,
            "Check asset governance and refresh Story entities.",
        )
    if "cap.not_found" in codes:
        summary = "Matched asset has no Canonical Asset Profile."
        repair = "Check the profile import for the existing asset and refresh Story entities."
        if any(
            str(tag).casefold() == "xpd:cap_status=locked" for tag in asset.get("tags", []) or []
        ):
            evidence += " XPD Locked is an import tag only."
    elif "cap.not_approved" in codes:
        summary = "Matched asset has an unapproved profile."
        repair = "Review the existing CAP and refresh Story entities."
    elif any(code.startswith("reference.") for code in codes):
        summary = "Matched asset lacks required approved reference coverage."
        repair = "Check the approved reference library and refresh Story entities."
    else:
        summary = "Canonical readiness is incomplete."
        repair = "Check the current asset diagnostics and refresh Story entities."
    if (
        status == "partial"
        and codes in ({"cap.not_found"}, {"reference.approved_missing"})
        and data.get("canonical_scope") == "project_canonical"
        and isinstance(data.get("canonical_scope_reviewed_by"), str)
        and data["canonical_scope_reviewed_by"].strip()
        and data.get("canonical_resolution_source") == "human_review"
        and proposal.status is not AutomationProposalStatus.REJECTED
        and asset.get("checksum")
        and store is not None
        and store.governed_assets is not None
    ):
        try:
            uses = _scope_evidence(
                store, proposal, store.governed_assets, asset["checksum"], codes, authority
            )
        except _ScopeUnavailableError as exc:
            evidence += f" {exc}"
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
            evidence += " Unable to read current Shot or asset evidence."
        else:
            return CanonicalFinding(
                "Deferred canonical maintenance. " + summary,
                f"{evidence} Reviewed nonvisual use only — {uses}.",
                "Leave this asset unaccepted. Resolve coverage before visible use.",
                True,
            )

    return CanonicalFinding(summary, evidence, repair)
