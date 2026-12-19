"""Deterministic, PROVISIONAL CAP-PRP-001 GLB proposal; never Canon authority.

The dimensions and unseen surfaces below are modelling hypotheses for human
review, not measured geometry or an approved MASTER replacement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkstationDraftDimensions:
    width_m: float = 0.80
    depth_m: float = 0.55
    worktop_height_m: float = 0.90
    worktop_thickness_m: float = 0.025
    leg_section_m: float = 0.028
    lower_shelf_height_m: float = 0.24
    lower_shelf_thickness_m: float = 0.025
    rear_lip_height_m: float = 0.055
    side_return_front_height_m: float = 0.02
    foot_radius_m: float = 0.027


class _MeshParts:
    def __init__(self) -> None:
        self.vertices: list[list[tuple[float, float, float]]] = [[], [], []]
        self.triangles: list[list[int]] = [[], [], []]

    def face(self, material: int, corners: list[tuple[float, float, float]]) -> None:
        vertices = self.vertices[material]
        indices = self.triangles[material]
        base = len(vertices)
        vertices.extend(corners)
        indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))

    def box(
        self, material: int, x: float, y: float, z: float, w: float, d: float, h: float
    ) -> None:
        x0, x1 = x - w / 2, x + w / 2
        y0, y1 = y - d / 2, y + d / 2
        z0, z1 = z - h / 2, z + h / 2
        self.face(material, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])
        self.face(material, [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)])
        self.face(material, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)])
        self.face(material, [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)])
        self.face(material, [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)])
        self.face(material, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)])

    def side_return(
        self,
        *,
        x: float,
        width: float,
        y_front: float,
        y_rear: float,
        base_z: float,
        front_height: float,
        rear_height: float,
    ) -> None:
        """A short wedge; sloped rise is PROPOSED, not measured."""
        a, b = x - width / 2, x + width / 2
        zf, zr = base_z + front_height, base_z + rear_height
        self.face(0, [(a, y_front, zf), (b, y_front, zf), (b, y_rear, zr), (a, y_rear, zr)])
        self.face(
            0,
            [(a, y_rear, base_z), (b, y_rear, base_z), (b, y_front, base_z), (a, y_front, base_z)],
        )
        self.face(
            0, [(a, y_front, base_z), (b, y_front, base_z), (b, y_front, zf), (a, y_front, zf)]
        )
        self.face(0, [(b, y_rear, base_z), (a, y_rear, base_z), (a, y_rear, zr), (b, y_rear, zr)])
        self.face(0, [(a, y_rear, base_z), (a, y_front, base_z), (a, y_front, zf), (a, y_rear, zr)])
        self.face(0, [(b, y_front, base_z), (b, y_rear, base_z), (b, y_rear, zr), (b, y_front, zf)])

    def foot(self, x: float, y: float, radius: float) -> None:
        segment_count = 20

        def p(angle: float, z: float) -> tuple[float, float, float]:
            return (x + radius * math.cos(angle), y + radius * math.sin(angle), z)

        for step in range(segment_count):
            a = 2 * math.pi * step / segment_count
            b = 2 * math.pi * (step + 1) / segment_count
            self.face(2, [p(a, 0.008), p(b, 0.008), p(b, 0.027), p(a, 0.027)])
            # Disc sectors as degenerate quads are valid triangles, with dark flat caps.
            self.face(2, [(x, y, 0.027), p(a, 0.027), p(b, 0.027), (x, y, 0.027)])
            self.face(2, [(x, y, 0.008), p(b, 0.008), p(a, 0.008), (x, y, 0.008)])


def build_provisional_workstation_glb(
    dimensions: WorkstationDraftDimensions | None = None,
) -> bytes:
    """Build a standalone glTF 2.0 GLB with model-space metres and no external deps."""
    s = dimensions if dimensions is not None else WorkstationDraftDimensions()
    if not (0.5 <= s.width_m <= 2 and 0.3 <= s.depth_m <= 1.5 and 0.5 <= s.worktop_height_m <= 1.5):
        raise ValueError("Proposed workstation dimensions are outside the draft modelling range")
    parts = _MeshParts()
    top_z = s.worktop_height_m
    parts.box(
        1, 0, 0, top_z - s.worktop_thickness_m / 2, s.width_m, s.depth_m, s.worktop_thickness_m
    )
    leg_x = s.width_m / 2 - s.leg_section_m / 2 - 0.015
    leg_y = s.depth_m / 2 - s.leg_section_m / 2 - 0.015
    for x in (-leg_x, leg_x):
        for y in (-leg_y, leg_y):
            height = top_z - s.worktop_thickness_m - 0.04
            parts.box(0, x, y, 0.04 + height / 2, s.leg_section_m, s.leg_section_m, height)
            parts.foot(x, y, s.foot_radius_m)
    shelf_z = s.lower_shelf_height_m
    parts.box(
        1,
        0,
        0,
        shelf_z - s.lower_shelf_thickness_m / 2,
        2 * leg_x + s.leg_section_m,
        2 * leg_y + s.leg_section_m,
        s.lower_shelf_thickness_m,
    )
    for y in (-leg_y, leg_y):
        parts.box(0, 0, y, shelf_z - 0.025, 2 * leg_x + s.leg_section_m, 0.025, 0.03)
    for x in (-leg_x, leg_x):
        parts.box(0, x, 0, shelf_z - 0.025, 0.025, 2 * leg_y + s.leg_section_m, 0.03)
    rear_y = s.depth_m / 2 - 0.012
    parts.box(
        1, 0, rear_y, top_z + s.rear_lip_height_m / 2, s.width_m - 0.03, 0.024, s.rear_lip_height_m
    )
    for x in (-s.width_m / 2 + 0.014, s.width_m / 2 - 0.014):
        parts.side_return(
            x=x,
            width=0.022,
            y_front=rear_y - 0.145,
            y_rear=rear_y,
            base_z=top_z,
            front_height=s.side_return_front_height_m,
            rear_height=s.rear_lip_height_m,
        )

    binary = bytearray()
    views: list[dict[str, object]] = []
    accessors: list[dict[str, object]] = []
    primitives: list[dict[str, object]] = []
    for material, (vertices, indices) in enumerate(
        zip(parts.vertices, parts.triangles, strict=True)
    ):
        while len(binary) % 4:
            binary.append(0)
        position_offset = len(binary)
        # glTF uses +Y up; VSCS and Blender cameras use +Z up.
        # Export (x, z, -y) so Blender imports the intended (x, y, z).
        gltf_vertices = [(x, z, -y) for x, y, z in vertices]
        for point in gltf_vertices:
            binary.extend(struct.pack("<3f", *point))
        views.append(
            {
                "buffer": 0,
                "byteOffset": position_offset,
                "byteLength": len(vertices) * 12,
                "target": 34962,
            }
        )
        positions = list(zip(*gltf_vertices, strict=True))
        accessors.append(
            {
                "bufferView": len(views) - 1,
                "componentType": 5126,
                "count": len(vertices),
                "type": "VEC3",
                "min": [min(axis) for axis in positions],
                "max": [max(axis) for axis in positions],
            }
        )
        while len(binary) % 4:
            binary.append(0)
        index_offset = len(binary)
        for index in indices:
            binary.extend(struct.pack("<I", index))
        views.append(
            {
                "buffer": 0,
                "byteOffset": index_offset,
                "byteLength": len(indices) * 4,
                "target": 34963,
            }
        )
        accessors.append(
            {
                "bufferView": len(views) - 1,
                "componentType": 5125,
                "count": len(indices),
                "type": "SCALAR",
                "min": [min(indices)],
                "max": [max(indices)],
            }
        )
        primitives.append(
            {
                "attributes": {"POSITION": len(accessors) - 2},
                "indices": len(accessors) - 1,
                "material": material,
            }
        )
    materials = [
        ("Proposed satin grey powder-coated steel", [0.42, 0.44, 0.45, 1], 0.65),
        ("Proposed dark composite worktop and shelf", [0.15, 0.16, 0.16, 1], 0.1),
        ("Proposed black elastomer floor pads", [0.035, 0.035, 0.035, 1], 0.0),
    ]
    gltf = {
        "asset": {"version": "2.0", "generator": "VSCS provisional workstation v1 — NOT CANON"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "PROVISIONAL CAP-PRP-001", "mesh": 0}],
        "meshes": [{"name": "Proposed workstation geometry", "primitives": primitives}],
        "materials": [
            {
                "name": name,
                "pbrMetallicRoughness": {
                    "baseColorFactor": color,
                    "metallicFactor": metallic,
                    "roughnessFactor": 0.65,
                },
                "doubleSided": True,
            }
            for name, color, metallic in materials
        ],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": views,
        "accessors": accessors,
    }
    json_chunk = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_chunk += b" " * ((-len(json_chunk)) % 4)
    while len(binary) % 4:
        binary.append(0)
    total = 12 + 8 + len(json_chunk) + 8 + len(binary)
    return (
        struct.pack("<4sII", b"glTF", 2, total)
        + struct.pack("<I4s", len(json_chunk), b"JSON")
        + json_chunk
        + struct.pack("<I4s", len(binary), b"BIN\x00")
        + binary
    )


def proposed_model_evidence(
    content: bytes, dimensions: WorkstationDraftDimensions
) -> dict[str, object]:
    return {
        "asset_id": "CAP-PRP-001",
        "status": "PROVISIONAL — NOT APPROVED",
        "geometry_sha256": hashlib.sha256(content).hexdigest(),
        "dimension_units": "metres; proposed, not measured",
        "proposed_dimensions": asdict(dimensions),
        "visible_design_intent": [
            "Square-cornered dark rectangular worktop",
            "Four steel-frame legs",
            "Raised rear lip and sloped short side returns",
            "Open lower shelf",
            "Circular black floor-contact pads",
            "No physical connection to diagnostic console",
        ],
        "unverified_geometry": [
            "Exact unseen rear and side construction",
            "Section sizes and fastening/joint details",
            "Precise elevation of lower shelf",
            "Physical worktop thickness and material finish",
            "Foot pad radius and attachment method",
            "Absolute scale and all proposed measurements",
        ],
        "approval": "None. Inspect this model independently in Blender and review every component and face.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="PROVISIONAL GLB destination")
    args = parser.parse_args()
    dimensions = WorkstationDraftDimensions()
    content = build_provisional_workstation_glb(dimensions)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(content)
    evidence = proposed_model_evidence(content, dimensions)
    args.output.with_suffix(".proposal.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
