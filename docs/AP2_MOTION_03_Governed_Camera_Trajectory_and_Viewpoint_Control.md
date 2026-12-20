# AP2-MOTION-03 — Governed Camera Trajectory and Viewpoint Control

Owner implementation approval: 2026-12-20. Scope: review-only trajectory
conditioning qualification for the current 15-second stationary single-prop
inspection shot. No third GPU attempt, provider submission, selected media,
approval, task completion or launch-claim reset is authorized.

## Entry evidence and investigation

AP2-MOTION-02 execution and governance was formally accepted; its corrective
video was **rejected** by explicit human temporal QC. The original video was
also rejected. The corrective preview improved continuity and framing but did
not establish a sufficiently stable governed viewpoint/occlusion. The exact
managed media IDs are GM-H3-D6B0245AD98F9F98AEC1D762 and
GM-H3-E1407E30DB891034A3317C69. Keep both prior videos, claims, original
technical receipts and QC decisions. The current task remains READY.

The native ComfyUI implementation permits chained MiniMaxH3AddGuide nodes at
specified frame indices; unlike picture references used for identity, these
supply time-local image conditioning. See the [official H3 ComfyUI native
workflow documentation](https://github.com/Comfy-Org/docs/blob/main/tutorials/video/minimax/minimax-h3-multiframe.mdx)
and [native ComfyUI source](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_minimax_h3.py).
This is a plausible corrective approach, **not** a guarantee of trajectory
control. No proven numeric 3D camera pose input exists in the qualified VSCS
baseline. Actual GPU feasibility with extra image conditioning is unverified.

## Review-only policy

Reuse the approved frame-zero still (unchanged), all ordered canonical direct
references, exact corrected H3 prompt, model configuration/seed, 360 editorial
and 362 native frames at 24 fps, and 608x352 native/1280x720 delivery policy.
Do not use frames from the rejected videos as trajectory authorities. Generate
no new visual content: use deterministic CPU center-crop and resample of the
approved opening, matching the native guide canvas.

| Editorial frame | Seconds | Relative composition scale | Role |
| --- | --- | --- | --- |
| 0 | 0 | 100% | Display proxy; original opening binding remains unchanged |
| 12 | 0.50 | 100.5% | Proposed early viewpoint/occlusion restraint |
| 180 | 7.50 | 108% | Proposed midpoint composition |
| 359 | 14.96 | 116% | Proposed closing composition with full enclosure |

116% is a conservative proposed endpoint (approximately 84% height if the
opening is 72.5%; operator must inspect actual margins). The guide sequence is
a two-dimensional projection, not a true dolly, lens change, 3D reconstruction
or physical trajectory specification. It cannot establish parallax, stationary
support or continuity between anchors. Scope explicitly excludes moving
subjects, multiple assets, introductions, other durations and resolutions.

The actual proposed graph chains original AddGuide 144 through 201, 203, 205
(each receiving the unchanged base latent and video VAE) to BasicGuider 126.
The original workflow and real ComfyUI staging directory are untouched. A
temporary shadow staging compiler authenticates the exact previous corrective
graph and current authority. Added guide inputs are **review-only** names,
not staged provider files. The review graph is not a runnable production
workflow. Both rejected media and QC hashes are verified before proposing and
again before recording the immutable review. Explicit acceptance is composition
acceptance only; it does not change readiness, adoption, media or task state.

## Windows UI qualification (no generation)

1. Update the approved branch only after exact-head CI PASS; run Ruff, mypy
   and pytest locally. Open VSCS_AP1_MASTER_QUALIFICATION.
2. Open shot EP-001-SCN-001-SHT-001 > Production Tasks; select the Current READY
   task PT-VIDEO-GENERATION-849C1C2165474C89. Do not supersede or recompile
   current authority merely to review this proposal.
3. Click **Review H3 Trajectory (No Generation)**. Both original and corrective
   rejected candidate evidence must be present; a blocked result must be
   investigated, not bypassed.
4. Inspect all four previews, the unchanged references and exact conditioning
   tabs. Require consistent front-left enclosure surface, naturally hidden
   right connector, complete upright instrument with sufficient margins,
   unchanged identity and neutral setting. The preview must grow modestly
   without rotation. Compare the baseline fingerprint to AP2-MOTION-02.
5. Enter human reviewer and actual review notes, attest that the stationary
   single-prop guide composition was inspected, and choose Accept composition
   proposal only or Reject composition proposal. Record explicit composition
   review. Alternatively close with no decision.
6. Verify the displayed immutable evidence path under
   `.vscs/production_execution/ap2_h3_trajectory_review/<proposal fingerprint>/`
   containing four previews, review-only graph and review.json. Confirm no
   provider job submitted, original media remain rejected, and current task READY.
   Do not run the review-only JSON in ComfyUI.

Next gate: review this composition proposal and determine whether to implement
a distinct governed successor execution route, including hardware and
conditioning qualification, before any separate one-use live authorization.
Full-clip temporal visual QC remains mandatory after any future render.

## Windows review outcome (2026-12-20)

Owner supplied the four composition previews and the persisted composition-review status with the task READY; exact-head CI passed 3468 tests. Operator authorized implementation of [AP2-MOTION-04](AP2_MOTION_04_Governed_Multi_Anchor_H3_Execution_and_Temporal_Visual_Qualification.md). That gate must reload and verify the actual accepted decision and review bytes; no GPU consent or temporal video qualification is implied.
