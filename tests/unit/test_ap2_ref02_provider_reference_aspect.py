"""Offline provider-aware dimension acceptance, without any provider execution."""

from dataclasses import replace

import pytest

from vscs.application.acpp.reference_roles import (
    ProviderReadyReferenceResolver,
    ProviderReferenceCapabilities,
    ReferenceClass,
    ReferenceCoverage,
    ReferencePriority,
    ReferenceRole,
    ReferenceRoleRequest,
    ReferenceSubjectType,
    ReferenceTarget,
    ShotReference,
)
from vscs.application.production_execution.provider_policy_profiles import (
    ProviderPolicyProfileRegistry,
)
from vscs.infrastructure.production_execution.provider_policy_profiles import (
    MINIMAX_H3_POLICY_PROFILE_ID,
    default_provider_policy_profile_registry,
)


class _Catalog:
    def references_for_asset(self, asset_id: str) -> tuple[ShotReference, ...]:
        return ()


def _ref(**changes) -> ShotReference:
    return replace(
        ShotReference(
            reference_id="REF-AP2",
            role=ReferenceRole.PROP_REFERENCE,
            reference_class=ReferenceClass.CANONICAL_MASTER,
            priority=ReferencePriority.REQUIRED,
            subject_type=ReferenceSubjectType.PROP,
            source_path="instrument.png",
            asset_id="CAP-PRP-001",
            width=1024,
            height=1024,
            provider_ready=True,
            provider_profiles=("production-video-16x9",),
            coverage=ReferenceCoverage("full_asset", "full_required_asset"),
        ),
        **changes,
    )


def _resolve(reference, provider="minimax-h3-ref2va", *, resolver=None, capabilities=None):
    return (resolver or ProviderReadyReferenceResolver(_Catalog())).resolve(
        target=ReferenceTarget(1280, 720, "production-video-16x9", provider_id=provider),
        requests=(
            ReferenceRoleRequest(
                reference.role,
                ReferencePriority.REQUIRED,
                preferred_reference_id=reference.reference_id,
            ),
        ),
        supplied_references=(reference,),
        capabilities=capabilities,
    )


@pytest.mark.parametrize("size", [(1024, 1024), (800, 1200), (1200, 800)])
@pytest.mark.parametrize(
    "ref_class", [ReferenceClass.CANONICAL_MASTER, ReferenceClass.PROVIDER_READY_DERIVATIVE]
)
def test_h3_independent_supporting_pictures(size, ref_class):
    ref = _ref(width=size[0], height=size[1], reference_class=ref_class)
    result = _resolve(ref)
    assert result.passed
    assert result.plan.references == (ref,)


@pytest.mark.parametrize(
    "role",
    [
        ReferenceRole.PRIMARY_IDENTITY,
        ReferenceRole.SECONDARY_IDENTITY,
        ReferenceRole.GROUP_IDENTITY,
        ReferenceRole.ENVIRONMENT_REFERENCE,
        ReferenceRole.BACKGROUND_IDENTITY,
        ReferenceRole.FURNITURE_REFERENCE,
    ],
)
def test_h3_other_declared_supporting_roles(role):
    assert _resolve(_ref(role=role)).passed


@pytest.mark.parametrize("provider", [None, "unknown", "ltx-2.5", "ltx23-local"])
def test_unknown_and_ltx_keep_existing_aspect_validation(provider):
    rejected = _resolve(_ref(), provider)
    assert not rejected.passed
    assert "REFERENCE_ASPECT_MISMATCH" in {d.code for d in rejected.diagnostics}
    assert _resolve(_ref(width=1024, height=576), provider).passed
    # Relative tolerance: 608/352 ~2.84% from 16:9; 600/352 exceeds 3%.
    assert _resolve(_ref(width=608, height=352), provider).passed
    assert not _resolve(_ref(width=600, height=352), provider).passed


