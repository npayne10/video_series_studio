"""Human-reviewed geometry binding for deterministic CAP camera renders.

The approval document records operator attestation, not a cryptographic signature.
It must remain a separate, reviewable authority from the geometry manifest.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from vscs.domain.caps import CanonicalReferenceView


class GeometryAuthorityError(ValueError):
    """Geometry cannot be used as an approved renderer input."""


CARDINAL_VIEWS = frozenset(
    {
        CanonicalReferenceView.FRONT,
        CanonicalReferenceView.REAR,
        CanonicalReferenceView.LEFT,
        CanonicalReferenceView.RIGHT,
    }
)


@dataclass(frozen=True)
class VerifiedGeometry:
    path: Path
    geometry_sha256: str
    master_sha256: str
    reviewer: str
    rationale: str
    approved_views: frozenset[CanonicalReferenceView]
    approval_path: Path


def _json_object(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise GeometryAuthorityError(f"Cannot read geometry authority document: {path}") from exc
    if not isinstance(value, dict):
        raise GeometryAuthorityError("Geometry authority document must be a JSON object")
    return value


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_verified_geometry(
    manifest_path: Path, *, asset_id: str, master_path: Path, view: CanonicalReferenceView
) -> VerifiedGeometry:
    """Revalidate all file bindings immediately before invoking the renderer."""
    if view not in CARDINAL_VIEWS:
        raise GeometryAuthorityError("Geometry camera renderer supports cardinal views only")
    manifest = _json_object(manifest_path)
    if manifest.get("schema_version") != 1 or manifest.get("asset_id") != asset_id.upper():
        raise GeometryAuthorityError("Geometry manifest schema or asset identity mismatch")
    relative = manifest.get("geometry_path")
    geometry_hash = manifest.get("geometry_sha256")
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise GeometryAuthorityError("Geometry file path must be relative")
    if not isinstance(geometry_hash, str) or len(geometry_hash) != 64:
        raise GeometryAuthorityError("Geometry SHA-256 is invalid")
    try:
        root = manifest_path.parent.resolve(strict=True)
        geometry = (root / relative).resolve(strict=True)
        if (
            not geometry.is_relative_to(root)
            or not geometry.is_file()
            or geometry.suffix.lower() != ".glb"
        ):
            raise GeometryAuthorityError("Renderer geometry must be a self-contained GLB file")
        if _digest_file(geometry) != geometry_hash:
            raise GeometryAuthorityError("Geometry SHA-256 does not match bytes")
        master_hash = _digest_file(master_path)
    except OSError as exc:
        raise GeometryAuthorityError("Geometry or MASTER is missing or unreadable") from exc

    # Separate explicit human review; a self-declared manifest is insufficient.
    approval_path = manifest_path.with_suffix(".approval.json")
    if not approval_path.resolve(strict=False).is_relative_to(manifest_path.parent.resolve()):
        raise GeometryAuthorityError("Approval must remain alongside its geometry manifest")
    approval = _json_object(approval_path)
    if (
        approval.get("schema_version") != 1
        or approval.get("asset_id") != asset_id.upper()
        or approval.get("geometry_sha256") != geometry_hash
        or approval.get("master_sha256") != master_hash
        or approval.get("decision") != "approved"
    ):
        raise GeometryAuthorityError("Independent geometry review is absent or stale")
    reviewer = approval.get("reviewer")
    rationale = approval.get("rationale")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise GeometryAuthorityError("Human geometry reviewer is required")
    if not isinstance(rationale, str) or len(rationale.strip()) < 40:
        raise GeometryAuthorityError("Substantive human geometry rationale is required")
    view_names = approval.get("approved_views")
    if not isinstance(view_names, list) or not all(isinstance(x, str) for x in view_names):
        raise GeometryAuthorityError("Approved geometry views are required")
    try:
        approved_views = frozenset(CanonicalReferenceView(x) for x in view_names)
    except ValueError as exc:
        raise GeometryAuthorityError("Unknown approved geometry view") from exc
    if view not in approved_views or not approved_views.issubset(CARDINAL_VIEWS):
        raise GeometryAuthorityError("Requested viewpoint has no geometry-review approval")
    return VerifiedGeometry(
        geometry,
        geometry_hash,
        master_hash,
        reviewer.strip(),
        rationale.strip(),
        approved_views,
        approval_path.resolve(strict=True),
    )
