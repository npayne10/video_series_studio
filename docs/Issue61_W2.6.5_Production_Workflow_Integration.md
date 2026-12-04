# W2.6.5 — Production workflow integration

Open a current Ready Shot in the governed Shot Planner, then Asset Resolver,
then Production Preparation. The dialog assesses the entire owning Episode,
not only the selected Shot. The worklist is advisory and does not replace
existing Asset/CAP/Canon or production execution readiness.

Assess/Refresh invokes deterministic classification, reference demand,
cinematic suitability and priority engines. Unresolved current bindings may
receive explicit reviewed classification. Enter reviewer name. Import the
W2.6.2 review file if already approved; confirm replacing current planning
reviews. Optional semantic proposals use an explicit model ID. Read cached
proposals costs nothing. Request semantic proposals requires explicit consent
for at most one paid request on a cache miss; no images are submitted.
Review each proposal individually; it cannot approve a binding.

Review viewpoint attributes actual shot text to the selected asset, or
explicitly records that no dedicated viewpoint is required. Inspect/review
image decodes the verified approved reference, displays it with full-size
toggle and runs existing offline CIEE technical diagnostics on identical
bytes. Record actual criterion observations, not synthetic passes; unknown
remains unresolved. A minor observation requires explicit lack of shot,
continuity and requirement impact. Existing observations are prefilled for
the same reference; actual inspection confirmation is required on save.
Use CAP preparation for P0/P1 work; existing CAP Manager retains authority.
No automatic repair, generation or execution.

Reviewed inputs live under .vscs/production_preparation, keyed by exact
snapshot or reference-report fingerprint. Old revisions remain; current
evidence is recomputed before saves and on refresh. A changed shot invalidates
the episode planning revision; changed coverage invalidates visual reviews.
This deliberately conservative whole-report invalidation is not incremental
per-asset refresh. Multiple simultaneous editors are not supported.
No semantic vision automation or automatic correction history/cost lookup;
manual reviewed image observations are the authority, with local technical
diagnostics as evidence. Existing quality evaluation is not itself an approval.

Qualification: open the disposable project, select the governed Ready shot,
open Production Preparation, import existing W262_Approved_Classification.json.
Expect seven requirements, P0=1/P2=4/P4=2 before visual review. Reopen and
verify persistence. Inspect the actual workstation and console references;
record only genuine observations. Confirm P3/P4 reuse only when warranted,
P0/P1 only for material findings, no GPU/API request without opt-in.
Review the inspection-bay viewpoint applicability. Verify refresh and
stale-evidence handling in disposable data, not production Canon.
