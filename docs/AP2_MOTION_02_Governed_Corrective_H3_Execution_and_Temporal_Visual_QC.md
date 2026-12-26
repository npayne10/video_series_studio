# AP2-MOTION-02 — Governed Corrective H3 Execution and Temporal Visual QC

## Scope and qualification boundary

Owner authorized implementation 2026-12-19 after Windows AP2-MOTION-01 no-generation
inspection displayed the corrected actual H3 conditioning. This is not authorization
for a GPU submission. AP2-EXEC-01 technically passed, but its first candidate
GM-H3-D6B0245AD98F9F98AEC1D762 is visually unacceptable: cropping by ~4 s,
invented gold component by ~8 s, abrupt cut/viewpoint change near 11.7 s and visible
right-hand connector around 12 s. Preserve all first-attempt files and receipts.

This implementation supports exactly one separately authorized successor of a
technically qualified, human-rejected AP2 first candidate on the same current READY
one-span task. It deliberately does not support general retries, multiple corrective
attempts, changing seed/resolution/references/guide/model to bypass claim authority,
or automatic media approval. It fails closed if necessary original artifact,
receipt, adoption or rejection evidence is missing or changed.

## Windows no-generation qualification

1. Open VSCS_AP1_MASTER_QUALIFICATION, Shot EP-001-SCN-001-SHT-001, Production
   Tasks. Select current READY PT-VIDEO-GENERATION-849C1C2165474C89.
2. Enable live provider feedback in Settings if desired; start existing ComfyUI.
   Verify H3 Readiness (No Generation), then Review H3 Motion (No Generation).
   Review exact opening, prompt, reference order and 360/362 at 24 fps,
   expected 608x352 native and 1280x720 delivery. The approved opening guide,
   task/package, reference/model configuration including seed and workload must
   be unchanged. Corrected plan, job, prompt and workflow identities must differ.
3. Click **Review H3 Temporal Visual QC...**. The first candidate displays its
   immutable managed identity, checksum and file path. Open exact video in the
   default player. Watch full playback and scrub frame zero, ~4 s, ~8 s,
   ~11.7-12 s and closing plus any other suspect interval. Check every row Pass
   or Fail, enter actual human reviewer and timestamped observations, and attest
   full playback. Record Explicit Temporal QC Decision. A failed candidate
   transitions through human review to REJECTED; its file and original evidence
   remain. A predecessor PASS does not authorize correction. No generation.
4. Click **Review Corrective H3 Execution...**. The read-only review shows
   original rejected media and evidence fingerprints, distinct current plan
   and workflow, exact corrected prompt and current live inventory. The original
   Review Controlled H3 Execution remains blocked by its permanent claim.
   Cancel (No Generation). Supply screenshot; no provider submission, correction
   claim or new video should exist yet.
5. Only after separate owner authorization reopen the corrective review and
   enter its exact fresh **AUTHORIZE ONE H3 CORRECTIVE GPU RUN ...** phrase.
   Do not reuse a phrase, select a second task, change settings, or delete claims.
   Progress shows phase/elapsed with unknown ETA; optional endpoint log window
   should auto-show and stream fresh actual provider feedback. Keep VSCS and
   ComfyUI open. Failure/ambiguous launch retains the corrective claim and
   requires investigation, not rerun.

## After separately authorized execution

The provider validates native 608x352, 362 frames, 24 fps; the governed final
must be 1280x720, 360 frames, 24 fps (15 s) with fit and side padding. Existing
receipt and hardware sampler preserved. New distinct media remains GENERATED
and pending temporal QC. Prior launch claim, evidence, rejected media and file
remain; the previous readiness/adoption are snapshotted in corrective
authorized.json before replacing the current pending-adoption pointer after
technical success. No selection, task completion or provider acceptance.

Reopen Review H3 Temporal Visual QC for the corrective candidate. Review the
entire video and specified intervals against the approved guide/current motion
authority. For this instrument, require a complete upright enclosure throughout,
front-left dominant face and left-side housing, right-side connector occluded,
same recessed screen, three horizontal black buttons, single amber stripe,
stable grey surface and illumination, unbroken modest push-in with no drift,
cut, orbit, reframe, invented details or flicker. Mark each criterion individually.
A recorded FAIL transitions the candidate to REJECTED. A PASS records visual
QC evidence bound to media SHA and current authority; does not approve, select
or complete the task. Normal Generated Media approval is blocked for a corrective
candidate without PASS. Only after actual human visual qualification should
separate normal media review/approval, selection and reconciliation be considered.

## Evidence

Under project .vscs/production_execution:

- h3_launch_claims/: original permanent claim, unchanged.
- ap2_h3_qualification/<original claim stem>/: authorized, technical, outcome,
  hardware samples and newly recorded temporal_qc.json (no evidence overwritten).
- h3_corrective_launch_claims/: separate exclusive successor claim.
- ap2_h3_corrective_qualification/<original claim stem>/: separate authorized,
  technical, outcome, hardware samples and temporal_qc.json after explicit review.
- Generated Media retains both identities/revisions and lifecycle histories.
  The prior readiness/adoption snapshots in corrective authorized.json preserve
  provenance while the current adoption pointer follows the verified successor.

If any check fails, stop; do not delete either claim, force the lifecycle,
approve failed media or make an automatic third attempt. A human checklist is
not automated pixel/geometry/camera motion measurement. Visual PASS does not
prove physical camera travel versus an equivalent projected zoom, nor guarantee
other shots. Live GPU and Windows behavior remain unqualified until demonstrated.

## Owner qualification outcome (2026-12-20)

Execution/governance formally accepted. The corrective generation completed and the shared live feedback window automatically opened. Both prior candidates have explicit human temporal QC FAIL, with rejection evidence retained. The corrected video is not approved production media; the task remains READY. Proceed to [AP2-MOTION-03](AP2_MOTION_03_Governed_Camera_Trajectory_and_Viewpoint_Control.md) no-generation composition review.
