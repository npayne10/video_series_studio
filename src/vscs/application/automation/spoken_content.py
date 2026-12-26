"""Conservative normalisation of explicit no-speech placeholders."""

from __future__ import annotations

from .contracts import AutomationProposal, AutomationProposalType

_NO_SPEECH = frozenset(
    {
        "no dialogue",
        "no dialogue or spoken content",
        "no dialogue or speech",
        "no spoken content",
        "no speech",
        "no dialogue required",
        "no spoken dialogue",
    }
)


def normalize_spoken_content(value: str, dialogue_requirement: object) -> str:
    """Remove only explicit silence markers for a Shot explicitly requiring no dialogue."""
    marker = " ".join(value.split()).casefold().removesuffix(".")
    if dialogue_requirement == "" and marker in _NO_SPEECH:
        return ""
    return value


def has_no_speech_placeholder(
    proposal: AutomationProposal, parent: AutomationProposal | None
) -> bool:
    """Check exact parent, target and revision before identifying a repairable placeholder."""
    if (
        proposal.proposal_type is not AutomationProposalType.ACTION_PERFORMANCE
        or parent is None
        or parent.proposal_type is not AutomationProposalType.SHOT
        or parent.proposal_id != proposal.metadata.get("parent_shot_proposal_id")
        or parent.target_id != proposal.target_id
        or parent.provenance.source_story_id != proposal.provenance.source_story_id
        or parent.provenance.source_revision != proposal.provenance.source_revision
    ):
        return False
    value = proposal.payload.get("spoken_content")
    return (
        isinstance(value, str)
        and bool(value)
        and normalize_spoken_content(value, parent.payload.get("dialogue_requirement")) == ""
    )
