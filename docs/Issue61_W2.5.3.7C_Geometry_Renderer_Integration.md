# Issue #61 — W2.5.3.7C Verified Geometry & Deterministic Camera Rendering

## Architecture

An opt-in **Blender — Reviewed Geometry Orthographic v1** provider uses a real
3D mesh and orthographic camera transforms. Front = camera along world -Y;
Rear = +Y; Left = -X; Right = +X; +Z is up. Blender's projected bounds determine
the orthographic framing. The camera pose, bounds, hashes and reviewer are
recorded in the generated Candidate's provenance. No Qwen prompt/LoRA attempts
to create the missing surfaces. The original locked MASTER stays unchanged.

## Explicit human geometry review

Before any render, prepare a project-local geometry manifest and a **separate**
human decision file. These are distinct from CAP MASTER approval. An approved
MASTER image cannot establish unobserved geometry. Geometry should be obtained
from original CAD, measured modelling or independently reviewed reconstructed
geometry. Use the project-local `Canonical Assets/<ASSET>/Geometry/` directory.

`workstation.json`:

```json
{
  "schema_version": 1,
  "asset_id": "CAP-PRP-001",
  "geometry_path": "workstation.glb",
  "geometry_sha256": "<sha256-of-workstation.glb>"
}
```

`workstation.approval.json` (written only following independent human review):

```json
{
  "schema_version": 1,
  "asset_id": "CAP-PRP-001",
  "geometry_sha256": "<sha256-of-workstation.glb>",
  "master_sha256": "<sha256-of-current-locked-MASTER-image>",
  "decision": "approved",
  "reviewer": "<human reviewer>",
  "rationale": "<at least 40 characters explaining independently reviewed surfaces and limitations>",
  "approved_views": ["front", "rear", "left", "right"]
}
```

`approved_views` must list only views whose geometry was actually reviewed.
These are local operator attestations, **not** cryptographically authenticated
signatures. They never grant production-reference approval. Changes to either
MASTER or mesh invalidate this review automatically by SHA-256 mismatch.

## Operator configuration

1. Install Blender with the built-in glTF importer; verify the executable. The
   renderer requires self-contained binary GLB geometry to avoid untracked OBJ
   material/texture dependencies.
2. Store mesh, manifest and human geometry review inside the open VSCS project.
3. In Windows PowerShell *before launching VSCS*, set:

   ```powershell
   $env:VSCS_VERIFIED_GEOMETRY_MANIFEST = "D:\VSCS\C4B2B_DISPOSABLE_GPU_01\Canonical Assets\CAP-PRP-001\Geometry\workstation.json"
   $env:VSCS_BLENDER_EXECUTABLE = "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
   ```

4. Open Generate Production References, choose the Blender orthographic provider,
   select one missing cardinal view and generate. A missing/unapproved geometry
   source fails without creating a Candidate.
5. Review the resulting **Candidate** with CIEE, SIEE and independent human
   viewpoint verification. Use existing approval lifecycle. An active Front
   Candidate still needs rejection/archival before another Front can be created.

## Constraints and test safety

- The render is a **real Blender render** and can use local compute resources;
  VSCS runs it only on an operator-initiated Generate action. No background or
  automatic qualification trial is performed.
- The workflow does not create a 3D model from a single photo; the operator
  must supply independently reviewed geometry. Physical dimensions/materials
  depend entirely on the mesh, not inferred image semantics.
- Original 7A prompt-guided Qwen route remains available and is still clearly
  labelled as non-geometric.
- A file with `decision: approved` is a manually authored review attestation;
  a future hardened approval UI/signature store can strengthen provenance.
- All generated assets enter the CAP as **Candidates** with hashes and camera
  evidence. Viewpoint SIEE and human approval gates remain in force.
