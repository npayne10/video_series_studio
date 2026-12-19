# AP2-EXEC-01 — Controlled Governed H3 Video Execution Qualification

Owner implementation approval: 2026-12-17. AP2-HW formally accepted.
Implementation and no-generation UI qualification are separate from consent
to perform an actual GPU attempt. No CI test may submit a real provider job.

## Scope and current authority

Use the existing VSCS_AP1_MASTER_QUALIFICATION project, Shot
EP-001-SCN-001-SHT-001, approved package PP-EP-001-SCN-001-SHT-001-F7635F824F1A,
current READY task PT-VIDEO-GENERATION-849C1C2165474C89, authority fingerprint
0aad0cada8e67b21d5f1ba1b042650d751746dc45d19ae1149295979b5d27662.
The prior task PT-VIDEO-GENERATION-9932D9D2BE45E29D is historical and superseded.
The approved CPU reference-anchored opening is LIVE-START_FRAME_REFERENCE-AB5A35B9B000.
The instrument remains upright and stationary, front-left, right connector
occluded, approximately 72.5% subject height at frame zero, with controlled
15-second camera push-in and complete enclosure. No changes to approved
authority, prompt, seed, model, reference bindings, or native workload.

* One governed span, 360 editorial frames and 362 provider frames, 24 fps.
* Expected native 608x352, 0.20 MP ResolutionSelector; governed 1280x720,
  aspect-preserving 1244x720 fit and 18px black padding each side.
* Existing pinned MiniMax H3 ref2va workflow/model settings. Inventory PASS
  does not guarantee fit for 362 frames on the RTX 5060 Ti 16 GB.
* The existing legacy Production Execution UI assumes LTX-specific composition
  keyframe authority and does not supply the H3 explicit authorization
  contract. For this first single-span qualification, use the current
  Production Tasks route; it uses the same authenticated H3 compiler,
  guarded provider executor, shared exclusive direct-launch claim and
  production media/adoption stores. It does not fabricate LTX keyframes,
  queue/schedule records, or completed tasks. General scheduled H3
  integration and multi-span live qualification remain separate.

## Windows UI qualification — no generation

1. After exact-head GitHub CI passes, pull the branch with a clean worktree;
   run Ruff lint/format check, mypy src and the full pytest suite.
2. Keep the existing project, approved opening and current task intact.
   Start ComfyUI and verify the queue is idle. Use existing session variables
   VSCS_H3_COMFYUI_ENDPOINT, VSCS_H3_COMFYUI_INPUT_DIR and
   VSCS_H3_COMFYUI_OUTPUT_DIR, pointing to the actual installation (latest
   operator screenshot: D:\ComfyUI1\ComfyUI_windows_portable\ComfyUI\output).
3. In Production Tasks select the Current READY task, run **Verify H3
   Readiness (No Generation)**, and inspect authority and hardware inventory.
4. Click **Review Controlled H3 Execution…**. Inspect the bound task,
   package, plan, workflow/model/prompt/reference fingerprints, endpoint,
   input/output directories, frame counts, resolution and fresh hardware.
   Run is disabled without the exact one-use phrase. **Cancel (No Generation)**.
   Confirm queue/history unchanged and no generated media, launch claim or
   attempt evidence created. Historical task must not enable this review.
5. Provide screenshot of the review and cancellation, along with local regression
   results. Stop here; obtain separate named operator consent for one GPU run.

## Separately authorized live qualification (not part of this update)

1. After explicit authorization, re-open the review for the same current task.
   Do not reuse a prior phrase. Check idle queue and fresh inventory again.
   Enter the exact displayed phrase; deliberately click **Authorize and Run
   ONE H3 GPU Qualification**. UI remains responsive in a modal worker; closing
   the modal is disabled while active. Do not close VSCS/ComfyUI or run other
   jobs. Provider execution retains its existing one-hour timeout; timeout
   does not prove a provider job stopped.
2. The service consumes the confirmation, re-reads persisted task/authority,
   compares the entire preflight and runtime identity, acquires the shared
   exclusive claim, and records authorized request. Existing video, adoption,
   durable job or claim blocks first qualification. Provider's final guard
   rechecks exact current payload and inventory before POST; launch intent
   is written before POST and receipt with prompt ID immediately after.
   One provider submission only, no automatic retry. Ambiguous transport or
   timeout retains claim/receipt and does not call /free on potentially active
   work. No automatic downgrade, shortening or regeneration.
3. The sampler attempts central hardware observations every two seconds plus
   the time spent retrieving the observations. It records sampled local and
   endpoint VRAM and endpoint RAM usage peaks, elapsed time, and sampling
   errors. These are sampled system/device usage, not exact allocator peaks.
