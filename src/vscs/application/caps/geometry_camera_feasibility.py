"""Fail-closed, offline feasibility assessment for geometry-controlled CAP views.

An image-edit angle prompt is not a camera transform. A mesh supplied by an
operator is evidence to review, not authorization to generate production views.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GeometryCameraFeasibility:
    """Machine-readable feasibility result; never confers production approval."""

    classification: str
    geometry_evidence_present: bool
    geometry_integrity_verified: bool
    independent_geometry_approval: bool
    renderer_verified: bool
    deterministic_camera_available: bool
    reasons: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "classification": self.classification,
            "geometry_evidence_present": self.geometry_evidence_present,
            "geometry_integrity_verified": self.geometry_integrity_verified,
            "independent_geometry_approval": self.independent_geometry_approval,
            "renderer_verified": self.renderer_verified,
            "deterministic_camera_available": self.deterministic_camera_available,
            "reasons": list(self.reasons),
        }

    def display_report(self) -> str:
        lines = [
            "W2.5.3.7B — Geometry-Controlled Reference Feasibility",
            f"Classification: {self.classification}",
            f"Geometry evidence supplied: {'Yes' if self.geometry_evidence_present else 'No'}",
            f"Geometry file integrity: {'Verified' if self.geometry_integrity_verified else 'Unverified'}",
            "Independent geometry approval: "
            + ("Yes" if self.independent_geometry_approval else "Not established"),
            f"Verified geometric renderer: {'Yes' if self.renderer_verified else 'No'}",
            "Deterministic camera generation available: "
            + ("Yes" if self.deterministic_camera_available else "No"),
            "",
            "Findings",
            *(f"• {reason}" for reason in self.reasons),
            "",
            "No generation, GPU submission, MASTER change, or approval was performed.",
        ]
        return "\n".join(lines)


def assess_geometry_camera_feasibility(
    *,
    asset_id: str,
    evidence_manifest: Path | None = None,
) -> GeometryCameraFeasibility:
    """Inspect optional local geometry evidence without executing any provider.

    Expected manifest (v1) has asset_id, geometry_path (relative OBJ/GLB),
    geometry_sha256 and provenance. Even matching hashes cannot establish that
    geometry is canonical or that a camera renderer exists.
    """
    reasons = [
        "Current Qwen CameraAngle/LoRA route is prompt-guided image editing, not a 3D transform.",
        "The opt-in Blender orthographic adapter requires independently reviewed GLB geometry "
        "and a matching MASTER-bound geometry approval before any render.",
    ]
    if evidence_manifest is None:
        reasons.append(
            "No independently reviewed 3D geometry was supplied; a single MASTER image "
            "cannot establish unseen faces or exact depth."
        )
        return GeometryCameraFeasibility(
            "not_feasible", False, False, False, False, False, tuple(reasons)
        )

    integrity = False
    try:
        manifest_path = evidence_manifest.resolve(strict=True)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("Manifest must be a JSON object")
        if manifest.get("schema_version") != 1 or manifest.get("asset_id") != asset_id:
            raise ValueError("Schema version or asset identity does not match")
        relative = manifest.get("geometry_path")
        digest = manifest.get("geometry_sha256")
        if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
            raise ValueError("Geometry path must be relative to the manifest")
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise ValueError("Invalid lowercase SHA-256 geometry digest")
        target = (manifest_path.parent / relative).resolve(strict=True)
        if not target.is_relative_to(manifest_path.parent) or target.suffix.lower() not in {
            ".obj",
            ".glb",
        }:
            raise ValueError("Geometry must be a contained OBJ or GLB file")
        if not target.is_file():
            raise ValueError("Geometry target is not a file")
        hasher = hashlib.sha256()
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(chunk)
        if hasher.hexdigest() != digest:
            raise ValueError("Geometry content SHA-256 does not match")
        integrity = True
        reasons.append("Local geometry bytes match the supplied manifest SHA-256.")
        reasons.append(
            "Manifest provenance alone is not independent approval of inferred/unseen geometry."
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
        reasons.append(f"Geometry evidence could not be validated: {exc}")

    return GeometryCameraFeasibility(
        classification="evidence_requires_review" if integrity else "not_feasible",
        geometry_evidence_present=True,
        geometry_integrity_verified=integrity,
        independent_geometry_approval=False,
        renderer_verified=False,
        deterministic_camera_available=False,
        reasons=tuple(reasons),
    )
