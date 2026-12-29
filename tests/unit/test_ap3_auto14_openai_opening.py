"""AP3-AUTO-14. Synthetic images and fake client only, no account access."""

from __future__ import annotations

import base64
import io
import json
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

from vscs.application.production_execution.openai_opening import build_opening_config
from vscs.application.production_execution.opening_refinement import (
    Refinement,
    build_refinement,
    make_mask,
    verified_parent,
)
from vscs.application.production_execution.shot_opening_candidates import (
    OpeningImageConsent,
    ShotOpeningCandidateError,
    ShotOpeningCandidateService,
)
from vscs.application.production_execution.shot_opening_preparation import (
    OpeningReferenceInput,
    ShotOpeningRequest,
    canonical_json,
    digest,
)
from vscs.application.production_execution.spatial_opening import Placement
from vscs.infrastructure.ai.openai_opening_image import OpenAIOpeningProvider

PLANET = Placement("P", "P-ref", 0.78, 0.4, 0.30)
SHIP = Placement("S", "S-ref", 0.32, 0.55, 0.50, "right")
LAYERS = (PLANET, SHIP)


def _png(width: int = 1280, height: int = 720, colour: str = "blue") -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def arrival(tmp_path: Path) -> ShotOpeningRequest:
    refs = []
    for asset, colour in (("P", "blue"), ("S", "grey")):
        raw = _png(240, 140, colour)
        path = tmp_path / f"{asset}.png"
        path.write_bytes(raw)
        refs.append(OpeningReferenceInput(asset + "-ref", asset, path.name, digest(raw), 240, 140))
    intent = {
        "camera": {"screen_direction": "left_to_right", "composition": "Planet ahead on right"},
        "environment": {"environment_context": "orbital_space"},
        "opening_assets": [
            {"asset_id": "P", "category": "planet", "name": "Xorix"},
            {"asset_id": "S", "category": "ship"},
        ],
        "reference_evidence": [
            {
                "asset_id": r.asset_id,
                "reference_id": r.reference_id,
                "reference_class": "canonical_master",
            }
            for r in refs
        ],
    }
    return ShotOpeningRequest(
        str(tmp_path),
        "EP-001-SCN-001-SHT-001",
        "plan",
        "timing",
        ("P", "S"),
        ("P", "S"),
        ("later",),
        tuple(refs),
        1280,
        720,
        "production-video-16x9",
        "minimax-h3-ref2va",
        canonical_json({"intent": intent}),
        "Preserve the approved hull. Image 2 = S (S-ref): canonical MASTER",
    )


