# Issue #61 — W2.5.3.7B Geometry-Controlled Reference Feasibility

## Result

**Not production-feasible with the current Qwen single-image workflow.**
`CameraAngle` supplies text conditioning, and its angle parameters do not drive
a renderer's camera matrix. Neither a longer sampling run nor a more emphatic
prompt changes this capability class.

VSCS now offers **Assess Geometry-Controlled Feasibility...** in Generate
Production References. It runs offline and reports the existing constraints.
Optionally, an operator may select a local JSON geometry-evidence manifest; the
assessment validates a contained `.obj` or `.glb` file and its SHA-256 hash.
That yields only `evidence_requires_review`: the integrity of bytes alone does
not verify an asset's surfaces, dimensions, or provenance.

Manifest v1 example (not an authority or an approval record):

```json
{
  "schema_version": 1,
  "asset_id": "CAP-PRP-001",
  "geometry_path": "workstation.glb",
  "geometry_sha256": "<64 lowercase hexadecimal characters>",
  "provenance": "Operator-provided geometry for independent review"
}
```

## Conditions for a future deterministic renderer

1. Introduce an independently reviewed 3D geometry contract with identity,
   real-world scale, face coverage, hash, provenance, reviewer and acceptance
   trail. A MASTER photograph cannot prove hidden rear and side features.
2. Register a reviewed renderer adapter that loads the **same approved** geometry
   and produces measured orthographic camera matrices for Front/Rear/Left/Right,
   including an auditable image-to-pose correspondence.
3. Preserve immutable evidence for geometry, camera matrix, output pixels,
   renderer version/settings and derived-view provenance.
4. Keep all outputs as Candidates requiring semantic assessment and independent
   human acceptance. Do not bypass the existing viewpoint approval gate.

## Explicit boundaries of 7B

- No new model/provider was installed and no GPU or image generation was run.
- A file-hash match is **not** approval of geometry or evidence of a verified
  physical camera transform.
- No existing MASTER, CAP, reference, candidate, or rejection record is changed.
- The existing prompt-guided generation remains available but must not be
  described as a deterministic physical-view pipeline.
