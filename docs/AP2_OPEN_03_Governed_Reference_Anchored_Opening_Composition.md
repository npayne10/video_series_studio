# AP2-OPEN-03 — Governed Reference-Anchored Opening Composition

Owner approved 2026-12-15. Implementation and offline qualification precede separate
Windows operator acceptance. AP2-OPEN-02 Qwen attempts 1–3 passed technical still-image
checks but failed visual qualification (first: flat pose; second and third: wrong side,
right connector exposed, insufficient opening margin). Retain all attempts unapproved.
The reviewed camera and physical state are now explicit. Do not retry prompt-only Qwen
generation or manually substitute a canonical MASTER as a start frame.

## Scope and method

Use current compiled production authority, explicit timed presence, approved ReferencePlan
and reviewed canonical evidence from AP2-OPEN-02. For one required frame-zero prop on a
compatible neutral backdrop, propose approved full-coverage supplementary viewpoints.
A unique eligible view is proposed automatically; multiple eligible views require
explicit selection. Neither filename nor generic three-quarter coverage proves sidedness.
The operator must inspect the actual source against current camera, physical state,
lighting, environment and occlusion. No MASTER or candidate is silently substituted.
Other scene types and inherited closing-boundary continuity retain their existing routes.

The local deterministic CPU renderer proposes high-contrast subject bounds against the
neutral backdrop with a conservative border check. It uses the midpoint of an explicitly
recognized governed image-height range (otherwise a separately reviewed placement value).
A preview shows the source with the proposed bounds and the resulting composition.
The operator confirms the bounds encompass the complete prop and approves the exact
placement, including margins and backdrop compatibility; cancel on any mismatch.
The entire source is resampled isotropically, centered on the reviewed subject bounds,
and the remaining canvas is filled from its nearest edge pixels. No crop, flip, pose
change, inpainting, subject reconstruction, model execution or GPU is used. Rounded
raster dimensions can cause subpixel scale rounding. Neutral border checks/contrast
proposals are not semantic segmentation or visual assessment: unsuitable sources,
background artifacts, inaccurate bounds or incompatible lighting must be blocked or
rejected. The method is intentionally bounded; do not broaden it through silent fallback.

## Governed storage and approval

The existing request fingerprint captures current scene intent and reference bytes.
A separate versioned local renderer configuration records source ID/checksum, reviewed
bounds, target height, scaled dimensions, placement, named reviewer and workflow checksum.
Named consent binds the exact configuration and request. A transient preview is not
persisted. The existing isolated Opening Candidates attempt directory receives the
candidate PNG and manifest only on consent. Existing canonical files are never modified.
Freshness and deterministic reproduction are checked during candidate inspection, reuse,
suitability approval, downstream UPD re-resolution and persisted H3 readiness. Final
visual suitability remains a separate explicit human decision; no automatic video job.

## Windows qualification: Instrument Inspection

1. After exact-head CI and local regression, reopen current production package. Verify
   CAP-PRP-001 current/required on frames 0–359, series-entry continuity, compiled
   Camera and Lighting, and existing supporting ReferencePlan. No unchanged planning
   contract should be reauthored solely because the rendering route changed.
2. Open Timed Asset Presence > Review Reference Suitability. Unselect/remove the
   failed start-frame candidate if present; do not delete history.
3. Select **Compose / Review Reference-Anchored Opening (CPU)…**. Confirm the actual
   approved supplementary front-left view (left lateral enclosure visible, connector
   hidden), current 70–75% image-height requirement, and review name. Confirm the
   proposed bounds cover the whole upright instrument and the 1280x720 preview has
   sufficient surrounding margin (subject approximately 504–540 pixels high).
4. Explicitly consent to save one candidate. Inspect full result for canonical geometry,
   pose, view, color, materials, three buttons, amber stripe, natural occlusion, soft
   contact shadows and background-extension artifacts. Reject rather than approve
   if any fails. No external manual edit, fourth Qwen retry or video submission.
5. When visually correct, enter CAP-PRP-001 under Contains props, review framing and
   coverage, record named review/notes, and explicitly approve as provider-ready. Persist
   suitability and rebuild affected UPD/provider output/review/task authority; perform
   no-generation H3 verification. Windows visual acceptance remains open until actual
   evidence is reviewed. Automated semantic evaluation and AP2-RES-01 remain separate.

## Formal qualification acceptance — 2026-12-16

Neill Payne formally accepted AP2-OPEN-01 and AP2-OPEN-03. The reference-anchored
CPU composition for EP-001-SCN-001-SHT-001 preserved the approved front-left
viewpoint and upright pose, natural connector occlusion and 72.5% subject height.
The 1280×720 candidate LIVE-START_FRAME_REFERENCE-AB5A35B9B000 was explicitly
reviewed, the ReferencePlan passed, and the refreshed package passed Phase 19.4.
Following explicit task supersession and readiness refresh, H3 no-generation
preflight passed one governed span (minimax-h3-ref2va-v1). No provider job was
submitted and no media was approved by preflight. AP2-OPEN-02 generative viewpoint
fidelity remains unqualified; native resolution, hardware fit and live video remain
separate gates. See [AP2-TASK-01](AP2_TASK_01_Governed_Production_Task_Authority_Refresh_and_Supersession.md)
for the task freshness issue uncovered during qualification.
