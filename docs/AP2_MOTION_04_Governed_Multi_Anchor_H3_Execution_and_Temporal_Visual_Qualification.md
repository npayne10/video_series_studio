# AP2-MOTION-04 — Governed Multi-Anchor H3 Execution and Temporal Visual Qualification

Owner implementation approval: 2026-12-20. Continue Accelerated Production
Delivery Mode (D-030): reuse existing mechanisms, qualify quality-critical
changes on the current real shot and do not expand into generalized trajectory
authoring, new models, higher resolution, or multi-shot production in this step.

## Entry and scope

AP2-MOTION-03 Windows composition preview inspected: the instrument is upright,
front-left face and natural occlusion are preserved across all four previews.
Operator screenshot confirms the explicit review was recorded and the task
remains READY. The runtime must independently verify the persisted accepted
decision, exact review graph, each PNG checksum, reviewer and notes, and both
earlier rejected candidate/claim/QC links. A screenshot is not authorization.
Both earlier H3 videos were technically generated and explicitly failed temporal
QC, and must remain rejected. No third attempt is authorized by implementation
or composition review.

Current qualification: EP-001-SCN-001-SHT-001 / current READY video task in
VSCS_AP1_MASTER_QUALIFICATION, stationary single prop, full-shot 15 seconds,
360 editorial / 362 native at 24fps, native 608x352 -> governed 1280x720.
Keep the original opening binding, ordered canonical reference slots, exact
corrected prompt, models, seed, sampler, scheduler, frame counts and resolution.
Use three additional native timeline guides at editorial frames 12, 180, 359
from the accepted AP2-MOTION-03 composition review; frame zero remains the
original opening, NOT the proxy preview. This is time-local image conditioning,
not proof of a true 3D trajectory. Added guide encodings can increase memory
pressure, despite unchanged native video dimensions and frame count. Hardware
inventory is not proof of memory fit. Do not change settings or shorten the
clip to circumvent this qualification.

## Execution/governance

- Recompile original current corrected authority including freshness/ref
  gates; verify the exact accepted proposal, original graph, source opening,
  review and image bytes. The new execution identity hashes the approved
  proposal and saved review; it gets a distinct span job, plan and output
  namespace. The standard single-opening compiler refuses this extended span.
- Rebind only image staging and output names in the approved chained graph.
  Original AddGuide 144 -> 201 -> 203 -> 205 -> BasicGuider 126. No additional
  reference slots or changes to model/seed/prompt. Stage only under the new
  job ID; conflicting bytes fail rather than overwrite. The reviewed graph
  remains unchanged, and the real workflow fingerprint is rechecked immediately
  before submission using the existing authenticated payload guard.
- Preserve original and corrective launch claims, all technical and temporal QC
  evidence, provider receipts/native outputs, and rejected media. Separate
  exclusive h3_multi_anchor_launch_claims claim only for a fresh one-use phrase.
  Never retry after a claim, ambiguous submission or unsuccessful result.
- Existing central hardware inventory checks runtime, exact loader models,
  required nodes, queue, disk, FFmpeg/ffprobe. Existing progress phases and
  optional live ComfyUI feedback continue to apply.
- Store actual authorized graph, authorized report, predecessor adoption and
  readiness snapshot, approved review fingerprint/guide bindings, hardware
  sample stream, technical checks and outcome in
  .vscs/production_execution/ap2_h3_multi_anchor_qualification/<claim-stem>/.
  Verify provider receipts bind the review and exact staged guides; require
  the exclusive output prefix, actual native and final frame counts, rate,
  dimensions and checksums. Register only GENERATED, pending human visual QC;
  only verified output can advance the pending adoption pointer. No selection,
  media approval or ProductionTask completion is performed automatically.
