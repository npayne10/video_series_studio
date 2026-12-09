# W2.6.3 — Proportional cinematic acceptance

Advisory only. Recompute W2.6.2 reference requirements on the closed project
with the existing classification review. Add --cinematic-acceptance to the
report command. Without visual observations, approved coverage is REVIEW,
missing required coverage is PREPARATION, contextual is NONE, and optional
background preparation remains OPTIONAL. No pixel-level pass is inferred.

Optional --cinematic-review-file accepts JSON with reference_report_fingerprint
and reviews: each asset_id, shot_id, view, orientation, reference_id,
image_sha256, reference_version, reviewer and observations. Each observation
has criterion (identity, geometry, viewpoint, detail, continuity, technical),
finding (pass, minor, material, unknown, not_applicable), explanation,
optional shot_requirement, and explicit affects_shot, affects_continuity,
violates_explicit_requirement booleans. Missing or unknown observations
remain REVIEW. Any material impact or explicit requirement violation
recommends correction, regardless of classification. Minor geometry/detail
deficiencies for B/C/D may be deferred only with explicit negative impact
findings. A requires stricter review. Identity, technical usability and
required viewpoint cannot be waived by a minor finding. Continuity must be
assessed. No numerical quality score substitutes for these observations.

The same approved MASTER may be evaluated for the requested front-left
orientation without producing a dedicated derived view. The reviewer must
actually inspect the image; no orientation is inferred from metadata.
Missing approved MASTER coverage, unknown classification and unattributed
viewpoints cannot be resolved by a cinematic review. Stale report/image
fingerprints, unrelated references and duplicate reviews fail closed.
No generation, approval, readiness override, paid API or UI changes.
W2.6.4 will prioritize confirmed material corrections. W2.6.5 will integrate
the advisory policy into governed production workflows.
