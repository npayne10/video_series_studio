"""Opt-in Blender adapter for independently human-reviewed CAP geometry."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from vscs.application.caps.derived_reference_generation import (
    DerivedReferenceRequest,
    GeneratedDerivedReference,
)
from vscs.application.caps.verified_geometry_contract import (
    GeometryAuthorityError,
    load_verified_geometry,
)


class VerifiedGeometryCameraProvider:
    """Render explicit orthographic poses; all output stays in Candidate review."""

    name = "Blender — Reviewed Geometry Orthographic v1"
    production_capable = True

    def __init__(self, *, manifest_path: Path | None = None, blender_path: Path | None = None):
        self.manifest_path = manifest_path
        self.blender_path = blender_path

    def generate(self, request: DerivedReferenceRequest) -> GeneratedDerivedReference:
        if request.project_directory is None:
            raise GeometryAuthorityError("Project directory required for reviewed geometry")
        manifest = self.manifest_path or Path(os.environ.get("VSCS_VERIFIED_GEOMETRY_MANIFEST", ""))
        if not str(manifest) or str(manifest) == ".":
            raise GeometryAuthorityError(
                "Set VSCS_VERIFIED_GEOMETRY_MANIFEST to the reviewed JSON geometry manifest"
            )
        project = request.project_directory.resolve(strict=True)
        manifest = manifest.resolve(strict=True)
        if not manifest.is_relative_to(project):
            raise GeometryAuthorityError("Geometry manifest must reside inside the open project")
        geometry = load_verified_geometry(
            manifest,
            asset_id=request.asset_id,
            master_path=request.master_path,
            view=request.view,
        )
        blender = self.blender_path or Path(
            os.environ.get("VSCS_BLENDER_EXECUTABLE", shutil.which("blender") or "")
        )
        if not str(blender) or str(blender) == "." or not blender.is_file():
            raise GeometryAuthorityError("Blender executable is not configured or installed")
        script = (
            Path(__file__).resolve().parents[4]
            / "resources"
            / "workflows"
            / "geometry_cardinal_blender.py"
        )
        if not script.is_file():
            raise GeometryAuthorityError("Reviewed Blender cardinal renderer script is unavailable")
        with tempfile.TemporaryDirectory(prefix="vscs-geometry-camera-") as scratch:
            scratch_path = Path(scratch)
            output = scratch_path / "render.png"
            pose = scratch_path / "pose.json"
            config = scratch_path / "request.json"
            config.write_text(
                json.dumps(
                    {
                        "geometry_path": str(geometry.path),
                        "view": request.view.value,
                        "width": request.width,
                        "height": request.height,
                        "output_path": str(output),
                        "pose_path": str(pose),
                    }
                ),
                encoding="utf-8",
            )
            if request.progress_callback is not None:
                request.progress_callback(
                    f"Rendering verified {request.view.value} orthographic camera"
                )
            try:
                process = subprocess.run(
                    [
                        str(blender),
                        "--background",
                        "--factory-startup",
                        "--python",
                        str(script),
                        "--",
                        str(config),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise RuntimeError("Verified geometry renderer failed or timed out") from exc
            if process.returncode != 0 or not output.is_file() or not pose.is_file():
                raise RuntimeError(
                    f"Verified geometry renderer failed (exit {process.returncode}): "
                    f"{process.stderr[-1000:]}"
                )
            image = output.read_bytes()
            if not image.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError("Renderer did not produce a PNG image")
            camera_pose = json.loads(pose.read_text(encoding="utf-8"))
        return GeneratedDerivedReference(
            filename=f"{request.asset_id}_{request.view.value}_orthographic.png",
            content=image,
            media_type="image/png",
            provider_name=self.name,
            model="Blender orthographic geometry renderer v1",
            provenance={
                "geometry_sha256": geometry.geometry_sha256,
                "master_sha256": geometry.master_sha256,
                "image_sha256": sha256(image).hexdigest(),
                "geometry_approval_sha256": sha256(geometry.approval_path.read_bytes()).hexdigest(),
                "geometry_reviewer": geometry.reviewer,
                "camera_pose": camera_pose,
                "geometry_source": str(geometry.path.relative_to(project)),
                "authority": "operator-attested geometry; derived Candidate only",
            },
        )
