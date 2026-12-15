from __future__ import annotations

import io
import json
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from PIL import Image

from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceSuitabilityAuthoringService,
    SuitabilityReviewTarget,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConfiguration,
    OpeningImageConsent,
    OpeningImageInput,
    OpeningImageOutput,
    ShotOpeningCandidateError,
    ShotOpeningCandidateService,
)
from vscs.application.production_execution.shot_opening_preparation import (
    ShotOpeningPreparationError,
    ShotOpeningPreparationService,
    ShotOpeningRequest,
    digest,
)
from vscs.application.production_package import (
    ProductionPackage,
    ProductionPackageProvenance,
    ProductionPackageService,
)
from vscs.application.projects import ProjectService
from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)

SHOT = "EP-001-SCN-001-SHT-001"
TARGET = SuitabilityReviewTarget(provider_id="minimax-h3-ref2va")


def png(width: int, height: int, color: str = "gray") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format="PNG")
    return buffer.getvalue()


class Packages:
    package: ProductionPackage

    def require_current_package(self, shot_id: str) -> ProductionPackage:
        assert shot_id == SHOT
        return self.package


class PlanSource:
    plan: dict[str, Any]

    def reference_plan_for_shot(self, shot_id: str) -> dict[str, Any]:
        assert shot_id == SHOT
        return self.plan


class Projects:
    def __init__(self, root: Path) -> None:
        self.project_directory = root


class Fixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.packages = Packages()
        self.source = PlanSource()
        self.authoring = GovernedReferenceSuitabilityAuthoringService(
            cast(ProjectService, Projects(root))
        )
        assets: list[dict[str, Any]] = []
        records: list[dict[str, Any]] = []
        for asset, names in (
            ("CAP-PRP-001", ("master.png", "three_quarter.png")),
            ("CAP-PRP-002", ("future.png",)),
        ):
            paths = []
            for name in names:
                file = root / name
                raw = png(1024, 1024)
                file.write_bytes(raw)
                paths.append(str(file))
                records.append(
                    {
                        "reference_id": f"{asset}-{name}",
                        "asset_id": asset,
                        "canonical_source_id": asset,
                        "role": "prop_reference",
                        "reference_class": (
                            "provider_ready_derivative"
                            if name == "three_quarter.png"
                            else "canonical_master"
                        ),
                        "source_path": str(file),
                        "file_checksum": digest(raw),
                        "width": 1024,
                        "height": 1024,
                        "provider_ready": True,
                        "priority": "required",
                        "coverage": {"required_features_visible": True},
                        "provider_profiles": ["production-video-16x9"],
                    }
                )
            assets.append(
                {
                    "production": {
                        "asset_id": asset,
                        "role": "Prop",
                        "category": "prop",
                        "canonical_reference": paths[0],
                        "canonical_references": paths,
                    }
                }
            )
        self.source.plan = {
            "status": "passed",
            "target": {
                "width": 1280,
                "height": 720,
                "profile_id": "production-video-16x9",
                "provider_id": "minimax-h3-ref2va",
            },
            "references": records,
        }
        self.timed = TimedAssetPresencePlan(
            SHOT,
            24,
            360,
            (
                TimedAssetPresence(
                    "CAP-PRP-001",
                    TimedAssetKind.PROP,
                    0,
                    359,
                    canonical_reference_ids=(
                        "CAP-PRP-001-master.png",
                        "CAP-PRP-001-three_quarter.png",
                    ),
                ),
                TimedAssetPresence(
                    "CAP-PRP-002",
                    TimedAssetKind.PROP,
                    120,
                    359,
                    introduction=AssetPresenceIntroduction.ENTER,
                    canonical_reference_ids=("CAP-PRP-002-future.png",),
                ),
            ),
        )
        self.packages.package = ProductionPackage(
            package_id="PACKAGE",
            shot_id=SHOT,
            schema_version="1.0",
            source_fingerprint="planning-fingerprint",
            package_fingerprint="package-A",
            provenance=ProductionPackageProvenance("PIP", "source", "PRV", "review"),
            story_context={},
            shot={
                "production_objective": "Inspect the instrument",
                "shot_constraints": ["Preserve the three black buttons and amber stripe"],
            },
            assets=tuple(assets),
            camera={"production": {"composition": "Elevated front-left, full enclosure"}},
            lighting={"production": {"key_quality": "soft", "color_temperature_k": 5000}},
            environment={"environment_context": "interior", "surface_state": "Neutral grey"},
            action_performance={"opening_state": "Stationary instrument"},
            continuity={
                "production": {
                    "inheritance_mode": "series-entry",
                    "opening_state": "Resting on surface",
                }
            },
            style={},
            dialogue=(),
            effects=(),
            references=(),
            universal_description={},
            provider_outputs={},
            validation=dict.fromkeys(
                (
                    "action_performance_complete",
                    "assets_complete",
                    "camera_complete",
                    "lighting_complete",
                    "continuity_complete",
                    "timed_asset_presence_complete",
                ),
                True,
            ),
            timed_asset_presence=self.timed.to_dict(),
        )
        self.service = ShotOpeningPreparationService(
            cast(ProductionPackageService, self.packages), self.source, self.authoring
        )
        self.candidates = ShotOpeningCandidateService(self.service)

    def prepare(self) -> ShotOpeningRequest:
        return self.service.prepare(SHOT, TARGET)


