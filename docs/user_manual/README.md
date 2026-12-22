# VSCS — Operator Help and User Manual Index

**AP1 status (scoped):** Practical first-MASTER in-app workflow accepted 2026-12-08, including approved/locked source and shot-reference integration. Existing or historical authority blocks replacement on the first-MASTER route; broader replacement, interrupted-approval recovery, explicit live cache/cost evidence and advanced scoring/ROI correction remain open under D-030. New paid requests and GPU work always require separate explicit authorization. AP2 accepted 2026-12-21 for the controlled 15-second instrument Shot and one-Shot Episode; AP3-01 is active. See the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) for current scope and status.

## Application audit (CU-01–CU-03, 2026-12-22)

[Read-only runtime inventory operator procedure](VSCS_User_Manual.md#cu-01--read-only-runtime-ui-inventory-audit-not-a-production-step) and [source audit / preservation map](../engineering/VSCS_CU01_CU03_Application_Audit_and_Preservation_Map.md). Approved planning workstream only; continue AP3-01 using existing UI. The schema 1.1 enhancement needs exact-head CI and Windows capture; no new production menu, paid call, approval or migration. Only the Master Delivery Backlog tracks CU status.

## Automated structured CAP completion

For an existing human-reviewed CAP, **Structured Production Knowledge → Prepare from Reviewed CAP (Offline)…** creates reviewable Facts, visible affordances, canonical Constraints and a draft Visual Identity from saved, current reviewed CAP fields. **Accept Reviewed Entries**, inspect and Save to persist; approval of CAP, Asset and reference views remains separate. The optional **AI Proposal (May Cost)…** requires explicit cost confirmation. [Operator procedure](../engineering/VSCS_Automated_Structured_CAP_Knowledge_Completion.md).

## Issue #67 — Offline MASTER prompt preparation

[Current operator procedure](VSCS_User_Manual.md#issue-67--prepare-openai-master-prompt-offline) (implementation awaiting qualification). Story/CAP-bound preparation is offline. Settings now includes separate image model/quality/attempt limit controls for the initial internal candidate-only provider foundation. The separate [candidate workflow](VSCS_User_Manual.md#issue-67--openai-master-candidate-workflow-pending-qualification) requires explicit paid consent and independent human approval; Windows qualification remains outstanding.

## Current Production Preparation and reference qualification

[Current operator workflow — Production Preparation (W2.6–W2.7)](VSCS_User_Manual.md#current-operator-workflow--production-preparation-w26w27): classification, viewpoint review, missing MASTER registration, scope-aware visual review, cache-first AI, proportional correction, reuse, revision freshness and troubleshooting. Use the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) for current status and next task. Manual and Runbook updates are required with material workflow changes.

## AP2 — Specialist planning and integration

[Verified operator walkthrough](VSCS_User_Manual.md#ap2--governed-specialist-planners-and-planning-integration-windows-verified-2026-12-09): Camera, Lighting, Environment, Planning Review and CURRENT integrated package verified on Windows 2026-12-09. Continue at Production Packages, Action & Performance. Historical 2026-12-09 Action & Performance Draft content verified; AP2 subsequently accepted the current instrument task/output. Independent/generalized compiler step verification remains scoped in the Master Backlog. W8.1-NAV task-oriented menu redesign was owner approved 2026-12-09 and is deferred to AP6 in the Master Delivery Backlog; no current menu changes or video authorization.

## Start here for every Episode

**[End-to-End Episode Production Runbook](VSCS_Episode_Production_Runbook.md)** is the required operator sequence: Story and proposal compilation → Episode/Scene/Shot Planner → Asset Resolver → Camera/Lighting/Environment Planner → Planning Review → Production Packages and all compiler tabs → Tasks/Scheduling → provider readiness → separately authorized video → GeneratedMedia QC → Episode Assembly → Post-Production/export. It includes per-gate acceptance checks and a record template.

**Historical stop (2026-11-26; see Master Delivery Backlog for current status):** the diagnostic-console Shot's Asset Resolver shows **5 declared, 0 production-ready, 3 unresolved/Draft/stale visible assets, 2 reviewed nonvisual**. Resolve these three visible requirements before Camera Planner Ready and downstream W2.2 execution. The H3 GPU trial is **on hold**, regardless of code-level readiness.

**Version:** v0.17 (living documentation, updated 2026-12-07)
**Source:** Current VSCS development branch; do not treat work-in-progress instructions as accepted production authority.

## Issue #61 — governed ChatGPT MASTER-to-derived-reference route (Stage A accepted)

The real entry point is **Assets → Add Asset / Edit Selected → Browse…** with a separately human-approved, authentic ChatGPT image and explicit provenance confirmation. That **single save** registers, approves and locks the MASTER immediately; the software does not perform a staged ChatGPT MASTER quality review for the operator. Existing local ComfyUI/Qwen supplementary Candidates remain supplementary and may not be mislabelled as ChatGPT MASTER. **Canonical Profiles → Generate Production References** requires consistent locked MASTER authority and produces **Supplementary Candidates**, not approved references. The gallery now routes registered derived approvals/rejections/archives into the production library, prevents derived-Primary/MASTER promotion, and clearly distinguishes an unregistered gallery image from production authority. Readiness fails closed on a legacy/library lock mismatch.

- [Exact Windows runbook: accepted offline checks and controlled real MASTER/derived cycle](VSCS_User_Manual.md#issue-61--governed-chatgpt-master-and-derived-references-stage-a-accepted-stage-b-pending)
- [Issue #61 formal engineering contract, view templates and acceptance matrix](../engineering/Issue_61_Governed_MASTER_Workflow_Audit.md)

**Stage A operator accepted on 2026-11-23:** 19 focused / 2,993 full Windows tests (2 expected skips), CI, four UI screens, and 9 protected SHA-256 snapshot entries unchanged. **Historical Stage B handoff (2026-11-23):** the console image had not yet been imported at that checkpoint. The console and bay MASTERs are now registered and locked; current workflow and status are linked above. Follow the [exact Console source handoff and SHA test](../engineering/Issue_61_Stage_B_Console_Reference_Handoff.md). Actual derived GPU generation still requires separate per-call consent. No new real CAP/Canon/production or video approval was granted.

**Target automation (approved specification; not yet built):** [Governed OpenAI MASTER generation and correction v1.0](../engineering/Governed_OpenAI_MASTER_Generation_Specification_V1.md), tracked separately in [Issue #67](https://github.com/npayne10/video_series_studio/issues/67). The approved Master Delivery Backlog V2.0 now tracks the remaining delivery and qualification, including Issue #67 sequencing.

## Issue #58 — honest multi-field Stage C1 review (merged, operator accepted 2026-11-22)

The Stage C1 implementation candidate now permits one *source-quoted, operator-reviewed* shared atomic correction for two independently FAILED accepted CAP fields, such as the Console Candidate 1 raised dial violating both `geometry` and `components`. Different failures remain FAILED and need their own correction scope, not an invented PASS. C2.1 retains the scope for offline replay while resetting fresh ROI consent. Semantic findings are saved-report hints only; no paid AI, GPU job, attempt or image is initiated.

- [Exact GUI runbook from launching VSCS through SHA non-mutation checks](VSCS_User_Manual.md#issue-58--correlated-stage-b--c1-field-failures-pr-65-merged-2026-11-22)
- [Stage C engineering contract](../F5_4_2_STAGE_C_GOVERNED_VISUAL_CORRECTION.md)

**Merged in PR #65** on 2026-11-22 following operator UI approval and historical CAP review non-mutation. Protected historical Candidate 4 and existing C2/C2.1 evidence remain governed; later actual edits and generation require fresh consent.

## Open first

1. [VSCS User Manual](VSCS_User_Manual.md) — project creation, Story, analysis, approved Story workflow, proposal/authority separation, CAP review, safety and acceptance steps.
   - [AP2-REF-02 — Provider-aware reference dimensions](VSCS_User_Manual.md#ap2-ref-02--provider-aware-reference-dimensions): reviewed canonical pictures, strict frame anchors, capacity and timed-presence approval.
2. [Automation Progress Audit](Automation_Progress_Audit.md) — which Story Automation buttons lack running feedback, safety constraints, remediation and Qt acceptance criteria.
3. [Production workflow architecture](../engineering/VSCS_Video_Production_Workflow_V2.md) — architecture/aspirational workflow for context; verify every action against the user manual and actual UI.
4. [B.5.22 disk-backed acceptance](../engineering/Phase_20_19_3B5_22_Disk_Backed_CAP_Persistence_Acceptance.md) — automated SQLite durability, governance and separate desktop operator acceptance.

## Stage C4B.2A — disposable runtime preparation (formally accepted offline)

**Offline safety functionality only.** C4B.2A now provides
a separate, SHA-bound disposable source/mask staging bundle,
manifest/graph integrity verification, a **non-executing**
ComfyUI localhost port 8298 launcher-command preview,
static runtime-node/model choice/GPU schema checks and
an exact RGB external-output pixel comparison.
It **cannot** launch a process or submit ComfyUI `POST /prompt`.

A disposable test project must be **separate from the protected
production project** and contain the exact
`.c4b2_disposable_project` marker. C4B.2A refuses
known protected Diagnostic Console assets, symlink or
junction paths, historical masks, or overlapping roots.
No C4B.2A operator controls have been added to the
Candidate review dialog, because the guarded Candidate 4
must not be used as a disposable GPU test fixture.
Synthetic temporary evidence is created only by the
automated acceptance tests.

[Complete C4B.2A engineering acceptance steps](../F5_4_2_STAGE_C4B2_DISPOSABLE_RUNTIME_PREFLIGHT.md)
and [C4B.2A operator guidance](VSCS_User_Manual.md#f542-c4b2a--disposable-mask-runtime-preparation-no-generation).

**Status: C4B.2A FORMALLY ACCEPTED 2026-11-17, offline only.**
Windows Ruff/format/Mypy passed; 54 focused tests passed (1 skipped)
and 2,902 full tests passed (2 symlink skips). The operator explicitly
attested Candidate 4/C2.1/masks/authority/attempt 2/2 unchanged,
with no new ComfyUI job or paid review.

## Stage C4B.2B — supervised disposable GPU qualification (code candidate)

A separate, one-use local ComfyUI controller has been implemented on
`phase-f5.4.2-c4b2b-supervised-disposable-gpu-qualification`.
It requires a new sealed disposable project/bundle, dedicated
port 8298, explicit model file SHA checks, process PID/port ownership,
external-only output, durable pre-launch reservation and exact
operator consent. **Windows engineering passed 2026-11-17:** Ruff/format/Mypy
clean, 66 focused passed (1 skipped), 2,914 full passed (2 skipped).
**Windows and operator protected-state non-mutation checks were ACCEPTED 2026-11-17.**
Read-only host readiness found ComfyUI Python and `main.py`, port
8298 unbound and RTX 5060 Ti (16,311 MiB total; 13,877 MiB free).
The reviewed workflow names match the installed Qwen edit UNET
(19.12 GiB), Qwen VL encoder in `text_encoders\\qwen`
(8.74 GiB), and Qwen VAE (0.24 GiB); the identical filename
under `text_encoders\\hunyuan` is not the selected input.
These observations do **not** establish model compatibility,
safe memory offloading or GPU qualification. An actual
separate disposable CURRENT C1/C2 source/mask, external bundle,
read-only `--inspect` and fresh one-shot operator consent
are still PENDING. The next UI step is an **empty, new
disposable VSCS project**; no GPU job or paid evaluation.
No GPU run is authorized by this code commit; production Candidate/CAP
correction remains blocked.

[Complete C4B.2B engineering acceptance procedure](../F5_4_2_STAGE_C4B2B_SUPERVISED_GPU_QUALIFICATION.md)
and [safe Windows/UI steps](VSCS_User_Manual.md#f542-c4b2b--supervised-disposable-qwen-gpu-qualification-implementation-candidate).

**Operator choice — Approach B (2026-11-17):** Full new
VSCS Story → reviewed planning/Shot binding → Draft CAP →
local image Candidate → genuine saved quality evaluation →
current C1/C2 reviewed mask → sealed C4B.2A bundle.
The new project and exact disposable marker are operator-verified;
source Story and downstream evidence remain pending.
The [original draft Story source](
../fixtures/C4B2B_Real_World_Story_Source.txt)
and [exact non-paid setup runbook](
../F5_4_2_STAGE_C4B2B_REAL_WORLD_STORY_SETUP.md)
are now available. Do not run Analyse Story, pay for AI
review or start a GPU job without separately authorized
checkpoints.

## Stage C4B.1 — isolated Qwen mask-provider qualification (operator accepted 2026-11-17)

**C4B.1 was Windows/UI operator accepted on 2026-11-17 for offline and GET-only scope.** This is the
next still-image correction development gate after accepted C4A.
The F5.4.2 advisory matrix now includes **Inspect C4B Isolated
Mask Graph (No Generation)** and **Probe C4B Local Mask Nodes
(GET Only)**. The former needs a currently bound C1/C2 mask;
the old Candidate 4 C2 masks are HISTORICAL and must be blocked.
The latter uses operator-consented localhost GET-only node/GPU
inventory and never starts an AI job.

The isolated graph replaces XCIC loader/writer dependencies
with core `LoadImage`/`SaveImage` and uses a resized
mask for latent conditioning, then **original-size**
protected-region compositing against the unmodified source.
This is **offline graph design**, not proven Qwen inpainting
or pixel fidelity. `SaveImage` must never be queued on
the shared ComfyUI server; a future separately approved
runtime needs disposable input/temp/output roots.

See [C4B.1 User Manual operator test](VSCS_User_Manual.md#f542-stage-c4b1--isolated-qwen-mask-provider-qualification-offline)
and [C4B engineering qualification contract](../F5_4_2_STAGE_C4B_ISOLATED_MASK_PROVIDER_QUALIFICATION.md).
**Accepted evidence:** Ruff/format clean (1,704 files), Mypy
clean (713 source files), 51 focused and 2,890 full tests passed
with one Windows symlink skip. The historical mask was blocked;
GET-only inspection identified all nine required classes and
15.9 GiB total/14.7 GiB free GPU memory. The operator confirmed
No cancels without an inventory report, and attested that
Candidate 4, both masks, saved C2.1 review, CAP/Canon/MASTER,
gallery and governed attempts remained unchanged, with no
ComfyUI generation, edited result, paid evaluation or attempt
reservation. This is an operator attestation, not an independent
filesystem/provider request audit.

**C4B.2 live GPU tests, correction output, attempt reservation
and Candidate registration remain unauthorized.**

## Upcoming H3-MF1 multi-frame video research (backlog only — 2026-11-17)

The operator-supplied MiniMax H3 multi-frame reference workflow
is tracked as [GitHub issue #52](https://github.com/npayne10/video_series_studio/issues/52)
and described in the
[H3-MF engineering assessment](../PHASE_20_H3_MF_MULTIFRAME_REFERENCE_WORKFLOW_ASSESSMENT.md).
The original editor JSON has undefined numbered Picture references for
its timed-guide-only images, no explicit frame-zero guide,
a frame-120 guide in a 124-frame example and random seed behavior.
**H3-MF1 is PLANNED BUT DEFERRED UNTIL C4B AND THE IMAGE-CORRECTION LOOP ARE FINISHED**: no API submission, GPU run, UI control,
CAP/Canon/MASTER modification or GeneratedMedia registration
has been added. H3-MF2–MF4 require separate future approvals.
See [Architecture vNext backlog](../roadmap/VSCS_ARCHITECTURE_VNEXT_ROADMAP.md)
and [milestone tracker](../roadmap/MILESTONE_TRACKER.md).

## C4A and F5.4.2 matrix acceptance evidence — 2026-11-17

**Windows:** Ruff lint clean, Ruff formatting clean (1,700
files), Mypy clean (712 source files), 9 focused tests
passed and 2,871 full-suite tests passed with one
Windows symlink skip. Git diff check clean, with only
two pre-existing untracked audit/preflight files.

**Operator UI:** C2.1 review resumed with 4/4 fields and
original normalized ROI; C1/C2 checkboxes were reset
on resume. C4A produced a sealed offline provider
preparation that rejected the historical C2 mask as
not current. An invalid review phrase was blocked;
exact `REVIEW ONLY` produced visible
**REVIEW ACKNOWLEDGED — NO GENERATION** status.

The operator explicitly confirmed unchanged Candidate 4,
saved AI report, C2 masks, C2.1 session, CAP/Canon/MASTER,
gallery registration and governed attempt count, with
no ComfyUI generation, corrected image, paid evaluation
or reservation.

[Formal C4A acceptance](../F5_4_2_STAGE_C4A_MASK_PROVIDER_CONTRACT.md#formal-c4a-operator-acceptance--2026-11-17) and
[Formal matrix-layout acceptance](../F5_4_2_REVIEW_MATRIX_UI_REFINEMENT.md#formal-layout-acceptance--2026-11-17).

**Only preparation and UI are accepted. No real masked
provider execution or governed C4 correction is authorized.**

## F5.4.2 review matrix UI — operator accepted 2026-11-17

**Operator accepted 2026-11-17, presentation only.** The
General Visual Correction Review dialog now groups Finding/
Classification, B, C1, C2, C2.1 Sessions, C2.1 Masks,
C3 and C4A into compact, labelled Qt grid sections. Saved
session and mask dropdowns are adjacent to their Refresh/
Resume/Inspect actions; the field status and source ROI
sit beside their Stage B operations. C1/C2 confirmations
remain in the same section as their gated actions.
All existing button object identifiers and callbacks are retained.

The C4A matrix also includes a visible **Review phrase** input
and **BLOCKED / REVIEW ACKNOWLEDGED — NO GENERATION**
status label. This replaces the earlier modal entry flow
after the operator reported no visible acknowledgement.
Type exactly `REVIEW ONLY` to record an in-memory
review receipt; it is not execution consent.

This is **presentation only**; no paid AI request, GPU job,
mask write, attempt reservation or CAP/Canon authority is added.
The shared C2 mask selector remains the sole input for C3/C4A
inspection to avoid divergent selections.

See [User Manual and controlled operator test](VSCS_User_Manual.md#f542--compact-review-matrix-layout-ui-refinement)
and [layout/regression acceptance plan](../F5_4_2_REVIEW_MATRIX_UI_REFINEMENT.md).

## Stage C4A — Mask Provider Contract Preparation (operator accepted 2026-11-17)

**Operator accepted for offline preparation and review-only acknowledgement on 2026-11-17.**
The F5.4.2 advisory dialog now includes **Inspect C4A Mask Provider
Contract (No Generation)** and **Acknowledge C4A Preparation Review
(Not Execution Consent)**. The first verifies source/CAP/C1/C2 mask
provenance, checks the experimental masked graph wiring offline and
seals an inspection report with unresolved provider/GPU/Candidate
governance blockers. The second requires the exact typed phrase
`REVIEW ONLY`, storing an ephemeral acknowledgement that
**never authorizes execution or reserves an attempt**.

The new C4A backend also includes a pure read-only protected
RGB pixel-comparison function for already-existing disposable
external PNGs. It rejects non-current C2 masks, mismatched
dimensions and any attempt to treat results inside the active
CAP project as an external experiment. This cannot validate
live Qwen inference or correction semantics; it only measures
whether protected pixels changed in a supplied example output.
The managed XCIC provider is **not yet mask-compatible**.

Instructions beginning with launching `vscs`:
[C4A User Manual procedure](VSCS_User_Manual.md#f542-stage-c4a--mask-capable-provider-preparation-and-protected-pixel-audit)
and [C4A engineering acceptance plan](../F5_4_2_STAGE_C4A_MASK_PROVIDER_CONTRACT.md).

**Stage C3 remains accepted. Stage C4A and the matrix layout were
operator accepted on 2026-11-17 for offline preparation and
presentation only. Live Stage C4 generation, GPU execution and
Candidate 4's protected final Attempt 2/2 remain prohibited.**

## Stage C3 — Provider Mask Compatibility & Controlled Dry-Run (operator accepted 2026-11-16)

**Accepted as read-only, diagnostic-only capability on 2026-11-16.**
New F5.4.2 review controls **Inspect C3 Offline Provider Mask Dry-Run
(No Generation)** and **Probe Local ComfyUI C3 Node Schemas (GET Only)**
check source/C1/mask identity, managed Qwen graph limitations and
experimental F5.4.1B mask topology without writing or generating.
The optional probe is explicitly consented and limited to localhost
GET `/object_info` and `/system_stats`. Node presence does not
prove working inpainting, protected-pixel preservation or GPU fit.

The two currently saved C2 masks are `HISTORICAL` relative to
the resumed C2.1 ROI, and must remain ineligible for the current
C1 proposal. The managed Qwen correction builder does not support
a non-null mask path. **C3 grants no execution or registration
permissions; C4 is still locked.**

**Accepted evidence:** Ruff lint/format clean (1,695 files),
Mypy clean on 711 source files, focused tests `43 passed`,
full tests `2,862 passed, 1 skipped`. The operator verified an
offline in-memory graph diagnostic, then a consented GET-only
ComfyUI inventory that reported all three relevant mask node
classes and RTX 5060 Ti total VRAM ~15.9 GiB. The chosen
`1aa336f6...` mask remained `HISTORICAL` and not bound to
the current C1. The operator explicitly confirmed no Candidate,
CAP/Canon, saved report, C2 mask, C2.1 record, gallery or
attempt mutation, nor any correction job/output.

**Formal acceptance:** [C3 operator evidence](../F5_4_2_STAGE_C3_MASK_PROVIDER_DRY_RUN.md#formal-operator-acceptance-record--2026-11-16).
**C4 and all GPU mask generation remain blocked.**

Full Windows instructions starting with `vscs`:
[C3 operator workflow](VSCS_User_Manual.md#f542-stage-c3--local-provider-mask-compatibility-and-controlled-dry-run)
and [C3 engineering acceptance](../F5_4_2_STAGE_C3_MASK_PROVIDER_DRY_RUN.md).

## Stage C2.1 — Persistent Human-Review Sessions (operator accepted 2026-11-16)

**Accepted for read-only human-review persistence and mask inspection.** In the existing
F5.4.2 advisory review dialog, new C2.1 controls support
**Save Human Review Session**, **Refresh Saved Human Reviews** and
**Resume Selected Human Review**. Save creates a new immutable,
source-SHA/CAP-fingerprint-bound JSON review record under
`.metadata/human_visual_reviews` after the operator has committed
Stage B evidence. Resume replays fields through the Stage B contract,
restoring review status, observations, typed defect and normalized ROI.
Saved C1 SHA-256 is provenance only; ROI and mask confirmations reset.
An unsaved-session warning is shown on the dialog Close button.

**Find Masks for Current C1 Proposal** lists existing C2 mask evidence
with `CURRENT` or `HISTORICAL` labels and verifies file digests,
format, dimensions and binary pixels. Historical masks are not
automatically adopted. **Inspect Selected Existing Mask** never enables
ComfyUI, GPU, attempt reservations, Candidate registration or CAP/Canon
approval.

For exact activation commands, GUI navigation starting at `vscs`,
restart/resume evidence and negative tests, see
[Stage C2.1 User Manual](VSCS_User_Manual.md#f542-stage-c21--save-and-resume-human-correction-reviews)
and [engineering acceptance plan](../F5_4_2_STAGE_C2_1_PERSISTENT_HUMAN_REVIEW.md).

**Stage C2 remains accepted. Stage C2.1 was accepted 2026-11-16
after Ruff/Mypy checks, 73 focused tests, 2,857 full-suite passes
(1 Windows symlink skip), and an actual shutdown/restart/resume
operator test.** The saved `c21-4-d1aafcc27b2d4e098d835702542261c8.json`
session restored four reviewed fields and the exact ROI; the operator
confirmed the C1 SHA-256 reproduced and all Candidate/CAP/Canon/attempt
records remained unchanged. Both original C2 masks were listed as
historical and explicitly inspection-only. See
[formal acceptance evidence](../F5_4_2_STAGE_C2_1_PERSISTENT_HUMAN_REVIEW.md#formal-operator-acceptance-record--2026-11-16).
**Stages C3/C4 remain unauthorized.**

## Stage C2 formally accepted — 2026-11-15

**Operator accepted:** native-resolution interactive ROI selection, Stage B
evidence, sealed C1 advisory handoff, C2 red overlay and reviewed mask
construction; both evidence PNGs have matching stored/source SHA-256 checks.
The second mask's exact repeat save correctly displayed **Mask evidence
already exists; never overwrite**. The operator explicitly confirmed
Candidate 4, its evaluation, accepted CAP/Canon authority and governed
attempt counters remained unchanged. Two geometrically distinct mask
evidence versions exist and must both be preserved.

Read the [full operator acceptance and repeatable workflow](VSCS_User_Manual.md#formal-f542-stage-c2-and-interactive-roi-acceptance--2026-11-15)
and [engineering acceptance record](../F5_4_2_STAGE_C2_HUMAN_REVIEWED_MASK_EVIDENCE.md#formal-operator-acceptance-record--2026-11-15).

**Next engineering gate:** govern persistence/resumption of Stage B/C1
human review sessions and explicit selection between existing masks.
**C3/C4 are not accepted or authorized**; no ComfyUI GPU corrections,
new Candidate registration, protected attempt reservation or CAP/Canon
promotion follows from Stage C2 acceptance.

## Interactive ROI PNG loading correction — 2026-11-14

The surfaced Windows error identified a PySide6 `QPixmap.loadFromData`
overload failure with binary source bytes in the exception message.
The source selector now opens the SHA-bound PNG by verified file path,
checks its digest again after loading, and blocks stale/invalid images.
Future unexpected Qt exception messages are sanitized to avoid dumping
image bytes. Regression cases were added; **Windows lint/tests and real
UI acceptance remain pending**. Follow the
[controlled operator retest](VSCS_User_Manual.md#f542-c2--interactive-source-image-roi-selection-implementation-candidate)
without another paid semantic evaluation or mask save.

## ROI selector silent-click diagnostic — 2026-11-14

The initial Windows UI test reported no visible action from **Select ROI on
Source Image (No Generation)**. The handler now catches unexpected Qt/Python
exceptions, displays an **ROI Selection Failed** message, and writes a traceback
to the application logger. This is a diagnostic fix, **not yet confirmed to
resolve the underlying runtime problem**. Pull the latest branch, restart VSCS,
reopen the existing saved review without a paid request, repeat the click and
capture the dialog or error. See [controlled troubleshooting](VSCS_User_Manual.md#f542-c2--interactive-source-image-roi-selection-implementation-candidate).
Stage C1/C2 acceptance must remain paused until the selector operates correctly.

## Interactive source-image ROI selection — F5.4.2 C2 (2026-11-14)

**Code implemented; Windows and UI acceptance pending.** The Stage B
normalized ROI field is now **read-only**. Press **Select ROI on Source Image
(No Generation)** to open a 100%-pixel-resolution, scrollable Candidate preview.
Drag the red rectangle around the actual defect, check the pixel and normalized
coordinates, then press **Apply Selected ROI (No Generation)**. This is an
uncommitted proposal until **Inspect Stage B Evidence / ROI (No Generation)**.
Cancel does nothing. The Candidate source hash is revalidated before display
and application. Pixel-edge conversion is made stable against floating point
rounding, avoiding an extra row or column in a later mask.

Use the [fully controlled VSCS-launch-to-ROI test](VSCS_User_Manual.md#f542-c2--interactive-source-image-roi-selection-implementation-candidate)
before accepting this change. The procedure includes the saved (non-billable)
AI review, exact sidebar and CAP gallery route, a cancellation negative test,
field isolation, screenshots and source/CAP/attempt non-mutation confirmation.
**The ROI selector cannot approve a mask or generate an image.**

## Saved Candidate AI review reuse — no repeat charge (2026-11-14)

**Implementation added; Windows/UI validation pending.** In **Canonical Profiles
→ Edit Selected → Canonical Reference Gallery**, select the existing reviewed
supplementary image Candidate and choose **Open Saved Candidate Review…**.
This new control opens the previously saved AI semantic-quality report and
F5.4.2 Stage B/C1/C2 review UI **without running OpenAI, rerunning CIEE,
consuming attempts or generating**. It checks the current source-image SHA,
CAP fingerprints, reviewed requirements and report metadata; stale or missing
reports fail closed. The AI result persists, while Stage B field findings and
C1 proposals remain in-memory per dialog session.

For complete preflight, **VSCS startup**, exact navigation, expected output,
negative tests, and non-mutation acceptance use
[Controlled UI test F5.4.2-SAVED-01](VSCS_User_Manual.md#f542--reopen-saved-candidate-review-without-repeating-paid-ai-analysis-new-workflow).
Never click **Review Visual Candidate… → Yes** merely to access the saved
review; that invokes an additional billable vision evaluation.

## Mandatory feature documentation and controlled UI acceptance (2026-11-14)

Every implemented functionality change must update **this index** and the
[VSCS User Manual](VSCS_User_Manual.md) on the same GitHub development
branch. In particular, C2 now has a complete numbered procedure starting
from the installed `vscs` startup command, through active project verification,
Canonical Profiles and the Candidate Quality dialog, Stage B/C1 review, mask
overlay, explicit operator confirmation, mask evidence save, duplicate-write
rejection and source/CAP/attempt non-mutation checks.

**Current phase:** F5.4.2 Stage A, B and C1 are accepted; **C2 is code
implemented but awaits operator UI acceptance**, with C3/C4 still gated.
Read the [F5.4.2 controlled launch-to-C2 procedure](VSCS_User_Manual.md#f542-stage-b-c1-and-c2--controlled-visual-correction-operator-guide-2026-11-14).
The C2 code is governed by [its detailed engineering contract](../F5_4_2_STAGE_C2_HUMAN_REVIEWED_MASK_EVIDENCE.md).

**Required shape of every future UI test:** branch and preflight → application
launch → confirm active project and Candidate identity → exact sidebar/menu
navigation → named controls and values → expected result after each action →
evidence capture → stop/abort rules → non-mutation audit → explicit operator
acceptance. Never infer a saved-report viewer from the existing button to start
a fresh potentially billable evaluation. If no safe path exists, stop and
document the missing control rather than asking for an unauthorized API call.

## Known verified current path for B.5.22

`B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` → `STORY-001` Approved → Story Analysis complete → **Planning Proposals generated** (1 Episode + 1 Scene, no authority yet) → **Review Proposals…** → review/accept → **Compile Accepted…** → inspect actual **Production Planning** Episode/Scene records.

Next: Shot Proposals, review/accept/compile, register and bind assets, CAP context/queue/review, reviewed Draft CAP save, project close/reopen and provenance/status check. Each stage is a separate acceptance checkpoint. Do not modify `B5_19A_ACCEPTANCE`.

## B.5.26F F5 operator procedures — updated 2026-11-10

Read [VSCS User Manual — B.5.26F, F5.0–F5.3](VSCS_User_Manual.md#b526f--qwen-image-editing-f5-hardware-tests-and-gpu-memory-release-operator-procedure) for the **mandatory numbered procedure** when creating a fresh disposable Candidate lineage, running dual-workflow inspection, checking F5 hardware readiness, releasing ComfyUI GPU cache and conducting the first controlled source-conditioned Qwen edit.

**Operator-verified:** F5.1 and F5.2 code validated with **2,681 passed, 1 Windows symlink skip**; release button sent one accepted local `/free` request while idle; refreshed F5 readiness showed **14,174 MiB free of 16,311 MiB**, with Qwen nodes/model choices available. **Still pending:** genuine local Qwen GPU inference, new Candidate registration and visual quality acceptance.

The old `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` Engineering Control Room source **Candidate 2 is at attempt 2/2**, so do not use it for initial F5.3 hardware qualification. The manual now describes how to establish an **independent disposable project, genuine approved Draft CAP, source Candidate and saved failed semantic report** without fabricating evidence. Screens not yet walked end to end are marked as checkpoints. The paid semantic review requires separate cost approval.

**Mandatory documentation contract:** Every future recommendation implying action by the operator must provide a numbered, UI-accurate, reproducible step-by-step procedure, explicit preconditions, isolation, expected responses, evidence, stop/retry rules and separate acceptance gates. Update this index and the User Manual in the **same development phase and GitHub branch as the feature**. Do not present a mock-test pass or read-only preflight as real GPU acceptance.


## Governed revision of existing Draft CAPs — development update

The existing CAP Batch **Discover Shot Assets** dropdown excludes assets
already holding a structured CAP. The new separate **Existing Draft CAPs**
selector and **Edit Existing Draft CAP…** dialog enable a review-controlled
revision of **one Deferred/Rejected field**, preserving all accepted field
decisions and failing stale or approved database writes.

See the numbered
[Diagnostic Console revision acceptance procedure](VSCS_User_Manual.md#b526f-f53-prerequisite--edit-existing-draft-cap-new-governed-revision-workflow).
**Development status:** committed; Windows regression and real UI acceptance
pending. Never infer that the Geometry blocker is cleared before the
actual saved Draft and subsequent Visual Identity inspection are verified.


## Automation-first existing Draft CAP revisions — correction (2026-11-10)

**The current Edit Existing Draft CAP workflow is an audited manual-review/persistence mechanism, not automated content generation.** It is **not accepted for F5.3 automated source preparation** until VSCS can propose the deferred Geometry field itself from governed Story and accepted CAP context. The operator must review and approve a generated, evidence-labelled proposal, rather than type/paste a replacement just to clear readiness. Explicit paid-provider consent, structured validation, cached provenance and governed one-field persistence are mandatory.

**Immediate operator action:** Cancel the open Diagnostic Console Geometry editor; leave Geometry **Defer**, preserve Materials/Components/Scale and Engineering Control Room Candidate 2 attempt 2/2. See [automation-first corrective procedure](VSCS_User_Manual.md#vscs-automation-principle--correction-to-f53-acceptance).


## Automated existing Draft CAP field proposals — implementation update

The former manual Geometry-entry route is superseded by **Generate / Regenerate Field Proposal (AI — Paid)** in the existing Draft CAP editor. The operator reviews automatically generated, source-grounded fields, which are **read-only** in the dialog. The separate **Load Latest Cached Field Proposal (No AI Charge)** button reopens a completed proposal without another provider call; **Reject Generated Proposal (Keep Draft)** clears the selection without changing the CAP. Saving still requires a separate reviewed Draft-only confirmation.

[Read the full numbered operator acceptance and safe paid-provider test procedure](VSCS_User_Manual.md#b526f--automated-existing-draft-cap-field-regeneration-operator-procedure).

**Status:** Committed to GitHub and **not yet operator-accepted**. Ruff/Mypy/full regression and UI checks are required before initiating a paid test. The Diagnostic Console Geometry is still deferred; no automatically generated CAP value has been accepted yet. The Engineering Control Room Candidate 2 attempt **2/2** remains out of scope.


## F5.3 — Isolated Qwen GPU acceptance (outside CAP)

**Implemented, not yet locally validated:** `python -m vscs.application.caps.qwen_f53_isolated_acceptance` supports offline **--prepare** (copy disposable source image, write bounded single-job Qwen queue and graph in an external directory) and explicitly confirmed **--execute** (one real source-conditioned ComfyUI GPU request). It does not import or call CAP registration, CAP quality report or guided correction-attempt journal. The actual GPU test has **not yet been run** and no acceptance can be claimed from mocked pytest.

See [F5.3 isolated managed Qwen GPU acceptance — numbered operator instructions](VSCS_User_Manual.md#b526f-f53--isolated-managed-qwen-gpu-acceptance-no-cap-correction).

**Do not change the existing Diagnostic Console Candidate 3 or its genuine `HUMAN_REVIEW_REQUIRED` semantic report; do not spend the Engineering Control Room Candidate 2 attempt 2/2.** The test uses an exact byte-for-byte **copy** of Candidate 3 in a new directory **outside** the VSCS project, with a separate output. GPU inference requires independent operator confirmation and must follow successful Ruff/Mypy/pytest acceptance.


## Required documentation for each UI action

| Item | Requirement |
|---|---|
| UI location | Navigation path, actual control label and screenshot |
| Preconditions | Project, Story/Shot/asset states and provider configuration |
| Effect | Read-only/proposal/Draft/Canon/governed/paid authority level |
| Result | Actual data path/record and expected status |
| Failure | Error text, underlying cause and safe recovery |
| Verification | Automated test ID and actual operator screenshot |
| Progress | Whether operation shows Running, provider, elapsed time, success/failure |
| Source status | UI verified / code confirmed / planned / not yet evidenced |

When a feature changes, modify the User Manual in the **same GitHub branch** as the code, then update applicable help UI and screenshots after local operator acceptance.

## Manual completion tracker

- [x] Project lifecycle basics — UI verified
- [x] Story source, metadata, analysis, approval — UI verified
- [x] Planning Proposal generation and proposal-vs-authority distinction — UI verified
- [x] Story Automation actions inventory — code confirmed
- [x] CAP batch read-only discovery and caching — prior operator UI verified
- [x] Disk-backed Draft CAP durability — automated integration verified
- [x] Proposal review/accept/compile — UI verified for one Episode and one Scene, no blockers
- [ ] Shot proposal review → governed Shot plan — awaiting current operator UI walkthrough
- [ ] Actual desktop Draft CAP save/reopen — awaiting current operator UI walkthrough
- [ ] Asset and reference canonical approval
- [ ] Provider selection, internal/hybrid/external generation
- [ ] Production Task / H3 readiness / scheduling
- [ ] Generated media, Episode Assembly and Post-production
- [ ] Project preferences, export, backup/restore, diagnostics
- [ ] Complete Automation progress indicator implementation — shared Planning/Shot runner committed, local acceptance pending; other actions outstanding
- [x] F5.1 dual-workflow and F5.2 ComfyUI memory-release operator guidance — documented and UI observed
- [x] Existing Draft CAP guarded manual-review persistence — 2,695 passed, 1 skipped baseline
- [x] Automated existing Draft field generation/cache UI — Diagnostic Console Geometry proposal recovered without additional provider charge and saved in governed Draft; Visual Identity READY, operator observed
- [x] F5.3 isolated one-shot Qwen GPU inference — RTX 5060 Ti actual run completed 2026-11-10: 1392 × 752 PNG, 371.54 s, verified output SHA-256; independent CAP isolation audit and visual quality comparison pending
- [ ] F5.4.1B Isolated Mask-Aware Qwen Workflow Qualification — separate experimental masked graph, external ROI/mask preparation, one-shot guarded ComfyUI test runner and pixel-preservation audit committed; Windows regression, node compatibility and real GPU/semantic acceptance pending
- [ ] F5.4.1 Qwen Spatial Edit Fidelity — read-only managed graph/PNG diagnostic and fail-closed degraded final attempt gate committed; local regression/UI acceptance pending; genuine masked spatial editing NOT YET IMPLEMENTED
- [ ] F5.4 governed human-review correction — implementation committed: immutable reviewer disposition for saved HUMAN_REVIEW_REQUIRED reports, accepted-field scope, sealed worker check and tighter Qwen edit prompt; local regression and UI acceptance pending
- [ ] Context-sensitive Help integration in VSCS

**No part of this index lifts the H3 live-execution hold or authorises paid provider work without explicit operator action.**

## Latest operator checkpoint — 2026-11-04

The `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` Episode and Scene both show Ready and 0:35 runtime, with 0:00 Scene budget remaining. Navigation relabelled in GitHub (Story → Episode Planner, top-level Production Packages) and approved by operator, awaiting local quality gates. Shared progress runner for Planning/Shot proposal generation committed, awaiting targeted and full regression. **Do not rerun Planning Proposals to test progress; it could overwrite accepted proposal records.** Run Shot Proposals once only after local validation, then inspect resulting proposal IDs/durations before human acceptance.

**Automation UX scope update:** shared progress is now committed for six Story proposal-generation actions; SQLite-linked Resolve Assets and synchronous Review Gaps are not migrated. Local acceptance is pending.

## F5.3 confirmed hardware inference — 2026-11-10

The operator completed the **first real RTX 5060 Ti 16 GB source-conditioned Qwen Image Edit run** using the external `D:\VSCS_QWEN_F53_ACCEPTANCE\run_001` bundle. `GPU_OUTPUT_VERIFIED_NO_CAP_CHANGES` was reported, output **1392 × 752**, runtime **371.54 s**, checksum `59832d36eaa59fe3746e91ca29639e2ab2361122b5771607e91692e75d696778`; external bundle includes the reservation and result evidence. Post-run GPU allocation was **13,018 MiB** of **16,311 MiB**, but **peak was not measured**. The implementation reports no Candidate registration, Canon approval or correction attempt. Independent GUI persistence audit and visual-quality assessment remain outstanding; Candidate 3's original semantic decision remains `HUMAN_REVIEW_REQUIRED` and cannot be rewritten. **Never rerun `run_001`.** See [F5.3 hardware acceptance evidence and non-generative next steps](VSCS_User_Manual.md#b526f-f53--real-rtx-5060-ti-hardware-acceptance-evidence-2026-11-10).

## F5.4 governance and edit fidelity — 2026-11-10

F5.4 is committed but **not locally validated**. It adds **Record Human Correction From Saved Review…** to the Canonical Reference Editor (no new OpenAI charge), allowing a named reviewer to select exactly **one already accepted Draft CAP field** and save an immutable discrepancy finding associated with the original Candidate image and semantic-report checksums. It does **not** rewrite the original `HUMAN_REVIEW_REQUIRED` report, approve the Candidate or generate an image. The existing **Correct From Saved Review…** route then verifies that disposition as an independent correction authority while retaining the two-attempt cap and current CAP/Candidate checks. Managed Qwen Image Edit receives tighter accepted-field-specific edit and source-preservation instructions; the worker rechecks the reviewer record hash before and after the real GPU run. The original F5.3 external GPU success remains a separate milestone; these F5.4 behaviors require Ruff, Mypy, pytest and guarded UI review before any new inference. See [F5.4 User Manual](VSCS_User_Manual.md#b526f-f54--governed-human-review-correction-and-qwen-edit-fidelity).

## F5.4.1 spatial fidelity and final-attempt protection

Candidate 4's real semantic review returned `REGENERATE_RECOMMENDED` with semantic **81 (from 88)** and design consistency **68 (from 75)**; the raised dial remained unresolved. The existing Qwen managed graph has **KSampler denoise=1.0**, source-image conditioning but **no validated region mask/inpainting input**. F5.4.1 commits a **read-only** capability inspector, optional PNG-level difference diagnostics and a **degraded final-attempt safety guard**. In **Correct From Saved Review…** for Candidate 4, click **F5.4.1 Inspect Spatial Edit Fidelity (No Generation)**. If the final attempt is **2/2** and the prior evaluation reports declining effectiveness, both Generate controls are blocked. It does not spend an attempt or make an API call. Genuine region-controlled Qwen editing requires separate workflow development and isolated GPU qualification. See [the full F5.4.1 guide](VSCS_User_Manual.md#f541--qwen-spatial-edit-fidelity-first-guarded-capability-assessment).

## F5.4.1B isolated masked Qwen qualification

Implementation creates a **separate experimental** Qwen Image Edit graph using `LoadImageMask` → `SetLatentNoiseMask` → the existing KSampler, followed by **ImageCompositeMasked** against the original source. The second composite is necessary for exact protection outside the editable white mask. The **trusted managed graph remains unchanged**. External offline bundles contain `source.png`, `mask.png`, `experimental_masked_api.json` and `qualification_manifest.json`; no mask upload or GPU generation occurs at this step. A separate operator-authorised one-shot test runner checks local node schemas, models and bundle integrity, uploads the disposable mask to ComfyUI and preserves a reservation before possible GPU submission. It compares exact RGB pixels outside the mask after inference, but **does not prove the requested geometry was corrected**. It is not yet tested on Windows or accepted on GPU. The genuine Candidate 4 Attempt **2/2 remains disabled**. See [F5.4.1B step-by-step acceptance workflow](VSCS_User_Manual.md#f541b--isolated-mask-aware-qwen-workflow-qualification).

### F5.4.1B live qualification — 2026-11-11

The first **isolated** masked Qwen GPU run completed in external `run_002` (344.7 seconds; ComfyUI prompt `329001b5-e2b1-4e51-96f7-b8efcb1a08b3`). The saved qualification returned `SPATIAL_PIXEL_PRESERVATION_VERIFIED` and **0 changed RGB pixels outside the reviewed mask**. The produced dial still looks **raised rather than visibly recessed**, so **geometry-edit fidelity is not accepted**. No CAP registration, Canon approval, or governed Attempt 2/2 consumption occurred. Preserve the existing experimental bundle. See the full evidence table and disposition in [VSCS User Manual](VSCS_User_Manual.md#f541b--first-real-isolated-mask-aware-gpu-qualification-evidence-2026-11-11).

## F5.4.1C — Geometry-aware masked Qwen qualification

Following the first isolated masked Qwen GPU test, pixel preservation **passed** (zero outside-mask changed pixels), but the rotary dial remained visibly **raised**. F5.4.1C introduces a separately SHA-bound **recessed-dial geometry intent**, an external-only `run_003` preparation workflow, an operator-only dial context crop and independent measurements of changes **inside** the mask. The isolated Qwen GPU runner uses the new intent only after verifying its reviewed prompt, source/mask hashes and context provenance. Any in-mask change is **not** proof of a recessed dial; geometry acceptance still requires visual review. **Code committed; local static/pytest and new GPU tests pending.** The trusted graph, `run_002`, Candidate 4 and final governed Attempt 2/2 stay unchanged. See [F5.4.1C operator stages](VSCS_User_Manual.md#f541c--geometry-aware-masked-qwen-correction-isolated-qualification).


### F5.4.1C first isolated geometry-aware output — 2026-11-12

The `run_003` geometry-aware masked Qwen output **preserved all 1,039,784 outside-mask pixels** (0 changes) and changed **6,581/7,000 pixels inside** the mask (94.0143%). Visual review shows a recessed circular **well but no visible rotary dial within it**, so **complete geometry fidelity remains unaccepted**. Preserve `run_003`, its history and all CAP records; do not consume Candidate 4 final Attempt 2/2. See [F5.4.1C evidence and disposition](VSCS_User_Manual.md#f541c--first-real-geometry-aware-masked-gpu-output-2026-11-12).


### F5.4.1D reusable geometry correction (foundation)

The next stage is intentionally **generalised**, not another unlimited rotary-dial experiment. Following the F5.4.1C result (recess present, dial absent), the new offline `geometry_correction_policy.py` classifies that state as a `missing_component` defect and plans `reconstruct_component → verify_design`. It also defines reusable failure categories for merged objects, wrong count/placement/proportions/materials and unreviewed features; hashes reviewed source/mask evidence; requires outside-mask preservation and explicit review; and enforces **one** new disposable GPU trial in the plan. The planning module cannot authorize GPU execution, approve Canon, register a CAP Candidate or consume Attempt 2/2. **The generic policy is not yet connected to automated production or source-bound reconstructive inference.** See [F5.4.1D operator and engineering policy](VSCS_User_Manual.md#f541d--reusable-staged-visual-geometry-correction-policy-implementation-foundation).


### F5.4.1D final isolated reconstruction preparation (code committed)

The generic F5.4.1D policy passed **2,777 tests, 1 Windows symlink skip**, with clean Ruff/Mypy. The follow-on implementation creates **external `run_004`** directly from the verified output of completed F5.4.1C `run_003`, using a **smaller mask constrained to the prior cavity** and sealed `inset_dial_intent.json` / `geometry_repair_plan.json`. The one-shot isolated worker checks parent output and result SHA, mask/source hashes, generic defect classification (`missing_component`) and the one-trial limit, while leaving all CAP and earlier external evidence untouched. **This follow-on source-linked capability has not yet passed local regression or real GPU acceptance.** Do not execute GPU inference before the reviewed mask and separate readiness test. See [F5.4.1D one-shot run_004 operator procedure](VSCS_User_Manual.md#f541d--single-source-linked-inset-dial-reconstruction-experiment-implementation-validation-pending).


### F5.4.1D final trial disposition — 2026-11-12

The one permitted isolated `run_004` Qwen GPU reconstruction finished (353.14 seconds; prompt `a37e8035-b2e5-4e74-9858-2384a7bb8b88`) with **0 outside-mask pixels changed**. A previously absent rotary dial is now visible in the target cavity, but close review does **not** reliably confirm that its top lies below the shelf plane: the outer grooved rim still looks raised. **Partial component recovery, final geometry NOT accepted.** Machine semantic/geometry acceptance remains `null`. The agreed dial-specific GPU investigation is **closed**; no extra retry, CAP registration, Canon approval, or governed Attempt 2/2 release. Next focus is integration of the reusable defect-stage, mask-preservation and mandatory-feature review into general VSCS Candidate production. See [final F5.4.1D evidence](VSCS_User_Manual.md#f541d--final-isolated-source-linked-inset-dial-gpu-result-2026-11-12).


### F5.4.2 generalized Candidate visual correction — Stage A

The operator has **visually approved the final isolated F5.4.1D `run_004` illustration** as acceptable for the experiment. This is **human advisory visual acceptance**, not CAP registration, Canon/MASTER approval, semantic auto-pass or release of Candidate 4 Attempt 2/2. The dial-specific GPU trials are closed. F5.4.2 Stage A introduces `general_visual_correction_triage.py` plus **F5.4.2 Review General Visual Correction (No Generation)…** in the existing Candidate Quality Review UI. Every reviewed Draft CAP field appears as an **unverified mandatory visual check**; an operator can select an accepted field and defect category, describe the visible discrepancy and inspect the deterministic correction stage sequence, without a new API call or any generation/approval. The existing source-provenance and final-attempt guards remain unchanged. **Implementation committed; local Ruff/Mypy/pytest/UI acceptance pending.** Full automated pixel-to-defect attribution, mask suggestion and controlled corrected-Candidate generation remain later stages. See [F5.4.2 operator workflow](VSCS_User_Manual.md#f542--generalized-visual-correction-integration-stage-a-candidate-review-first-triage).

### F5.4.2 Stage A operator acceptance — 2026-11-12

Software validation **2,800 passed, 1 skipped**, Ruff/Mypy clean. UI screenshot confirms the Candidate review shows four reviewed fields as unverified, separates advisory semantic findings, and routes operator-selected `components` + `missing_component` to `reconstruct_component -> verify_design` with no generation action. **Stage A accepted** for visible workflow; no independent CAP non-mutation audit was supplied. Candidate 4's historic report remains distinct from visually approved external `run_004`. Candidate 4 governed final Attempt 2/2 remains protected. See [Stage A acceptance record](VSCS_User_Manual.md#f542-stage-a--operator-ui-acceptance-evidence-2026-11-12).

# Issue #61 Stage B.2 — viewpoint qualification

The [Stage B.2 engineering/operator runbook](../engineering/Issue_61_Stage_B2_Deterministic_Viewpoint_Qualification.md)
documents isolated derived-reference prompts and the read-only evaluation of
ComfyUI's Qwen multiple-angle camera workflow. The audit never authorises
generation, modification of approved MASTER assets or automated reference
approval. The original managed Qwen v2.1 workflow remains unchanged.

### Issue #61 Stage B.2C — camera workflow preflight

The [offline multiple-angle binding runbook](../engineering/Issue_61_Stage_B2C_Multiple_Angle_Offline_Binding.md)
documents provisional cardinal camera settings, locked MASTER source-binding
checks, required node/model evidence, and the explicit no-GPU boundary.
The compiled draft graph is not executable or production-approved.

### Issue #61 Stage B.2D — offline provider compatibility

The [provider compatibility preflight runbook](../engineering/Issue_61_Stage_B2D_Provider_Compatibility_Preflight.md)
explains how to compare the reviewed API workflow with a saved ComfyUI
`/object_info` snapshot, interpret missing node interfaces and model selectors,
and preserve the MASTER/candidate audit boundary. Results do not authorise GPU
generation. Camera calibration and VRAM fit remain operator qualification gates.

Stage B.2D.1 refines this report for dynamic `ComfySwitchNode` branches and the
intentional pending MASTER source marker. Mixed/unresolved switch types remain
blocking; the marker is reported as unresolved binding, not a missing model.

### Issue #61 Stage B.2E — MASTER runtime qualification readiness

The [Stage B.2E readiness runbook](../engineering/Issue_61_Stage_B2E_MASTER_Runtime_Readiness.md)
describes governed MASTER hash/authority rechecks, unique non-overwriting
queue/output planning and the explicit execution stop gates. Plans exist only
in memory and do not create candidates, stage queue files or run ComfyUI.

### Issue #61 Stage B.2F — offline execution safeguard preparation

The [Stage B.2F staging runbook](../engineering/Issue_61_Stage_B2F_Execution_Safeguards.md)
covers explicit offline-only staging consent, exclusive queue/manifest creation,
restart inspection, cancellation records and failure handling. Do not use the
protected disposable GPU project for staging tests: pytest creates disposable
fixtures. No ComfyUI submission or generated Candidate is authorised.
