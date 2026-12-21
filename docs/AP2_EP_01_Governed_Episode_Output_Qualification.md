# AP2-EP-01 — Governed Episode Completion, Assembly and Final Output Qualification

Owner authorization: 2026-12-21. D-030 Accelerated Production Delivery Mode.
AP2-MEDIA-01 and AP2-UI-01 formally accepted. Preserve every approved/rejected
source, task and execution record. This is an explicit, CPU-only downstream gate.

## Authority and lifecycle

- Resolve all currently Ready Episode, Scene and Shot plans and approved,
  current Planning Reviews in authoritative order. No manual Shot IDs or
  inference from one selected task row.
- Each required Shot needs one current completed video ProductionTask with
  approved UPD authority; historical superseded/cancelled tasks are not eligible.
  Require matching persisted completion reconciliation evidence (contract,
  selection ID, media ID, revision and approved UPD fingerprint) and reassess
  approval/selection, scope, technical status and authority through the existing
  completion gate. Unresolved obsolete active tasks block readiness.
- Verify selected approved file exists within project, size and SHA-256 match,
  and decode source frame count; require governed Shot duration at 24 fps.
- Readiness is read-only. Show complete ordered source and timeline ranges
  and Shot continuity-in/out. Human explicitly confirms review of every full
  clip and boundary before publishing an immutable planning snapshot, complete
  Draft timeline, Shot-set completion declaration and continuity review.
- A second explicit authorization performs CPU assembly. Revalidate authority,
  declaration and source bytes. Single shot: copy byte-for-byte. Multiple
  shots: FFmpeg concat stream-copy; compare ordered decoded frame hashes and
  total frame count. No trimming, transitions, padding, interpolation, video
  re-encoding, audio creation or provider submission. Incompatible streams,
  dialogue or missing evidence block.
- A third explicit human action records full-output visual QC Pass/Fail for the
  exact technical receipt and output checksum. Reopening revalidates current
  selection/authority, output and source hashes; any stale evidence blocks.
  A failed decision is preserved, not overwritten; no automatic retry.
- No changes to existing source approvals, selections, task states, claims,
  provider adoption or prior review records. This qualification does not
  automatically close an Episode, picture-lock/edit a timeline, master audio,
  or claim general delivery readiness. The earlier partial-draft workspace
  remains available separately.

## AP2-EP-01A — Governed Scene Identity Reconciliation

Owner implementation approval: 2026-12-21. Windows readiness reported
`Selected media Shot/Scene identity mismatch`. Read-only evidence confirmed:

| Source | Scene ID | Shot ID |
| --- | --- | --- |
| Governed Shot Plan | EP-001-SCN-001 | EP-001-SCN-001-SHT-001 |
| Completed Production Task | SCN-001 | EP-001-SCN-001-SHT-001 |
| Authoritatively selected Generated Media | SCN-001 | EP-001-SCN-001-SHT-001 |

The Production Task compiler extracts the episode-relative Scene ID;
Generated Media inherits that scope. The governed Scene Planner stores the
fully qualified ID. Reconcile these existing contracts at the Episode
qualification boundary, not through persisted-record migration.

- Require exact Episode/Shot membership and identical nonempty stored task and
  media Scene IDs. For a fully qualified planned Scene, verify its Episode
  component and the exact qualified Shot hierarchy; accept only the full Scene
  ID or its exact episode-relative Scene component. Existing exact legacy
  matches remain supported; no suffix matching, case folding or guessed aliases.
- Retain the exact stored Scene ID for timeline source evidence, with the
  governing planning snapshot separately identifying the fully qualified plan.
  Every completion, approval, selection, revision, checksum, duration and
  freshness gate remains enforced. Recheck on publication, assembly and QC.
- On mismatch report the planned, task and media Scene IDs or the differing
  Episode/Shot identities. No writes during readiness and no media, task,
  selection or provenance mutation during reconciliation.
- Regression scope: exact qualified and episode-relative Scene representations,
  the reported 15-second hierarchy, invalid Scene/Episode/Shot IDs, discordant
  persisted scope, read-only verification, byte-for-byte source evidence
  preservation through final QC, and real multi-Shot FFmpeg assembly.
- Linux development validation: Ruff lint and format PASS; mypy PASS across
  793 source files; focused AP2-EP-01 tests 20 passed (including real FFmpeg
  assembly); complete regression 3,519 passed, 3 non-blocking dependency
  warnings. Exact-head GitHub CI and Windows qualification remain pending.
- After exact-head CI and local Windows regression checks, reopen AP2-EP-01
  and repeat read-only readiness using
  the existing completed task/media. If it passes, continue to continuity
  review. Stop on any genuine blocker; do not regenerate or modify JSON.

## Windows UI qualification

1. With exact-head CI passing and local regressions passed, open
   VSCS_AP1_MASTER_QUALIFICATION. Select EP-001-SCN-001-SHT-001, Production
   Tasks, Task workflow, Episode / Video Shots Complete….
2. Click Verify Episode Readiness (Read Only). If EP-001 contains any other
   planned Shots, they must also have current completed tasks and exact approved
   selected media; stop if any blocker appears. For the known accepted Shot,
   expect PT-VIDEO-GENERATION-849C1C2165474C89, media
   GM-H3-FBC32386E13C6DA18FC74FE4, SHA-256
   ecc04fb6b1d0abd18a4a6c0ee91bf700fd6df944c279328375eb612f715efa08,
   360 frames, 24 fps and 15 seconds. If this is the only planned Shot,
   total frames are 360 and there are no adjacent Shot boundaries.
3. Review exact selected sources; use the named review, continuity notes and
   attestation. Publish Immutable Timeline & Declare Shots Complete… and
   confirm. Reopen to verify proof remains available.
4. Authorize Assemble Verified Episode (CPU Only)…. Verify technical PASS,
   output path and no new ComfyUI jobs. One-Shot output must equal exact
   source bytes. Do not proceed if any blocked status occurs.
5. Open Exact Episode Candidate, watch entire video, enter a named reviewer,
   visual/continuity and intended-silence notes, attest, choose Pass or Fail,
   and Record Explicit Final Output QC Decision…. Return status screenshot
   and evidence files. Close/reopen and verify persisted decision.
6. Check the current task is still completed, prior task superseded, source
   media selection/approval/hash and prior rejected candidates unchanged.

## Evidence

Under the project directory:
`Media Output/episode_qualification/<qualification fingerprint>/` contains
`timeline_review.json`, `episode.mp4`, `technical.json`, and after explicit
QC, `final_qc.json`. The planning snapshot, timeline and Shot-set declaration
use normal append-only repositories. A partially published artifact without
matching evidence is a blocker; preserve it for investigation rather than
delete or edit it. The source/media task repositories are not changed.
