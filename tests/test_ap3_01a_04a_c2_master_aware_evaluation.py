"""AP3-01A-04A-C2: contextual evaluation preserves governed MASTER authority."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PySide6.QtGui import QColor, QImage, QPainter

from vscs.application.ciee import CanonicalImageEvaluationEngine, CIEEError, EvaluationDecision
from vscs.application.pre import CanonRisk, PREError, ProductionDecision, ProductionReadinessEngine
from vscs.application.pre.models import ReadinessState
from vscs.application.siee import (
    SemanticDecision,
    SemanticImageEvaluationEngine,
    SemanticMetric,
    SemanticModelResult,
    SIEEError,
)
from vscs.domain.assets import AssetCategory
from vscs.domain.caps import (
    CanonicalReference,
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceOrigin,
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    CanonicalReferenceType,
    CanonicalReferenceView,
    ReferenceLibraryEntry,
)
from vscs.infrastructure.ai.openai_semantic_evaluator import OpenAISemanticImageEvaluator
from vscs.presentation.widgets import cap_reference_evaluation_context as context


def _dark_image(path: Path, *, black: bool = False) -> Path:
    image = QImage(1280, 720, QImage.Format.Format_RGB32)
    image.fill(QColor("black"))
    if not black:
        painter = QPainter(image)
        painter.fillRect(0, 230, 1280, 260, QColor(155, 155, 155))
        painter.end()
    assert image.save(str(path))
    return path


def test_dark_master_context_retains_scores_and_metrics(tmp_path: Path) -> None:
    image = _dark_image(tmp_path / "ship.png")
    digest = sha256(image.read_bytes()).hexdigest()
    engine = CanonicalImageEvaluationEngine()
    ordinary = engine.evaluate(image, asset_id="CAP-SHP-001", category=AssetCategory.SHIP)
    master = engine.evaluate(
        image,
        asset_id="CAP-SHP-001",
        category=AssetCategory.SHIP,
        locked_master=True,
        intentional_dark_background=True,
    )
    assert master.overall_score == ordinary.overall_score
    assert master.metrics == ordinary.metrics
    assert master.contextual_warnings
    assert any("clipping" in value for value in master.contextual_warnings)
    assert master.decision is EvaluationDecision.REVIEW
    assert master.as_dict()["intentional_dark_background"] is True
    assert sha256(image.read_bytes()).hexdigest() == digest


def test_black_master_keeps_blockers_and_candidate_regenerates(tmp_path: Path) -> None:
    path = _dark_image(tmp_path / "black.png", black=True)
    engine = CanonicalImageEvaluationEngine()
    args = {"asset_id": "CAP-SHP-001", "category": AssetCategory.SHIP}
    candidate = engine.evaluate(path, **args)
    master = engine.evaluate(path, **args, locked_master=True, intentional_dark_background=True)
    assert candidate.decision is EvaluationDecision.REGENERATE
    assert master.decision is EvaluationDecision.REVIEW
    assert any(metric.blocking for metric in master.metrics)
    assert any("Mean luminance" in warning for warning in master.warnings)
    with pytest.raises(CIEEError, match="governed locked MASTER"):
        engine.evaluate(path, **args, intentional_dark_background=True)


def _semantic_result(*, blocking: bool = False, unverified: bool = False) -> SemanticModelResult:
    def metric(name: str, is_blocking: bool = False) -> SemanticMetric:
        return SemanticMetric(
            name=name, score=95, summary="Observed evidence", blocking=is_blocking
        )

    return SemanticModelResult(
        prompt_adherence=metric("Prompt adherence"),
        category_validity=metric("Category validity", blocking),
        visible_text=metric("Visible text"),
        canon_consistency=metric("Canon consistency"),
        engineering_plausibility=metric("Engineering plausibility"),
        cinematic_quality=metric("Cinematic quality"),
        violations=("Visible registry conflict",) if blocking else (),
        unverified_features=("Fourth rear engine obscured",) if unverified else (),
        recommendations=("Regenerate candidate",),
        summary="Observed spacecraft",
    )


class _Provider:
    provider_name = "Mock vision"
    model_name = "mock"

    def __init__(self, result: SemanticModelResult) -> None:
        self.result = result
        self.kwargs: dict[str, Any] = {}

    def evaluate(self, _image_path: Path, **kwargs: Any) -> SemanticModelResult:
        self.kwargs = kwargs
        return self.result


def _semantic_args() -> dict[str, Any]:
    return {
        "asset_id": "CAP-SHP-001",
        "asset_name": "ISG Mauritania",
        "category": AssetCategory.SHIP,
        "canonical_description": "Exploration carrier",
        "visual_identity": "Long hull",
        "production_notes": "Four rear engines",
        "generation_prompt": "Registered reference description",
    }


def test_master_semantic_unverified_feature_requires_review() -> None:
    provider = _Provider(_semantic_result(unverified=True))
    engine = SemanticImageEvaluationEngine(provider)
    report = engine.evaluate(Path("master.png"), **_semantic_args(), locked_master=True)
    assert report.decision is SemanticDecision.REVIEW
    assert not report.violations
    assert report.unverified_features == ("Fourth rear engine obscured",)
    assert report.overall_score == 95
    assert provider.kwargs["locked_master"] is True
    assert provider.kwargs["primary_reference_path"] is None
    with pytest.raises(SIEEError, match="do not supply"):
        engine.evaluate(
            Path("master.png"),
            **_semantic_args(),
            locked_master=True,
            primary_reference_path=Path("another.png"),
        )


def test_master_semantic_preserves_actual_blockers() -> None:
    provider = _Provider(_semantic_result(blocking=True))
    engine = SemanticImageEvaluationEngine(provider)
    master = engine.evaluate(Path("master.png"), **_semantic_args(), locked_master=True)
    candidate = engine.evaluate(Path("candidate.png"), **_semantic_args())
    assert master.decision is SemanticDecision.REVIEW
    assert candidate.decision is SemanticDecision.REGENERATE
    assert master.violations == candidate.violations
    assert master.metrics == candidate.metrics
    assert any(metric.blocking for metric in master.metrics)


def test_openai_master_context_submits_single_image_with_unverified_contract(
    tmp_path: Path,
) -> None:
    path = _dark_image(tmp_path / "master.png")
    captured: dict[str, Any] = {}

    def parse(**kwargs: Any) -> SimpleNamespace:
        captured.update(kwargs)
        return SimpleNamespace(output_parsed=_semantic_result(unverified=True))

    provider = object.__new__(OpenAISemanticImageEvaluator)
    provider._client = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    provider.model_name = "mock"
    report = SemanticImageEvaluationEngine(provider).evaluate(
        path, **_semantic_args(), locked_master=True
    )
    content = captured["input"][0]["content"]
    assert sum(item["type"] == "input_image" for item in content) == 1
    assert "not applicable (selected MASTER)" in content[0]["text"]
    assert "unverified_features" in captured["instructions"]
    assert "never count those as violations" in captured["instructions"]
    assert report.unverified_features
    assert report.as_dict()["locked_master"] is True


def _reports(tmp_path: Path, image: Path) -> tuple[Path, Path]:
    metadata = {
        "asset_id": "CAP-SHP-001",
        "reference_id": 7,
        "image_sha256": sha256(image.read_bytes()).hexdigest(),
        "locked_master": True,
        "engine_version": "1.1",
    }
    technical = tmp_path / "master.ciee.json"
    semantic = tmp_path / "master.siee.json"
    technical.write_text(
        json.dumps(
            {
                **metadata,
                "overall_score": 56,
                "metrics": [],
                "warnings": [],
                "contextual_warnings": ["Intentional dark background; inspect subject"],
            }
        )
    )
    semantic.write_text(
        json.dumps(
            {
                **metadata,
                "overall_score": 78,
                "metrics": [{"name": "Canon consistency", "score": 90, "blocking": False}],
                "violations": [],
                "unverified_features": ["Fourth engine obscured"],
                "recommendations": ["Regenerate or compare against MASTER"],
            }
        )
    )
    return technical, semantic


def _pre(image: Path, technical: Path, semantic: Path):
    return ProductionReadinessEngine().evaluate(
        image_path=image,
        asset_id="CAP-SHP-001",
        reference_id=7,
        technical_report_path=technical,
        semantic_report_path=semantic,
        locked=True,
        locked_master=True,
    )


def test_pre_locked_master_separates_advice_from_actions(tmp_path: Path) -> None:
    image = _dark_image(tmp_path / "master.png")
    technical, semantic = _reports(tmp_path, image)
    report = _pre(image, technical, semantic)
    assert report.overall_score == 74
    assert report.decision is ProductionDecision.REVIEW
    assert report.canon_risk is CanonRisk.LOW
    assert report.readiness_state is ReadinessState.CANON_LOCKED
    assert report.unverified_features and report.contextual_warnings
    assert report.provider_advisories == ("Regenerate or compare against MASTER",)
    assert not any("regenerate" in item.lower() for item in report.recommendations)
    assert not report.blocking_reasons


def test_pre_master_blocker_is_preserved_without_regeneration(tmp_path: Path) -> None:
    image = _dark_image(tmp_path / "master.png")
    technical, semantic = _reports(tmp_path, image)
    payload = json.loads(technical.read_text())
    payload["metrics"] = [{"name": "Resolution", "score": 25, "blocking": True}]
    technical.write_text(json.dumps(payload))
    report = _pre(image, technical, semantic)
    assert report.decision is ProductionDecision.REVIEW
    assert report.blocking_reasons
    assert report.readiness_state is ReadinessState.CANON_LOCKED


@pytest.mark.parametrize(
    "field,value",
    [
        ("locked_master", False),
        ("engine_version", "1.0"),
        ("asset_id", "CAP-SHP-002"),
        ("reference_id", 8),
        ("image_sha256", "0" * 64),
    ],
)
def test_pre_rejects_stale_or_wrong_master_reports(
    tmp_path: Path, field: str, value: object
) -> None:
    image = _dark_image(tmp_path / "master.png")
    technical, semantic = _reports(tmp_path, image)
    payload = json.loads(semantic.read_text())
    payload[field] = value
    semantic.write_text(json.dumps(payload))
    with pytest.raises(PREError, match="not current MASTER-aware evidence"):
        _pre(image, technical, semantic)


def _reference(image: Path) -> CanonicalReference:
    return CanonicalReference(
        id=7,
        cap_id=3,
        reference_type=CanonicalReferenceType.IMAGE,
        role=CanonicalReferenceRole.PRIMARY,
        title="Mauritania",
        file_path=image,
        description="",
        notes="",
        version="1.0",
        status=CanonicalReferenceStatus.APPROVED,
        locked=True,
    )


def _entry(image: Path) -> ReferenceLibraryEntry:
    return ReferenceLibraryEntry(
        reference_record_id=7,
        reference_id="CAP-SHP-001-REF-0007",
        asset_id="CAP-SHP-001",
        family=CanonicalReferenceFamily.MASTER,
        lifecycle=CanonicalReferenceLifecycle.LOCKED,
        view=CanonicalReferenceView.MASTER,
        origin=CanonicalReferenceOrigin.CHATGPT_MASTER,
        source_sha256=sha256(image.read_bytes()).hexdigest(),
    )


def test_governed_master_context_requires_matching_authority_and_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = _dark_image(tmp_path / "master.png")
    ref = _reference(image)
    entry = _entry(image)
    assert context.is_locked_master(ref, entry, "CAP-SHP-001")
    assert not context.is_locked_master(
        ref.model_copy(update={"locked": False}), entry, "CAP-SHP-001"
    )
    assert not context.is_locked_master(ref, entry, "CAP-SHP-002")
    assert not context.is_locked_master(
        ref,
        entry.model_copy(update={"lifecycle": CanonicalReferenceLifecycle.CANDIDATE}),
        "CAP-SHP-001",
    )
    monkeypatch.setattr(
        context, "ReferenceLibraryService", lambda _: SimpleNamespace(get=lambda _: entry)
    )
    dialog = SimpleNamespace(
        reference_service=object(), profile=SimpleNamespace(asset_id="CAP-SHP-001")
    )
    assert context.locked_master_context(dialog, ref, image)
    with pytest.raises(ValueError, match="inconsistent"):
        context.locked_master_context(dialog, ref.model_copy(update={"locked": False}), image)
    image.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        context.locked_master_context(dialog, ref, image)


def test_preserves_previous_evaluation_before_refresh(tmp_path: Path) -> None:
    path = tmp_path / "master.siee.json"
    path.write_bytes(b"original report")
    context.preserve_previous_report(path)
    assert path.read_bytes() == b"original report"
    archived = list(tmp_path.glob("master.siee.*.json"))
    assert len(archived) == 1 and archived[0].read_bytes() == b"original report"
