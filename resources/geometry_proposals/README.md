# PROVISIONAL workstation geometry — not Canon

`CAP-PRP-001_workstation_PROVISIONAL_v1.glb` is a deterministic **draft** from
`vscs.application.caps.workstation_provisional_model`. The neighbouring
`.proposal.json` records the SHA-256, proposed measurements and unresolved
geometry. This GLB has **not** been independently reviewed or approved.

It is deliberately outside all managed `Canonical Assets` folders. Import it
through the VSCS C.4 acquisition dialog only after understanding the limits;
do not tick review/approval attestations until the actual model has been
inspected in Blender or equivalent independent 3D viewer.

To regenerate from source after editing dimensions, run from repo root:

```powershell
python -m vscs.application.caps.workstation_provisional_model --output resources/geometry_proposals/CAP-PRP-001_workstation_PROVISIONAL_v1.glb
```

The GLB's +Y-up coordinate convention is converted to Blender/VSCS +Z-up on
import. A local Blender 4.3.2 import check reported bounds of approximately
0.80 m X, 0.55 m Y, 0.947 m Z (including the rear lip above the proposed
0.90 m work surface). These are **modelled**, not measured, dimensions.
