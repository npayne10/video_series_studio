from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from vscs.application.production_execution import (
    GovernedInternalRenderSpanCompiler,
    GovernedIntroductionKeyframeRequirementCompiler,
    GovernedIntroductionKeyframeStore,
    TimedCanonicalReferenceActivationCompiler,
)
from vscs.application.production_execution.package_compilation import CompiledProductionPackage
from vscs.application.production_execution.span_scoped_provider_inputs import (
    SpanReferenceSlot,
    SpanScopedProviderInputs,
)
from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)
from vscs.infrastructure.production_execution.h3_resolution import H3ResolutionPlan

from vscs.infrastructure.production_execution import (
    MiniMaxH3SpanAdapterCompiler,
    MiniMaxH3SpanAdapterError,
)
from vscs.infrastructure.production_execution.minimax_h3_span_adapter import (
    MINIMAX_H3_DURATION_VALIDATION_CANDIDATES_SECONDS,
    MINIMAX_H3_MAXIMUM_DIRECT_DURATION_SECONDS,
    MiniMaxH3SpanExecution,
    _h3_provider_frame_count,
    _require_h3_direct_duration,
)


def test_h3_direct_duration_policy_targets_rtx5060ti_revalidation_envelope() -> None:
    assert MINIMAX_H3_MAXIMUM_DIRECT_DURATION_SECONDS == 15
    assert MINIMAX_H3_DURATION_VALIDATION_CANDIDATES_SECONDS == (8, 10, 12, 15)

    expected_provider_frames = {
        8: 192,
        10: 243,
        12: 294,
        15: 362,
    }
    for seconds, provider_frames in expected_provider_frames.items():
        governed_frames = seconds * 24
        _require_h3_direct_duration(governed_frames, frames_per_second=24)
        assert _h3_provider_frame_count(governed_frames) == provider_frames

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="provider-capacity subdivision is required",
    ):
        _require_h3_direct_duration(361, frames_per_second=24)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_governed_boundary_registry(
    project: Path,
    *,
    source_shot_id: str = "EP-001-SCN-001-SHT-001",
) -> Path:
    image = project / ".vscs" / "governed_shot_boundaries" / source_shot_id / "GBF-TEST.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    image.write_bytes(b"published-governed-shot-boundary")
    registry = project / ".vscs" / "governed_shot_boundaries.json"
    registry.parent.mkdir(parents=True, exist_ok=True)
    registry.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "boundaries": [
                    {
                        "schema_version": "1.0",
                        "boundary_id": "GBF-TEST",
                        "shot_id": source_shot_id,
                        "status": "published",
                        "image_path": image.relative_to(project).as_posix(),
                        "image_sha256": _sha(image),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return image


def test_h3_introduction_span_uses_local_person_count_prompt(
    tmp_path: Path,
) -> None:
    compiled = _live_shaped_projection_compiled(tmp_path)
    compiled = replace(
        compiled,
        positive_prompt=(
            "Show the Iron Horizon bridge with Xorix visible. "
            "Major Ros Rohsgard must be absent during the opening portion and enter "
            "exactly at 4.000 seconds / global frame 96. "
            "Hold one continuous wide, static, eye-level bridge shot. "
            "Frames 0-95: Ros is absent. "
            "At frame 96 Ros enters naturally. "
            "Frames 96-143: Ros remains present. "
            "Use a medium close eye level 50 mm shot."
        ),
        motion_prompt=(
            "Frames 0-95 Ros is absent. At frame 96 Ros enters. Frames 96-143 Ros remains present."
        ),
        negative_prompt=(
            "identity swap; duplicated character; "
            "Do not introduce Ros early.; "
            "Do not add extra bridge crew or other people."
        ),
    )
    _approve_intro(tmp_path, compiled)

    second = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
        compiled,
        sequence_number=2,
    )

    combined = " ".join(
        (
            second.positive_prompt,
            second.motion_prompt,
            second.negative_prompt,
        )
    ).casefold()

    assert "exactly 3 people" in combined
    assert "local frame-0 guide" in combined
    assert "no additional person" in combined

    assert "frames 0-95" not in combined
    assert "frame 96" not in combined
    assert "4.000 seconds" not in combined
    assert "global frame 96" not in combined
    assert "ros is absent" not in combined
    assert "introduce ros early" not in combined
    assert "medium close" not in combined
    assert "50 mm" not in combined


def _timed() -> TimedAssetPresencePlan:
    return TimedAssetPresencePlan(
        shot_id="EP-001-SCN-001-SHT-002",
        frames_per_second=24,
        frame_count=144,
        presences=(
            TimedAssetPresence(
                asset_id="CAP-CHR-001",
                asset_kind=TimedAssetKind.CHARACTER,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-JAMES",),
            ),
            TimedAssetPresence(
                asset_id="CAP-CHR-003",
                asset_kind=TimedAssetKind.CHARACTER,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-SANDRA",),
            ),
            TimedAssetPresence(
                asset_id="CAP-LOC-021",
                asset_kind=TimedAssetKind.LOCATION,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-BRIDGE",),
            ),
            TimedAssetPresence(
                asset_id="CAP-PLN-002",
                asset_kind=TimedAssetKind.PLANET,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-XORIX",),
            ),
            TimedAssetPresence(
                asset_id="CAP-CHR-005",
                asset_kind=TimedAssetKind.CHARACTER,
                from_frame=96,
                through_frame=143,
                introduction=AssetPresenceIntroduction.ENTER,
                canonical_reference_ids=("REF-ROS",),
            ),
        ),
    )


def _reference(
    reference_id: str,
    asset_id: str,
    role: str,
    label: str,
) -> dict[str, object]:
    return {
        "reference_id": reference_id,
        "asset_id": asset_id,
        "role": role,
        "label": label,
        "reference_class": "provider_ready_derivative",
        "priority": "required",
        "subject_type": "character",
        "source_path": f"references/{reference_id}.png",
        "provider_ready": True,
        "file_checksum": f"sha-{reference_id}",
        "reference_fingerprint": f"fp-{reference_id}",
    }


def _reference_plan() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "status": "passed",
        "references": [
            _reference("REF-JAMES", "CAP-CHR-001", "primary_identity", "Commander James Spence"),
            _reference("REF-SANDRA", "CAP-CHR-003", "secondary_identity", "Sandra Crawford"),
            _reference(
                "REF-BRIDGE",
                "CAP-LOC-021",
                "environment_reference",
                "Iron Horizon bridge",
            ),
            _reference("REF-XORIX", "CAP-PLN-002", "environment_reference", "Xorix"),
            _reference("REF-ROS", "CAP-CHR-005", "secondary_identity", "Major Ros Rohsgard"),
        ],
        "diagnostics": [],
    }


def _authority() -> tuple[
    TimedAssetPresencePlan,
    object,
    object,
    object,
]:
    timed = _timed()
    spans = GovernedInternalRenderSpanCompiler().compile(timed)
    activation = TimedCanonicalReferenceActivationCompiler().compile(
        timed,
        spans,
        _reference_plan(),
    )
    requirements = GovernedIntroductionKeyframeRequirementCompiler().compile(
        spans,
        activation,
    )
    return timed, spans, activation, requirements


