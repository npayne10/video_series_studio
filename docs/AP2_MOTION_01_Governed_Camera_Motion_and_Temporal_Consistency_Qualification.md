# AP2-MOTION-01 — Governed Camera Motion and Temporal Consistency Qualification

Owner implementation authorization: 2026-12-19. This milestone qualifies
compiled motion conditioning offline and exposes the exact proposed H3 payload
for operator review. It does **not** authorize another GPU job, recover a prior
claim, approve media, or qualify current visual fidelity.

## Baseline and findings

The first AP2-EXEC-01 render on 2026-12-17 technically passed (native 608x352,
362 frames; governed 1280x720, 360 frames at 24 fps). Final media
GM-H3-D6B0245AD98F9F98AEC1D762 is generated_pending_visual_qc, not approved.
The original final SHA-256 is
d8e66b61b27509928bfeaf929e46bc24d0336ac091d57eeb8028c10cbfb78c9c.
Visual review identified cropping around 4 s, an invented faceplate component
around 8 s, a cut around 11.71 s and a side view revealing the connector around
12 s. Retain this media and the exclusive production launch claim for task
PT-VIDEO-GENERATION-849C1C2165474C89. No retry.

Source inspection identified concrete conditioning deficiencies, not a proven
single causal explanation of H3's generative behavior:

* Provider-neutral scene compilation treated camera composition as optional
  under its 150-word budget. Camera movement notes, focus and continuity were
  not carried into the motion-only prompt. Affirmative camera/shot constraints
  could be discarded by the negative-channel partitioning. The legacy generic
  camera regex can also confuse asset measurements with focal lengths and
  phrases containing "wide" with a shot-size label.
* The H3 baseline has a single text input (node 138 -> node 136.prompt) with
  local frame-zero guide conditioning. Both canonical photographs were
  authoritative references but the initial-span policy did not establish the
  approved guide as the exclusive opening viewpoint. Distinct reference views
  may compete with that viewpoint. No independent negative-conditioning
  socket is claimed: the workflow concatenates the three text channels.
* The source video is technically normalized, not temporally corrected. The
  fit/pad and leading-360-frame retention do not remove frame-internal cuts,
  geometry changes, viewpoint drift or cropping. No evidence establishes that
  memory pressure, native resolution, or duration alone caused those defects.

## Corrective conditioning

For a full-shot single-span `push_in`, with no future/introduction assets and
all declared assets active, compile explicit structured Camera authority into
H3 conditioning. Other shot types and multi-span introduction/continuity paths
retain existing scoped policies. Do not infer a motion or retrofit a new pose.

1. One uninterrupted shot from the approved frame-zero guide, with the guide
   controlling composition, physical pose and visible viewpoint. Reference slots
   retain their governed order and canonical identity/appearance purpose, not
   alternative shots or target viewpoints. No changes to reference priorities,
   asset identity, guide path/hash or frame-zero guide placement.
2. Explicit composition, reviewed camera constraints, focal length and focus
   strategy lead the scene conditioning. Carry reviewed shot constraints,
   opening state, lighting/environment constraints and existing scene/action
   text. Coarse shot-size labels cannot override explicit framing. Physical
   asset dimensions are not lens lengths. Carry movement and continuity notes,
   closing state, uninterrupted trajectory and stable governed lighting and
   environment in motion conditioning. Deduplicate identical sentences;
   fail closed on missing composition/movement notes or recognized explicit
   affirmative contradictory camera instructions. An application limit of
   800 words fails rather than truncating; this is not a claimed model limit.
   Prose interpretation is limited; the operator must still inspect the text.
3. Reuse existing H3 baseline models, sampler, seed, guide frame, 0.20 MP
   selector, editorial/native frames, normalization and delivery. Do not add
   another guide as a temporal gate, reduce the authorized runtime, synthesize
   arbitrary end-frame magnification or use digital zoom as a substitute for
   the physical camera push-in. The new motion policy/validation output changes
   provider prompt, job/plan and workflow fingerprints; it does not modify the
   approved UPD, task authority, existing render, or launch/adoption evidence.
4. H3-009 binds the exact motion policy to the existing validation path and
   retains other span, reference, guide and frame-grid rules. The legacy generic
   camera-size/focal regex rule is replaced for this typed push-in path only.
   Verify the actual workflow text at 138 and its link to 136.prompt.
   Freshness checks still independently recompile persisted task authority.

## Windows no-generation qualification

After GitHub CI and local Ruff, mypy and pytest, open the existing qualification
project, select EP-001-SCN-001-SHT-001 in **Production Tasks**, select Current
READY task PT-VIDEO-GENERATION-849C1C2165474C89 and click **Review H3 Motion
(No Generation)**. The dialog uses the existing current-task preflight and
local staged input compilation; it does not probe hardware, submit a job,
consume a phrase or alter the prior held claim. It displays literal exact node
138 text, guide path/hash, ordered direct references and fingerprints, and
native/governed frame and size values. Copy the text for review. Check:

* 70–75% subject height at opening, complete upright enclosure throughout,
  front face dominant and left side visible, right-side connector occluded.
* Movement along initial viewing axis, slow continuous 15-second advance,
  no alternate angle, orbit/cut/reframe; instrument stationary; original
  physical orientation and neutral grey surface retained.
* Canonical screen, three circular black buttons and amber stripe preserved;
  dimensions 220 x 120 x 45 mm distinguished from 65 mm focal length.
* Original guide hash d8b63eb493fb7cb4f1dedd6ea376e290d7f77b87403a04b49f09addf82bfa0a7;
  two prop references in their existing order, no reference removed. 360/362
  frames, expected 608x352 -> 1280x720. Same unchanged model configuration.
* Close (No Generation); original media, exclusive claim and task lifecycle
  unchanged. Verify H3 Readiness (No Generation) remains a separate inventory
  check. Existing Review Controlled H3 Execution continues to refuse a task
  with a prior launch claim/adoption or video; do not bypass it.

## Visual qualification and next decision

A valid prompt is not proof of temporal adherence, and no model guarantee or
new workload capacity is inferred. The next separately proposed milestone
is **AP2-MOTION-02 — Governed Corrective H3 Execution and Temporal Visual QC**:
a reviewed successor qualification with explicit provenance to the rejected
first candidate, retained claims/evidence, and a new one-use consent; never
reuse/erase the prior first-attempt claim or casually change production authority
to defeat it. Its design and actual GPU attempt require separate approval.
Before accepting a candidate, inspect full playback and frames at the opening,
approx. 4, 8, 11.7 and 12 s and closing; require stable canonical components,
complete enclosure, connector occlusion, monotonic modest approach, fixed view,
and no cuts or jitter. No automated pass from frame checks alone. Verify native
and final FFprobe metrics, actual hardware samples, and AP2-PROG-01 live monitor
behavior during that independently authorized execution. If H3 still fails,
review a controlled alternative rather than blind retries or raising resolution.

Windows no-generation review evidence supplied 2026-12-19 shows the exact corrected
conditioning; implementation of AP2-MOTION-02 was authorized. The live result
remains unqualified. See [AP2-MOTION-02](AP2_MOTION_02_Governed_Corrective_H3_Execution_and_Temporal_Visual_QC.md).
