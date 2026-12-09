# Issue #61 — W2.5.3.7C.5 Maintenance Workstation 3D Proposal & Review

## Result and authority

VSCS now carries a reproducible, non-authoritative GLB **proposal**, not a
finished canonical 3D model. The model is deliberately held in
`resources/geometry_proposals/`, outside governed `Canonical Assets`.

The generator reproduces the visible approved workstation features: square
rectangular worktop, grey four-leg frame, open lower shelf, rear raised lip,
short sloped side returns and dark circular floor-contact pads. The diagnostic
console is excluded and remains a separate asset.

## Proposed modelling dimensions (metres)

| Feature | Modelled value | Authority |
| --- | ---: | --- |
| Worktop width | 0.80 | Proposed CAP scale, not measured |
| Worktop depth | 0.55 | Proposed CAP scale, not measured |
| Worktop surface height | 0.90 | Proposed CAP scale, not measured |
| Worktop thickness | 0.025 | Reconstruction hypothesis |
| Steel frame section | 0.028 | Reconstruction hypothesis |
| Lower shelf elevation | 0.24 | Reconstruction hypothesis |
| Rear lip height | 0.055 | Reconstruction hypothesis |
| Side-return front rise | 0.020 | Reconstruction hypothesis |
| Foot-pad radius | 0.027 | Reconstruction hypothesis |

Hidden rear/side construction, precise joints, underside and shelf attachment,
exact steel sections, foot connections, texture and measured proportions
**are not established** by the MASTER image. They must be independently
reviewed or left deferred. The GLB contains no work tools, signage or console.

## Review process

1. Pull this branch. Open
   `resources/geometry_proposals/CAP-PRP-001_workstation_PROVISIONAL_v1.glb`
   directly in Blender. Rotate around it and compare with the approved MASTER.
2. Inspect front, rear, left, right, top and underside. Specifically look for
   unintended geometry, square-corner fidelity, side-return slope, shelf
   arrangement, legs and pad design.
3. Record corrections and distinguish explicitly measured facts from plausible
   modelling choices. Do **not** represent proposed unseen surfaces as Canon.
4. Only if sufficiently reviewed, open VSCS → `CAP-PRP-001` → Generate
   Production References → **Acquire / Review Maintenance Workstation Geometry**.
5. Browse to the draft GLB; provenance should say:
   `VSCS C.5 provisional reconstruction from reviewed MASTER visible features; hidden geometry proposed, not independently measured`.
6. Click **Acquire GLB (Unapproved)**. Verify the managed model path and inspect
   that **managed copy** independently before attesting.
7. Tick only components and faces actually reviewed. The C.4 UI intentionally
   requires all six components confirmed before human geometry approval.
   If any component cannot be verified, **stop** and revise the model; do not
   approve a guess.
8. Leave dimensions set to **Proposed dimensions only — not verified** unless
   independently measured. Do not trigger Blender reference generation until
   human geometry review and the existing CAP gates are satisfied.

## Technical verification

The deterministic generator uses the Python standard library (no GPU or
ComfyUI), exports a self-contained glTF 2.0 GLB with three material groups and
embedded vertex/index buffers. Tests check reproducible bytes, file integrity,
proposed bounds and absence of approval records. The GLB was also imported
successfully into headless Blender 4.3.2 as a mesh with approximate dimensions
`(0.80, 0.55, 0.947)` metres. Import validation is **not visual approval**.