def _compiled(project: Path) -> CompiledProductionPackage:
    timed, spans, activation, requirements = _authority()
    opening = project / "boundaries" / "shot-opening.png"
    opening.parent.mkdir(parents=True, exist_ok=True)
    opening.write_bytes(b"governed-shot-opening")

    assets = [
        {"asset_id": "CAP-CHR-001", "name": "Commander James Spence", "category": "character"},
        {"asset_id": "CAP-CHR-003", "name": "Sandra Crawford", "category": "character"},
        {"asset_id": "CAP-CHR-005", "name": "Major Ros Rohsgard", "category": "character"},
        {"asset_id": "CAP-LOC-021", "name": "Iron Horizon bridge", "category": "location"},
        {"asset_id": "CAP-PLN-002", "name": "Xorix", "category": "planet"},
    ]
    return CompiledProductionPackage(
        task_id="PT-VIDEO-SHT-002",
        production_id="XORIX",
        episode_id="EP-001",
        scene_id="SCN-001",
        shot_id="EP-001-SCN-001-SHT-002",
        profile="production",
        authority_id="UPD-SHT-002",
        authority_revision=1,
        authority_fingerprint="authority",
        approved_by="Neill Payne",
        source_package_id="PP-SHT-002",
        source_package_fingerprint="source",
        source_schema_version="1.0",
        universal_text="governed",
        positive_prompt=(
            "Create a photorealistic bridge shot. "
            "James remains on the left side of the bridge. "
            "Sandra remains at the right control station. "
            "Ros Rohsgard enters naturally from the far left edge. "
            "Xorix remains visible through the forward display."
        ),
        negative_prompt="extra people; identity swap; do not duplicate Ros; warped faces",
        motion_prompt="James and Sandra remain stable. Ros enters naturally from the left edge.",
        previous_approved_final_frame=str(opening.relative_to(project)),
        filename_prefix="XORIX/EP-001/PT-VIDEO-SHT-002",
        width=1280,
        height=720,
        frame_count=144,
        frames_per_second=24,
        cfg=1.0,
        ic_lora_strength=1.0,
        seed=42,
        composition_plan={"assets": assets},
        production_authority={"assets": assets},
        package_fingerprint="package-fingerprint",
        timed_asset_presence=timed.to_dict(),
        internal_render_spans=spans.to_dict(),
        timed_reference_activation=activation.to_dict(),
        reference_plan=_reference_plan(),
        introduction_keyframe_requirements=requirements.to_dict(),
    )


def _live_shaped_projection_compiled(project: Path) -> CompiledProductionPackage:
    base = _compiled(project)
    timed = TimedAssetPresencePlan(
        shot_id="EP-001-SCN-001-SHT-002",
        frames_per_second=24,
        frame_count=144,
        presences=(
            TimedAssetPresence(
                asset_id="CAP-CHR-001",
                asset_kind=TimedAssetKind.CHARACTER,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-JAMES",),
            ),
            TimedAssetPresence(
                asset_id="CAP-CHR-003",
                asset_kind=TimedAssetKind.CHARACTER,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-SANDRA",),
            ),
            TimedAssetPresence(
                asset_id="CAP-ENV-004",
                asset_kind=TimedAssetKind.ENVIRONMENT,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-ENV",),
            ),
            TimedAssetPresence(
                asset_id="CAP-LOC-021",
                asset_kind=TimedAssetKind.LOCATION,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=(),
            ),
            TimedAssetPresence(
                asset_id="CAP-PLN-002",
                asset_kind=TimedAssetKind.PLANET,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-XORIX",),
            ),
            TimedAssetPresence(
                asset_id="CAP-SHP-002",
                asset_kind=TimedAssetKind.SHIP,
                from_frame=0,
                through_frame=143,
                canonical_reference_ids=("REF-SHIP",),
            ),
            TimedAssetPresence(
                asset_id="CAP-CHR-005",
                asset_kind=TimedAssetKind.CHARACTER,
                from_frame=96,
                through_frame=143,
                introduction=AssetPresenceIntroduction.ENTER,
                canonical_reference_ids=("REF-ROS",),
            ),
        ),
    )
    spans = GovernedInternalRenderSpanCompiler().compile(timed)
    references = {
        "schema_version": "1.0",
        "status": "passed",
        "references": [
            _reference("REF-JAMES", "CAP-CHR-001", "secondary_identity", "Commander James Spence"),
            _reference("REF-SANDRA", "CAP-CHR-003", "primary_identity", "Sandra Crawford"),
            {
                **_reference(
                    "REF-ENV", "CAP-ENV-004", "environment_reference", "Environment Context"
                ),
                "priority": "preferred",
                "subject_type": "environment",
            },
            {
                **_reference("REF-XORIX", "CAP-PLN-002", "environment_reference", "Xorix"),
                "priority": "preferred",
                "subject_type": "environment",
            },
            {
                **_reference(
                    "REF-SHIP", "CAP-SHP-002", "background_identity", "Iron Horizon exterior"
                ),
                "priority": "preferred",
                "subject_type": "ship",
            },
            _reference("REF-ROS", "CAP-CHR-005", "secondary_identity", "Major Ros Rohsgard"),
            {
                "reference_id": "REF-BRIDGE-COMPOSITION",
                "asset_id": None,
                "canonical_source_id": None,
                "role": "scene_composition_anchor",
                "label": "Shot composition — EP-001-SCN-001-SHT-002",
                "reference_class": "shot_composite",
                "priority": "required",
                "subject_type": "multi_subject_scene",
                "source_path": "references/CAP-LOC-021_V2_1280x720.png",
                "provider_ready": True,
                "file_checksum": "sha-bridge-composition",
                "reference_fingerprint": "fp-bridge-composition",
                "contains_environments": ["CAP-LOC-021"],
                "contains_subjects": [],
                "contains_props": [],
            },
        ],
        "diagnostics": [],
    }
    activation = TimedCanonicalReferenceActivationCompiler().compile(
        timed,
        spans,
        references,
    )
    requirements = GovernedIntroductionKeyframeRequirementCompiler().compile(
        spans,
        activation,
    )
    assets = list(base.production_authority["assets"])
    assets.extend(
        [
            {"asset_id": "CAP-ENV-004", "name": "Environment Context", "category": "environment"},
            {"asset_id": "CAP-SHP-002", "name": "Iron Horizon exterior", "category": "ship"},
        ]
    )
    return replace(
        base,
        timed_asset_presence=timed.to_dict(),
        internal_render_spans=spans.to_dict(),
        timed_reference_activation=activation.to_dict(),
        reference_plan=references,
        introduction_keyframe_requirements=requirements.to_dict(),
        production_authority={"assets": assets},
        composition_plan={"assets": assets},
    )


