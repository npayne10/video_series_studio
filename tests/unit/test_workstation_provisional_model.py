"""Deterministic draft GLB must stay inspectable and explicitly non-authoritative."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import pytest

from vscs.application.caps.workstation_geometry_acquisition import inspect_self_contained_glb
from vscs.application.caps.workstation_provisional_model import (
    WorkstationDraftDimensions,
    build_provisional_workstation_glb,
    proposed_model_evidence,
)


def test_generated_workstation_is_valid_self_contained_glb(tmp_path: Path) -> None:
    content = build_provisional_workstation_glb()
    path = tmp_path / "proposed.glb"
    path.write_bytes(content)
    inspection = inspect_self_contained_glb(path)
    assert inspection.mesh_count == 1
    assert inspection.primitive_count == 3
    assert inspection.material_count == 3
    assert inspection.file_sha256 == hashlib.sha256(content).hexdigest()


def test_provisional_model_is_deterministic_and_has_expected_bounds() -> None:
    first = build_provisional_workstation_glb()
    assert first == build_provisional_workstation_glb()
    json_length = struct.unpack("<I", first[12:16])[0]
    gltf = json.loads(first[20 : 20 + json_length].decode("utf-8"))
    positions = [
        gltf["accessors"][primitive["attributes"]["POSITION"]]
        for primitive in gltf["meshes"][0]["primitives"]
    ]
    lower = [min(accessor["min"][axis] for accessor in positions) for axis in range(3)]
    upper = [max(accessor["max"][axis] for accessor in positions) for axis in range(3)]
    assert upper[0] - lower[0] == pytest.approx(0.8, abs=1e-6)
    assert upper[1] == pytest.approx(0.955, abs=0.01)  # glTF +Y is vertical
    assert upper[2] - lower[2] == pytest.approx(0.55, abs=1e-6)
    assert "NOT CANON" in gltf["asset"]["generator"]


def test_review_evidence_defers_unseen_geometry_and_absolute_scale() -> None:
    dims = WorkstationDraftDimensions()
    content = build_provisional_workstation_glb(dims)
    evidence = proposed_model_evidence(content, dims)
    assert evidence["status"] == "PROVISIONAL — NOT APPROVED"
    assert evidence["proposed_dimensions"]["width_m"] == 0.8
    assert "Absolute scale and all proposed measurements" in evidence["unverified_geometry"]
    assert evidence["geometry_sha256"] == hashlib.sha256(content).hexdigest()


def test_reject_out_of_range_provisional_dimensions() -> None:
    with pytest.raises(ValueError, match="outside"):
        build_provisional_workstation_glb(WorkstationDraftDimensions(width_m=20))


def test_checked_in_draft_matches_generator_without_approval_file() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    draft = (
        repository_root / "resources/geometry_proposals/CAP-PRP-001_workstation_PROVISIONAL_v1.glb"
    )
    assert draft.read_bytes() == build_provisional_workstation_glb()
    assert not draft.with_suffix(".approval.json").exists()