@pytest.fixture
def fixture(tmp_path: Path) -> Fixture:
    return Fixture(tmp_path)


def test_frame_zero_scope_without_final_upd_or_opening_reference(fixture: Fixture) -> None:
    initial = set(fixture.root.iterdir())
    result = fixture.prepare()
    assert result.opening_asset_ids == ("CAP-PRP-001",)
    assert result.required_asset_ids == ("CAP-PRP-001",)
    assert result.later_asset_ids == ("CAP-PRP-002",)
    assert [ref.relative_path for ref in result.references] == ["master.png", "three_quarter.png"]
    assert "Elevated front-left" in result.prompt
    assert "Neutral grey" in result.prompt
    assert "amber stripe" in result.prompt
    assert "future.png" not in result.prompt
    assert result.fingerprint == fixture.prepare().fingerprint
    assert set(fixture.root.iterdir()) == initial


def test_specific_viewpoint_and_physical_pose_are_separate(fixture: Fixture) -> None:
    fixture.packages.package = replace(
        fixture.packages.package,
        camera={
            "production": {
                "angle": "high",
                "shot_size": "close_up",
                "composition": "Slightly elevated three-quarter front-left; full enclosure",
                "camera_constraints": ["No forced right-side connector reveal"],
            }
        },
        continuity={
            "production": {
                "inheritance_mode": "series-entry",
                "opening_state": "Instrument stands upright on its base",
            }
        },
    )
    fixture.source.plan["references"][0]["coverage"]["framing_type"] = "medium_close"
    fixture.source.plan["references"][1]["coverage"]["framing_type"] = "three_quarter"
    request = fixture.prepare()
    prompt = request.prompt
    assert "Instrument stands upright on its base" in prompt
    assert "Slightly elevated three-quarter front-left; full enclosure" in prompt
    assert prompt.index("Slightly elevated") < prompt.index("Angle: high")
    assert "take precedence over" in prompt
    assert "do not rotate, tilt, lay down or stand up the subject" in prompt
    assert "No forced right-side connector reveal" in prompt
    assert "Image 1 = CAP-PRP-001 (CAP-PRP-001-master.png): canonical MASTER" in prompt
    assert "Image 2 = CAP-PRP-001 (CAP-PRP-001-three_quarter.png): approved derivative" in prompt
    assert "reviewed framing: three_quarter" in prompt
    assert "future.png" not in prompt
    assert (
        json.loads(request.authority_json)["intent"]["reference_evidence"][1]["framing_type"]
        == "three_quarter"
    )
    assert request.fingerprint == fixture.prepare().fingerprint
    fixture.source.plan["references"][1]["coverage"]["framing_type"] = "full"
    assert fixture.prepare().fingerprint != request.fingerprint


def test_explicit_other_pose_and_view_are_not_overridden(fixture: Fixture) -> None:
    fixture.packages.package = replace(
        fixture.packages.package,
        camera={"production": {"composition": "Overhead view from the rear"}},
        continuity={
            "production": {
                "inheritance_mode": "series-entry",
                "opening_state": "Instrument lies horizontally on the inspection mat",
            }
        },
    )
    prompt = fixture.prepare().prompt
    assert "Instrument lies horizontally on the inspection mat" in prompt
    assert "Overhead view from the rear" in prompt
    assert "upright" not in prompt
    assert "front-left" not in prompt
    assert "If the Shot does not explicitly change the subject pose" in prompt


def test_frame_zero_canonical_description_only(fixture: Fixture) -> None:
    assets = list(fixture.packages.package.assets)
    assets[0]["resolution"] = {
        "asset": {"name": "Portable Diagnostic Instrument"},
        "cap": {
            "canonical_description": "Rounded rectangular enclosure",
            "visual_identity": "Brushed aluminium faceplate",
            "production_notes": "Later event",
        },
    }
    assets[1]["resolution"] = {"cap": {"canonical_description": "FUTURE ONLY IDENTITY"}}
    fixture.packages.package = replace(fixture.packages.package, assets=tuple(assets))
    request = fixture.prepare()
    assert "Portable Diagnostic Instrument" in request.prompt
    assert "Rounded rectangular enclosure" in request.prompt
    assert "Brushed aluminium faceplate" in request.prompt
    assert "Later event" not in request.prompt
    assert "FUTURE ONLY IDENTITY" not in request.prompt
    assets[0]["resolution"]["cap"]["visual_identity"] = "Matte finish"
    assert fixture.prepare().fingerprint != request.fingerprint


