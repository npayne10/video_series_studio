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


def package(
    reviewed=True, planet="Visible Planet", active_label="Vehicle/Ship", future_label="Vehicle/Ship"
):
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
                notes="Gradual reveal through frame 239 (formation)."
                if reviewed and i == 2
                else "",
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
    return SimpleNamespace(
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


def encounter(**kwargs):
    return SpanScopedProviderInputCompiler().compile(package(**kwargs)).spans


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


def cinematic_source():
    source = package()
    source.production_authority.update(
        camera={
            "screen_direction": "preserve_previous",
            "movement": "track",
            "camera_height_frame": "ship_relative",
            "movement_notes": "Track steadily with the carrier for one continuous 15-second shot. Allow the formations to become visible between seconds 4 and 10.",
        },
        continuity={"screen_direction": "left_to_right"},
    )
    prose = (
        "The Mauritania continues its established approach. "
        "The guarded approach remains established through the end of the shot. "
        "Let the gradual reveal build scale and tension without battle or firing. "
        "4\u201310 seconds: The distant shapes become visible."
    )
    source.positive_prompt = prose + " Position the camera at ship centre level."
    source.motion_prompt = prose + " The environment remains visually stable throughout the shot."
    source.negative_prompt = "No firing; no cropping; no premature reveal"
    return source


def test_encounter_node_138_is_local_to_each_span():
    from vscs.application.production_execution.provider_span_governance import (
        ProviderSpanGovernanceCompiler,
    )
    from vscs.infrastructure.production_execution.minimax_h3_comfyui_provider import (
        MiniMaxH3ComfyUIWorkflowCompiler,
    )
    from vscs.infrastructure.production_execution.minimax_h3_prompt_policy import (
        MiniMaxH3PromptPolicyCompiler,
    )

    source = cinematic_source()
    spans = SpanScopedProviderInputCompiler().compile(source).spans
    outputs = []
    for metadata, span in zip(
        ProviderSpanGovernanceCompiler().compile(source).spans, spans, strict=True
    ):
        policy = MiniMaxH3PromptPolicyCompiler().compile(
            governance=metadata,
            reference_slots=span.reference_slots,
            base_positive_prompt=span.positive_prompt,
            base_negative_prompt=span.negative_prompt,
            base_motion_prompt=span.motion_prompt,
        )
        text = MiniMaxH3ComfyUIWorkflowCompiler._provider_prompt(
            SimpleNamespace(
                positive_prompt=policy.positive_prompt,
                motion_prompt=policy.motion_prompt,
                negative_prompt=policy.negative_prompt,
                prompt_validated_rules=(),
            )
        )
        outputs.append(text.lower())
    first, second = outputs
    for text in outputs:
        for forbidden in (
            "guarded approach",
            "end of the shot",
            "gradual reveal build",
            "10 seconds",
        ):
            assert forbidden not in text
        for expected in (
            "ship centre level",
            "mauritania",
            "left to right",
            "parallel",
            "apparent scale",
            "no firing",
            "no cropping",
            "visually stable",
        ):
            assert expected in text
    for forbidden in ("reveal", "zagkron", "formation", "cap-shp-006"):
        assert forbidden not in first
    assert "without slowing" in first and "without slowing" not in second
    assert "local guide" in second and "first 6 seconds" in second
    assert second.count("gradually reveal") == 1 and "cap-shp-006" in second


def test_direction_freshness_and_non_tracking_camera():
    source = cinematic_source()
    compiler = SpanScopedProviderInputCompiler()
    original = compiler.compile(source)
    source.production_authority["continuity"]["screen_direction"] = "right_to_left"
    reverse = compiler.compile(source)
    assert reverse.fingerprint != original.fingerprint
    assert all("right to left" in span.motion_prompt for span in reverse.spans)
    source.production_authority["camera"]["movement"] = "static"
    source.production_authority["continuity"] = {}
    for span in compiler.compile(source).spans:
        assert "parallel" not in span.motion_prompt and "left to right" not in span.motion_prompt


def test_unreviewed_timing_keeps_original_prose():
    source = package(reviewed=False)
    source.positive_prompt = "Let the gradual reveal build."
    assert (
        "gradual reveal"
        in SpanScopedProviderInputCompiler().compile(source).spans[0].positive_prompt
    )


def test_camera_height_alone_does_not_authorize_parallel_tracking():
    source = cinematic_source()
    source.production_authority["camera"]["movement_notes"] = (
        "Do not track parallel to the carrier."
    )
    source.negative_prompt = "No cropping through the final frame."
    first, _ = SpanScopedProviderInputCompiler().compile(source).spans
    assert "parallel" not in first.motion_prompt
    assert "No cropping" in first.negative_prompt