def _approve_intro(project: Path, compiled: CompiledProductionPackage) -> Path:
    raw = compiled.introduction_keyframe_requirements
    assert isinstance(raw, dict)
    from vscs.application.production_execution import IntroductionKeyframeRequirementPlan

    requirements = IntroductionKeyframeRequirementPlan.from_dict(raw)
    requirement = requirements.requirements[0]
    source = project / "boundaries" / "frame-000095.png"
    intro = project / "keyframes" / "frame-000096.png"
    source.parent.mkdir(parents=True, exist_ok=True)
    intro.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"exact-frame-95")
    intro.write_bytes(b"approved-frame-96-with-ros")
    store = GovernedIntroductionKeyframeStore(project)
    record = store.create_record(
        requirement,
        image_path=intro.relative_to(project).as_posix(),
        image_sha256=_sha(intro),
        source_boundary_image_path=source.relative_to(project).as_posix(),
        source_boundary_image_sha256=_sha(source),
        approved_by="Neill Payne",
        approved_at="2026-10-03T12:00:00+02:00",
    )
    store.save(record, requirement)
    return intro


def test_h3_span_adapter_isolates_references_and_uses_only_local_frame_zero_guides(
    tmp_path: Path,
) -> None:
    compiled = _compiled(tmp_path)
    intro = _approve_intro(tmp_path, compiled)

    plan = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)

    assert plan.provider_id == "minimax-h3-ref2va"
    assert plan.mode == "governed_isolated_span_ref2va"
    assert plan.governed_frame_count == 144
    assert len(plan.spans) == 2
    first, second = plan.spans

    assert (first.global_start_frame, first.global_through_frame) == (0, 95)
    assert first.governed_frame_count == 96
    assert first.provider_frame_count == 107
    assert first.provider_trim_frames == 11
    assert first.guide_frame_idx == 0
    assert first.guide_source_kind == "shot_opening_authority"
    assert "REF-ROS" not in tuple(slot.reference_id for slot in first.reference_slots)
    assert (
        "ros"
        not in " ".join(
            (first.positive_prompt, first.negative_prompt, first.motion_prompt)
        ).casefold()
    )

    assert (second.global_start_frame, second.global_through_frame) == (96, 143)
    assert second.governed_frame_count == 48
    assert second.provider_frame_count == 56
    assert second.provider_trim_frames == 8
    assert second.guide_frame_idx == 0
    assert second.guide_source_kind == "governed_introduction_keyframe"
    assert Path(second.guide_image_path) == intro.resolve(strict=False)
    assert second.guide_image_sha256 == _sha(intro)
    assert "REF-ROS" in tuple(slot.reference_id for slot in second.reference_slots)
    assert second.to_dict()["guide_semantics"] == "frame_state_anchor"
    assert second.to_dict()["temporal_asset_gate"] is False


def test_h3_live_shaped_projection_prefers_required_bridge_composition_anchor(
    tmp_path: Path,
) -> None:
    compiled = _live_shaped_projection_compiled(tmp_path)

    first = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
        compiled,
        sequence_number=1,
    )

    assert tuple(slot.asset_id for slot in first.reference_slots) == (
        "CAP-CHR-001",
        "CAP-CHR-003",
        "CAP-LOC-021",
        "CAP-PLN-002",
    )
    assert tuple(slot.reference_id for slot in first.reference_slots) == (
        "REF-JAMES",
        "REF-SANDRA",
        "REF-BRIDGE-COMPOSITION",
        "REF-XORIX",
    )
    serialized = " ".join(
        (
            first.positive_prompt,
            first.negative_prompt,
            first.motion_prompt,
            *(slot.reference_id for slot in first.reference_slots),
        )
    ).casefold()
    assert "ref-env" not in serialized
    assert "ref-ship" not in serialized
    assert "ref-ros" not in serialized
    assert "<picture 5>" not in first.positive_prompt.casefold()


def test_h3_live_shaped_projection_fills_five_slots_when_ros_becomes_active(
    tmp_path: Path,
) -> None:
    compiled = _live_shaped_projection_compiled(tmp_path)
    _approve_intro(tmp_path, compiled)

    second = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
        compiled,
        sequence_number=2,
    )

    assert tuple(slot.asset_id for slot in second.reference_slots) == (
        "CAP-CHR-001",
        "CAP-CHR-003",
        "CAP-CHR-005",
        "CAP-LOC-021",
        "CAP-PLN-002",
    )
    assert tuple(slot.reference_id for slot in second.reference_slots) == (
        "REF-JAMES",
        "REF-SANDRA",
        "REF-ROS",
        "REF-BRIDGE-COMPOSITION",
        "REF-XORIX",
    )
    assert len(second.reference_slots) == 5
    assert "REF-ENV" not in {slot.reference_id for slot in second.reference_slots}
    assert "REF-SHIP" not in {slot.reference_id for slot in second.reference_slots}


def test_h3_provider_grid_uses_native_17k_plus_5_frame_class(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)
    _approve_intro(tmp_path, compiled)
    plan = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)

    for span in plan.spans:
        assert span.provider_frame_count % 17 == 5


def test_h3_first_span_can_compile_without_future_introduction_keyframe(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)

    first = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
        compiled,
        sequence_number=1,
    )

    assert first.sequence_number == 1
    assert (first.global_start_frame, first.global_through_frame) == (0, 95)
    assert first.provider_frame_count == 107
    assert first.governed_frame_count == 96
    assert "REF-ROS" not in tuple(slot.reference_id for slot in first.reference_slots)
    assert (
        "ros"
        not in " ".join(
            (first.positive_prompt, first.negative_prompt, first.motion_prompt)
        ).casefold()
    )


def test_h3_first_span_resolves_published_previous_shot_boundary_when_legacy_path_missing(
    tmp_path: Path,
) -> None:
    compiled = _compiled(tmp_path)
    governed = _write_governed_boundary_registry(tmp_path)
    compiled = replace(
        compiled,
        previous_approved_final_frame=None,
        production_authority={
            **compiled.production_authority,
            "continuity": {
                "shot_boundary_mode": "continuous",
                "inheritance_mode": "previous-shot-closing-state",
                "previous_shot_id": "EP-001-SCN-001-SHT-001",
                "source_shot_id": "EP-001-SCN-001-SHT-001",
            },
        },
    )

    first = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
        compiled,
        sequence_number=1,
    )

    assert Path(first.guide_image_path) == governed.resolve(strict=False)
    assert first.guide_image_sha256 == _sha(governed)
    assert first.guide_source_kind == "shot_opening_authority"


def test_h3_published_previous_shot_boundary_checksum_mismatch_fails_closed(
    tmp_path: Path,
) -> None:
    compiled = _compiled(tmp_path)
    governed = _write_governed_boundary_registry(tmp_path)
    compiled = replace(
        compiled,
        previous_approved_final_frame=None,
        production_authority={
            **compiled.production_authority,
            "continuity": {
                "shot_boundary_mode": "continuous",
                "previous_shot_id": "EP-001-SCN-001-SHT-001",
            },
        },
    )
    governed.write_bytes(b"tampered-after-publication")

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="SHA-256 mismatch",
    ):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
            compiled,
            sequence_number=1,
        )


def test_h3_second_span_single_compile_still_requires_approved_intro(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="no approved Introduction Keyframe",
    ):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
            compiled,
            sequence_number=2,
        )


def test_h3_second_span_requires_approved_introduction_keyframe(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="no approved Introduction Keyframe",
    ):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)


def test_h3_first_span_requires_existing_opening_authority(tmp_path: Path) -> None:
    compiled = replace(_compiled(tmp_path), previous_approved_final_frame=None)
    _approve_intro(tmp_path, compiled)

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="requires governed Shot opening image authority",
    ):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)


