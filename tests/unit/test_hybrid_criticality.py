"""Hybrid qualification uses the reported production instructions, without network calls."""

from dataclasses import replace

import pytest

from vscs.application.caps.asset_criticality import (
    AssetCriticality,
    AssetShotEvidence,
    AssetUsage,
    assess_asset_criticality,
)
from vscs.application.caps.hybrid_criticality import (
    SemanticCandidate,
    SemanticProposal,
    SemanticResponse,
    propose_unresolved,
)
from vscs.application.caps.production_criticality import ProductionCriticalitySnapshot

ACTION = (
    "From a three-quarter front-left view, the automated inspection camera advances slowly "
    "toward the console, showing it beside the separate workstation."
)
OBJECTIVE = (
    "Keep the console and workstation visibly distinct, reveal the console controls clearly, "
    "and end on the console."
)
PURPOSE = (
    "Establish the unoccupied inspection bay and conclude the automated diagnostics at the console."
)


def snapshot():
    assets = (
        ("console", "Diagnostic console", "visible_asset", True, False),
        ("bay", "Engineering inspection bay", "visible_asset", None, False),
        ("workstation", "Maintenance workstation", "visible_asset", None, False),
        ("ship", "Deep-space survey vessel", "setting_context", False, True),
        ("camera", "Automated inspection camera", "camera_viewpoint", False, True),
    )
    assessments = []
    bindings = []
    for asset, name, scope, visible, exempt in assets:
        evidence = AssetShotEvidence(
            asset,
            "story",
            "scene",
            "shot",
            f"governed-binding:{asset}",
            "revision",
            usage=AssetUsage.CONTEXT_ONLY if exempt else AssetUsage.UNKNOWN,
            visible=visible,
        )
        assessments.append(
            assess_asset_criticality(
                asset_id=asset, scope_id="scope", evidence=(evidence,), expected_shot_ids=("shot",)
            )
        )
        bindings.append((asset, asset, name, scope, True, exempt))
    fields = (
        ("required_action", ACTION),
        ("production_objective", OBJECTIVE),
        ("narrative_purpose", PURPOSE),
    )
    return ProductionCriticalitySnapshot(
        "story",
        "episode",
        tuple(assessments),
        (),
        "fingerprint",
        tuple((asset[0], "shot") for asset in assets),
        (("shot", fields),),
        tuple(bindings),
    )


def proposal(asset, alias, field, excerpt, usage):
    return SemanticProposal(
        asset_id=asset,
        shot_id="shot",
        alias=alias,
        field=field,
        excerpt=excerpt,
        usage=usage,
        detailed_fidelity_required=False,
        story_critical_visual_identity=False,
        rationale="Explicit production instruction",
    )


class Provider:
    identity = "fake:test"

    def __init__(self, proposals):
        self.response = SemanticResponse(proposals=tuple(proposals))
        self.calls = []

    def propose(self, candidates: tuple[SemanticCandidate, ...]) -> SemanticResponse:
        self.calls.append(candidates)
        return self.response


def proposals():
    return (
        proposal("console", "console", "required_action", ACTION, AssetUsage.PRIMARY),
        proposal("bay", "inspection bay", "narrative_purpose", PURPOSE, AssetUsage.PRIMARY),
        proposal(
            "workstation", "workstation", "production_objective", OBJECTIVE, AssetUsage.SECONDARY
        ),
    )


def test_actual_production_batch_and_cache(tmp_path):
    provider = Provider(proposals())
    original = snapshot()
    result = propose_unresolved(original, provider, tmp_path)
    assert result.requests == 1
    assert len(provider.calls) == 1
    assert {item.asset_id for item in provider.calls[0]} == {"console", "bay", "workstation"}
    assert {item.asset_id: item.classification for item in result.proposals} == {
        "console": AssetCriticality.FEATURED,
        "bay": AssetCriticality.FEATURED,
        "workstation": AssetCriticality.SUPPORTING,
    }
    assert len(result.unresolved_pairs) == 3
    assert original.assessments[0].highest_evidenced_class is None
    cached = propose_unresolved(original, provider, tmp_path, max_requests=0)
    assert cached.cache_hits == 1 and cached.requests == 0
    assert cached.proposals == result.proposals
    changed = propose_unresolved(
        replace(original, fingerprint="changed"), provider, tmp_path, max_requests=0
    )
    assert not changed.proposals
    assert changed.cache_hits == 0


@pytest.mark.parametrize(
    "change",
    [
        {"asset_id": "ship"},
        {"shot_id": "other"},
        {"alias": "workstation"},
        {"excerpt": "invented console excerpt"},
        {"field": "wrong"},
        {"usage": AssetUsage.CONTEXT_ONLY},
    ],
)
def test_reject_untrusted_proposal(tmp_path, change):
    provider = Provider((proposals()[0].model_copy(update=change),))
    result = propose_unresolved(snapshot(), provider, tmp_path)
    assert not result.proposals
    assert result.warnings
    assert not list(tmp_path.glob("*.json"))


def test_duplicate_proposals_not_used(tmp_path):
    provider = Provider((proposals()[0], proposals()[0]))
    assert not propose_unresolved(snapshot(), provider, tmp_path).proposals


def test_zero_budget(tmp_path):
    provider = Provider(proposals())
    result = propose_unresolved(snapshot(), provider, tmp_path, max_requests=0)
    assert result.requests == 0 and not provider.calls and not result.proposals


def test_ambiguous_alias(tmp_path):
    original = snapshot()
    bindings = tuple(
        (item[0], item[1], "Auxiliary console", *item[3:]) if item[1] == "workstation" else item
        for item in original.binding_context
    )
    provider = Provider((proposals()[0],))
    result = propose_unresolved(replace(original, binding_context=bindings), provider, tmp_path)
    assert not result.proposals


def test_provider_failure_is_advisory(tmp_path):
    class Failing:
        identity = "fake:failure"

        def propose(self, candidates):
            raise RuntimeError("secret provider details")

    result = propose_unresolved(snapshot(), Failing(), tmp_path)
    assert result.requests == 1 and not result.proposals
    assert len(result.unresolved_pairs) == 3
    assert "secret" not in str(result.warnings)