def test_old_prompt_policy_attempt_is_not_reused(
    fixture: Fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vscs.application.production_execution import shot_opening_preparation

    provider = FakeProvider()
    with monkeypatch.context() as patch:
        patch.setattr(shot_opening_preparation, "_POLICY", "AP2-OPEN-02-v1")
        old_request = fixture.prepare()
        old_fingerprint = old_request.fingerprint
        old_consent = OpeningImageConsent.confirmed(old_request, provider.configuration, "Operator")
        old_candidate = fixture.candidates.generate(old_request, old_consent, provider)
    current = fixture.prepare()
    assert current.fingerprint != old_fingerprint
    assert fixture.candidates.current_candidates(current, provider.configuration) == ()
    with pytest.raises(ShotOpeningCandidateError, match="manifest is unavailable"):
        fixture.candidates.inspect(current, provider.configuration, old_candidate.attempt_id)
    with pytest.raises(ShotOpeningCandidateError, match="Consent does not authorize"):
        fixture.candidates.generate(current, old_consent, provider)
    assert old_candidate.image_path.is_file()
    assert provider.calls == 1


def test_downstream_revision_and_opening_row_do_not_self_invalidate(fixture: Fixture) -> None:
    first = fixture.prepare()
    fixture.packages.package = replace(
        fixture.packages.package,
        package_id="PACKAGE-B",
        package_fingerprint="other",
        universal_description={"compiled": True},
        provider_outputs={"compiled": True},
    )
    fixture.source.plan["references"].append(
        {
            "reference_id": "opening",
            "role": "start_frame_reference",
        }
    )
    assert fixture.prepare().fingerprint == first.fingerprint


def test_changed_camera_and_timing_invalidate(fixture: Fixture) -> None:
    initial = fixture.prepare()
    fixture.packages.package = replace(
        fixture.packages.package, camera={"production": {"composition": "Different viewpoint"}}
    )
    assert fixture.prepare().fingerprint != initial.fingerprint
    current = fixture.prepare()
    fixture.packages.package = replace(
        fixture.packages.package,
        timed_asset_presence=replace(
            fixture.timed,
            presences=(
                fixture.timed.presences[0],
                replace(fixture.timed.presences[1], from_frame=121),
            ),
        ).to_dict(),
    )
    assert fixture.prepare().fingerprint != current.fingerprint


@pytest.mark.parametrize("mode", ["continuous", "match_cut", "special", ""])
def test_inherited_or_undefined_route_does_not_generate(fixture: Fixture, mode: str) -> None:
    fixture.packages.package = replace(
        fixture.packages.package, continuity={"production": {"shot_boundary_mode": mode}}
    )
    with pytest.raises(ShotOpeningPreparationError, match="existing Shot boundary"):
        fixture.prepare()


def test_missing_timing_blocks_instead_of_defaulting_assets(fixture: Fixture) -> None:
    fixture.packages.package = replace(fixture.packages.package, timed_asset_presence={})
    with pytest.raises(ShotOpeningPreparationError, match="Timed Asset Presence"):
        fixture.prepare()


def test_supporting_review_target_and_file_freshness(fixture: Fixture) -> None:
    fixture.source.plan["target"]["width"] = 1024
    with pytest.raises(ShotOpeningPreparationError, match="target changed"):
        fixture.prepare()
    fixture.source.plan["target"]["width"] = 1280
    (fixture.root / "master.png").write_bytes(png(1024, 1024, "black"))
    with pytest.raises(ShotOpeningPreparationError, match="changed or no longer governed"):
        fixture.prepare()


def test_saved_active_review_change_requires_reapproval(fixture: Fixture) -> None:
    review = {
        "shot_id": SHOT,
        "target": fixture.source.plan["target"],
        "references": fixture.source.plan["references"],
    }
    path = fixture.authoring.review_file(SHOT)
    path.parent.mkdir()
    path.write_text(json.dumps(review), encoding="utf-8")
    assert fixture.prepare().references
    changed = json.loads(path.read_text())
    changed["references"][0]["provider_ready"] = False
    path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ShotOpeningPreparationError, match="review changed"):
        fixture.prepare()


def test_opening_row_cannot_replace_canonical_input(fixture: Fixture) -> None:
    fixture.source.plan["references"][0]["role"] = "start_frame_reference"
    with pytest.raises(ShotOpeningPreparationError, match="lacks reviewed canonical"):
        fixture.prepare()


class FakeProvider:
    def __init__(self, output: bytes | None = None) -> None:
        self.calls = 0
        self.output = output if output is not None else png(1280, 720)
        self.configuration = OpeningImageConfiguration(
            "fake", "fake-model", "fake-workflow", "0" * 64, '{"seed":1}', 1280, 720, 2
        )

    def configuration_for(self, request: ShotOpeningRequest) -> OpeningImageConfiguration:
        return self.configuration

    def generate(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        inputs: tuple[OpeningImageInput, ...],
        attempt_id: str,
    ) -> OpeningImageOutput:
        self.calls += 1
        assert [item.reference.asset_id for item in inputs] == ["CAP-PRP-001"] * 2
        assert all(digest(item.content) == item.reference.sha256 for item in inputs)
        return OpeningImageOutput(self.output, "mock-job")