def test_h3_opening_authority_checksum_is_pinned(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)
    _approve_intro(tmp_path, compiled)
    plan = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)
    first = plan.spans[0]

    opening = Path(first.guide_image_path)
    opening.write_bytes(b"mutated-opening")

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="no longer matches governed source authority",
    ):
        plan.require_source(compiled, tmp_path)


def test_h3_plan_rejects_package_fingerprint_change(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)
    _approve_intro(tmp_path, compiled)
    plan = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)

    with pytest.raises(
        MiniMaxH3SpanAdapterError,
        match="source package fingerprint changed",
    ):
        plan.require_source(replace(compiled, package_fingerprint="changed"), tmp_path)


def test_h3_reference_slots_are_exactly_span_scoped(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)
    _approve_intro(tmp_path, compiled)
    first, second = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled).spans

    assert tuple(slot.picture_tag for slot in first.reference_slots) == (
        "<Picture 1>",
        "<Picture 2>",
        "<Picture 3>",
        "<Picture 4>",
    )
    assert tuple(slot.picture_tag for slot in second.reference_slots) == (
        "<Picture 1>",
        "<Picture 2>",
        "<Picture 3>",
        "<Picture 4>",
        "<Picture 5>",
    )
    assert first.reference_image_size == "match"
    assert second.reference_image_size == "match"


def test_h3_plan_is_deterministic(tmp_path: Path) -> None:
    compiled = _compiled(tmp_path)
    _approve_intro(tmp_path, compiled)

    first = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)
    second = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)

    assert first.fingerprint == second.fingerprint
    assert first.plan_id == second.plan_id
    assert first.spans[0].reference_slot_fingerprint == (second.spans[0].reference_slot_fingerprint)
    assert first.spans[1].prompt_fingerprint == second.spans[1].prompt_fingerprint


def test_h3_priority_projection_defers_preferred_reference_beyond_five_slots(
    tmp_path: Path,
) -> None:
    compiled = _compiled(tmp_path)
    references = {
        "schema_version": "1.0",
        "status": "passed",
        "references": [
            {
                **_reference(
                    "REF-SANDRA",
                    "CAP-CHR-003",
                    "primary_identity",
                    "Sandra Crawford",
                ),
                "priority": "required",
            },
            {
                **_reference(
                    "REF-JAMES",
                    "CAP-CHR-001",
                    "secondary_identity",
                    "Commander James Spence",
                ),
                "priority": "required",
            },
            {
                **_reference(
                    "REF-BRIDGE",
                    "CAP-LOC-021",
                    "environment_reference",
                    "Iron Horizon bridge",
                ),
                "priority": "required",
            },
            {
                **_reference(
                    "REF-XORIX",
                    "CAP-PLN-002",
                    "environment_reference",
                    "Xorix",
                ),
                "priority": "required",
            },
            {
                **_reference(
                    "REF-ORBIT",
                    "CAP-ENV-004",
                    "environment_reference",
                    "Xorix Orbit",
                ),
                "priority": "preferred",
            },
            {
                **_reference(
                    "REF-SHIP",
                    "CAP-SHP-002",
                    "background_identity",
                    "Iron Horizon",
                ),
                "priority": "preferred",
            },
        ],
        "diagnostics": [],
    }
    compiled = replace(compiled, reference_plan=references)
    slot_specs = (
        ("REF-SANDRA", "CAP-CHR-003", "primary_identity", "Sandra Crawford"),
        ("REF-JAMES", "CAP-CHR-001", "secondary_identity", "Commander James Spence"),
        ("REF-BRIDGE", "CAP-LOC-021", "environment_reference", "Iron Horizon bridge"),
        ("REF-XORIX", "CAP-PLN-002", "environment_reference", "Xorix"),
        ("REF-ORBIT", "CAP-ENV-004", "environment_reference", "Xorix Orbit"),
        ("REF-SHIP", "CAP-SHP-002", "background_identity", "Iron Horizon"),
    )
    slots = tuple(
        SpanReferenceSlot(
            picture_index=index,
            picture_tag=f"<Picture {index}>",
            reference_id=reference_id,
            asset_id=asset_id,
            role=role,
            source_path=f"references/{reference_id}.png",
            semantic_label=label,
        )
        for index, (reference_id, asset_id, role, label) in enumerate(slot_specs, start=1)
    )
    declaration = " ".join(
        f"{slot.picture_tag} is the authoritative reference for {slot.semantic_label}."
        for slot in slots
    )
    span_input = SpanScopedProviderInputs(
        span_id="SPAN-001",
        sequence_number=1,
        positive_prompt=f"{declaration} Preserve the governed bridge composition.",
        negative_prompt="identity swap",
        motion_prompt="Restrained natural movement.",
        reference_slots=slots,
        active_asset_ids=tuple(slot.asset_id for slot in slots),
        active_reference_ids=tuple(slot.reference_id for slot in slots),
        omitted_future_aliases=(),
        source_execution_id="PTSE-TEST",
        source_execution_plan_fingerprint="execution-fingerprint",
    )

    projected, positive_prompt, deferred = MiniMaxH3SpanAdapterCompiler(
        tmp_path
    )._priority_projected_reference_slots(
        span_input,
        tuple(dict(item) for item in references["references"]),
    )

    assert tuple(slot.reference_id for slot in projected) == (
        "REF-SANDRA",
        "REF-JAMES",
        "REF-BRIDGE",
        "REF-XORIX",
        "REF-ORBIT",
    )
    assert deferred == ("REF-SHIP",)
    assert "<Picture 6>" not in positive_prompt
    assert "REF-SHIP" not in tuple(slot.reference_id for slot in projected)


def test_h3_accepted_anchor_path_does_not_add_empty_deferred_authority(
    tmp_path: Path,
) -> None:
    compiled = _live_shaped_projection_compiled(tmp_path)

    first = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(
        compiled,
        sequence_number=1,
    )

    assert first.deferred_reference_ids == ()
    assert "deferred_reference_ids" not in first.to_dict()


def test_h3_span_execution_serializes_deferred_reference_ids() -> None:
    slot = SpanReferenceSlot(
        picture_index=1,
        picture_tag="<Picture 1>",
        reference_id="REF-SANDRA",
        asset_id="CAP-CHR-003",
        role="primary_identity",
        source_path="references/sandra.png",
        semantic_label="Sandra Crawford",
    )
    execution = MiniMaxH3SpanExecution(
        resolution=H3ResolutionPlan(1280, 720),
        span_id="SPAN-001",
        sequence_number=1,
        global_start_frame=0,
        global_through_frame=95,
        governed_frame_count=96,
        provider_frame_count=107,
        reference_slots=(slot,),
        positive_prompt="<Picture 1> is the authoritative reference for Sandra Crawford.",
        negative_prompt="identity swap",
        motion_prompt="Restrained natural motion.",
        guide_source_kind="shot_opening_authority",
        guide_image_path="boundaries/opening.png",
        guide_image_sha256="a" * 64,
        guide_frame_idx=0,
        source_span_input_id="SSPI-TEST",
        source_span_input_plan_fingerprint="input-plan-fingerprint",
        prompt_validation_id="H3PV-TEST",
        prompt_validation_fingerprint="validation-fingerprint",
        prompt_validated_rules=("H3-001",),
        deferred_reference_ids=("REF-SHIP",),
    )

    payload = execution.to_dict()

    assert payload["deferred_reference_ids"] == ["REF-SHIP"]
    assert "REF-SHIP" not in {item["reference_id"] for item in payload["reference_slots"]}


