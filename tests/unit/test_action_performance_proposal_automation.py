from dataclasses import replace
from pathlib import Path

import pytest

from vscs.application.automation import (
    ActionPerformanceProposalAutomationService,
    AutomationProposal,
    AutomationProposalError,
    AutomationProposalService,
    AutomationProposalStatus,
    AutomationProposalType,
    AutomationProvenance,
    AutomationSourceKind,
    TemplateActionPerformanceProposalProvider,
)
from vscs.application.automation.action_performance import ActionPerformanceProposalDraft
from vscs.application.automation.spoken_content import normalize_spoken_content
from vscs.application.projects import ProjectService
from vscs.infrastructure.configuration import ConfigurationService


def _service(
    tmp_path: Path,
) -> tuple[ActionPerformanceProposalAutomationService, AutomationProposalService]:
    configuration = ConfigurationService(tmp_path / "settings.yaml")
    configuration.load()
    projects = ProjectService(configuration)
    projects.create(tmp_path / "project", name="Phase 19.5.6 Test")
    store = AutomationProposalService(projects)
    store.save(
        AutomationProposal(
            proposal_id="AUT-SHOT-1",
            proposal_type=AutomationProposalType.SHOT,
            target_id="EP-001-SC-001-SHT-001",
            payload={
                "required_action": "James enters the bridge.",
                "dialogue_requirement": "Report.",
                "continuity_in": "Corridor",
                "continuity_out": "At console",
                "target_runtime_seconds": 12,
            },
            provenance=AutomationProvenance(
                source_kind=AutomationSourceKind.AI_INFERENCE,
                source_story_id="STORY-001",
                source_revision="rev-1",
                source_scope="scene",
                provider="test",
                model="test",
            ),
        )
    )
    return ActionPerformanceProposalAutomationService(
        TemplateActionPerformanceProposalProvider(), store
    ), store


def test_performance_automation_creates_proposal_without_authority(tmp_path: Path) -> None:
    service, store = _service(tmp_path)
    proposals = service.generate(
        story_id="STORY-001",
        source_text="James enters the bridge and says, Report.",
        source_revision="rev-1",
    )
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.proposal_type is AutomationProposalType.ACTION_PERFORMANCE
    assert proposal.status.value == "proposed"
    assert not proposal.consumable
    assert proposal.payload["temporal_narrative"] == "James enters the bridge."
    assert proposal.payload["spoken_content"] == "Report."
    assert proposal.metadata["parent_shot_proposal_id"] == "AUT-SHOT-1"
    assert len(store.list_proposals()) == 2


def test_performance_automation_requires_current_shot_proposals(tmp_path: Path) -> None:
    service, _store = _service(tmp_path)
    with pytest.raises(ValueError, match="Shot proposals"):
        service.generate(story_id="STORY-001", source_text="Story", source_revision="rev-2")


class _SilenceProvider(TemplateActionPerformanceProposalProvider):
    def propose_action_performance(
        self,
        *,
        story_id: str,
        source_text: str,
        shot_payload: dict[str, object],
    ) -> ActionPerformanceProposalDraft:
        draft = super().propose_action_performance(
            story_id=story_id, source_text=source_text, shot_payload=shot_payload
        )
        return replace(draft, spoken_content="No dialogue or spoken content.")


def _silent_shot(store: AutomationProposalService) -> None:
    shot = store.proposal("AUT-SHOT-1")
    assert shot is not None
    store.save(replace(shot, payload={**shot.payload, "dialogue_requirement": ""}))


@pytest.mark.parametrize(
    ("spoken", "requirement", "expected"),
    [
        ("No dialogue or spoken content.", "", ""),
        (" NO SPEECH. ", "", ""),
        ("Report.", "", "Report."),
        ('"No speech."', "", '"No speech."'),
        ("No speech.", "No speech.", "No speech."),
        ("No speech.", None, "No speech."),
        ("No dialogue. Keep moving.", "", "No dialogue. Keep moving."),
    ],
)
def test_silence_normalization_preserves_real_dialogue(
    spoken: str, requirement: object, expected: str
) -> None:
    assert normalize_spoken_content(spoken, requirement) == expected


def test_provider_silence_is_normalized_before_persistence(tmp_path: Path) -> None:
    _, store = _service(tmp_path)
    _silent_shot(store)
    service = ActionPerformanceProposalAutomationService(_SilenceProvider(), store)
    (proposal,) = service.generate(
        story_id="STORY-001", source_text="Silent inspection.", source_revision="rev-1"
    )
    assert proposal.payload["spoken_content"] == ""
    assert proposal.metadata["no_speech_original"] == "No dialogue or spoken content."
    assert store.proposal(proposal.proposal_id) == proposal
    assert proposal.status is AutomationProposalStatus.PROPOSED


def test_existing_silence_proposal_requires_offline_repair(tmp_path: Path) -> None:
    service, store = _service(tmp_path)
    _silent_shot(store)
    (proposal,) = service.generate(
        story_id="STORY-001", source_text="Silent inspection.", source_revision="rev-1"
    )
    original = store.save(
        replace(
            proposal,
            payload={**proposal.payload, "spoken_content": "No dialogue or spoken content."},
        )
    )
    with pytest.raises(AutomationProposalError, match="before review"):
        store.mark_reviewed(original.proposal_id, reviewed_by="Operator")
    with pytest.raises(AutomationProposalError, match="current Proposed"):
        store.normalize_no_speech(
            original.proposal_id,
            story_id="STORY-001",
            source_revision="rev-2",
            reviewer="Operator",
        )
    assert store.proposal(original.proposal_id) == original
    repaired = store.normalize_no_speech(
        original.proposal_id, story_id="STORY-001", source_revision="rev-1", reviewer="Operator"
    )
    assert repaired.payload == {**original.payload, "spoken_content": ""}
    assert repaired.metadata["no_speech_original"] == original.payload["spoken_content"]
    assert repaired.metadata["no_speech_normalized_by"] == "Operator"
    assert repaired.provenance == replace(original.provenance, proposal_version=2)
    assert repaired.status is AutomationProposalStatus.PROPOSED
    assert not repaired.human_reviewed
    store.mark_reviewed(repaired.proposal_id, reviewed_by="Operator")
    accepted = store.accept(repaired.proposal_id, accepted_by="Operator")
    assert accepted.consumable
    assert accepted.payload["spoken_content"] == ""
    with pytest.raises(AutomationProposalError, match="current Proposed"):
        store.normalize_no_speech(
            accepted.proposal_id,
            story_id="STORY-001",
            source_revision="rev-1",
            reviewer="Operator",
        )
    assert store.proposal(accepted.proposal_id) == accepted
