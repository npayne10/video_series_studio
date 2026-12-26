# AP2-TASK-01 — Governed Production Task Authority Refresh and Supersession

Owner implementation approval: 2026-12-16. Scope: current compiled UPD freshness for
governed VIDEO_GENERATION tasks, existing task persistence and explicit supersession,
and the operator scheduling/H3 no-generation boundary. No provider execution authorized.

## Qualification evidence and root cause

The formally accepted AP2-OPEN-01 and AP2-OPEN-03 qualification of
EP-001-SCN-001-SHT-001 produced a passed three-reference plan including the approved
1280×720 CPU-composed opening. Phase 19.4 passed. However, the historical READY task
PT-VIDEO-GENERATION-9932D9D2BE45E29D still matched the earlier Production Package
PP-EP-001-SCN-001-SHT-001-E0328D529476 (two supporting prop references, no opening).
The current package PP-EP-001-SCN-001-SHT-001-F7635F824F1A had a different UPD authority
fingerprint. H3 first compiled the old package, then reported zero opening references.
No provider request was sent.

The operator compiled the new task PT-VIDEO-GENERATION-849C1C2165474C89, confirmed
explicit supersession of the historical task, refreshed readiness, and successfully
ran H3 no-generation preflight: one governed span, minimax-h3-ref2va-v1. The original
task remained persisted SUPERSEDED. This proved the existing recovery path; it did not
qualify live video or establish GPU fit.

## Correction

- Compare the persisted task's immutable UPD fingerprint with the current compiled,
  cross-authority-consistent UPD, not the numeric revision, obsolete lifecycle
  READY state, or a changed package ID alone. Missing/unverifiable authority blocks.
- Display Authority Freshness separately from lifecycle, and surface an actionable
  obsolete/missing authority message in Production Tasks. Disable H3 readiness for
  an obsolete/unavailable/non-READY selection.
- Persist only a successful new compilation, not previously cached task rows after
  a blocked compile. Task IDs/fingerprints retain the existing deterministic algorithm.
- Preserve historical records and the existing explicit supersession confirmation:
  verify a replacement against current UPD before allowing the transition.
- Reject active stale authority at operator readiness, schedule creation, approval,
  queue compilation, priority changes and predecessor resolution. Superseded,
  completed and cancelled records remain historical, not active scheduling blockers.
- Reject obsolete authority before H3 compiles the historical execution package or
  adapter. Preserve the existing independent persisted reference, workflow, and
  submission freshness checks; historical package lookup remains available for
  provenance/reconciliation.

This change does not rewrite or automatically cancel existing tasks, migrate project
JSON, replace low-level scheduler algorithms, approve a schedule, or execute a job.
The authority-aware scheduling facade is used by the production workspace; standalone
scheduler/repository consumers still need to supply current authority where applicable.

## Windows non-generation qualification

After exact-head CI and local regression, open the existing qualification project.
Do not return the accepted opening or any approved authority to Draft simply to
manufacture a stale task. Verify the existing historical and current task rows:
the old SUPERSEDED row is Historical; the new READY row is Current. Select the old
row: H3 preflight must not be enabled. Select the current row: H3 no-generation
readiness must pass. Compile current tasks again: no duplicate task or changed
authority. Inspect the current schedule/queue only if needed; no provider request.

For the active-obsolete regression use an isolated copy or the automated regression
fixture (prior READY task, newly approved UPD, same authority revision). Confirm
Obsolete, actionable compile/supersede guidance, no readiness/schedule/queue or H3
preflight on old authority. Compile the current replacement, explicitly supersede the
old task, refresh readiness, and verify only the replacement can be scheduled.
A missing current package must also block. Do not modify persisted JSON manually.

## Formal acceptance — 2026-12-16

Neill Payne formally accepted AP2-TASK-01 after the exact-head CI #1755 PASS
(3,399 tests) and Windows UI qualification. The existing package retained the
Current READY task and Historical SUPERSEDED task, with distinct fingerprints.
The historical selection disabled Supersede Obsolete Task and H3 readiness;
recompilation returned one current task without duplicating either persisted row.
H3 no-generation preflight passed one governed span with policy
minimax-h3-ref2va-v1. No provider request or media approval occurred.
AP2-RES-01 implementation was authorized next.