def _new_composition_with_opening(
    project: Path,
    *,
    updates: dict[str, object] | None = None,
    omit: bool = False,
    duplicate: bool = False,
    boundary: dict[str, str] | None = None,
) -> tuple[CompiledProductionPackage, Path]:
    from PIL import Image

    compiled = _compiled(project)
    timed = _timed()
    spans = GovernedInternalRenderSpanCompiler().compile(timed)
    image = project / "opening.png"
    Image.new("RGB", (1280, 720), "gray").save(image)
    opening = {
        "reference_id": "REF-OPENING",
        "role": "start_frame_reference",
        "reference_class": "shot_composite",
        "priority": "required",
        "source_path": image.name,
        "width": 1280,
        "height": 720,
        "provider_ready": True,
        "provider_profiles": ["production-video-16x9"],
        "file_checksum": _sha(image),
        "coverage": {
            "required_features_visible": True,
            "identity_visible": True,
            "full_required_asset_visible": True,
        },
        "contains_subjects": ["CAP-CHR-001", "CAP-CHR-003"],
        "contains_props": [],
        "contains_environments": ["CAP-LOC-021", "CAP-PLN-002"],
        **(updates or {}),
    }
    plan = _reference_plan()
    plan["target"] = {
        "width": 1280,
        "height": 720,
        "profile_id": "production-video-16x9",
        "provider_id": "minimax-h3-ref2va",
    }
    references = plan["references"]
    assert isinstance(references, list)
    if not omit:
        references.append(opening)
    if duplicate:
        references.append({**opening, "reference_id": "REF-OTHER-OPENING"})
    activation = TimedCanonicalReferenceActivationCompiler().compile(timed, spans, plan)
    requirements = GovernedIntroductionKeyframeRequirementCompiler().compile(spans, activation)
    return replace(
        compiled,
        previous_approved_final_frame=None,
        reference_plan=plan,
        timed_reference_activation=activation.to_dict(),
        introduction_keyframe_requirements=requirements.to_dict(),
        production_authority={
            **compiled.production_authority,
            "continuity": boundary
            or {
                "shot_boundary_mode": "new_composition",
                "inheritance_mode": "series-entry",
            },
        },
    ), image


@pytest.mark.parametrize(
    "boundary",
    [
        {"shot_boundary_mode": "new_composition", "inheritance_mode": "series-entry"},
        {"inheritance_mode": "series-entry"},
        {
            "shot_boundary_mode": "new_composition",
            "inheritance_mode": "previous-shot-closing-state",
            "previous_shot_id": "EP-001-SCN-001-SHT-001",
        },
    ],
)
def test_new_composition_uses_reviewed_opening_not_picture_slot(tmp_path: Path, boundary) -> None:
    compiled, image = _new_composition_with_opening(tmp_path, boundary=boundary)
    _approve_intro(tmp_path, compiled)
    adapter = MiniMaxH3SpanAdapterCompiler(tmp_path)
    first = adapter.compile_execution(compiled, sequence_number=1)
    full = adapter.compile(compiled)
    assert full.spans[0] == first
    assert Path(first.guide_image_path) == image
    assert first.guide_image_sha256 == _sha(image)
    assert first.guide_frame_idx == 0
    assert first.guide_source_kind == "shot_opening_authority"
    assert "REF-OPENING" not in {
        slot.reference_id for span in full.spans for slot in span.reference_slots
    }
    assert "REF-JAMES" in {slot.reference_id for slot in first.reference_slots}
    assert full.spans[1].guide_source_kind == "governed_introduction_keyframe"


@pytest.mark.parametrize(
    "updates,reason",
    [
        ({"provider_ready": False}, "provider-ready required Shot composite"),
        ({"priority": "preferred"}, "provider-ready required Shot composite"),
        ({"reference_class": "canonical_master"}, "provider-ready required Shot composite"),
        ({"asset_id": "CAP-CHR-001"}, "provider-ready required Shot composite"),
        ({"provider_profiles": ["other"]}, "not reviewed for the target profile"),
        ({"width": 1024, "height": 1024}, "exact target dimensions"),
        ({"coverage": {}}, "explicit reviewed coverage"),
        ({"contains_subjects": ["CAP-CHR-001"]}, "required frame-zero assets"),
        (
            {"contains_subjects": ["CAP-CHR-001", "CAP-CHR-003", "CAP-CHR-005"]},
            "future or inactive assets",
        ),
        ({"file_checksum": "0" * 64}, "SHA-256 differs"),
        ({"source_path": "missing.png"}, "existing image inside"),
    ],
)
def test_invalid_opening_frame_fails_closed(tmp_path: Path, updates, reason) -> None:
    compiled, _ = _new_composition_with_opening(tmp_path, updates=updates)
    with pytest.raises(MiniMaxH3SpanAdapterError, match=reason):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(compiled, sequence_number=1)


@pytest.mark.parametrize("omit,duplicate", [(True, False), (False, True)])
def test_new_composition_requires_exactly_one_start_frame_even_with_legacy_path(
    tmp_path: Path, omit: bool, duplicate: bool
) -> None:
    compiled, _ = _new_composition_with_opening(tmp_path, omit=omit, duplicate=duplicate)
    compiled = replace(compiled, previous_approved_final_frame="boundaries/shot-opening.png")
    with pytest.raises(
        MiniMaxH3SpanAdapterError, match="exactly one approved start_frame_reference"
    ):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(compiled, sequence_number=1)


def test_continuous_shot_does_not_substitute_new_opening_reference(tmp_path: Path) -> None:
    compiled, _ = _new_composition_with_opening(
        tmp_path,
        boundary={
            "shot_boundary_mode": "continuous",
            "previous_shot_id": "EP-001-SCN-001-SHT-001",
        },
    )
    governed = _write_governed_boundary_registry(tmp_path)
    first = MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(compiled, sequence_number=1)
    assert Path(first.guide_image_path) == governed
    governed.unlink()
    with pytest.raises(MiniMaxH3SpanAdapterError, match="governed Shot opening image authority"):
        MiniMaxH3SpanAdapterCompiler(tmp_path).compile_execution(compiled, sequence_number=1)


def test_opening_image_actual_dimensions_and_changed_bytes_are_checked(tmp_path: Path) -> None:
    from PIL import Image

    compiled, image = _new_composition_with_opening(tmp_path)
    Image.new("RGB", (1024, 1024), "gray").save(image)
    adapter = MiniMaxH3SpanAdapterCompiler(tmp_path)
    with pytest.raises(MiniMaxH3SpanAdapterError, match="single 1280x720 image"):
        adapter.compile_execution(compiled, sequence_number=1)
    Image.new("RGB", (1280, 720), "blue").save(image)
    with pytest.raises(MiniMaxH3SpanAdapterError, match="SHA-256 differs"):
        adapter.compile_execution(compiled, sequence_number=1)