def test_candidate_isolated_exact_bytes_and_no_duplicate_submission(fixture: Fixture) -> None:
    request = fixture.prepare()
    provider = FakeProvider()
    consent = OpeningImageConsent.confirmed(request, provider.configuration, "Operator")
    canonical = (fixture.root / "master.png").read_bytes()
    candidate = fixture.candidates.generate(request, consent, provider)
    assert candidate.image_path.is_file()
    assert candidate.image_path.read_bytes() == provider.output
    manifest = json.loads((candidate.image_path.parent / "attempt.json").read_text())
    assert manifest["status"] == "candidate"
    assert manifest["image"]["sha256"] == candidate.sha256
    assert "approval" not in manifest
    assert (fixture.root / "master.png").read_bytes() == canonical
    assert not (fixture.root / "production").exists()
    assert (
        fixture.candidates.inspect(request, provider.configuration, consent.attempt_id) == candidate
    )
    with pytest.raises(ShotOpeningCandidateError, match="already exists"):
        fixture.candidates.generate(request, consent, provider)
    assert provider.calls == 1
    candidate.image_path.write_bytes(png(1280, 720, "red"))
    with pytest.raises(ShotOpeningCandidateError, match="invalid, stale or incomplete"):
        fixture.candidates.inspect(request, provider.configuration, consent.attempt_id)


def test_consent_bound_to_provider_settings_before_execution(fixture: Fixture) -> None:
    request = fixture.prepare()
    provider = FakeProvider()
    consent = OpeningImageConsent.confirmed(request, provider.configuration, "Operator")
    provider.configuration = replace(provider.configuration, settings_json='{"seed":2}')
    with pytest.raises(ShotOpeningCandidateError, match="Consent does not authorize"):
        fixture.candidates.generate(request, consent, provider)
    assert provider.calls == 0


def test_stale_request_no_submission(fixture: Fixture) -> None:
    request = fixture.prepare()
    provider = FakeProvider()
    consent = OpeningImageConsent.confirmed(request, provider.configuration, "Operator")
    fixture.packages.package = replace(fixture.packages.package, source_fingerprint="updated")
    with pytest.raises(ShotOpeningCandidateError, match="request is stale"):
        fixture.candidates.generate(request, consent, provider)
    assert provider.calls == 0


def test_wrong_size_original_retained_and_invalid_for_review(fixture: Fixture) -> None:
    request = fixture.prepare()
    provider = FakeProvider(png(1024, 1024))
    consent = OpeningImageConsent.confirmed(request, provider.configuration, "Operator")
    with pytest.raises(ShotOpeningCandidateError, match="original output retained"):
        fixture.candidates.generate(request, consent, provider)
    stored = list((fixture.root / "Shot References").rglob("candidate.png"))
    assert len(stored) == 1 and stored[0].read_bytes() == provider.output
    assert json.loads((stored[0].parent / "attempt.json").read_text())["status"] == "failed"
    assert provider.calls == 1
    with pytest.raises(ShotOpeningCandidateError, match="invalid, stale or incomplete"):
        fixture.candidates.inspect(request, provider.configuration, consent.attempt_id)


def test_backend_capability_blocks_without_attempt(fixture: Fixture) -> None:
    request = fixture.prepare()
    provider = FakeProvider()
    provider.configuration = replace(provider.configuration, max_references=1)
    with pytest.raises(ShotOpeningCandidateError, match="all required opening references"):
        OpeningImageConsent.confirmed(request, provider.configuration, "Operator")
    assert provider.calls == 0


class FakeOpeningComfyTransport:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.graph: dict[str, Any] = {}
        self.return_wrong_output = False
        self.inventory: dict[str, Any] = {}
        self.uploaded: list[bytes] = []

    def object_info(self) -> dict[str, Any]:
        self.calls.append("inventory")
        return self.inventory

    def queue_status(self) -> dict[str, Any]:
        self.calls.append("queue")
        return {"queue_running": [], "queue_pending": []}

    def upload(self, content: bytes, filename: str, media_type: str) -> str:
        self.calls.append("upload")
        assert media_type == "image/png"
        self.uploaded.append(content)
        return filename

    def submit(self, prompt: dict[str, Any]) -> str:
        self.calls.append("submit")
        self.graph = prompt
        return "prompt-test"

    def wait(self, prompt_id: str, timeout_seconds: float) -> dict[str, Any]:
        self.calls.append("wait")
        assert prompt_id == "prompt-test"
        name = self.graph["22"]["inputs"]["filename_prefix"] + "_00001_.png"
        if self.return_wrong_output:
            name = "other_attempt.png"
        return {
            "outputs": {"22": {"images": [{"filename": name, "subfolder": "", "type": "output"}]}}
        }

    def fetch_output_image(self, image: dict[str, Any]) -> bytes:
        self.calls.append("fetch")
        return png(1280, 720)


def _local_qwen(fixture: Fixture) -> tuple[Any, FakeOpeningComfyTransport]:
    from vscs.infrastructure.production_execution.qwen_shot_opening_provider import (
        QwenShotOpeningProvider,
    )

    request = fixture.prepare()
    transport = FakeOpeningComfyTransport()
    provider = QwenShotOpeningProvider("http://127.0.0.1:8188", transport=transport)
    config = provider.configuration_for(request)
    graph = provider._graph(request, config, ("first.png", "second.png"), "1" * 32)
    for node in graph.values():
        fields = {
            field: [[value]]
            if field in {"unet_name", "clip_name", "vae_name", "lora_name"}
            else ["ANY"]
            for field, value in node["inputs"].items()
        }
        optional = {}
        if node["class_type"] == "TextEncodeQwenImageEditPlus":
            for field in ("vae", "image1", "image2"):
                optional[field] = fields.pop(field)
            optional["image3"] = ["IMAGE"]
        transport.inventory[node["class_type"]] = {
            "input": {"required": fields, "optional": optional}
        }
    return provider, transport


