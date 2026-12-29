"""Orbital opening qualification on disposable governed inputs only."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image, ImageDraw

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
from vscs.application.production_execution.spatial_opening import (
    Placement,
    SpatialOpeningProvider,
    check_heading,
    render_layout,
)


def _request(root: Path, *, opaque: bool = False, clipped: bool = False) -> ShotOpeningRequest:
    refs = []
    evidence = []
    assets = []
    for asset, kind in (("P", "planet"), ("S", "ship")):
        im = Image.new("RGB" if opaque else "RGBA", (240, 140))
        draw = ImageDraw.Draw(im)
        if asset == "P":
            draw.ellipse((60, 10, 179, 129 if not clipped else 165), fill=(20, 165, 230))
        else:
            draw.polygon([(15, 40), (168, 40), (222, 70), (168, 99), (15, 99)], fill="white")
            draw.rectangle((18, 44, 35, 94), fill="red")
        path = root / f"{asset}.png"
        im.save(path)
        refs.append(
            OpeningReferenceInput(
                asset + "-ref", asset, path.name, digest(path.read_bytes()), *im.size
            )
        )
        assets.append({"asset_id": asset, "category": kind})
        evidence.append(
            {
                "reference_id": asset + "-ref",
                "asset_id": asset,
                "reference_class": "canonical_master",
                "coverage": {
                    "required_features_visible": True,
                    "identity_visible": True,
                    "full_required_asset_visible": True,
                },
            }
        )
    intent = {
        "camera": {"screen_direction": "left_to_right", "composition": "Planet ahead on right"},
        "environment": {"environment_context": "orbital_space"},
        "opening_assets": assets,
        "reference_evidence": evidence,
    }
    return ShotOpeningRequest(
        str(root),
        "EP-001-SCN-001-SHT-001",
        "plan",
        "timing",
        ("P", "S"),
        ("P", "S"),
        ("L",),
        tuple(refs),
        1280,
        720,
        "production-video-16x9",
        "minimax-h3-ref2va",
        canonical_json({"intent": intent}),
        "test",
    )


PLANET = Placement("P", "P-ref", 0.78, 0.40, 0.30)
SHIP = Placement("S", "S-ref", 0.32, 0.55, 0.50, "right")
LAYERS = (PLANET, SHIP)


@pytest.mark.parametrize("opaque", [True, False])
def test_preview_positions_orientation_and_no_writes(tmp_path: Path, opaque: bool) -> None:
    request = _request(tmp_path, opaque=opaque)
    raw = render_layout(request, LAYERS)
    assert raw == render_layout(request, LAYERS)
    with Image.open(io.BytesIO(raw)) as image:
        assert image.size == (1280, 720)
        assert image.getpixel((998, 288)) == (20, 165, 230)
        assert image.getpixel((130, 396)) == (255, 0, 0)
        assert image.getpixel((620, 396)) == (255, 255, 255)
    assert len(list(tmp_path.iterdir())) == 2
    for ref in request.references:
        ref.read_verified(tmp_path)


@pytest.mark.parametrize(
    "bad",
    [
        (SHIP,),
        (PLANET, PLANET),
        (PLANET, replace(SHIP, reference_id="P-ref")),
        (PLANET, replace(SHIP, asset_id="L")),
        (PLANET, replace(SHIP, x=0.05)),
        (PLANET, replace(SHIP, size=float("nan"))),
        (PLANET, replace(SHIP, x=0.68)),
    ],
)
def test_invalid_placement(tmp_path: Path, bad: tuple[Placement, ...]) -> None:
    with pytest.raises(ShotOpeningCandidateError):
        render_layout(_request(tmp_path), bad)


def test_clipped_planet_and_unreviewed_coverage(tmp_path: Path) -> None:
    request = _request(tmp_path, clipped=True)
    with pytest.raises(ShotOpeningCandidateError, match="complete"):
        render_layout(request, LAYERS)
    request = _request(tmp_path)
    authority = json.loads(request.authority_json)
    authority["intent"]["reference_evidence"][0]["coverage"]["identity_visible"] = False
    with pytest.raises(ShotOpeningCandidateError, match="reviewed"):
        render_layout(replace(request, authority_json=canonical_json(authority)), LAYERS)


def test_heading_is_observed_not_flipped(tmp_path: Path) -> None:
    request = _request(tmp_path)
    for heading in ("", "left"):
        layers = (PLANET, replace(SHIP, heading=heading))
        assert render_layout(request, layers) == render_layout(request, LAYERS)
        with pytest.raises(ShotOpeningCandidateError):
            check_heading(request, layers)
    with pytest.raises(ShotOpeningCandidateError, match="opposite sides"):
        check_heading(request, (replace(PLANET, x=0.15), SHIP))
    reverse = replace(
        request, authority_json=request.authority_json.replace("left_to_right", "right_to_left")
    )
    check_heading(reverse, (replace(PLANET, x=0.2), replace(SHIP, x=0.68, heading="left")))


def test_attempt_roundtrip_consent_and_tampering(tmp_path: Path) -> None:
    request = _request(tmp_path)
    service = ShotOpeningCandidateService(SimpleNamespace(prepare=lambda *args: request))
    raw = render_layout(request, LAYERS)
    provider = SpatialOpeningProvider(LAYERS, "Reviewer", digest(raw))
    config = provider.configuration_for(request)
    consent = OpeningImageConsent.confirmed(request, config, "Reviewer")
    with pytest.raises(ShotOpeningCandidateError):
        service.generate(
            request, consent, replace(provider, layers=(replace(PLANET, y=0.45), SHIP))
        )
    with pytest.raises(ShotOpeningCandidateError):
        replace(config, settings_json="{}").validate(request)
    with pytest.raises(ShotOpeningCandidateError):
        service.generate(replace(request, timing_fingerprint="changed"), consent, provider)
    candidate = service.generate(request, consent, provider)
    assert candidate.image_path.read_bytes() == raw
    assert service.current_candidates(request, config) == (candidate,)
    marker = candidate.image_path.parent / "attempt.json"
    meta = json.loads(marker.read_text())
    assert meta["status"] == "candidate" and "approval" not in meta
    with pytest.raises(ShotOpeningCandidateError):
        service.generate(request, consent, provider)
    Image.new("RGB", (1280, 720), "pink").save(candidate.image_path)
    meta["image"]["sha256"] = digest(candidate.image_path.read_bytes())
    marker.write_text(json.dumps(meta))
    with pytest.raises(ShotOpeningCandidateError):
        service.inspect(request, config, candidate.attempt_id)
    (tmp_path / "S.png").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        provider.preview(request)


def test_spatial_dialog_requires_current_preview_and_named_review(
    tmp_path: Path, qapp: Any
) -> None:
    from vscs.presentation.widgets.spatial_opening_dialog import SpatialOpeningDialog

    dialog = SpatialOpeningDialog(_request(tmp_path))
    ship = dialog.rows["S"]
    dialog.preview_button.click()
    assert not dialog.next_button.isEnabled()
    ship.bow.setCurrentIndex(1)
    dialog.preview_button.click()
    assert "Mirroring" in dialog.notice.text()
    ship.bow.setCurrentIndex(2)
    dialog.preview_button.click()
    dialog.confirm.setChecked(True)
    assert not dialog.next_button.isEnabled()
    dialog.actor.setText("Reviewer")
    assert dialog.next_button.isEnabled()
    ship.x.setValue(34)
    assert not dialog.next_button.isEnabled() and not dialog.confirm.isChecked()
    dialog.preview_button.click()
    dialog.confirm.setChecked(True)
    dialog.next_button.click()
    assert dialog.provider is not None
    assert dialog.provider.layers[1].x == 0.34
    assert len(list(tmp_path.iterdir())) == 2


def test_unusable_source_keeps_guide_only(tmp_path: Path, qapp: Any) -> None:
    from vscs.presentation.widgets.spatial_opening_dialog import SpatialOpeningDialog

    dialog = SpatialOpeningDialog(_request(tmp_path, clipped=True))
    dialog.preview_button.click()
    assert not dialog.image.pixmap().isNull()
    assert "Save blocked" in dialog.notice.text()
    assert not dialog.confirm.isEnabled()
    assert dialog.provider is None
    dialog.reject()


def test_multiple_distinct_ships_and_separate_layout(tmp_path: Path) -> None:
    request = _request(tmp_path)
    data = json.loads(request.authority_json)
    intent = data["intent"]
    intent["opening_assets"].append({"asset_id": "T", "category": "ship"})
    intent["reference_evidence"].append(
        dict(intent["reference_evidence"][1], asset_id="T", reference_id="T-ref")
    )
    other = replace(request.references[1], asset_id="T", reference_id="T-ref")
    request = replace(
        request,
        authority_json=canonical_json(data),
        opening_asset_ids=("P", "S", "T"),
        references=(*request.references, other),
    )
    layers = (*LAYERS, Placement("T", "T-ref", 0.27, 0.18, 0.25, "right"))
    check_heading(request, layers)
    assert render_layout(request, layers).startswith(b"\x89PNG")