@pytest.mark.parametrize("explicit_motion", [False, True])
def test_ap2_15_second_instrument_shape_compiles_with_two_square_supporting_references(
    tmp_path: Path,
    explicit_motion: bool,
) -> None:
    from PIL import Image
    from vscs.application.production_execution.governed_reference_compilation import (
        GovernedReferenceCompiler,
    )
    from vscs.application.provider_reference_capacity import project_provider_reference_capacity
    from vscs.infrastructure.production_execution.provider_policy_profiles import (
        MINIMAX_H3_POLICY_PROFILE_ID,
    )

    from vscs.infrastructure.production_execution import (
        MiniMaxH3ComfyUIWorkflowCompiler,
        default_provider_policy_profile_registry,
    )

    shot = "EP-001-SCN-001-SHT-001"
    prop = "CAP-PRP-001"
    records = []
    for index, (size, role, ref_class) in enumerate(
        (
            ((1024, 1024), "prop_reference", "canonical_master"),
            ((1024, 1024), "prop_reference", "provider_ready_derivative"),
            ((1280, 720), "start_frame_reference", "shot_composite"),
        )
    ):
        path = tmp_path / f"ref-{index}.png"
        Image.new("RGB", size, (index * 50, 40, 40)).save(path)
        records.append(
            {
                "reference_id": f"REF-{index}",
                "role": role,
                "reference_class": ref_class,
                "asset_id": prop if index < 2 else None,
                "canonical_source_id": prop if index < 2 else None,
                "subject_type": "prop" if index < 2 else "multi_subject_scene",
                "priority": "required",
                "label": "Instrument inspection",
                "provider_ready": True,
                "provider_profiles": ["production-video-16x9"],
                "source_path": str(path),
                "file_checksum": _sha(path),
                "width": size[0],
                "height": size[1],
                "coverage": {
                    "required_features_visible": True,
                    "identity_visible": True,
                    "full_required_asset_visible": True,
                },
                "contains_subjects": [],
                "contains_props": [prop] if index == 2 else [],
                "contains_environments": [],
            }
        )
    resolved = GovernedReferenceCompiler(tmp_path).compile(
        {
            "status": "passed",
            "target": {
                "width": 1280,
                "height": 720,
                "profile_id": "production-video-16x9",
                "provider_id": "minimax-h3-ref2va",
            },
            "references": records,
        },
        width=1280,
        height=720,
        profile="production",
    )
    assert resolved is not None and resolved.passed
    plan = resolved.to_dict()
    policy = default_provider_policy_profile_registry().require(MINIMAX_H3_POLICY_PROFILE_ID)
    plan["provider_capacity_projection"] = project_provider_reference_capacity(
        policy, resolved.plan.references
    ).to_dict()
    timed = TimedAssetPresencePlan(
        shot_id=shot,
        frames_per_second=24,
        frame_count=360,
        presences=(
            TimedAssetPresence(
                asset_id=prop,
                asset_kind=TimedAssetKind.PROP,
                from_frame=0,
                through_frame=359,
                canonical_reference_ids=("REF-0", "REF-1"),
            ),
        ),
    )
    spans = GovernedInternalRenderSpanCompiler().compile(timed)
    activation = TimedCanonicalReferenceActivationCompiler().compile(timed, spans, plan)
    requirements = GovernedIntroductionKeyframeRequirementCompiler().compile(spans, activation)
    assets = [{"asset_id": prop, "name": "Portable Diagnostic Instrument", "category": "prop"}]
    authority = {
        "assets": assets,
        "continuity": {"shot_boundary_mode": "new_composition", "inheritance_mode": "series-entry"},
    }
    if explicit_motion:
        # Governed source based on the operator-reviewed AP2 instrument shot.
        authority.update(
            {
                "shot": {
                    "production_objective": "Show the enclosure and front-face details during the prescribed slow approach.",
                    "required_action": "The instrument remains stationary on the neutral grey inspection surface throughout the approach.",
                    "shot_constraints": [
                        "Maintain the prescribed slow advance from a three-quarter front-left viewpoint, focusing on the instrument's physical design.",
                        "The rounded rectangular enclosure measures 220 mm high, 120 mm wide and 45 mm deep, with matte dark-grey polymer housing and a brushed aluminium front faceplate.",
                        "Preserve the recessed rectangular screen in the upper half of the faceplate, three circular black buttons horizontally below it, and a single amber stripe across the lower front housing.",
                        "Preserve one recessed data connector on the right-hand side; do not alter the approach solely to reveal it.",
                    ],
                },
                "camera": {
                    "movement": "push_in",
                    "shot_size": "close_up",
                    "angle": "high",
                    "focal_length_mm": 65,
                    "camera_height_m": 0.16,
                    "composition": "Frame the complete upright instrument from a slightly elevated three-quarter front-left viewpoint matching the approved supplementary reference. Show the front face and the lateral enclosure surface on the left of the image. The right-side data connector remains naturally occluded. At frame zero, the instrument should occupy approximately 70\u201375% of the image height, with sufficient surrounding margin for the subsequent camera push-in.",
                    "movement_notes": "Advance slowly and continuously along the initial viewing axis over approximately 15 seconds. Maintain the established front-left viewpoint without orbiting. Limit the approach distance so that the complete instrument remains visible throughout the shot, including at the closing frame.",
                    "camera_constraints": [
                        "Preserve the three-quarter front-left viewpoint matching the approved supplementary reference.",
                        "Maintain the front face as the dominant visible surface.",
                        "Keep the right-side data connector naturally occluded.",
                        "Maintain approximately 70\u201375% subject height at frame zero.",
                        "Keep the complete enclosure visible throughout the approach.",
                        "Do not orbit, mirror, rotate or reorient the instrument to achieve the camera viewpoint.",
                    ],
                    "focus_strategy": "Maintain focus on the faceplate and enclosure; use sufficient depth of field to keep the screen recess, buttons and amber stripe legible.",
                    "continuity_notes": "The instrument stands upright on its base on the neutral grey inspection surface and remains stationary throughout. Preserve its physical orientation. Only the camera moves. Camera height is relative to the inspection surface.",
                },
                "action_performance": {
                    "opening_state": "The Portable Diagnostic Instrument stands upright on its base on the neutral grey inspection surface, with its front face vertical. It is stationary and maintains its canonical physical orientation.",
                    "closing_state": "The camera approach concludes with the instrument still standing upright on its base, stationary on the neutral grey inspection surface, with its original physical orientation unchanged.",
                    "temporal_narrative": "Over approximately 15 seconds, the camera slowly approaches the stationary Portable Diagnostic Instrument, which stands upright on its base on the neutral grey inspection surface. The inspection emphasizes the enclosure and front-face details. The camera approach is not altered solely to reveal the right-side connector.",
                    "performance_direction": "Maintain an unhurried, consistent inspection pace. The instrument remains upright, stationary and supported on its base throughout. Only the camera moves.",
                },
                "lighting": {
                    "lighting_intent": "naturalistic",
                    "color_temperature_k": 5000,
                    "key_direction": "front_side",
                    "key_quality": "soft",
                    "fill_level_percent": 40,
                    "lighting_constraints": [
                        "Do not introduce visible light sources or environmental details.",
                        "Avoid specular glare over the screen and faceplate details.",
                        "Preserve the matte dark-grey housing and brushed aluminium appearance.",
                    ],
                },
                "environment": {
                    "surface_state": "Neutral grey inspection surface",
                    "environmental_motion": "No environmental motion is specified.",
                    "environment_constraints": [
                        "Keep the inspection surface neutral grey.",
                        "Preserve the instrument's stationary position on the surface throughout the inspection.",
                    ],
                },
            }
        )
    from vscs.application.production_execution.provider_prompt import (
        ProductionProviderPromptCompiler,
    )

    source_prompt = (
        ProductionProviderPromptCompiler().compile(authority) if explicit_motion else None
    )
    compiled = replace(
        _compiled(tmp_path),
        shot_id=shot,
        frame_count=360,
        previous_approved_final_frame=None,
        production_authority=authority,
        composition_plan=authority,
        positive_prompt=source_prompt.positive_prompt
        if source_prompt
        else "Show the stationary instrument from slightly elevated front-left.",
        negative_prompt=source_prompt.negative_prompt
        if source_prompt
        else "Do not redesign or crop the instrument.",
        motion_prompt=source_prompt.motion_prompt
        if source_prompt
        else "Slow push-in, instrument stationary.",
        reference_plan=plan,
        timed_asset_presence=timed.to_dict(),
        internal_render_spans=spans.to_dict(),
        timed_reference_activation=activation.to_dict(),
        introduction_keyframe_requirements=requirements.to_dict(),
    )
    result = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)
    assert len(result.spans) == 1
    execution = result.spans[0]
    assert (execution.governed_frame_count, execution.provider_frame_count) == (360, 362)
    assert [slot.reference_id for slot in execution.reference_slots] == ["REF-0", "REF-1"]
    assert execution.guide_image_sha256 == records[2]["file_checksum"]
    job = MiniMaxH3ComfyUIWorkflowCompiler(
        tmp_path,
        comfyui_input_directory=tmp_path / "input",
        workflow_path=Path(__file__).resolve().parents[2]
        / "resources/workflows/manual/minimax_h3_ref2va_sht002_baseline_api.json",
    ).compile(execution)
    assert len(job.staged_input_names) == 3
    if explicit_motion:
        from vscs.infrastructure.production_execution.h3_motion_contract import MOTION_RULE

        actual_prompt = job.workflow["138"]["inputs"]["value"]
        assert MOTION_RULE in execution.prompt_validated_rules
        assert "One continuous uninterrupted shot" in actual_prompt
        assert "Keep the complete enclosure visible throughout the approach" in actual_prompt
        assert "Keep the right-side data connector naturally occluded" in actual_prompt
        assert "Advance slowly and continuously along the initial viewing axis" in actual_prompt
        assert "70\u201375% subject height at frame zero" in actual_prompt
        assert "220 mm high, 120 mm wide and 45 mm deep" in actual_prompt
        assert "fixed 65 mm focal length" in actual_prompt
        assert "Opening camera height is 0.16 m" in actual_prompt
        assert "Use camera travel, not a zoom" in actual_prompt
        assert "not alternative shots or target viewpoints" in actual_prompt
        assert "original physical orientation unchanged" in actual_prompt
        assert "No cuts" in actual_prompt or "no cuts" in actual_prompt
        assert "close up high" not in actual_prompt
        assert job.workflow["136"]["inputs"]["length"] == 362
        assert job.workflow["144"]["inputs"]["frame_idx"] == 0
        assert result == MiniMaxH3SpanAdapterCompiler(tmp_path).compile(compiled)
        from vscs.infrastructure.production_execution.minimax_h3_automated_execution import (
            MiniMaxH3AutomatedExecutionError,
            _motion_review_text,
        )

        review = _motion_review_text(compiled, result, [job])
        assert actual_prompt in review
        assert execution.guide_image_sha256 in review
        assert execution.reference_slot_fingerprint in review
        assert "360/362" in review
        tampered = replace(
            job, workflow={**job.workflow, "138": {"inputs": {"value": "wrong viewpoint"}}}
        )
        with pytest.raises(MiniMaxH3AutomatedExecutionError, match="actual workflow prompt"):
            _motion_review_text(compiled, result, [tampered])
        wrong_route = replace(
            job, workflow={**job.workflow, "136": {"inputs": {"prompt": ["999", 0]}}}
        )
        with pytest.raises(MiniMaxH3AutomatedExecutionError, match="actual workflow prompt"):
            _motion_review_text(compiled, result, [wrong_route])

        from vscs.application.production_execution.provider_prompt_validation import (
            ProviderPromptValidationError,
        )
        from vscs.application.production_execution.provider_span_governance import (
            ProviderSpanGovernanceCompiler,
        )
        from vscs.infrastructure.production_execution.minimax_h3_prompt_validation import (
            MiniMaxH3PromptMetadataValidator,
        )

        from vscs.infrastructure.production_execution.h3_motion_contract import (
            compile_h3_motion_contract,
        )

        governance = ProviderSpanGovernanceCompiler().compile(compiled).spans[0]
        contract = compile_h3_motion_contract(compiled, governance, execution.reference_slots)
        assert contract is not None
        with pytest.raises(ProviderPromptValidationError, match="H3-009"):
            MiniMaxH3PromptMetadataValidator().validate(
                governance=governance,
                policy=replace(contract, motion_prompt="Different trajectory."),
                reference_slots=execution.reference_slots,
                provider_frame_count=362,
                guide_frame_idx=0,
                guide_semantics="frame_state_anchor",
                temporal_asset_gate=False,
                expected_motion_contract=contract,
            )
        assert (
            compile_h3_motion_contract(
                replace(
                    compiled,
                    production_authority={
                        **authority,
                        "assets": [*assets, {"asset_id": "CAP-CHR-UNAVAILABLE"}],
                    },
                ),
                governance,
                execution.reference_slots,
            )
            is None
        )
        # Exercise the tracking path through the actual adapter and node routing.
        tracking_authority = {
            **authority,
            "camera": {
                "movement": "track",
                "screen_direction": "right_to_left",
                "composition": "Keep the complete instrument visible.",
                "movement_notes": "Track laterally. Hold the closing view.",
            },
            "action_performance": {"temporal_narrative": "The instrument remains stationary."},
            "shot": {"required_action": "The instrument remains stationary."},
        }
        tracking_package = replace(
            compiled, production_authority=tracking_authority, composition_plan=tracking_authority
        )
        tracking_plan = MiniMaxH3SpanAdapterCompiler(tmp_path).compile(tracking_package)
        tracking_job = MiniMaxH3ComfyUIWorkflowCompiler(
            tmp_path,
            comfyui_input_directory=tmp_path / "input",
            workflow_path=Path(__file__).resolve().parents[2]
            / "resources/workflows/manual/minimax_h3_ref2va_sht002_baseline_api.json",
        ).compile(tracking_plan.spans[0])
        tracking_review = _motion_review_text(tracking_package, tracking_plan, [tracking_job])
        text138 = tracking_job.workflow["138"]["inputs"]["value"]
        assert text138.count("[Shot 1]") == 1
        assert "Negative constraints:" not in text138
        assert "camera cut" in tracking_plan.spans[0].negative_prompt
        assert "H3-010-governed-tracking" in tracking_review
        assert "right to left" in tracking_review
        assert tracking_review.count("Hold the closing view.") == 1
        assert "bow pointing" not in tracking_review
        assert tracking_job.workflow["138"]["inputs"]["value"] in tracking_review
        assert tracking_plan.spans[0].guide_image_sha256 == execution.guide_image_sha256
        assert tracking_plan.spans[0].reference_slots == execution.reference_slots

        # Missing movement notes must block, not silently fallback to vague prose.
        changed = {**authority, "camera": {**authority["camera"], "movement_notes": ""}}
        with pytest.raises(
            MiniMaxH3SpanAdapterError, match="reviewed camera composition and movement notes"
        ):
            MiniMaxH3SpanAdapterCompiler(tmp_path).compile(
                replace(compiled, production_authority=changed)
            )
        changed["camera"]["movement_notes"] = "The camera remains locked in place."
        with pytest.raises(MiniMaxH3SpanAdapterError, match="conflicts"):
            MiniMaxH3SpanAdapterCompiler(tmp_path).compile(
                replace(compiled, production_authority=changed)
            )

    assert job.workflow["145"]["inputs"]["image"] == job.staged_input_names[2]
    assert job.workflow["144"]["inputs"]["frame_idx"] == 0
    assert job.workflow["136"]["inputs"]["ref_image_size"] == "match"


