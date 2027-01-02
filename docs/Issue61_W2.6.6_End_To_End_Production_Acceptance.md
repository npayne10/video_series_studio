# W2.6.6 — End-to-end production acceptance and automation

This increment adds optional AI-assisted visual assessment to the existing
Production Preparation image review. The existing human review, Canon
and production readiness controls are unchanged. It does not authorize
video generation, approval or correction execution.

Select a current reference requirement, enter an approved vision-capable
OpenAI model ID in the preparation window, and inspect the approved image.
Load cached AI assessment is offline. Propose assessment with AI first
checks the exact cache, then asks for explicit consent to transmit the
selected image and current shot context for at most one paid request.
There is no automatic retry. The cache is keyed by image digest, reference
version, shot requirements, technical evidence, model and policy. Invalid
or stale responses are rejected. Proposals are separate from saved
reviews. No API credentials or image bytes are stored in proposal JSON.

The model must provide all six criteria, using unknown for missing evidence.
Exact shot quotations and impact flags are validated, but this cannot prove
semantic truth or cross-shot continuity. AI fills only unknown criteria;
the operator inspects the actual image, checks/edits the proposed findings,
and confirms once to save the whole reference assessment. Existing reviewed
findings remain intact. The optional proposal provenance is retained in
saved reviews. Partial reviews remain P2; confirmed material findings route
to P0/P1; minor nonmaterial deficiencies can route to P3; sufficient
observations route to P4. Existing Canon rules remain mandatory.

Reviewer name is retained in local UI settings (editable), the selected
worklist row is retained after refresh where possible, validation errors
do not discard a valid assessment, and original deterministic warnings
are explicitly labelled separately from current coverage warnings.

Qualification uses the disposable EP-001 project and existing saved workstation
review. Verify P4 persists after reopen. Inspect diagnostic console MASTER
and required front-left separately, assess actual evidence, and verify the
priority transitions. Do not invent defects to force a result; controlled
regression tests exercise material and minor outcomes. Investigate the
inspection bay missing locked MASTER using existing CAP controls. If a
vision request is authorized, select the approved model and explicitly consent
to one request; close/reopen without changing evidence and verify cache
reuse without additional cost. A provider failure leaves existing reviews
untouched. Finish production readiness and actual video qualification
only with the separate established execution authorization.

Limitations: selected-reference requests, not episode-wide batch approval;
synchronous provider request; no automatic visual approval, no proof of
cross-shot continuity from one image, no automated camera inference,
no automatic repair or video generation. Final real-world acceptance
requires Windows UI and provider qualification; CI uses controlled test
providers, never paid calls.