4. After provider completion, existing orchestrator validates native size,
   native frame count, exact leading interval, fit/padding and final count.
   Independently verify raw/final dimensions, count, FPS and SHA-256, match
   provider evidence/receipt to the authorized workflow, model and job, then
   re-read current authority. Register a managed **GENERATED** video only,
   with adoption **generated_pending_visual_qc**. No automatic acceptance,
   selection, completion, or subsequent generation. Existing normalized
   output has no audio; audio qualification is separate.
5. Durable evidence under .vscs/production_execution: shared
   h3 direct-launch claim, ap2_h3_qualification/<claim-id>/authorized.json,
   hardware_samples.jsonl, technical.json (if technical checks pass),
   outcome.json. Provider launch/submission/success receipts are in existing
   H3 evidence storage. Preserve raw provider file and final managed copy.
6. On a failure or ambiguous launch, inspect ComfyUI queue/history and
   receipt, error and sampling evidence. Do not delete claims, alter the
   production task or retry. Governed recovery requires separate review.

## Qualification exit

Technical success is not visual success. Review the actual opening, identity,
left enclosure/right connector occlusion, neutral setting and stable lighting,
complete framing and smooth 15-second push-in; inspect full playback for
drift, flicker, deformation, cropping, or unintended subject motion. Confirm
actual native and final dimensions, frames, FPS, checksums, elapsed time and
available hardware samples. Explicit human visual QC, Generated Media approval
and selection, then governed task reconciliation are separate decisions.
If memory fit or visual fidelity fails, report the evidence and seek approval
for a distinct corrective path rather than silently changing the shot.

## First controlled live run — 2026-12-17

Owner separately authorized one actual GPU attempt and supplied the successful
VSCS result, ComfyUI console, assembled MP4 and persisted outcome.json.
Current task, workflow, prompt/reference/model fingerprints were preserved.

| Evidence | Observed |
|---|---|
| ComfyUI installation | D:\ComfyUI\ComfyUI_windows_portable\ComfyUI |
| Provider prompt ID | f9d2de61-70df-4303-ae7f-3891c9df7df3 |
| Span job ID | H3SPAN-001-3314E88E9538 |
| Native decoded media (persisted operator evidence) | 608x352, 362 frames at 24 fps |
| Governed final (independently FFprobed) | 1280x720, 360 frames at 24 fps, 15.000 seconds |
| Final SHA-256 (independently matched) | d8e66b61b27509928bfeaf929e46bc24d0336ac091d57eeb8028c10cbfb78c9c |
| Raw SHA-256 (operator evidence only) | 676502dbe04c14605f327221f87bffa49059a1be9f44702676f65127eb009704 |
| Provider elapsed | 705.453 seconds |
| Total execution elapsed | 713.824 seconds |
| Hardware samples | 337; complete, no sampling error |
| Endpoint sampled peak used VRAM | 16,771,096,138 bytes (15.62 GiB, about 98.2% of reported 15.90 GiB) |
| Local sampled peak used VRAM | 16,640,901,120 bytes (15.50 GiB) |
| Endpoint sampled peak used RAM | 30,677,807,104 bytes (28.57 GiB, about 91.9% of reported 31.10 GiB) |
| Generated Media ID | GM-H3-D6B0245AD98F9F98AEC1D762 |
| Media disposition | generated_pending_visual_qc; approved=false |

Technical execution PASS: current 0.20 MP, 362-native-frame workflow completed
on this RTX 5060 Ti 16 GB system and delivered the governed exact file. The raw
input/output itself was not independently supplied for probing; its metrics are
from the persisted technical evidence. Sampled peaks are total system/device
usage, not an exact GPU allocator peak, capacity guarantee or proof that a
higher resolution/longer workload will fit. The remaining sampled margin is
small; do not raise the pixel budget on this evidence.

Visual qualification FAIL: frame zero matches the approved reference-anchored
viewpoint; at ~4 seconds the enclosure is cropped, at ~8 seconds an invented
gold circular component appears on its faceplate, at ~11.71 seconds an abrupt
transition occurs, and at 12 seconds the connector is visibly exposed in a
side view. The full enclosure and single continuous front-left push-in are not
preserved. No approval/selection/completion; retain video, authority and
exclusive claim. AP2-EXEC-01 is not formally accepted as a complete visual
production qualification. Root-cause investigation and a separately authorized
corrective execution path remain outstanding; no automatic retry.

Operator noted the absence of useful progress during execution and formally
approved **AP2-PROG-01** implementation on 2026-12-17. See
[centralised provider feedback](AP2_PROG_01_Centralised_Provider_Execution_Progress_Monitoring.md).