@pytest.mark.parametrize(("side", "aft"), [("right", "left"), ("left", "right")])
@pytest.mark.parametrize("asset_format", ["named", "production", "prefixed"])
def test_h3_governed_tracking_fidelity(
    tmp_path: Path, side: str, aft: str, asset_format: str
) -> None:
    from vscs.application.production_execution.provider_prompt_validation import (
        ProviderPromptValidationError,
    )
    from vscs.application.production_execution.provider_span_governance import (
        ProviderSpanGovernance,
    )
    from vscs.infrastructure.production_execution.minimax_h3_prompt_validation import (
        MiniMaxH3PromptMetadataValidator,
    )

    from vscs.infrastructure.production_execution.h3_motion_contract import (
        TRACK_RULE,
        compile_h3_motion_contract,
    )

    camera = {
        "movement": "track",
        "composition": f"Frame Aurora with distant Haven ahead on the {side}.",
        "movement_notes": "Track alongside Aurora for 15 seconds. Hold the final composition.",
        "screen_direction": f"{aft}_to_{side}",
        "shot_size": "wide",
        "angle": "eye_level",
        "camera_constraints": [
            "No close-up characters, weapons fire, generated text, or title cards.",
            "One continuous 15-second shot.",
        ],
        "continuity_notes": "Maintain the approach.",
        "focal_length_mm": 50,
    }
    assets = [
        {"category": "ship", "asset_id": "S1", "name": "Aurora"},
        {"category": "planet", "asset_id": "P1", "name": "Haven"},
    ]
    if asset_format != "named":
        for asset in assets:
            name = asset.pop("name")
            if asset_format == "prefixed" and asset["category"] == "ship":
                name = "ISS " + name
            asset["requirement"] = (
                f"{name} is required by the governed Shot/Scene contract and must remain canonically identifiable where visible."
            )
    authority = {
        "assets": assets,
        "camera": camera,
        "shot": {
            "required_action": "Aurora advances.",
            "shot_constraints": [
                "One continuous shot.",
                "No close-up characters, weapons fire, generated text or title cards.",
            ],
        },
        "action_performance": {
            "opening_state": "Aurora is already approaching Haven.",
            "temporal_narrative": "Aurora advances.",
            "performance_direction": "Maintain the approach.",
            "timing_notes": "Hold the final composition. Ease gradually.",
            "closing_state": "Both remain visible.",
        },
    }
    compiled = replace(
        _compiled(tmp_path), production_authority=authority, frame_count=360, frames_per_second=24
    )
    gov = ProviderSpanGovernance(
        span_id="span",
        sequence_number=1,
        global_start_frame=0,
        global_through_frame=359,
        local_start_frame=0,
        local_through_frame=359,
        local_frame_count=360,
        active_asset_ids=("P1", "S1"),
        active_character_asset_ids=(),
        introduced_asset_ids=(),
        introduced_character_asset_ids=(),
        future_asset_ids=(),
        future_character_asset_ids=(),
        exact_active_character_count=0,
        has_character_introduction=False,
        source_execution_id="exec",
        source_execution_plan_fingerprint="plan",
    )
    slots = tuple(
        SpanReferenceSlot(
            i, f"<Picture {i}>", f"ref{i}", asset, "primary_identity", "image.png", asset
        )
        for i, asset in enumerate(("P1", "S1"), 1)
    )
    contract = compile_h3_motion_contract(compiled, gov, slots)
    assert contract is not None
    assert contract == compile_h3_motion_contract(compiled, gov, slots)
    text = " ".join((contract.positive_prompt, contract.motion_prompt, contract.negative_prompt))
    for instruction in (
        "One continuous",
        "15-second tracking shot",
        f"{aft} to {side}",
        f"bow pointing screen {side}",
        f"rear engines on the {aft}",
        "Never mirror the guide",
        "Hold the final composition",
        "Ease gradually",
        "Maintain the approach",
        "Aurora advances",
        "Both remain visible",
        "No close-up characters",
        "50 mm",
    ):
        assert text.count(instruction) == 1
    assert text.index("<Picture 1>") < text.index("<Picture 2>")
    assert "push-in" not in text
    validator = MiniMaxH3PromptMetadataValidator()

    def validate_tracking(tamper: bool) -> tuple[str, ...]:
        assert contract is not None
        return validator.validate(
            governance=gov,
            policy=replace(contract, motion_prompt="Move.") if tamper else contract,
            reference_slots=slots,
            provider_frame_count=362,
            guide_frame_idx=0,
            guide_semantics="frame_state_anchor",
            temporal_asset_gate=False,
            expected_motion_contract=contract,
        ).validated_rules

    assert TRACK_RULE in validate_tracking(False)
    unresolved = [
        {"category": "ship", "asset_id": "S1", "requirement": "Unrelated is required."},
        assets[1],
    ]
    with pytest.raises(ValueError, match="unresolved orbital heading"):
        compile_h3_motion_contract(
            replace(compiled, production_authority={**authority, "assets": unresolved}), gov, slots
        )
    assert compiled.production_authority == authority
    with pytest.raises(ProviderPromptValidationError):
        validate_tracking(True)
    for change, message in [
        ({"movement_notes": ""}, "movement notes"),
        ({"movement_notes": "The camera remains locked."}, "stationary camera"),
        ({"movement_notes": "One continuous 8-second shot."}, "duration"),
        ({"screen_direction": f"{side}_to_{aft}"}, "heading"),
        ({"continuity_notes": f"Move {side}-to-{aft}."}, "direction"),
        ({"movement_notes": "Track " + "steadily " * 801}, "800"),
    ]:
        with pytest.raises(ValueError, match=message):
            compile_h3_motion_contract(
                replace(
                    compiled, production_authority={**authority, "camera": {**camera, **change}}
                ),
                gov,
                slots,
            )
    assert (
        compile_h3_motion_contract(compiled, replace(gov, future_asset_ids=("X",)), slots) is None
    )
