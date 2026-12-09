"""C.4 managed workstation geometry intake and explicit authority tests."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import pytest

from vscs.application.caps.verified_geometry_contract import GeometryAuthorityError
from vscs.application.caps.workstation_geometry_acquisition import (
    WORKSTATION_COMPONENTS,
    WorkstationGeometryAcquisitionService,
    inspect_self_contained_glb,
)
from vscs.domain.caps import CanonicalReferenceView


def _glb(path: Path, *, external: bool = False) -> None:
    document = {
        "asset": {"version": "2.0"},
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "accessors": [{"count": 3, "type": "VEC3", "componentType": 5126, "bufferView": 0}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36}],
        "buffers": [{"byteLength": 36, **({"uri": "outside.bin"} if external else {})}],
        "nodes": [{"mesh": 0}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    payload = json.dumps(document).encode("utf-8")
    payload += b" " * ((-len(payload)) % 4)
    binary = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 1)
    size = 12 + 8 + len(payload) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<4sII", b"glTF", 2, size)
        + struct.pack("<I4s", len(payload), b"JSON")
        + payload
        + struct.pack("<I4s", len(binary), b"BIN\x00")
        + binary
    )


def test_managed_acquisition_is_unapproved_and_hash_bound(tmp_path: Path) -> None:
    model = tmp_path / "draft.glb"
    _glb(model)
    service = WorkstationGeometryAcquisitionService(tmp_path)
    manifest = service.acquire(model, source_description="Original CAD model for review")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["asset_id"] == "CAP-PRP-001"
    assert data["geometry_path"].endswith(".glb")
    assert data["geometry_sha256"] == inspect_self_contained_glb(model).file_sha256
    assert not manifest.with_suffix(".approval.json").exists()
    assert service.acquire(model, source_description="Original CAD model for review") == manifest


@pytest.mark.parametrize("external", [True, False])
def test_glb_structure_is_checked(tmp_path: Path, external: bool) -> None:
    model = tmp_path / "draft.glb"
    _glb(model, external=external)
    if external:
        with pytest.raises(GeometryAuthorityError, match="External GLB"):
            inspect_self_contained_glb(model)
    else:
        assert inspect_self_contained_glb(model).primitive_count == 1


def test_invalid_glb_fails_before_copy(tmp_path: Path) -> None:
    path = tmp_path / "draft.glb"
    path.write_bytes(b"not a glb")
    with pytest.raises(GeometryAuthorityError):
        WorkstationGeometryAcquisitionService(tmp_path).acquire(path, source_description="CAD")
    assert not (tmp_path / "Canonical Assets").exists()


def test_review_requires_components_3d_inspection_and_faces(tmp_path: Path) -> None:
    master = tmp_path / "master.png"
    master.write_bytes(b"master")
    model = tmp_path / "draft.glb"
    _glb(model)
    service = WorkstationGeometryAcquisitionService(tmp_path)
    manifest = service.acquire(model, source_description="Independently modelled")
    kwargs = {
        "master_path": master,
        "reviewer": "Neill Payne",
        "rationale": "I independently checked the 3D workstation surfaces against the evidence.",
        "confirmed_components": set(WORKSTATION_COMPONENTS),
        "reviewed_views": {CanonicalReferenceView.FRONT},
        "dimensions_status": "proposed_unverified",
        "inspected_external_3d_view": True,
    }
    with pytest.raises(GeometryAuthorityError, match="six canonical components"):
        service.approve(manifest, **{**kwargs, "confirmed_components": set()})
    with pytest.raises(GeometryAuthorityError, match="independent 3D viewer"):
        service.approve(manifest, **{**kwargs, "inspected_external_3d_view": False})
    with pytest.raises(GeometryAuthorityError, match="at least one"):
        service.approve(manifest, **{**kwargs, "reviewed_views": set()})
    approval = service.approve(manifest, **kwargs)
    assert json.loads(approval.read_text(encoding="utf-8"))["dimensions_status"] == (
        "proposed_unverified"
    )
    with pytest.raises(GeometryAuthorityError, match="immutable"):
        service.approve(manifest, **kwargs)


def test_mutated_mesh_blocks_approval(tmp_path: Path) -> None:
    model = tmp_path / "draft.glb"
    _glb(model)
    service = WorkstationGeometryAcquisitionService(tmp_path)
    manifest = service.acquire(model, source_description="CAD")
    managed = manifest.with_suffix(".glb")
    managed.write_bytes(b"changed")
    with pytest.raises(GeometryAuthorityError):
        service.approve(
            manifest,
            master_path=model,
            reviewer="Neill Payne",
            rationale="Independently reviewed each model component and orientation.",
            confirmed_components=set(WORKSTATION_COMPONENTS),
            reviewed_views={CanonicalReferenceView.FRONT},
            dimensions_status="proposed_unverified",
            inspected_external_3d_view=True,
        )
