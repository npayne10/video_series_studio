# W2.6.2 — Shot-driven reference requirements

This is an advisory planning increment, not an alternative Canon readiness gate.
Use the exact current criticality snapshot and evidence-bound operator decisions.
Assess each shot/asset pair independently. A/B/C use an approved MASTER first;
D reuses existing material and does not commission a dedicated reference unless
explicitly justified; E requests no visual preparation for that shot. Unknown
or missing evidence stays in review. No category-wide view expansion.

Read the reference-library overlay from the closed source project and the
structured records from the isolated database copy. Count only current approved
image records with locked MASTER, matching CAP identity, current parent/version,
and a readable project-local file. Record file digests and recapture coverage.
This is metadata/file verification, not new pixel-level geometry validation.
Candidate and cinematic-only references do not satisfy canonical coverage.

Shot-wide viewpoint wording is a review hint for A/B assets, not a proof of
asset-relative camera orientation. The optional view_requests array in the
existing review file attributes a view to an asset using a verbatim shot field
excerpt and reviewer rationale. Generic three-quarter images cannot prove an
explicit front-left or front-right orientation, which remains review-required.
No generation, provider calls, persistence, approval or UI changes occur.

Qualification: report_production_criticality.py PROJECT STORY EPISODE
--review-file REVIEW.json --reference-requirements. The review file contains
snapshot_fingerprint, decisions, and optional view_requests (asset_id, shot_id,
view, field, excerpt, reviewer, reason, orientation). No semantic model is needed.
Episode scope completeness remains false. Later production integration must
not treat this report as authority to skip existing readiness gates.
