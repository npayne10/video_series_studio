"""Governance tests for genuine, explicit Blender camera transforms."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from vscs.application.caps.derived_reference_generation import DerivedReferenceRequest
from vscs.application.caps.verified_geometry_contract import (
    GeometryAuthorityError,
    load_verified_geometry,
)
from vscs.domain.caps import CanonicalReferenceView
from vscs.infrastructure.ai.verified_geometry_camera_provider import (
    VerifiedGeometryCameraProvider,
)


def _fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    master = tmp_path / "master.png"
    master.write_bytes(b"locked-master")
    mesh = tmp_path / "geometry.glb"
    mesh.write_text("o workbench\nv 0 0 0\nv 1 1 1\n", encoding="utf-8")
    manifest = tmp_path / "geometry.json"
    mesh_hash = hashlib.sha256(mesh.read_bytes()).hexdigest()
    manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "asset_id": "CAP-PRP-001",
                "geometry_path": "geometry.glb",
                "geometry_sha256": mesh_hash,
            }
        ),
        encoding="utf-8",
    )
    approval = manifest.with_suffix(".approval.json")
    approval.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "asset_id": "CAP-PRP-001",
                "geometry_sha256": mesh_hash,
                "master_sha256": hashlib.sha256(master.read_bytes()).hexdigest(),
                "decision": "approved",
                "reviewer": "Neill Payne",
                "rationale": "I have independently reviewed all four surfaces and accepted the 3D geometry.",
                "approved_views": ["front", "rear", "left", "right"],
            }
        ),
        encoding="utf-8",
    )
    return master, manifest, approval


def test_approved_geometry_binds_separate_human_review_to_master(tmp_path: Path) -> None:
    master, manifest, _approval = _fixture(tmp_path)
    result = load_verified_geometry(
        manifest,
        asset_id="CAP-PRP-001",
        master_path=master,
        view=CanonicalReferenceView.FRONT,
    )
    assert result.reviewer == "Neill Payne"
    assert result.master_sha256 == hashlib.sha256(master.read_bytes()).hexdigest()


def test_missing_review_never_enables_renderer(tmp_path: Path) -> None:
    master, manifest, approval = _fixture(tmp_path)
    approval.unlink()
    with pytest.raises(GeometryAuthorityError, match="Cannot read"):
        load_verified_geometry(
            manifest,
            asset_id="CAP-PRP-001",
            master_path=master,
            view=CanonicalReferenceView.FRONT,
        )


@pytest.mark.parametrize("alter", ["master", "mesh", "view", "review"])
def test_stale_or_wrong_authority_fails_closed(tmp_path: Path, alter: str) -> None:
    master, manifest, approval = _fixture(tmp_path)
    view = CanonicalReferenceView.FRONT
    if alter == "master":
        master.write_bytes(b"revised-master")
    elif alter == "mesh":
        (tmp_path / "geometry.glb").write_bytes(b"altered")
    elif alter == "view":
        view = CanonicalReferenceView.TOP
    else:
        data = json.loads(approval.read_text(encoding="utf-8"))
        data["decision"] = "pending"
        approval.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(GeometryAuthorityError):
        load_verified_geometry(manifest, asset_id="CAP-PRP-001", master_path=master, view=view)


def test_renderer_retains_pose_hashes_and_candidate_only_provenance(tmp_path: Path) -> None:
    master, manifest, _approval = _fixture(tmp_path)
    executable = tmp_path / "blender"
    executable.write_bytes(b"binary")
    provider = VerifiedGeometryCameraProvider(manifest_path=manifest, blender_path=executable)
    request = DerivedReferenceRequest(
        asset_id="CAP-PRP-001",
        title="Workstation",
        view=CanonicalReferenceView.FRONT,
        master_path=master,
        prompt="Front",
        negative_prompt="",
        project_directory=tmp_path,
    )

    def pretend_render(args, **_kwargs):
        config = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
        Path(config["output_path"]).write_bytes(b"\x89PNG\r\n\x1a\nrendered")
        Path(config["pose_path"]).write_text(json.dumps({"projection": "ORTHO"}), encoding="utf-8")
        return type("Process", (), {"returncode": 0, "stderr": ""})()

    with patch("subprocess.run", side_effect=pretend_render) as runner:
        generated = provider.generate(request)
    assert runner.call_args.args[0][1:4] == ["--background", "--factory-startup", "--python"]
    assert generated.provenance["camera_pose"] == {"projection": "ORTHO"}
    assert generated.provenance["authority"].endswith("Candidate only")
    assert generated.provenance["master_sha256"] == hashlib.sha256(master.read_bytes()).hexdigest()
    assert generated.content.startswith(b"\x89PNG")