def test_local_opening_qwen_preflight_uses_inventory_only(fixture: Fixture) -> None:
    provider, transport = _local_qwen(fixture)
    request = fixture.prepare()
    assert transport.calls == []
    config = provider.preflight(request)
    assert (config.native_width, config.native_height, config.max_references) == (1280, 720, 3)
    assert transport.calls == ["inventory", "queue"]
    del transport.inventory["EmptySD3LatentImage"]
    with pytest.raises(ShotOpeningCandidateError, match="EmptySD3LatentImage"):
        provider.preflight(request)
    assert transport.calls == ["inventory", "queue", "inventory"]


def test_local_opening_qwen_binding_preserves_canonical_bytes(fixture: Fixture) -> None:
    provider, transport = _local_qwen(fixture)
    request = fixture.prepare()
    config = provider.configuration_for(request)
    consent = OpeningImageConsent.confirmed(request, config, "Operator")
    candidate = fixture.candidates.generate(request, consent, provider)
    assert transport.calls == ["inventory", "queue", "upload", "upload", "submit", "wait", "fetch"]
    assert transport.uploaded == [ref.read_verified(fixture.root) for ref in request.references]
    graph = transport.graph
    assert graph["13"]["class_type"] == "EmptySD3LatentImage"
    assert graph["13"]["inputs"] == {"width": 1280, "height": 720, "batch_size": 1}
    assert graph["20"]["inputs"]["latent_image"] == ["13", 0]
    assert graph["9"]["inputs"]["image1"] == ["31", 0]
    assert graph["9"]["inputs"]["image2"] == ["32", 0]
    assert "image3" not in graph["9"]["inputs"]
    assert graph["9"]["inputs"]["prompt"] == request.prompt
    assert not {"VAEEncode", "ResolutionSelector", "EmptyQwenImageLatent"} & {
        node["class_type"] for node in graph.values()
    }
    assert candidate.image_path.is_file()
    assert fixture.candidates.current_candidates(request, config) == (candidate,)
    assert transport.calls.count("submit") == 1


def test_local_opening_qwen_rejects_missing_input_and_foreign_output(fixture: Fixture) -> None:
    provider, transport = _local_qwen(fixture)
    request = fixture.prepare()
    config = provider.configuration_for(request)
    del transport.inventory["TextEncodeQwenImageEditPlus"]["input"]["optional"]["image2"]
    consent = OpeningImageConsent.confirmed(request, config, "Operator")
    with pytest.raises(ShotOpeningCandidateError, match="TextEncodeQwenImageEditPlus"):
        fixture.candidates.generate(request, consent, provider)
    assert transport.calls == ["inventory"]
    transport.inventory["TextEncodeQwenImageEditPlus"]["input"]["optional"]["image2"] = ["IMAGE"]
    transport.return_wrong_output = True
    retry = OpeningImageConsent.confirmed(request, config, "Operator")
    with pytest.raises(ShotOpeningCandidateError, match="exact attempt"):
        fixture.candidates.generate(request, retry, provider)
    assert "fetch" not in transport.calls
    assert transport.calls.count("submit") == 1
    assert fixture.candidates.current_candidates(request, config) == ()


def test_local_opening_qwen_rejects_remote_endpoint_and_incompatible_canvas(
    fixture: Fixture,
) -> None:
    from vscs.application.caps.guided_edit_live_transport import GuidedEditExecutionError
    from vscs.infrastructure.production_execution.qwen_shot_opening_provider import (
        QwenShotOpeningProvider,
    )

    with pytest.raises(GuidedEditExecutionError, match="loopback"):
        QwenShotOpeningProvider("https://example.com")
    provider, transport = _local_qwen(fixture)
    with pytest.raises(ShotOpeningCandidateError, match="divisible by 16"):
        provider.configuration_for(replace(fixture.prepare(), height=721))
    assert transport.calls == []


