"""Tests for Phase 11.7.3 evaluation-feedback regeneration."""

from vscs.presentation.widgets.cap_reference_regeneration import _feedback, _request_from_manifest


def test_feedback_merges_pre_siee_and_violations_without_duplicates() -> None:
    pre = {"recommendations": ["Remove hull lettering.", "Strengthen spacecraft silhouette."]}
    siee = {
        "recommendations": ["Remove hull lettering.", "Avoid maritime bridge forms."],
        "violations": ["Prominent non-canonical insignia."],
    }

    result = _feedback(pre, siee)

    assert result == (
        "Remove hull lettering.",
        "Strengthen spacecraft silhouette.",
        "Avoid maritime bridge forms.",
        "Correct this detected violation: Prominent non-canonical insignia.",
    )


def test_request_from_manifest_uses_new_seed_and_preserves_render_settings() -> None:
    request = _request_from_manifest(
        {
            "prompt": "Original compiled prompt",
            "negative_prompt": "text, watermark",
            "model": "Qwen Image 2512 via XCIC",
            "seed": 41,
            "width": 1664,
            "height": 928,
        }
    )

    assert request.seed == 42
    assert request.width == 1664
    assert request.height == 928
    assert request.variations == 1
    assert request.model == "Qwen Image 2512 via XCIC"


def test_feedback_regeneration_excludes_derived_views_with_matching_stem(qtbot, tmp_path):
    from types import SimpleNamespace

    from PySide6.QtWidgets import QPushButton

    from vscs.domain.caps import CanonicalReferenceType
    from vscs.presentation.widgets.cap_reference_regeneration import _metadata_paths, _update_button

    asset_id = "CAP-PRP-001"
    root = tmp_path / "Canonical Assets" / asset_id / "Images"
    root.mkdir(parents=True)
    image = root / "prop.png"
    image.write_bytes(b"image")
    reference = SimpleNamespace(
        cap_id=1,
        reference_type=CanonicalReferenceType.IMAGE,
        file_path=image.relative_to(tmp_path),
    )
    button = QPushButton()
    qtbot.addWidget(button)
    dialog = SimpleNamespace(
        profile=SimpleNamespace(id=1, asset_id=asset_id),
        project_directory=tmp_path,
        reference_gallery=SimpleNamespace(selected_reference=lambda: reference),
        regenerate_feedback_button=button,
    )
    for path in _metadata_paths(dialog, reference):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    _update_button(dialog)
    assert button.isEnabled()

    derived = root / "Derived" / image.name
    derived.parent.mkdir()
    derived.write_bytes(b"derived")
    reference.file_path = derived.relative_to(tmp_path)
    _update_button(dialog)
    assert not button.isEnabled()