- Temporal QC verifies the exact managed clip, current plan, immutable
  predecessor/accepted review evidence, and technical receipt. On failure,
  explicitly reject while retaining evidence. On all-criteria pass, persist
  trajectory-bound temporal review; normal separate human Generated Media
  approval remains required. A pass is neither an automatic approval nor a
  guarantee that subsequent shots will work. This stage does not qualify
  downstream selection/episode completion or automatic retry.

## Windows no-generation qualification (first)

1. After exact-head GitHub CI passes, update the governed branch; run Ruff,
   mypy and the full regression suite locally.
2. Open VSCS_AP1_MASTER_QUALIFICATION, shot EP-001-SCN-001-SHT-001, Production
   Tasks. Select the current READY video task (PT-VIDEO-GENERATION-849C1C2165474C89).
   Do not recompile or supersede this current authority to run the review.
3. Click **Review Multi-Anchor H3 Execution…**. Inspect distinct plan, workflow,
   span job, exact existing prompt, reference/model fingerprints, accepted
   review hash and guide indices 12/180/359, 360/362 frames, resolution and
   current hardware inventory. Exact review input PNGs can be staged in the
   distinct provider input namespace, but no GPU job is submitted by review.
4. Screenshot the review and **Cancel (No Generation)**. Verify no new launch
   claim, media approval, task completion or provider job submission. Resolve blockers
   instead of modifying evidence. Do not enter the phrase at this gate.

## Separate controlled live qualification (only after operator authorization)

Reopen the same dialog, read fresh authority and hardware; enter the fresh
exact one-use phrase and select **Authorize and Run ONE Multi-Anchor H3 GPU
Qualification**. Keep VSCS and ComfyUI running; optional existing live feedback
shows provider logs. Observe actual workload/memory. No automatic retry;
if launch is uncertain, inspect queue/history and durable evidence. On
completion record the reported outcome path and exact new media ID. Do not
approve/select the video yet.

Select current READY task > **Review Multi-Anchor Temporal QC…**. Open the
exact managed video, watch the entire 15-second clip, inspect the opening,
0.50s, 7.50s, 14.96s anchor targets, and the intervals between guides
(particularly around 4s, 8s, 11.7-12s and closing). Evaluate all seven criteria
including the actual continuous slow camera movement: no orbit, cuts or
reversal, complete enclosure coverage, correct identity and naturally
occluded connector, stable upright support, lighting and setting, and
agreement with the approved composition trajectory. A digital zoom is not
evidence of real physical travel. Record reviewer, actual findings (include
timestamps for failures), every decision and the full-clip attestation, then
**Record Explicit Temporal QC Decision**. If any criterion fails, reject and
stop; do not retry. If all pass, keep GENERATED until separate explicit media
approval and subsequent selection/completion qualification.

## Evidence and next gate

Implementation approval does not grant GPU consent. Windows no-generation
qualification, later one-use live authorization, actual technical result and
human temporal QC are independent acceptance gates. Continue downstream
production qualification only after the outcome is known. No fourth attempt
is included in this scope.

## Live and Windows qualification outcome (2026-12-21)

Exact-head CI passed (3480 tests). Separately authorized live execution completed
in 704.369 s total, with 608x352 / 362 native frames and 1280x720 / 360 final
frames at 24 fps. Managed candidate GM-H3-FBC32386E13C6DA18FC74FE4 has
SHA-256 ecc04fb6b1d0abd18a4a6c0ee91bf700fd6df944c279328375eb612f715efa08.
Operator recorded temporal QC PASS and accepted AP2-MOTION-03/04. It was
approved and selected through normal Generated Media. Task completion then
failed closed because the H3 registration omitted the task-authority fingerprint.
Owner approved [AP2-MEDIA-01](AP2_MEDIA_01_Governed_Generated_Media_Authority_Binding_and_Completion_Reconciliation.md) to recover only this missing binding
from original persisted evidence; preserve prior claims, media, approval and
selection. No new provider launch is required. Physically accurate 3D camera
travel remains unproven by composition proxies.
