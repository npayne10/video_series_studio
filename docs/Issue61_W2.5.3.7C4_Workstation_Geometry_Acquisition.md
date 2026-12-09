# Issue #61 — W2.5.3.7C.4 Workstation Geometry Acquisition & Validation

## Scope and authority

This workflow **does not** generate a 3D model from a MASTER photograph.
The existing approved `CAP-PRP-001` MASTER remains unchanged. The operator
must obtain a real 3D model from original CAD, measurement or independently
reviewed modelling. Details not visible in the MASTER must be explicitly
reviewed rather than inferred as Canon.

## Operator workflow

1. In VSCS, open `CAP-PRP-001` → **Generate Production References** →
   **Acquire / Review Maintenance Workstation Geometry...**.
2. Browse for a self-contained GLB v2, enter its independent source/provenance
   and click **Acquire GLB (Unapproved)**.
3. VSCS validates structural GLB metadata, its embedded geometry buffer and
   SHA-256, and copies the bytes into managed
   `Canonical Assets/CAP-PRP-001/Geometry/` storage, with a separate manifest.
   This step does **not** approve geometry.
4. Independently inspect the *managed GLB* in Blender or another trustworthy 3D
   viewer. Confirm each of the six canonical components: square-cornered
   worktop, rear lip, short sloped side returns, four rectangular-frame legs,
   open lower shelf, circular floor-contact pads.
5. Review Front/Rear/Left/Right geometry separately. Mark **only** faces whose
   previously unseen geometry is sufficiently supported by independent evidence.
6. Enter reviewer name and substantive acceptance rationale. Mark dimensions
   as **proposed/unverified** unless independently measured. Tick the independent
   3D inspection attestation and record the review.
7. The separate `<manifest>.approval.json` links the human review to the current
   locked MASTER SHA-256 and geometry SHA-256, with component and face decisions.
   VSCS selects the approved manifest for the current session.
8. Configure a Blender executable if required and, only with a reviewed face,
   select **Blender — Reviewed Geometry Orthographic v1** to produce a Candidate.
   Existing CIEE, SIEE and human-reference approval gates remain mandatory.

## Boundaries and follow-up

- Source GLB input is operator-provided. Neither asset dimensions nor hidden
  rear/side geometry is automatically recovered from the MASTER image.
- Import validation checks file structure, embedded buffers and hash; this is
  **not** proof of physical correctness, measured scale or component compliance.
- All six component checks and at least one cardinal-view review are required
  for the *separate human geometry approval* record. All checks start unchecked.
- The local operator attestation is not a cryptographic signature. Further
  hardening would require a signed/append-only approval authority.
- Existing approval files are immutable through this workflow. For a revised
  model, acquire a new GLB with new hash and complete a fresh review.
- No GPU job, geometry modelling or automatic reference approval is triggered
  by importing or reviewing the GLB.

## Suggested validation of the operator workflow

On `CAP-PRP-001` confirm the new button is visible; ensure nonexistent or
invalid GLB import fails; inspect valid GLB with all checkboxes blank; verify
approval cannot be recorded without a reviewer, substantive rationale,
independent viewer attestation and face selections; verify changed MASTER or
GLB bytes invalidate renderer approval. An actual Blender-render smoke test
requires a user-supplied reviewed GLB and local Blender executable.
