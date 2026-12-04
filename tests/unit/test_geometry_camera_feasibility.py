"""W2.5.3.7B feasibility must never mistake a file hash for camera control."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from vscs.application.caps.geometry_camera_feasibility import (
    assess_geometry_camera_feasibility,
)


def test_no_geometry_is_not_feasible() -> None:
    result = assess_geometry_camera_feasibility(asset_id="CAP-PRP-001")
    assert result.classification == "not_feasible"
    assert not result.geometry_evidence_present
    assert not result.deterministic_camera_available
    assert "No generation" in result.display_report()


def _manifest(tmp_path: Path, **updates: object) -> Path:
    mesh = tmp_path / "workstation.obj"
    mesh.write_text("o workstation\nv 0 0 0\n", encoding="utf-8")
    payload: dict[str, object] = {
        "schema_version": 1,
        "asset_id": "CAP-PRP-001",
        "geometry_path": "workstation.obj",
        "geometry_sha256": hashlib.sha256(mesh.read_bytes()).hexdigest(),
        "provenance": "operator supplied; not approved",
    }
    payload.update(updates)
    manifest = tmp_path / "geometry.json"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    return manifest


def test_hash_matching_geometry_is_evidence_not_approval(tmp_path: Path) -> None:
    result = assess_geometry_camera_feasibility(
        asset_id="CAP-PRP-001", evidence_manifest=_manifest(tmp_path)
    )
    assert result.classification == "evidence_requires_review"
    assert result.geometry_integrity_verified
    assert not result.independent_geometry_approval
    assert not result.renderer_verified
    assert not result.deterministic_camera_available


@pytest.mark.parametrize(
    "updates",
    [
        {"asset_id": "CAP-PRP-OTHER"},
        {"geometry_sha256": "0" * 64},
        {"geometry_path": "../untrusted.obj"},
        {"geometry_path": "/tmp/untrusted.obj"},
        {"schema_version": 9},
    ],
)
def test_invalid_evidence_fails_closed(tmp_path: Path, updates: dict[str, object]) -> None:
    result = assess_geometry_camera_feasibility(
        asset_id="CAP-PRP-001", evidence_manifest=_manifest(tmp_path, **updates)
    )
    assert result.classification == "not_feasible"
    assert not result.geometry_integrity_verified
    assert not result.deterministic_camera_available


def test_missing_or_invalid_json_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text("{not-json", encoding="utf-8")
    result = assess_geometry_camera_feasibility(asset_id="CAP-PRP-001", evidence_manifest=path)
    assert result.classification == "not_feasible"
    assert "could not be validated" in result.display_report()