class Fake:
    def __init__(self, raw: bytes | None) -> None:
        self.raw = raw
        self.calls: list[dict[str, Any]] = []

    def client(self, model: str) -> Any:
        return nullcontext(SimpleNamespace(images=self))

    def edit(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.raw is None:
            raise RuntimeError("secret-not-to-record")
        return SimpleNamespace(
            data=[SimpleNamespace(b64_json=base64.b64encode(self.raw))],
            _request_id="fake-1",
            usage=SimpleNamespace(input_tokens=83, output_tokens=17, total_tokens=100),
        )


def _service(request: ShotOpeningRequest) -> ShotOpeningCandidateService:
    return ShotOpeningCandidateService(SimpleNamespace(prepare=lambda *args: request))


def test_one_edit_order_cache_and_provenance(arrival: ShotOpeningRequest) -> None:
    config = build_opening_config(arrival, LAYERS, "gpt-image-2", "medium")
    api = Fake(_png())
    provider = OpenAIOpeningProvider(config, api.client)
    service = _service(arrival)
    consent = OpeningImageConsent.confirmed(arrival, config, "Operator")
    assert not api.calls
    candidate = service.generate(arrival, consent, provider)
    call = api.calls[0]
    assert call["size"] == "1280x720" and call["n"] == 1 and call["output_format"] == "png"
    assert call["model"] == "gpt-image-2" and call["quality"] == "medium"
    assert [image[1] for image in call["image"][:-1]] == [
        r.read_verified(Path(arrival.project)) for r in arrival.references
    ]
    assert len(call["image"]) == 3
    name, guide, mime = call["image"][-1]
    assert (name, mime) == ("layout-guide.png", "image/png")
    assert digest(guide) == json.loads(config.settings_json)["layout_guide"]["sha256"]
    assert "Image 3 is the spatial layout guide only" in call["prompt"]
    for phrase in (
        "Preserve the approved hull",
        "bow points right",
        "78.0%",
        "32.0%",
        "moons",
        "No Earth",
    ):
        assert phrase in call["prompt"]
    assert "S-ref" not in call["prompt"]
    assert arrival.project not in str(call)
    assert candidate.image_path.read_bytes() == api.raw
    manifest = json.loads((candidate.image_path.parent / "attempt.json").read_text())
    assert manifest["status"] == "candidate" and "approval" not in manifest
    assert (
        manifest["usage"]["total_tokens"] == 100
        and manifest["image"]["provider_request_id"] == "fake-1"
    )
    assert service.current_candidates(arrival, config) == (candidate,)
    with pytest.raises(ShotOpeningCandidateError):
        service.generate(arrival, consent, provider)
    assert len(api.calls) == 1


@pytest.mark.parametrize("failure", ["size", "invalid", "api"])
def test_no_retry_or_fallback(arrival: ShotOpeningRequest, failure: str) -> None:
    api = Fake({"size": _png(1536, 1024), "invalid": b"not PNG", "api": None}[failure])
    config = build_opening_config(arrival, LAYERS, "gpt-image-2.5-sunburst", "high")
    consent = OpeningImageConsent.confirmed(arrival, config, "Operator")
    with pytest.raises(ShotOpeningCandidateError) as exc:
        _service(arrival).generate(arrival, consent, OpenAIOpeningProvider(config, api.client))
    assert len(api.calls) == 1
    manifest = next(Path(arrival.project).rglob("attempt.json")).read_text()
    assert "secret-not-to-record" not in manifest + str(exc.value)
    assert json.loads(manifest)["status"] == "failed"
    assert not _service(arrival).current_candidates(arrival, config)


@pytest.mark.parametrize(
    "ship",
    [
        replace(SHIP, heading="left"),
        replace(SHIP, x=0.01),
        replace(SHIP, reference_id="P-ref"),
        replace(SHIP, size=float("nan")),
    ],
)
def test_bad_layout(arrival: ShotOpeningRequest, ship: Placement) -> None:
    with pytest.raises(ShotOpeningCandidateError):
        build_opening_config(arrival, (PLANET, ship), "gpt-image-2", "high")


def test_settings_changed_or_source_stale(arrival: ShotOpeningRequest) -> None:
    config = build_opening_config(arrival, LAYERS, "gpt-image-2", "high")
    api = Fake(_png())
    consent = OpeningImageConsent.confirmed(arrival, config, "Reviewer")
    with pytest.raises(ShotOpeningCandidateError):
        replace(config, settings_json=config.settings_json.replace("high", "low") + " ").validate(
            arrival
        )
    with pytest.raises(ShotOpeningCandidateError):
        build_opening_config(
            replace(arrival, references=arrival.references[::-1]), LAYERS, "gpt-image-2", "high"
        )
    with pytest.raises(ShotOpeningCandidateError):
        build_opening_config(replace(arrival, width=1024), LAYERS, "gpt-image-2", "high")
    other = build_opening_config(arrival, LAYERS, "gpt-image-2", "low")
    with pytest.raises(ShotOpeningCandidateError):
        _service(arrival).generate(arrival, consent, OpenAIOpeningProvider(other, api.client))
    (Path(arrival.project) / "S.png").write_bytes(b"edited")
    with pytest.raises(ValueError, match="changed"):
        _service(arrival).generate(arrival, consent, OpenAIOpeningProvider(config, api.client))
    assert not api.calls


def test_target_and_consent_are_separate(arrival: ShotOpeningRequest, qapp: Any) -> None:
    from vscs.presentation.widgets.openai_opening_dialog import OpenAIOpeningDialog
    from vscs.presentation.widgets.spatial_opening_dialog import SpatialOpeningDialog

    guide = SpatialOpeningDialog(arrival, target_only=True)
    assert guide.rows["S"].bow.currentData() == "right"
    guide.next_button.click()
    assert guide.target_layers == LAYERS and guide.provider is None
    review = OpenAIOpeningDialog(arrival, LAYERS, "gpt-image-2", "medium")
    assert "Image 2" in review.details.toPlainText()
    assert "Image 3: layout-guide.png" in review.details.toPlainText()
    assert review.guide.pixmap().width() == 320
    assert (
        review.config
        and json.loads(review.config.settings_json)["layout_guide"]["sha256"]
        in review.details.toPlainText()
    )
    assert not review.submit.isEnabled()
    review.actor.setText("Reviewer")
    review.check.setChecked(True)
    assert review.submit.isEnabled()
    review.quality.setCurrentText("high")
    assert not review.submit.isEnabled()
    review.check.setChecked(True)
    review.model.setCurrentText("gpt-image-2.5-flare")
    assert not review.check.isChecked()
    review.cached.click()
    assert review.consent is None
    review = OpenAIOpeningDialog(arrival, LAYERS, "gpt-image-2", "high")
    review.actor.setText("Reviewer")
    review.check.setChecked(True)
    review.submit.click()
    assert review.consent and review.consent.actor == "Reviewer"
    assert not list(Path(arrival.project).rglob("attempt.json"))


def test_cancel_or_unsupported_model_never_consents(arrival: ShotOpeningRequest, qapp: Any) -> None:
    from vscs.presentation.widgets.openai_opening_dialog import OpenAIOpeningDialog

    dialog = OpenAIOpeningDialog(arrival, LAYERS, "unsupported", "medium")
    dialog.actor.setText("Reviewer")
    dialog.check.setChecked(True)
    assert not dialog.submit.isEnabled()
    dialog.model.setCurrentText("gpt-image-2.5-sunburst")
    assert not dialog.check.isChecked()
    dialog.reject()
    assert dialog.consent is None


def test_wrong_shape_or_changed_endpoint_is_rejected(arrival: ShotOpeningRequest) -> None:
    config = build_opening_config(arrival, LAYERS, "gpt-image-2", "medium")
    with pytest.raises(ShotOpeningCandidateError):
        replace(
            config, settings_json=config.settings_json.replace("api.openai.com", "invalid.example")
        ).validate(arrival)
    with pytest.raises(ShotOpeningCandidateError):
        build_opening_config(
            arrival, (PLANET, replace(SHIP, x=0.48, size=0.92)), "gpt-image-2", "medium"
        )
    with pytest.raises(ShotOpeningCandidateError):
        build_opening_config(arrival, LAYERS, "gpt-image-2", "invalid")


def test_auto15_actual_guide_geometry_and_heading(arrival: ShotOpeningRequest) -> None:
    from vscs.application.production_execution.openai_opening import checked_layout_guide

    config = build_opening_config(arrival, LAYERS, "gpt-image-2", "medium")
    raw = checked_layout_guide(config)
    assert raw == checked_layout_guide(build_opening_config(arrival, LAYERS, "gpt-image-2", "high"))
    with Image.open(io.BytesIO(raw)) as guide:
        assert guide.size == (1280, 720) and guide.format == "PNG"
        assert not guide.info and len(guide.getcolors() or []) == 3
        assert guide.crop((0, 0, 800, 720)).getbbox() == (90, 345, 730, 447)
        assert guide.crop((800, 0, 1280, 720)).getbbox() == (90, 180, 306, 396)
        assert guide.getpixel((90, 345)) == (224, 224, 224)
        assert guide.getpixel((729, 345)) == (0, 0, 0)
        assert guide.getpixel((729, 395)) == (224, 224, 224)
    reverse = replace(
        arrival,
        authority_json=arrival.authority_json.replace("left_to_right", "right_to_left").replace(
            "ahead on right", "ahead on left"
        ),
    )
    layers = (replace(PLANET, x=0.22), replace(SHIP, x=0.68, heading="left"))
    other = checked_layout_guide(build_opening_config(reverse, layers, "gpt-image-2", "medium"))
    with Image.open(io.BytesIO(other)) as flipped:
        assert flipped.getpixel((550, 345)) == (0, 0, 0)
        assert flipped.getpixel((550, 395)) == (224, 224, 224)
        assert flipped.getpixel((1189, 345)) == (224, 224, 224)


def test_auto15_tamper_and_moved_guide_invalidate_consent(arrival: ShotOpeningRequest) -> None:
    config = build_opening_config(arrival, LAYERS, "gpt-image-2", "medium")
    settings = json.loads(config.settings_json)
    settings["layout_guide"]["sha256"] = "0" * 64
    api = Fake(_png())
    consent = OpeningImageConsent.confirmed(arrival, config, "Operator")
    service = _service(arrival)
    changed = build_opening_config(
        arrival, (PLANET, replace(SHIP, x=0.33)), "gpt-image-2", "medium"
    )
    for altered in (changed, replace(config, settings_json=canonical_json(settings))):
        with pytest.raises(ShotOpeningCandidateError):
            service.generate(arrival, consent, OpenAIOpeningProvider(altered, api.client))
    assert not api.calls
    service.generate(arrival, consent, OpenAIOpeningProvider(config, api.client))
    assert not service.current_candidates(arrival, changed)


def test_auto15_reserves_guide_slot(arrival: ShotOpeningRequest) -> None:
    refs = tuple(replace(ref, reference_id=str(i)) for i, ref in enumerate(arrival.references * 8))
    with pytest.raises(ShotOpeningCandidateError, match="Reserve"):
        build_opening_config(replace(arrival, references=refs), LAYERS, "gpt-image-2", "medium")


@pytest.fixture
def repair(arrival: ShotOpeningRequest) -> Refinement:
    config = build_opening_config(arrival, LAYERS, "gpt-image-2", "medium")
    parent = _service(arrival).generate(
        arrival,
        OpeningImageConsent.confirmed(arrival, config, "Operator"),
        OpenAIOpeningProvider(config, Fake(_png()).client),
    )
    return Refinement(
        parent.image_path,
        parent.sha256,
        ((15, 20, 55, 38), (80, 120, 160, 135)),
        "Restore the registry",
    )


def test_auto16_parent_mask_and_protected_pixels(
    arrival: ShotOpeningRequest, repair: Refinement
) -> None:
    config = build_refinement(arrival, repair, "gpt-image-2", "medium")
    api = Fake(_png(colour="red"))
    consent = OpeningImageConsent.confirmed(arrival, config, "Reviewer")
    service = _service(arrival)
    provider = OpenAIOpeningProvider(config, api.client)
    result = service.generate(arrival, consent, provider)
    call = api.calls[0]
    assert [item[1] for item in call["image"]] == [
        _png(),
        *(r.read_verified(Path(arrival.project)) for r in arrival.references),
    ]
    assert "Image 2: P" in call["prompt"] and "Image 3: S" in call["prompt"]
    assert repair.instruction in call["prompt"] and str(repair.source) not in call["prompt"]
    assert call["mask"] == ("mask.png", make_mask(repair.boxes), "image/png")
    with Image.open(io.BytesIO(call["mask"][1])) as mask:
        assert mask.getpixel((15, 20))[3] == 0 and mask.getpixel((55, 20))[3] == 255
    with Image.open(result.image_path) as output:
        expected = Image.new("RGBA", (1280, 720), "blue")
        for box in repair.boxes:
            expected.paste("red", box)
        assert output.convert("RGBA").tobytes() == expected.tobytes()
    assert result.image_path != repair.source and repair.source.read_bytes() == _png()
    assert service.current_candidates(arrival, config) == (result,)
    with pytest.raises(ShotOpeningCandidateError):
        service.generate(arrival, consent, provider)
    with pytest.raises(ShotOpeningCandidateError):
        verified_parent(arrival, result.image_path)
    assert len(api.calls) == 1
    manifest = result.image_path.parent / "attempt.json"
    data = json.loads(manifest.read_text())
    assert (
        "approval" not in data
        and json.loads(data["provider"]["settings_json"])["parent_attempt"]
        == repair.source.parent.name
    )
    result.image_path.write_bytes(_png(colour="red"))
    data["image"]["sha256"] = digest(result.image_path.read_bytes())
    manifest.write_text(json.dumps(data))
    assert not service.current_candidates(arrival, config)


@pytest.mark.parametrize(
    "boxes", [(), ((0, 0, 1280, 720),), ((-1, 0, 2, 3),), ((1, 2, 1, 4),), ((10, 20, 99, 721),)]
)
def test_auto16_invalid_masks(boxes: Any) -> None:
    with pytest.raises(ShotOpeningCandidateError):
        make_mask(boxes)


def test_auto16_stale_and_changed_consent(arrival: ShotOpeningRequest, repair: Refinement) -> None:
    config = build_refinement(arrival, repair, "gpt-image-2", "medium")
    consent = OpeningImageConsent.confirmed(arrival, config, "Reviewer")
    api = Fake(None)
    for edit in [
        replace(repair, instruction="Something else"),
        replace(repair, boxes=repair.boxes[:1]),
    ]:
        changed = build_refinement(arrival, edit, "gpt-image-2", "medium")
        with pytest.raises(ShotOpeningCandidateError):
            _service(arrival).generate(arrival, consent, OpenAIOpeningProvider(changed, api.client))
    with pytest.raises(ShotOpeningCandidateError):
        build_refinement(arrival, replace(repair, instruction=" "), "gpt-image-2", "medium")
    with pytest.raises(ShotOpeningCandidateError):
        config.validate(replace(arrival, prompt="stale"))
    repair.source.write_bytes(_png(colour="green"))
    with pytest.raises(ShotOpeningCandidateError):
        _service(arrival).generate(arrival, consent, OpenAIOpeningProvider(config, api.client))
    assert not api.calls


@pytest.mark.parametrize("raw", [None, _png(), _png(64, 64)])
def test_auto16_no_retry_or_noop(
    arrival: ShotOpeningRequest, repair: Refinement, raw: bytes | None
) -> None:
    config = build_refinement(arrival, repair, "gpt-image-2", "medium")
    api = Fake(raw)
    with pytest.raises(ShotOpeningCandidateError):
        _service(arrival).generate(
            arrival,
            OpeningImageConsent.confirmed(arrival, config, "Reviewer"),
            OpenAIOpeningProvider(config, api.client),
        )
    assert len(api.calls) == 1 and repair.source.read_bytes() == _png()
    assert not _service(arrival).current_candidates(arrival, config)


def test_auto16_select_review_and_cancel(
    arrival: ShotOpeningRequest, repair: Refinement, qapp: Any
) -> None:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from vscs.presentation.widgets.openai_opening_dialog import OpenAIOpeningDialog
    from vscs.presentation.widgets.opening_refinement_dialog import OpeningRefinementDialog

    dialog = OpeningRefinementDialog(arrival, repair.source)
    dialog.review.click()
    assert dialog.edit is None
    for _ in range(2):
        QTest.mousePress(dialog.canvas, Qt.MouseButton.LeftButton, pos=QPoint(70, 70))
        QTest.mouseRelease(dialog.canvas, Qt.MouseButton.LeftButton, pos=QPoint(139, 139))
    dialog.canvas.undo()
    dialog.notes.setPlainText(repair.instruction)
    dialog.review.click()
    assert dialog.edit and dialog.edit.boxes == ((100, 100, 200, 200),)
    review = OpenAIOpeningDialog(arrival, (), "gpt-image-2", "medium", edit=dialog.edit)
    assert "Image 1: opening.png" in review.details.toPlainText()
    assert (
        "mask.png" in review.details.toPlainText()
        and "layout-guide.png" not in review.details.toPlainText()
    )
    review.actor.setText("Operator")
    review.check.setChecked(True)
    assert review.submit.isEnabled()
    review.quality.setCurrentText("high")
    assert not review.submit.isEnabled()
    review.reject()
    assert review.consent is None