@pytest.mark.parametrize("anchored", [False, True])
def test_generated_opening_integrates_with_persisted_review_and_freshness(
    fixture: Fixture, anchored: bool
) -> None:
    from vscs.application.acpp.reference_roles import (
        ReferenceClass,
        ReferencePriority,
        ReferenceRole,
        ReferenceSubjectType,
    )
    from vscs.application.governed_reference_suitability import GovernedReferenceSuitabilityError
    from vscs.application.governed_reference_suitability_authoring import SuitabilityReferenceReview
    from vscs.application.governed_reference_suitability_review import (
        GovernedReferenceSuitabilityReviewService,
    )
    from vscs.application.production_execution.reference_anchored_opening import (
        ReferenceAnchoredOpeningProvider,
        eligible_references,
    )
    from vscs.application.production_execution.shot_opening_candidates import OpeningImageProvider
    from vscs.infrastructure.production_execution.provider_policy_profiles import (
        default_provider_policy_profile_registry,
    )

    if anchored:
        _anchored_fixture(fixture)
    authoring = GovernedReferenceSuitabilityReviewService(
        fixture.authoring.projects, provider_policies=default_provider_policy_profile_registry()
    )
    refs = tuple(
        SuitabilityReferenceReview(
            reference_id=row["reference_id"],
            asset_id=row["asset_id"],
            role=ReferenceRole.PROP_REFERENCE,
            reference_class=ReferenceClass(row["reference_class"]),
            subject_type=ReferenceSubjectType.PROP,
            priority=ReferencePriority.REQUIRED,
            source_path=row["source_path"],
            canonical_source_id=row["asset_id"],
            label=row["reference_id"],
            width=1024,
            height=1024,
            provider_ready=True,
            provider_profiles=(TARGET.profile_id,),
            framing_type="three_quarter",
            coverage="required_features",
            required_features_visible=True,
            identity_visible=True,
            full_required_asset_visible=True,
        )
        for row in fixture.source.plan["references"]
    )
    package = fixture.packages.package
    supporting_plan = authoring.approve_and_resolve(package, target=TARGET, references=refs)
    assert supporting_plan["status"] == "passed"
    service = ShotOpeningPreparationService(
        cast(ProductionPackageService, fixture.packages), authoring.suitability.store, authoring
    )
    candidates = ShotOpeningCandidateService(service)
    request = service.prepare(SHOT, TARGET)
    provider: OpeningImageProvider = (
        ReferenceAnchoredOpeningProvider(
            eligible_references(request)[0].reference_id, 72.5, "Operator"
        )
        if anchored
        else FakeProvider()
    )
    config = provider.configuration_for(request)
    candidate = candidates.generate(
        request, OpeningImageConsent.confirmed(request, config, "Operator"), provider
    )
    opening = SuitabilityReferenceReview(
        reference_id="OPENING-01",
        asset_id=None,
        role=ReferenceRole.START_FRAME_REFERENCE,
        reference_class=ReferenceClass.SHOT_COMPOSITE,
        subject_type=ReferenceSubjectType.MULTI_SUBJECT_SCENE,
        priority=ReferencePriority.REQUIRED,
        source_path=str(candidate.image_path),
        canonical_source_id=None,
        label="Shot opening",
        width=1280,
        height=720,
        provider_ready=True,
        provider_profiles=(TARGET.profile_id,),
        framing_type="scene_composition",
        coverage="start_frame",
        required_features_visible=True,
        identity_visible=True,
        full_required_asset_visible=True,
        contains_props=("CAP-PRP-001",),
        review_note="Composition and identity reviewed",
        expected_file_checksum=candidate.sha256,
        reviewed_by="",
    )
    with pytest.raises(GovernedReferenceSuitabilityError, match="named human review"):
        authoring.approve_and_resolve(package, target=TARGET, references=(*refs, opening))
    opening = replace(opening, reviewed_by="Named Reviewer")
    with pytest.raises(GovernedReferenceSuitabilityError, match="frame-zero"):
        authoring.approve_and_resolve(
            package,
            target=TARGET,
            references=(*refs, replace(opening, contains_props=("CAP-PRP-001", "CAP-PRP-002"))),
        )
    plan = authoring.approve_and_resolve(package, target=TARGET, references=(*refs, opening))
    assert plan["status"] == "passed"
    assert len(plan["provider_capacity_projection"]["selected_reference_ids"]) == 3
    assert service.prepare(SHOT, TARGET).fingerprint == request.fingerprint
    compiled = replace(package, universal_description={"production": {"reference_plan": plan}})
    authoring.suitability.verify_generated_openings_for_execution(compiled)
    changed = replace(compiled, camera={"production": {"composition": "new camera"}})
    with pytest.raises(GovernedReferenceSuitabilityError, match="stale"):
        authoring.suitability.verify_generated_openings_for_execution(changed)
    candidate.image_path.write_bytes(png(1280, 720, "red"))
    with pytest.raises(GovernedReferenceSuitabilityError, match="checksum"):
        authoring.suitability.verify_generated_openings_for_execution(compiled)


