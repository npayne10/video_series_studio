"""Managed GLB intake and independent operator review for CAP-PRP-001.

No geometry is inferred or created from the MASTER photo. An inspected model is
still unapproved until a second, explicit human review is committed.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path

from vscs.application.caps.verified_geometry_contract import (
    CARDINAL_VIEWS,
    GeometryAuthorityError,
    load_verified_geometry,
)
from vscs.domain.caps import CanonicalReferenceView

WORKSTATION_COMPONENTS = (
    "square_cornered_rectangular_worktop",
    "raised_rear_lip",
    "short_sloped_side_returns",
    "four_rectangular_frame_legs",
    "open_lower_shelf",
    "circular_floor_contact_pads",
)


@dataclass(frozen=True)
class GlbInspection:
    mesh_count: int
    primitive_count: int
    material_count: int
    node_count: int
    file_sha256: str


def inspect_self_contained_glb(path: Path) -> GlbInspection:
    """Parse GLB v2 structure without claiming semantic geometry inspection."""
    try:
        if not path.is_file() or path.stat().st_size > 1_000_000_000:
            raise GeometryAuthorityError("GLB must be a file no larger than 1 GB")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            header = stream.read(12)
            if len(header) != 12:
                raise GeometryAuthorityError("GLB header is missing")
            magic, version, total = struct.unpack("<4sII", header)
            if magic != b"glTF" or version != 2 or total != path.stat().st_size:
                raise GeometryAuthorityError("Invalid GLB v2 header or declared file length")
            chunk_header = stream.read(8)
            if len(chunk_header) != 8:
                raise GeometryAuthorityError("GLB JSON chunk is missing")
            length, kind = struct.unpack("<I4s", chunk_header)
            if kind != b"JSON" or length > total - 20:
                raise GeometryAuthorityError("Invalid GLB JSON chunk")
            document = json.loads(stream.read(length).decode("utf-8"))
            if not isinstance(document, dict) or document.get("asset", {}).get("version") != "2.0":
                raise GeometryAuthorityError("Invalid glTF asset metadata")
            meshes = document.get("meshes", [])
            if not isinstance(meshes, list) or not meshes:
                raise GeometryAuthorityError("GLB contains no meshes")
            primitives = sum(
                len(mesh.get("primitives", [])) for mesh in meshes if isinstance(mesh, dict)
            )
            if not primitives:
                raise GeometryAuthorityError("GLB contains no mesh primitives")
            accessors = document.get("accessors", [])
            if not isinstance(accessors, list) or not accessors:
                raise GeometryAuthorityError("GLB has no vertex accessors")
            buffer_views = document.get("bufferViews", [])
            buffers = document.get("buffers", [])
            if (
                not isinstance(buffer_views, list)
                or not isinstance(buffers, list)
                or len(buffers) != 1
            ):
                raise GeometryAuthorityError("A single embedded GLB geometry buffer is required")
            for mesh in meshes:
                if not isinstance(mesh, dict) or not isinstance(mesh.get("primitives"), list):
                    raise GeometryAuthorityError("Invalid GLB mesh structure")
                for primitive in mesh["primitives"]:
                    attributes = primitive.get("attributes", {})
                    position = attributes.get("POSITION") if isinstance(attributes, dict) else None
                    if not isinstance(position, int) or not 0 <= position < len(accessors):
                        raise GeometryAuthorityError("GLB mesh has no valid vertex positions")
                    accessor = accessors[position]
                    if (
                        not isinstance(accessor, dict)
                        or accessor.get("type") != "VEC3"
                        or accessor.get("componentType") != 5126
                        or accessor.get("count", 0) < 3
                    ):
                        raise GeometryAuthorityError(
                            "Position accessor must contain float VEC3 vertices"
                        )
                    buffer_view_index = accessor.get("bufferView")
                    if not isinstance(buffer_view_index, int) or not 0 <= buffer_view_index < len(
                        buffer_views
                    ):
                        raise GeometryAuthorityError(
                            "Position accessor has no embedded buffer view"
                        )
                    buffer_view = buffer_views[buffer_view_index]
                    if not isinstance(buffer_view, dict) or buffer_view.get("buffer") != 0:
                        raise GeometryAuthorityError("Geometry buffer view is not embedded")
            if any(
                isinstance(buffer, dict) and buffer.get("uri")
                for buffer in document.get("buffers", [])
            ) or any(
                isinstance(image, dict) and image.get("uri") for image in document.get("images", [])
            ):
                raise GeometryAuthorityError("External GLB buffers or textures are not allowed")
            binary_chunk = stream.read(8)
            if len(binary_chunk) != 8:
                raise GeometryAuthorityError("GLB embedded binary geometry is missing")
            binary_length, binary_kind = struct.unpack("<I4s", binary_chunk)
            if binary_kind != b"BIN\x00" or stream.tell() + binary_length != total:
                raise GeometryAuthorityError("GLB binary chunk is malformed")
            if binary_length < buffers[0].get("byteLength", 0):
                raise GeometryAuthorityError("GLB declared geometry exceeds embedded binary data")
            for view in buffer_views:
                if not isinstance(view, dict) or (
                    view.get("byteOffset", 0) + view.get("byteLength", 0) > binary_length
                ):
                    raise GeometryAuthorityError("GLB buffer view exceeds binary data")
            stream.seek(0)
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return GlbInspection(
            len(meshes),
            primitives,
            len(document.get("materials", [])),
            len(document.get("nodes", [])),
            digest.hexdigest(),
        )
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        struct.error,
        TypeError,
        AttributeError,
    ) as exc:
        raise GeometryAuthorityError("GLB structure could not be validated") from exc


class WorkstationGeometryAcquisitionService:
    """Acquire immutable source bytes; approve only after external human inspection."""

    def __init__(self, project: Path, *, asset_id: str = "CAP-PRP-001") -> None:
        self.project = project.resolve(strict=True)
        self.asset_id = asset_id.upper()

    def acquire(self, source: Path, *, source_description: str) -> Path:
        if not source_description.strip():
            raise GeometryAuthorityError("Describe the independent source of this 3D geometry")
        source = source.resolve(strict=True)
        if source.suffix.lower() != ".glb":
            raise GeometryAuthorityError("A self-contained .glb model is required")
        inspection = inspect_self_contained_glb(source)
        root = self.project / "Canonical Assets" / self.asset_id / "Geometry"
        root.mkdir(parents=True, exist_ok=True)
        stem = f"{self.asset_id}_geometry_{inspection.file_sha256[:12]}"
        destination = root / f"{stem}.glb"
        if destination.exists():
            if inspect_self_contained_glb(destination).file_sha256 != inspection.file_sha256:
                raise GeometryAuthorityError("Managed geometry destination has conflicting bytes")
        else:
            staging = root / f"{stem}.pending"
            try:
                with source.open("rb") as reader, staging.open("xb") as writer:
                    shutil.copyfileobj(reader, writer)
                if inspect_self_contained_glb(staging).file_sha256 != inspection.file_sha256:
                    raise GeometryAuthorityError("Acquired geometry hash changed during copy")
                staging.rename(destination)
            finally:
                staging.unlink(missing_ok=True)
        manifest = root / f"{stem}.json"
        payload = {
            "schema_version": 1,
            "asset_id": self.asset_id,
            "geometry_path": destination.name,
            "geometry_sha256": inspection.file_sha256,
            "provenance": source_description.strip(),
            "inspection": {
                "mesh_count": inspection.mesh_count,
                "primitive_count": inspection.primitive_count,
                "node_count": inspection.node_count,
                "material_count": inspection.material_count,
                "scope": "structural only; visible geometry not independently verified",
            },
        }
        if not manifest.exists():
            manifest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return manifest

    def approve(
        self,
        manifest: Path,
        *,
        master_path: Path,
        reviewer: str,
        rationale: str,
        confirmed_components: set[str],
        reviewed_views: set[CanonicalReferenceView],
        dimensions_status: str,
        inspected_external_3d_view: bool,
    ) -> Path:
        manifest = manifest.resolve(strict=True)
        if not manifest.is_relative_to(self.project):
            raise GeometryAuthorityError("Geometry approval must refer to a managed project model")
        try:
            details = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise GeometryAuthorityError("Geometry manifest cannot be read") from exc
        if details.get("asset_id") != self.asset_id:
            raise GeometryAuthorityError("Asset identity mismatch")
        geometry = (manifest.parent / str(details.get("geometry_path", ""))).resolve(strict=True)
        if not geometry.is_relative_to(manifest.parent):
            raise GeometryAuthorityError("Geometry path escapes its managed location")
        inspection = inspect_self_contained_glb(geometry)
        if inspection.file_sha256 != details.get("geometry_sha256"):
            raise GeometryAuthorityError("Geometry changed since acquisition")
        if not inspected_external_3d_view:
            raise GeometryAuthorityError("Inspect the model in an independent 3D viewer first")
        if confirmed_components != set(WORKSTATION_COMPONENTS):
            raise GeometryAuthorityError("All six canonical components need explicit review")
        if not reviewed_views or not reviewed_views.issubset(CARDINAL_VIEWS):
            raise GeometryAuthorityError("Select at least one independently reviewed cardinal face")
        if dimensions_status not in {"measured", "proposed_unverified"}:
            raise GeometryAuthorityError("Dimensions must be marked measured or unverified")
        if not reviewer.strip() or len(rationale.strip()) < 40:
            raise GeometryAuthorityError("Reviewer and substantive rationale (40+ chars) required")
        master_hash = hashlib.sha256(master_path.read_bytes()).hexdigest()
        approval = manifest.with_suffix(".approval.json")
        if approval.exists():
            raise GeometryAuthorityError(
                "Prior geometry review is immutable; acquire a new revision"
            )
        payload = {
            "schema_version": 1,
            "asset_id": self.asset_id,
            "geometry_sha256": inspection.file_sha256,
            "master_sha256": master_hash,
            "decision": "approved",
            "reviewer": reviewer.strip(),
            "rationale": rationale.strip(),
            "approved_views": sorted(view.value for view in reviewed_views),
            "confirmed_components": sorted(confirmed_components),
            "dimensions_status": dimensions_status,
            "independent_3d_inspection_attested": True,
            "limitations": "Unseen details not established by the MASTER photograph alone",
        }
        with approval.open("x", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2)
        load_verified_geometry(
            manifest,
            asset_id=self.asset_id,
            master_path=master_path,
            view=next(iter(reviewed_views)),
        )
        return approval
