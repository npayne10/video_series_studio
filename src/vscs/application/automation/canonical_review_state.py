"""Shared review state for refreshing current Story entity proposals."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from .contracts import AutomationProposal, AutomationProposalStatus, AutomationProposalType

LOCAL_SCOPES = frozenset({"prompt_element", "scene_continuity"})
REVIEW_FIELDS = (
    "canonical_scope",
    "canonical_scope_reviewed_by",
    "canonical_scope_resolution_source",
    "canonical_resolution_source",
    "original_detected_asset_category",
    "asset_category_resolution_source",
    "asset_category_corrected_by",
    "rejected_canonical_asset_ids",
)


def reviewed_local_scope(proposal: AutomationProposal) -> bool:
    """A human-scoped local entity is not an unresolved global asset."""
    payload = proposal.payload
    return (
        proposal.proposal_type is AutomationProposalType.ASSET
        and payload.get("canonical_scope") in LOCAL_SCOPES
        and bool(str(payload.get("canonical_scope_reviewed_by", "")).strip())
        and not payload.get("matched_asset_id")
        and payload.get("resolution_kind") == "non_global_scope"
    )


def identity_blocked(payload: Mapping[str, Any]) -> bool:
    """Missing or incompatible identity is distinct from incomplete CAP coverage."""
    return any(
        isinstance(item, dict)
        and item.get("code") in {"asset.not_found", "asset.category_mismatch"}
        for item in payload.get("diagnostics", [])
    )


def revise_proposal(
    current: AutomationProposal, refreshed: AutomationProposal
) -> AutomationProposal:
    """Retain exact review on unchanged content; invalidate changed authority only."""
    if current.status is AutomationProposalStatus.REJECTED:
        return current
    if (
        current.target_id == refreshed.target_id
        and current.payload == refreshed.payload
        and current.metadata.get("asset_dependency_fingerprint", "")
        == refreshed.metadata.get("asset_dependency_fingerprint", "")
    ):
        return current

    metadata = {**current.metadata, **refreshed.metadata}
    if current.human_reviewed or current.status is AutomationProposalStatus.ACCEPTED:
        metadata["superseded_human_review"] = json.dumps(
            {
                "status": current.status.value,
                "reviewed_by": current.reviewed_by,
                "accepted_by": current.accepted_by,
                "review_notes": current.review_notes,
                "proposal_version": current.provenance.proposal_version,
                "target_id": current.target_id,
                "asset_dependency_fingerprint": current.metadata.get(
                    "asset_dependency_fingerprint", ""
                ),
            },
            sort_keys=True,
        )
    return replace(
        refreshed,
        status=AutomationProposalStatus.PROPOSED,
        reviewed_by="",
        accepted_by="",
        rejected_by="",
        review_notes="",
        provenance=replace(
            refreshed.provenance,
            proposal_version=current.provenance.proposal_version + 1,
        ),
        metadata=metadata,
    )


def scoped_resolution(scope: str) -> dict[str, Any]:
    """An explicit local/deferred decision does not carry an XPD match or asset requirement."""
    local = scope in LOCAL_SCOPES
    return {
        "match_kind": "new",
        "resolution_kind": "non_global_scope" if local else "deferred",
        "matched_asset_id": "",
        "matched_asset_name": "",
        "canonical_status": "not_required" if local else "deferred",
        "human_resolution_required": not local,
    }