def test_readiness_discloses_exact_prompt_without_generation(
    fixture: Fixture, qapp: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from vscs.presentation.widgets.shot_opening_suitability_dialog import (
        ShotOpeningSuitabilityDialog,
    )

    _ = qapp
    dialog = ShotOpeningSuitabilityDialog(
        fixture.authoring,
        fixture.packages.package,
        cast(ProductionPackageService, fixture.packages),
    )
    provider, transport = _local_qwen(fixture)
    request = fixture.prepare()
    shown = []

    def capture(message: QMessageBox) -> int:
        shown.append((message.text(), message.informativeText(), message.detailedText()))
        return int(QMessageBox.StandardButton.Ok)

    monkeypatch.setattr(QMessageBox, "exec", capture)
    monkeypatch.setattr(dialog, "preparation", fixture.service)
    monkeypatch.setattr(dialog, "_target", lambda: TARGET)
    monkeypatch.setattr(dialog, "_provider", lambda: provider)
    monkeypatch.setattr(dialog.progress, "run", lambda *args, **kwargs: args[2]())
    dialog.opening_preflight_button.click()
    assert transport.calls == ["inventory", "queue"]
    assert len(shown) == 1
    assert "No image generation occurred" in shown[0][0]
    assert "physical orientation is ambiguous" in shown[0][1]
    assert request.prompt in shown[0][2]
    assert request.fingerprint in shown[0][2]
    dialog.close()


def test_opening_dialog_candidate_remains_unapproved_and_cancel_does_not_generate(
    fixture: Fixture, qapp: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QInputDialog, QMessageBox

    from vscs.application.acpp.reference_roles import ReferenceRole
    from vscs.presentation.widgets.shot_opening_suitability_dialog import (
        ShotOpeningSuitabilityDialog,
    )

    _ = qapp
    request = fixture.prepare()
    provider = FakeProvider()
    config = provider.configuration_for(request)
    candidate = fixture.candidates.generate(
        request, OpeningImageConsent.confirmed(request, config, "Operator"), provider
    )
    dialog = ShotOpeningSuitabilityDialog(
        fixture.authoring,
        fixture.packages.package,
        cast(ProductionPackageService, fixture.packages),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(dialog, "preparation", fixture.service)
    monkeypatch.setattr(dialog, "candidates", fixture.candidates)
    monkeypatch.setattr(dialog, "_target", lambda: TARGET)
    monkeypatch.setattr(QInputDialog, "getInt", lambda *args: (1, False))
    dialog.generate_opening_button.click()
    assert provider.calls == 1
    dialog._show_candidate(str(candidate.image_path))
    review = next(
        row for row in dialog._selected_reviews() if row.role is ReferenceRole.START_FRAME_REFERENCE
    )
    assert not review.provider_ready
    assert not review.identity_visible
    assert not review.full_required_asset_visible
    assert not review.reviewed_by
    assert review.expected_file_checksum == candidate.sha256
    dialog.close()


def test_local_opening_qwen_busy_queue_blocks_upload(
    fixture: Fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, transport = _local_qwen(fixture)
    request = fixture.prepare()
    config = provider.configuration_for(request)
    monkeypatch.setattr(
        transport, "queue_status", lambda: {"queue_running": ["existing"], "queue_pending": []}
    )
    consent = OpeningImageConsent.confirmed(request, config, "Operator")
    with pytest.raises(ShotOpeningCandidateError, match="queue is busy"):
        fixture.candidates.generate(request, consent, provider)
    assert transport.calls == ["inventory"]


def _anchored_fixture(fixture: Fixture) -> bytes:
    from PIL import ImageDraw

    image = Image.new("RGB", (1024, 1024), (180, 180, 180))
    draw = ImageDraw.Draw(image)
    draw.rectangle((310, 100, 709, 899), fill=(40, 40, 40))
    # Asymmetric panel: left side is visible. Mirroring would move it.
    draw.rectangle((310, 100, 389, 899), fill=(70, 70, 70))
    draw.rectangle((400, 160, 670, 400), fill=(15, 15, 15))
    out = io.BytesIO()
    image.save(out, format="PNG")
    raw = out.getvalue()
    (fixture.root / "three_quarter.png").write_bytes(raw)
    record = fixture.source.plan["references"][1]
    record["file_checksum"] = digest(raw)
    record["coverage"].update(
        identity_visible=True,
        full_required_asset_visible=True,
        framing_type="three_quarter",
    )
    fixture.packages.package = replace(
        fixture.packages.package,
        camera={
            "production": {
                "composition": "Front-left; approximately 70\u201375% of the image height",
                "camera_constraints": ["Keep right connector occluded"],
            }
        },
    )
    return raw


def test_ap2_open03_anchored_candidate_preserves_view_and_source(fixture: Fixture) -> None:
    from vscs.application.production_execution.reference_anchored_opening import (
        ReferenceAnchoredOpeningProvider,
        eligible_references,
    )

    original = _anchored_fixture(fixture)
    request = fixture.prepare()
    refs = eligible_references(request)
    assert len(refs) == 1
    assert refs[0].relative_path == "three_quarter.png"
    provider = ReferenceAnchoredOpeningProvider(refs[0].reference_id, 72.5, "Operator")
    config = provider.configuration_for(request)
    settings = json.loads(config.settings_json)
    assert settings["subject_bounds"] == [310, 100, 710, 900]
    assert settings["source_sha256"] == digest(original)
    preview = provider.preview(request)
    assert set(fixture.root.iterdir()) == {
        fixture.root / "master.png",
        fixture.root / "three_quarter.png",
        fixture.root / "future.png",
    }
    consent = OpeningImageConsent.confirmed(request, config, "Operator")
    candidate = fixture.candidates.generate(request, consent, provider)
    assert candidate.image_path.read_bytes() == preview
    assert (candidate.width, candidate.height) == (1280, 720)
    assert (fixture.root / "three_quarter.png").read_bytes() == original
    assert fixture.candidates.current_candidates(request, config) == (candidate,)
    with Image.open(io.BytesIO(preview)) as canvas, Image.open(io.BytesIO(original)) as source:
        x, y = settings["offset"]
        sw, sh = settings["source_size"]
        assert (
            canvas.crop((x, y, x + sw, y + sh)).tobytes()
            == source.resize((sw, sh), Image.Resampling.LANCZOS).tobytes()
        )
        assert abs(800 * sh / 1024 / 720 - 0.725) < 0.002
    with pytest.raises(ShotOpeningCandidateError, match="Consent does not authorize"):
        fixture.candidates.generate(
            request, consent, ReferenceAnchoredOpeningProvider(refs[0].reference_id, 70, "Operator")
        )


def test_ap2_open03_blocks_unreviewed_or_conflicting_placement(fixture: Fixture) -> None:
    from vscs.application.production_execution.reference_anchored_opening import (
        ReferenceAnchoredOpeningProvider,
        eligible_references,
    )

    with pytest.raises(ShotOpeningCandidateError, match="No current approved full-coverage"):
        eligible_references(fixture.prepare())
    _anchored_fixture(fixture)
    request = fixture.prepare()
    ref = eligible_references(request)[0]
    with pytest.raises(ShotOpeningCandidateError, match="conflicts"):
        ReferenceAnchoredOpeningProvider(ref.reference_id, 85, "Operator").configuration_for(
            request
        )
    with pytest.raises(ShotOpeningCandidateError, match="named review"):
        ReferenceAnchoredOpeningProvider(ref.reference_id, 72.5, "").configuration_for(request)
    with pytest.raises(ShotOpeningCandidateError, match="named review"):
        ReferenceAnchoredOpeningProvider(
            request.references[0].reference_id, 72.5, "Operator"
        ).configuration_for(request)
    with pytest.raises(ShotOpeningCandidateError, match="exactly one"):
        eligible_references(replace(request, opening_asset_ids=("CAP-PRP-001", "CAP-PRP-002")))


def test_ap2_open03_rejects_unsafe_background_and_no_subject() -> None:
    from PIL import ImageDraw

    from vscs.application.production_execution.reference_anchored_opening import propose_bounds

    image = Image.new("RGB", (512, 512), (180, 180, 180))
    with pytest.raises(ShotOpeningCandidateError, match="No reliable"):
        propose_bounds(image)
    ImageDraw.Draw(image).rectangle((0, 200, 250, 400), fill="red")
    with pytest.raises(ShotOpeningCandidateError, match="Source borders"):
        propose_bounds(image)


def test_ap2_open03_rejects_modified_candidate_even_with_updated_checksum(
    fixture: Fixture,
) -> None:
    from vscs.application.production_execution.reference_anchored_opening import (
        ReferenceAnchoredOpeningProvider,
        eligible_references,
    )

    _anchored_fixture(fixture)
    request = fixture.prepare()
    ref = eligible_references(request)[0]
    provider = ReferenceAnchoredOpeningProvider(ref.reference_id, 72.5, "Operator")
    config = provider.configuration_for(request)
    candidate = fixture.candidates.generate(
        request, OpeningImageConsent.confirmed(request, config, "Operator"), provider
    )
    replacement = png(1280, 720)
    candidate.image_path.write_bytes(replacement)
    manifest = candidate.image_path.parent / "attempt.json"
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    payload["image"]["sha256"] = digest(replacement)
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ShotOpeningCandidateError, match="invalid, stale or incomplete"):
        fixture.candidates.inspect(request, config, candidate.attempt_id)


def test_ap2_open03_ui_preview_cancel_and_cpu_candidate_review(
    fixture: Fixture, qapp: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QDialog, QInputDialog, QMessageBox

    from vscs.application.acpp.reference_roles import ReferenceRole
    from vscs.presentation.widgets.shot_opening_suitability_dialog import (
        ShotOpeningSuitabilityDialog,
    )

    _ = qapp
    _anchored_fixture(fixture)
    dialog = ShotOpeningSuitabilityDialog(
        fixture.authoring,
        fixture.packages.package,
        cast(ProductionPackageService, fixture.packages),
    )
    monkeypatch.setattr(dialog, "preparation", fixture.service)
    monkeypatch.setattr(dialog, "candidates", fixture.candidates)
    monkeypatch.setattr(dialog, "_target", lambda: TARGET)
    monkeypatch.setattr(QInputDialog, "getDouble", lambda *args: (72.5, True))
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Operator", True))
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: pytest.fail(str(args[-1])))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(QDialog, "exec", lambda *args: QDialog.DialogCode.Rejected)
    dialog.anchored_opening_button.click()
    assert not (fixture.root / "Shot References").exists()
    monkeypatch.setattr(QDialog, "exec", lambda *args: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QMessageBox, "exec", lambda *args: QMessageBox.StandardButton.Cancel)
    dialog.anchored_opening_button.click()
    assert not (fixture.root / "Shot References").exists()
    monkeypatch.setattr(QMessageBox, "exec", lambda *args: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(dialog.progress, "run", lambda title, shot, operation, **kw: operation())
    monkeypatch.setattr(dialog, "_provider", lambda *args: pytest.fail("Qwen must not be invoked"))
    dialog.anchored_opening_button.click()
    opening = next(
        row for row in dialog._selected_reviews() if row.role is ReferenceRole.START_FRAME_REFERENCE
    )
    assert not opening.provider_ready
    assert not opening.identity_visible
    assert not opening.reviewed_by
    assert Path(opening.source_path).is_file()
    dialog.close()
