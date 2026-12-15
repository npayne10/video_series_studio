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
