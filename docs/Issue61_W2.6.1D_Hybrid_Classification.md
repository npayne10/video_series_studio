# W2.6.1D — Hybrid automated asset classification

Deterministic classification is unchanged. The explicit semantic mode sends
only unresolved, current, non-exempt bound asset/shot pairs, in batches of up
to twelve. Each candidate includes the original shot fields, unique canonical
name suffixes and other bound asset names. No new assets or context exemptions
may be invented. Provider output is structurally checked against identities,
unique aliases and verbatim excerpts; contradictory proposals are rejected.
Semantic validity is not proved by quotation alone: every semantic proposal
remains unapproved and requires operator review. The original assessments
remain unchanged. An independent operator decision file may be passed to
the report script, bound to the exact evidence fingerprint. Results are
advisory and are not persisted as production authority.

The report script remains offline by default. Opt in using
`--semantic-model <approved-model> --cache-dir <external-directory>`.
This sends shot text and bound asset names/IDs to OpenAI and may incur cost.
The default budget is one request; use `--max-requests 0` for cache-only
operation. Cache keys include the evidence fingerprint, model and policy.
There is no automatic retry. No GPU or CAP generation is involved.
The external cache is the only intended persistent output besides a report
redirected by the operator. Review uses `--review-file <json>` with keys
snapshot_fingerprint and decisions (asset_id, shot_id, reviewer, reason,
usage, visible and optional fidelity/continuity flags). Review does not grant
Canon or readiness. No new desktop UI is implemented in this increment.

Offline tests use the actual inspection-bay text supplied in qualification
with a controlled fake provider. This tests routing, identity validation,
rejection and caching, not live model accuracy. A separate paid opt-in
qualification is needed to measure actual semantic success.
