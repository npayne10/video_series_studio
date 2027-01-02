"""Project-backed persistence and human governance for automation proposals."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from vscs.application.projects import ProjectNotOpenError, ProjectService

from .canonical_readiness import canonical_finding
from .contracts import (
    AutomationProposal,
    AutomationProposalStatus,
    AutomationProposalType,
    AutomationProvenance,
    AutomationSourceKind,
)
from .spoken_content import has_no_speech_placeholder

if TYPE_CHECKING:
    from vscs.application.story.asset_resolver import GovernedAssetResolutionService


class AutomationProposalError(RuntimeError):
    """Raised when an automation proposal cannot be processed safely."""


class AutomationProposalService:
    """Persist reviewable proposals without mutating governed production authority."""

    FILE_NAME = "automation_proposals.json"
    SCHEMA_VERSION = "1.0"

    def __init__(self, projects: ProjectService, *, install_hooks: bool = True) -> None:
        self.projects = projects
        self.governed_assets: GovernedAssetResolutionService | None = None
        from .accepted_proposal_integration import install_accepted_proposal_consumption

        if install_hooks:
            install_accepted_proposal_consumption(self)

    @property
    def proposal_file(self) -> Path:
        if self.projects.project_directory is None:
            raise ProjectNotOpenError("No VSCS project is currently open")
        return self.projects.project_directory / "automation" / self.FILE_NAME

    def list_proposals(self) -> tuple[AutomationProposal, ...]:
        path = self.proposal_file
        if not path.is_file():
            return ()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            proposals = tuple(self._from_dict(item) for item in raw.get("proposals", []))
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise AutomationProposalError(f"Unable to load automation proposals: {exc}") from exc
        return tuple(sorted(proposals, key=lambda item: item.proposal_id))

    def proposal(self, proposal_id: str) -> AutomationProposal | None:
        normalized = proposal_id.strip().upper()
        return next(
            (item for item in self.list_proposals() if item.proposal_id == normalized),
            None,
        )

    def save(self, proposal: AutomationProposal) -> AutomationProposal:
        """Persist a proposal. Production approval is intentionally outside this service."""
        normalized = proposal.proposal_id.strip().upper()
        if not normalized:
            raise ValueError("Automation proposal ID is required")
        if not proposal.target_id.strip():
            raise ValueError("Automation proposal target ID is required")
        proposals = {item.proposal_id: item for item in self.list_proposals()}
        stored = replace(
            proposal, proposal_id=normalized, target_id=proposal.target_id.strip().upper()
        )
        proposals[stored.proposal_id] = stored
        self._write(tuple(proposals.values()))
        return stored

    def needs_no_speech_normalization(self, proposal: AutomationProposal) -> bool:
        """Return whether current parent evidence identifies a silence placeholder."""
        parent_id = proposal.metadata.get("parent_shot_proposal_id", "")
        return bool(parent_id) and has_no_speech_placeholder(proposal, self.proposal(parent_id))

    def normalize_no_speech(
        self,
        proposal_id: str,
        *,
        story_id: str,
        source_revision: str,
        reviewer: str,
    ) -> AutomationProposal:
        """Repair a current Proposed silence marker without provider or approval activity."""
        current = self._require(proposal_id)
        operator = reviewer.strip()
        if not operator:
            raise ValueError("Human operator identity is required")
        if (
            current.status is not AutomationProposalStatus.PROPOSED
            or current.provenance.source_story_id != story_id.strip().upper()
            or current.provenance.source_revision != source_revision.strip()
            or not self.needs_no_speech_normalization(current)
        ):
            raise AutomationProposalError(
                "Only a current Proposed performance silence placeholder can be normalized"
            )
        return self.save(
            replace(
                current,
                payload={**current.payload, "spoken_content": ""},
                provenance=replace(
                    current.provenance,
                    proposal_version=current.provenance.proposal_version + 1,
                ),
                metadata={
                    **current.metadata,
                    "no_speech_original": str(current.payload["spoken_content"]),
                    "no_speech_normalization": "offline operator-confirmed",
                    "no_speech_normalized_by": operator,
                    "no_speech_normalized_at": datetime.now(UTC).isoformat(),
                },
            )
        )

    def mark_reviewed(
        self,
        proposal_id: str,
        *,
        reviewed_by: str,
        notes: str = "",
    ) -> AutomationProposal:
        current = self._require(proposal_id)
        reviewer = reviewed_by.strip()
        if not reviewer:
            raise ValueError("Human reviewer identity is required")
        if current.status is not AutomationProposalStatus.PROPOSED:
            raise AutomationProposalError("Only Proposed automation can enter human review")
        if self.needs_no_speech_normalization(current):
            raise AutomationProposalError(
                "Normalize the explicit no-speech placeholder before review"
            )
        updated = replace(
            current,
            status=AutomationProposalStatus.REVIEWED,
            reviewed_by=reviewer,
            review_notes=notes.strip(),
        )
        return self.save(updated)

    @staticmethod
    def environment_blocker(proposal: AutomationProposal) -> str:
        if proposal.proposal_type is AutomationProposalType.ENVIRONMENT:
            from .environment import reviewed_environment

            try:
                reviewed_environment(proposal)
            except (TypeError, ValueError) as exc:
                return f"Environment proposal requires correction. {exc}"
        return ""

    def camera_blocker(self, proposal: AutomationProposal) -> str:
        if proposal.proposal_type is AutomationProposalType.CAMERA:
            from .camera_reference import resolve_camera

            try:
                resolve_camera(self, proposal)
            except (ValueError, TypeError) as exc:
                return f"Camera proposal requires review. {exc}"
        return ""

    def clarify_camera(
        self, proposal: AutomationProposal, frame: str, reviewer: str
    ) -> AutomationProposal:
        from vscs.domain.camera_height import CameraHeightFrame

        from .camera_reference import FrameChoiceRequiredError, resolve_camera

        current = self._require(proposal.proposal_id)
        if (
            current != proposal
            or not reviewer.strip()
            or current.status
            not in (AutomationProposalStatus.PROPOSED, AutomationProposalStatus.REVIEWED)
        ):
            raise AutomationProposalError(
                "Refresh the proposal and enter the human reviewer first."
            )
        try:
            resolve_camera(self, current)
        except FrameChoiceRequiredError:
            resolved = resolve_camera(self, current, choice=CameraHeightFrame(frame))
        else:
            raise AutomationProposalError("This proposal does not require a height choice.")
        return self.save(
            replace(
                current,
                status=AutomationProposalStatus.PROPOSED,
                reviewed_by="",
                metadata={
                    **current.metadata,
                    "height_frame_reviewer": reviewer.strip(),
                    "reviewed_height_frame": resolved.frame.value,
                },
            )
        )

    def accept(self, proposal_id: str, *, accepted_by: str) -> AutomationProposal:
        """Accept for governed planner consumption; never approve production authority."""
        current = self._require(proposal_id)
        reviewer = accepted_by.strip()
        if not reviewer:
            raise ValueError("Human identity is required to accept automation")
        if current.status is not AutomationProposalStatus.REVIEWED or not current.human_reviewed:
            raise AutomationProposalError("Automation must be human-reviewed before acceptance")
        blocker = self.environment_blocker(current) or self.camera_blocker(current)
        if blocker:
            raise AutomationProposalError(blocker)
        finding = canonical_finding(self, current)
        if finding:
            raise AutomationProposalError(finding.message)
        if self.needs_no_speech_normalization(current):
            raise AutomationProposalError("Reject and replace the reviewed no-speech placeholder")
        updated = replace(
            current,
            status=AutomationProposalStatus.ACCEPTED,
            accepted_by=reviewer,
        )
        return self.save(updated)

    def reject(
        self,
        proposal_id: str,
        *,
        rejected_by: str,
        notes: str,
    ) -> AutomationProposal:
        current = self._require(proposal_id)
        reviewer = rejected_by.strip()
        reason = notes.strip()
        if not reviewer or not reason:
            raise ValueError("Human identity and rejection notes are required")
        if current.status not in {
            AutomationProposalStatus.PROPOSED,
            AutomationProposalStatus.REVIEWED,
        }:
            raise AutomationProposalError("Only unconsumed automation may be rejected")
        updated = replace(
            current,
            status=AutomationProposalStatus.REJECTED,
            rejected_by=reviewer,
            review_notes=reason,
            reviewed_by=current.reviewed_by or reviewer,
        )
        return self.save(updated)

    def _require(self, proposal_id: str) -> AutomationProposal:
        proposal = self.proposal(proposal_id)
        if proposal is None:
            raise AutomationProposalError(
                f"Automation proposal {proposal_id.strip().upper()} does not exist"
            )
        return proposal

    def _write(self, proposals: tuple[AutomationProposal, ...]) -> None:
        path = self.proposal_file
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "written_at": datetime.now(UTC).isoformat(),
            "proposals": [
                self._to_dict(item) for item in sorted(proposals, key=lambda p: p.proposal_id)
            ],
        }
        temporary = path.with_suffix(path.suffix + ".tmp")
        try:
            temporary.write_text(
                json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, default=str)
                + "\n",
                encoding="utf-8",
            )
            temporary.replace(path)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            raise AutomationProposalError(f"Unable to save automation proposals: {exc}") from exc

    @staticmethod
    def _to_dict(proposal: AutomationProposal) -> dict[str, Any]:
        raw = asdict(proposal)
        raw["proposal_type"] = proposal.proposal_type.value
        raw["status"] = proposal.status.value
        raw["provenance"]["source_kind"] = proposal.provenance.source_kind.value
        return raw

    @staticmethod
    def _from_dict(raw: dict[str, Any]) -> AutomationProposal:
        provenance_raw = dict(raw["provenance"])
        provenance_raw["source_kind"] = AutomationSourceKind(str(provenance_raw["source_kind"]))
        return AutomationProposal(
            proposal_id=str(raw["proposal_id"]),
            proposal_type=AutomationProposalType(str(raw["proposal_type"])),
            target_id=str(raw["target_id"]),
            payload=dict(raw.get("payload", {})),
            provenance=AutomationProvenance(**provenance_raw),
            status=AutomationProposalStatus(str(raw.get("status", "proposed"))),
            review_notes=str(raw.get("review_notes", "")),
            reviewed_by=str(raw.get("reviewed_by", "")),
            accepted_by=str(raw.get("accepted_by", "")),
            rejected_by=str(raw.get("rejected_by", "")),
            metadata={str(key): str(value) for key, value in dict(raw.get("metadata", {})).items()},
        )