@pytest.mark.parametrize(
    "role",
    [
        ReferenceRole.SCENE_COMPOSITION_ANCHOR,
        ReferenceRole.CONTINUITY_ANCHOR,
        ReferenceRole.START_FRAME_REFERENCE,
        ReferenceRole.END_FRAME_REFERENCE,
    ],
)
def test_all_frame_anchors_require_exact_dimensions(role):
    assert _resolve(_ref(role=role, width=1280, height=720)).passed
    for width, height in ((1024, 1024), (1920, 1080)):
        result = _resolve(_ref(role=role, width=width, height=height))
        assert not result.passed
        assert "REFERENCE_DIMENSIONS_MISMATCH" in {d.code for d in result.diagnostics}


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"provider_ready": False}, "REFERENCE_NOT_PROVIDER_READY"),
        ({"width": 0}, "REFERENCE_DIMENSIONS_UNKNOWN"),
        ({"provider_profiles": ("other",)}, "REFERENCE_PROFILE_UNSUPPORTED"),
        (
            {
                "coverage": ReferenceCoverage(
                    "full_asset", "partial_asset", full_required_asset_visible=False
                )
            },
            "REFERENCE_EXTRAPOLATION_RISK",
        ),
        (
            {
                "role": ReferenceRole.PRIMARY_IDENTITY,
                "coverage": ReferenceCoverage("full_asset", "full_asset", identity_visible=False),
            },
            "IDENTITY_NOT_VISIBLE",
        ),
        ({"reference_class": ReferenceClass.PROVIDER_SPECIFIC_HELPER}, "REFERENCE_ASPECT_MISMATCH"),
        ({"role": ReferenceRole.STYLE_REFERENCE}, "REFERENCE_ASPECT_MISMATCH"),
    ],
)
def test_independent_aspect_does_not_weaken_other_gates(changes, code):
    result = _resolve(_ref(**changes))
    assert not result.passed
    assert code in {d.code for d in result.diagnostics}


def test_ambiguous_disabled_or_mismatched_capability_is_conservative():
    h3 = default_provider_policy_profile_registry().require(MINIMAX_H3_POLICY_PROFILE_ID)
    for profiles in (
        (replace(h3, enabled=False),),
        (h3, replace(h3, profile_id="another-h3")),
    ):
        resolver = ProviderReadyReferenceResolver(
            _Catalog(), provider_policies=ProviderPolicyProfileRegistry(profiles)
        )
        assert not _resolve(_ref(), resolver=resolver).passed
    caps = ProviderReferenceCapabilities(
        "different-provider", "workflow", frozenset({ReferenceRole.PROP_REFERENCE})
    )
    assert not _resolve(_ref(), capabilities=caps).passed


def test_h3_policy_fingerprint_records_aspect_capability_and_strict_anchor_override():
    h3 = default_provider_policy_profile_registry().require(MINIMAX_H3_POLICY_PROFILE_ID)
    assert h3.fingerprint != replace(h3, independent_reference_aspect_roles=frozenset()).fingerprint
    assert "prop_reference" in h3.to_dict()["independent_reference_aspect_roles"]
    unsafe = replace(
        h3, independent_reference_aspect_roles=frozenset({ReferenceRole.START_FRAME_REFERENCE})
    )
    resolver = ProviderReadyReferenceResolver(
        _Catalog(), provider_policies=ProviderPolicyProfileRegistry((unsafe,))
    )
    assert not _resolve(_ref(role=ReferenceRole.START_FRAME_REFERENCE), resolver=resolver).passed


def test_xpc_cannot_refresh_opening_frame_review_after_file_replacement(tmp_path):
    import hashlib

    from PIL import Image

    from vscs.application.production_execution.governed_reference_compilation import (
        GovernedReferenceCompilationError,
        GovernedReferenceCompiler,
    )

    image = tmp_path / "opening.png"
    Image.new("RGB", (1280, 720), "gray").save(image)
    plan = {
        "status": "passed",
        "target": {
            "width": 1280,
            "height": 720,
            "profile_id": "production-video-16x9",
            "provider_id": "minimax-h3-ref2va",
        },
        "references": [
            {
                "reference_id": "OPENING",
                "role": "start_frame_reference",
                "reference_class": "shot_composite",
                "subject_type": "multi_subject_scene",
                "priority": "required",
                "source_path": image.name,
                "width": 1280,
                "height": 720,
                "provider_ready": True,
                "provider_profiles": ["production-video-16x9"],
                "file_checksum": hashlib.sha256(image.read_bytes()).hexdigest(),
                "coverage": {
                    "required_features_visible": True,
                    "identity_visible": True,
                    "full_required_asset_visible": True,
                },
            }
        ],
    }
    compiler = GovernedReferenceCompiler(tmp_path)
    result = compiler.compile(plan, width=1280, height=720, profile="production")
    assert result.passed
    Image.new("RGB", (1280, 720), "blue").save(image)
    with pytest.raises(
        GovernedReferenceCompilationError, match="REFERENCE_REVIEW_STALE: H3 opening frame"
    ):
        compiler.compile(plan, width=1280, height=720, profile="production")
