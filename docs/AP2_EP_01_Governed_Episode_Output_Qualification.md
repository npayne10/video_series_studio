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
  warnings. [Exact-head GitHub CI](https://github.com/npayne10/video_series_studio/actions/runs/50869236084) on [`9b8f60c`](https://github.com/npayne10/video_series_studio/commit/9b8f60c6e7052a0122468cacc85814fb2c48dbd7)
  passed both jobs: mypy 793 source files, 3,519 tests, 75% coverage.
  Windows readiness, full Episode qualification and owner acceptance passed
  2026-12-21; see the evidence below.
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

## Windows owner acceptance — 2026-12-21

Neill Payne explicitly formally accepted **AP2-EP-01A — Governed Scene
Identity Reconciliation** and **AP2-EP-01 — Governed Episode Completion,
Assembly and Final Output Qualification** on 2026-12-21 after reviewing the
Windows UI evidence, persisted evidence and exact output integrity. Both are
ACCEPTED within this controlled scope; this is not general Episode closure.

### Qualified software and regression evidence

- Implementation [`9b8f60c6e7052a0122468cacc85814fb2c48dbd7`](https://github.com/npayne10/video_series_studio/commit/9b8f60c6e7052a0122468cacc85814fb2c48dbd7).
- [CI run 50869236084](https://github.com/npayne10/video_series_studio/actions/runs/50869236084), both jobs successful;
  Ruff lint/format, mypy 793 files, 3,519 tests passed, 75% coverage.
- Windows operator supplied console output from `D:\LADE\workspace\video_series_studio`:
  Ruff check and format PASS (1,884 files); mypy src PASS (780 source files);
  pytest **3,517 passed, 2 skipped, 2 warnings in 75.48 s**. The skips were
  Windows symlink permissions; warnings were existing Pydantic serializer warnings.

### Production evidence (operator screenshots and read-only PowerShell)

| Item | Verified operator evidence |
| --- | --- |
| Project / Episode | VSCS_AP1_MASTER_QUALIFICATION / EP-001 |
| Shot | EP-001-SCN-001-SHT-001; full governed coverage exactly one Shot |
| Scene identity | plan EP-001-SCN-001; original task and media SCN-001; readiness PASS |
| Current task | PT-VIDEO-GENERATION-849C1C2165474C89, COMPLETED |
| UPD authority | 0aad0cada8e67b21d5f1ba1b042650d751746dc45d19ae1149295979b5d27662 |
| Selection | GMS-DE6FBDDA1B4D2FFC279CF7EF |
| Selected media | GM-H3-FBC32386E13C6DA18FC74FE4, approved/selected revision 3 |
| Timeline | AP2-EP-001 / REV-23930D0253C9FA7996505C80 |
| Timeline fingerprint | 4db7fddf6c63f52e3f3ad1955dfce8d6256470a3d5f4ac08fff788601c5ccda1 |
| Qualification fingerprint | 15dd17d38d84dd6d956652d67d6645dc611e00180c64be4b7caadeff070457c0 |
| Shot-set declaration | DECL-AP2-15DD17D38D84DD6D956652D67D6645DC611E00180C64BE4B7CAADEFF070457C0 |
| Timeline / source frames | [0, 360), 24 fps, 15 seconds; no adjacent boundaries |
| Output | episode.mp4, 562,863 bytes, silent H.264 1280x720/24 fps, 360 decoded frames |
| Source and actual output SHA-256 | ecc04fb6b1d0abd18a4a6c0ee91bf700fd6df944c279328375eb612f715efa08; PowerShell ExactMatch True |
| Timeline review SHA-256 (technical receipt) | 674c2509504193c1d71762a92a03622068a0e1b576c10ce2084849bfa6075b8f |
| Technical receipt SHA-256 (final QC receipt) | 4e1d531bc226e8fe2941a215c67ca1e10077adba91ba07342e56e72db9ae2a44 |
| Timeline / final QC reviewer | Neill Payne |
| Final QC | passed; full 15-second output watched, identity, camera movement, continuity and intended silence satisfactory |
| Reopen | Final qualification PASSED restored; no renewed publication, assembly or QC decision allowed |

Operator evidence showed `timeline_review.json` (1,555 bytes), `technical.json`
(494 bytes), `final_qc.json` (667 bytes) and output `episode.mp4` (562,863 bytes).
The technical receipt's immutable `generated_pending_final_qc` status is
expected; the separate final receipt records `decision: passed`. The decoded
frame fingerprint is null for the exact single-Shot byte-copy path, not a
failed technical check. The operator directly compared the actual assembled
file hash to the approved source hash. The linked receipt hashes were supplied
in the persisted records and the reopened application revalidated qualification;
no separate manual recomputation of those two receipt hashes was supplied.
The original completed task and exact approved/selected media remained visible.
Historical-record non-mutation is covered by automated tests; a new independent
Windows hash comparison of rejected predecessor records was not supplied.

### Next package

AP3 commercial teaser rough cut follows under D-030. The accepted AP2 project
and evidence must remain untouched. First agree an actual Xorix Story/project,
creative brief and ordered 30–60-second Shot list. Qualify at least two actual
commercially relevant approved Shots, continuity across their boundary, and a
persisted playable rough cut. Use existing governed planning, media and assembly
capabilities; address material gaps exposed by actual production, not speculative
redesign. Multi-Shot FFmpeg and decoded-frame checks have automated evidence,
not multi-Shot Windows production acceptance. Audio, transitions/editing when
required, picture lock, mastering and publishing remain open. No new live GPU
or paid work is authorized by this acceptance.
