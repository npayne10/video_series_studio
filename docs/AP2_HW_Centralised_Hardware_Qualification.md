# AP2-HW — Centralised Hardware Qualification

Owner implementation approval: 2026-12-16, following formal acceptance of
AP2-RES-01. This phase qualifies **current read-only hardware and dependency
inventory**, not actual generation capacity, visual quality or a live job.

## Scope and implementation

Reuse the application-scoped HardwareObservationService in Settings and
Shot Planner. Extend its shared ComfyUI system_stats parser with endpoint RAM
(total/free), runtime version, and device type. Do not infer free memory from
total, conflate local NVIDIA inventory with the configured endpoint, or
automatically change the governed Shot duration. Settings refresh remains
background, endpoint-scoped and timestamped; Shot Planner shares that
observation. The legacy LTX validated capability policy and its limits remain
independent; do not apply them to H3.

Production Tasks → **Verify H3 Readiness (No Generation)** now reports two
separate gates:

1. **H3 authority READY**: reload persisted task/approved package, reference and
   workflow authority; derive exact governed/native frames for *each* span and
   the AP2-RES-01 expected native and governed canvas. The existing static
   workflow compilation stages hash-checked private inputs into the configured
   ComfyUI input folder as before; there is no ProductionTask, ReferencePlan,
   package or media approval mutation.
2. **H3 hardware inventory PASS** or **H3 hardware BLOCKED**: fresh GET-only
   requests to the exact H3 session endpoint, not a cached Settings result.
   Report observation UTC, CUDA device and total/free VRAM, endpoint RAM and
   ComfyUI version; check one unambiguous CUDA device (do not aggregate multiple
   GPUs), positive reported free resources, configured input/output/project
   directories and observed free space, ffmpeg and ffprobe on PATH, required
   H3 workflow node types including the decoders, the four exact pinned model
   choices under their respective loader inputs, and a known idle ComfyUI
   queue. Missing/unavailable/malformed data or busy queue blocks rather than
   assuming readiness. A node class or a model filename mentioned in unrelated
   metadata is insufficient. The existing live execution service repeats the
   current runtime probe before handing control to the orchestrator, in
   addition to existing consent and authority checks.

No new provider submission, cleanup, model load, memory allocation, queue
mutation, scheduling or media approval occurs during this qualification.
The probe itself writes no files; static compilation retains its existing
input staging behavior. No new project state or task ID is required.
The legacy static CLI/dry_run still performs authority-only compilation; it
is not a substitute for the live inventory probe. No new connection settings
are introduced; W8.1-H3-CONFIG remains deferred.

## Limits of the evidence

The approved Instrument Inspection shot requests 360 editorial frames at
24 fps (15 seconds), 362 native H3 frames, expected 608x352 native canvas,
1280x720 governed output with 1244x720 fit and 18px side pads. Do not silently
shorten the shot, raise its resolution, change the model/scheduler, or use
the LTX ceiling to infer H3 capability.

The RTX 5060 Ti 16 GB short 56-frame, 608x352 experimental result previously
recorded peak **15,700 MiB** sampled VRAM. Other historical 175-frame H3
experiments do not establish the exact present 362-frame workflow's fit.
See [Q3.1 historical evidence](PHASE_Q3_1_H3_REFERENCE_CONDITIONING.md) and
[AP2-RES-01](AP2_RES_01_Governed_Resolution_Qualification.md). Peak sampled
usage is not an assured minimum free VRAM requirement. No linear memory
estimate, invented minimum RAM/disk thresholds, automatic capacity promotion
or guaranteed frame ceiling. Positive free resources are an *availability*
check only, not proof of sufficient memory, disk, loader compatibility,
actual selector output, speed or media quality. Inventory can change
immediately after observation and is not a reservation.

A successful Windows observation is evidence for the next controlled GPU
qualification decision, **not authority or an instruction to generate**.
If GPU identity/endpoint differs from the intended RTX 5060 Ti system,
inspect the configuration before going further. Read-only model schemas
do not attest to actual checkpoint integrity or loaded runtime behavior.
The baseline selector mapping remains historical until independently verified.

## Windows qualification (no generation)

After exact-head GitHub CI and Windows full regression:

1. Start the existing local ComfyUI installation; ensure the queue is idle.
   Do not submit any job, free memory by terminating services, or alter
   provider settings merely to obtain a pass.
2. Launch VSCS with the same previously qualified H3 session environment
   (VSCS_H3_COMFYUI_ENDPOINT, VSCS_H3_COMFYUI_INPUT_DIR,
   VSCS_H3_COMFYUI_OUTPUT_DIR). Verify the configured endpoint in Settings;
   click **Refresh Hardware**, wait for the observation, and capture the
   GPU, VRAM, system RAM, version and timestamp. If H3 override endpoint
   differs, the H3 probe reports the actual target independently.
3. Open the existing Instrument Inspection shot's **Shot Planner**. Confirm
   the shared hardware observation is visible, and the governed duration
   and approved planning have not changed. Do not click hardware-aware
   replan.
4. In Production Tasks, select the existing Current READY task
   PT-VIDEO-GENERATION-849C1C2165474C89, not the Historical superseded task.
   **Verify H3 Readiness (No Generation)**. Expect authority READY, one
   span, governed/native frames 360/362, existing spatial policy, then an
   endpoint-specific hardware inventory PASS or actionable BLOCKED message.
   Verify the actual GPU/VRAM/RAM, model choices, idle queue and disk evidence.
   Native size and GPU/RAM/disk fit must remain unverified.
5. Capture Settings, Shot Planner and H3 readiness evidence. Confirm the
   authoritative task and historical supersession are unchanged and no
   provider job or media approval occurred. If blocked, provide the actual
   message; do not bypass it or recompile planning.

Focused regression: tests/unit/test_ap2_hw_h3_hardware.py,
tests/unit/test_hardware_observation.py,
tests/test_h3_operator_workflow_readiness.py,
tests/test_h3_live_execution_freshness_gate.py. Fake GET transport checks
the real parser/provider probe, exact model choice placement, missing
hardware evidence, missing decoder, busy/malformed queue, absent tooling,
disk failures, and no file or provider submission side effects. Full
regression and exact-head CI required before local update.

## Owner acceptance — 2026-12-17

Neill Payne formally accepted AP2-HW after supplying Windows Settings and
current-task H3 readiness screenshots. Settings observed RTX 5060 Ti (15.93 GiB
total, 13.44 GiB free) and endpoint 15.90 GiB total / 14.71 GiB free, endpoint
RAM 31.10 GiB total / 17.12 GiB free, ComfyUI 0.48.0. The current-task
preflight then reported 17 required nodes, four exact model choices, idle
queue, FFmpeg/ffprobe and 666.1 GiB free on each reported volume; 360/362
governed/native frames and expected 608x352 -> 1280x720. The observations
are time-bound inventory, not peak-fit evidence. Independent Shot Planner
screenshot and local regression transcript were not supplied with this
acceptance; formal acceptance is the owner's decision. AP2-EXEC-01
implementation authorized; no live video execution authorized.
