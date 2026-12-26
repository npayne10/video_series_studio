# AP2-MEDIA-01 — Governed Generated Media Authority Binding and Completion Reconciliation

Owner approval: 2026-12-21. Decision D-030 Accelerated Production Delivery Mode.
The AP2-MOTION-04 live run and explicit temporal QC passed; media
GM-H3-FBC32386E13C6DA18FC74FE4 was separately human-approved and selected.
The current READY task PT-VIDEO-GENERATION-849C1C2165474C89 failed completion
with `production-authority-fingerprint-mismatch`. The operator readback proved
that the H3 provenance omitted `authority_fingerprint`, not that the saved UPD
fingerprint had changed. Current approved authority:
0aad0cada8e67b21d5f1ba1b042650d751746dc45d19ae1149295979b5d27662.

## Implementation

- New direct H3 registrations persist the immutable task authority fingerprint
  alongside existing package, plan and provider provenance. Historical evidence-only
  imports lacking the original compiled package remain intentionally unbound.
- On explicit **Reconcile Task Completion**, normal assessment first identifies
  a single output with the sole fingerprint mismatch. Only an absent binding on
  an approved, human-selected AP2-MOTION-04 production video may be recovered.
- Verify exact task, shot, media, provider profile, plan ID/fingerprint and
  exclusive launch claim, original authorization matching current task authority,
  original technical outcome, provider receipt and actual authorized graph,
  accepted trajectory review hash, all seven passed temporal QC decisions
  including full-clip attestation and stored QC checksum.
- Hash the original assembled and managed video bytes independently; require
  equality to the exact verified final checksum. Require recorded frame counts,
  rate and dimensions to match authorization. Do not contact the GPU/provider.
- Record only the original authorized fingerprint and audit provenance hashes
  in the existing media record, atomically with the normal media repository.
  Retain ID, revision, state, technical metadata, approval and selection.
  Re-assess through the unchanged normal completion service. Do not weaken its
  requirement for exact authority match; a conflicting/nonmissing binding is
  never overwritten. No automatic selection, approval or regeneration; no
  recovery of unrelated provider/legacy records.
- Original claims, review, outcome, technical records, all predecessor media
  and superseded task remain untouched. Evidence is fail-closed, not repaired
  by inference from current authority alone. The operator action is idempotent
  if recovery has already persisted or the task is completed.

## Windows no-generation qualification

1. Wait for exact-head CI PASS; update the governed branch and run local
   Ruff, mypy and all regression tests.
2. Open the existing VSCS_AP1_MASTER_QUALIFICATION project and Generated Media.
   Verify the qualified exact candidate is APPROVED, selected, technical passed;
   both predecessors remain rejected. Do not repeat human review or recompile.
3. In Production Tasks select the existing current READY task
   PT-VIDEO-GENERATION-849C1C2165474C89, not the historical superseded row.
   Click **Reconcile Task Completion**. Expected status includes original H3
   authority binding recovered and verified, followed by normal completion.
   No ComfyUI prompt submission. If blocked, preserve all evidence.
4. Verify the current task is COMPLETED and historical task superseded.
   **Refresh Task Readiness**. In Generated Media confirm exact media remains
   APPROVED and selected. Provenance now includes `authority_fingerprint`,
   `authority_binding_recovery=ap2_media_01_multi_anchor_v1` and bound evidence
   checksums. Verify no new media/revision and exact checksum remains
   ecc04fb6b1d0abd18a4a6c0ee91bf700fd6df944c279328375eb612f715efa08.
5. Repeating reconciliation is idempotent. Return screenshots of completion and
   media provenance; review adoption and completion readback before closing
   the downstream qualification. Provider adoption is a separate lifecycle
   concern; this correction does not rewrite the original execution outcome
   or legacy provider-adoption record.

No further GPU workload, new candidate, higher resolution, or repeat temporal
QC is authorized by this work. Exact-head CI passed (3498 tests). On 2026-12-21,
the operator supplied a Windows screenshot showing the original H3 authority
binding recovered and verified, completion with two governed lifecycle
transitions, the current task completed and the historical task superseded.
The owner formally accepted AP2-MEDIA-01 on 2026-12-21. Full Windows regression
output and media provenance readback have not been supplied; acceptance does
not represent independent verification of those records.
