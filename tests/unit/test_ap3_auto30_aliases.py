from types import SimpleNamespace

import pytest

from vscs.application.production_execution.internal_render_spans import (
    GovernedInternalRenderSpanCompiler,
)
from vscs.application.production_execution.span_scoped_provider_inputs import (
    SpanScopedProviderCompilationError,
    SpanScopedProviderInputCompiler,
)
from vscs.application.production_execution.timed_reference_activation import (
    TimedCanonicalReferenceActivationCompiler,
)
from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)


def encounter(planet="Visible Planet", active_label="Vehicle/Ship", future_label="Vehicle/Ship"):
    assets = ["CAP-PLN-002", "CAP-SHP-001", "CAP-SHP-006"]
    plan = TimedAssetPresencePlan(
        "EP-001-SCN-002-SHT-001",
        24,
        360,
        tuple(
            TimedAssetPresence(
                a,
                TimedAssetKind.SHIP if i else TimedAssetKind.PLANET,
                96 if i == 2 else 0,
                359,
                AssetPresenceIntroduction.REVEAL if i == 2 else AssetPresenceIntroduction.PRESENT,
                canonical_reference_ids=(f"ref{i}",),
                notes="Gradual reveal through frame 239 (formation)." if i == 2 else "",
            )
            for i, a in enumerate(assets)
        ),
    )
    spans = GovernedInternalRenderSpanCompiler().compile(plan)
    refs = {
        "status": "passed",
        "references": [
            {
                "asset_id": a,
                "reference_id": f"ref{i}",
                "role": ["environment_reference", "primary_identity", "group_identity"][i],
                "provider_ready": True,
            }
            for i, a in enumerate(assets)
        ],
    }
    for ref, label in zip(refs["references"], [planet, active_label, future_label], strict=True):
        ref.update(label=f"{ref['asset_id']} — {label}", source_path=f"{ref['asset_id']}.png")
    act = TimedCanonicalReferenceActivationCompiler().compile(plan, spans, refs)
    records = [
        {
            "asset_id": a,
            "requirement": f"{name} is required by the governed Shot/Scene contract.",
            "role": "Vehicle/Ship" if i else "Visible Planet",
        }
        for i, (a, name) in enumerate(
            zip(assets, ["Xorix", "Mauritania", "Zagkron Battleship"], strict=True)
        )
    ]
    return (
        SpanScopedProviderInputCompiler()
        .compile(
            SimpleNamespace(
                shot_id=plan.shot_id,
                frame_count=360,
                package_fingerprint="a" * 64,
                timed_asset_presence=plan.to_dict(),
                internal_render_spans=spans.to_dict(),
                timed_reference_activation=act.to_dict(),
                reference_plan=refs,
                production_authority={"assets": records},
                composition_plan={},
                positive_prompt="Track the ship toward Xorix. Zagkron approaches. A fleet appears.",
                negative_prompt="No cropping. No Zagkron duplicates.",
                motion_prompt="Maintain ship heading. Reveal the formation.",
            )
        )
        .spans
    )


def test_shared_ship_role_preserves_active_ship_and_hides_formation():
    opening, reveal = encounter()
    assert set(opening.active_asset_ids) == {"CAP-PLN-002", "CAP-SHP-001"}
    assert "CAP-SHP-001 — Vehicle/Ship" in opening.positive_prompt
    assert "Maintain ship heading" in opening.motion_prompt
    assert {"Zagkron", "Battleship", "CAP-SHP-006", "ref2"} <= set(opening.omitted_future_aliases)
    for channel in (opening.positive_prompt, opening.negative_prompt, opening.motion_prompt):
        for hidden in ("zagkron", "formation", "fleet", "cap-shp-006"):
            assert hidden not in channel.lower()
    assert "ref2" not in opening.active_reference_ids
    assert "ref2" in reveal.active_reference_ids
    assert "CAP-SHP-006 — Vehicle/Ship" in reveal.positive_prompt
    assert "multiple distinct vessels" in reveal.motion_prompt


@pytest.mark.parametrize("leak", ["Zagkron", "CAP-SHP-006", "ref2", "Battleship", "fleet"])
def test_real_identity_leak_in_active_label_is_blocked(leak):
    with pytest.raises(
        SpanScopedProviderCompilationError, match=r"leaks future asset semantics: .*" + leak
    ):
        encounter(planet=f"Visible Planet {leak}")


def test_non_role_ship_token_remains_protected():
    with pytest.raises(
        SpanScopedProviderCompilationError, match=r"leaks future asset semantics: .*Ship"
    ):
        encounter(future_label="Ghost Ship")


def test_no_shared_role_keeps_ship_filter():
    opening, _ = encounter(active_label="Mauritania")
    assert {"Vehicle", "Ship"} <= set(opening.omitted_future_aliases)
    assert "Maintain ship heading" not in opening.motion_prompt
