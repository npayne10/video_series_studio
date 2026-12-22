# VSCS — End-to-End Episode Production Runbook

**Version:** 1.2 — 2026-12-22  
**Status:** Code-verified operator sequence; Windows AP2 controlled single-Shot acceptance completed 2026-12-21. Multi-Shot, dialogue and completed commercial export remain pending. CU-01–CU-03 audit planning does not change the production gate sequence.  
**Owner:** Neill Payne.  
**Use:** Start here for each Episode. The [MASTER delivery backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) determines which work package is active; this runbook determines the **required in-app order**. Historical UI and architecture documents do not waive current readiness gates.

**CU parallel audit:** The read-only [runtime inventory](VSCS_User_Manual.md#cu-01--read-only-runtime-ui-inventory-audit-not-a-production-step) is not a production prerequisite. Continue with the current operator path; capture project-dependent labels/screens as encountered without performing extra paid, generation, migration, approval or assembly operations. CU-04 onward require separate implementation approval.

## Quick route — complete these gates in order

| # | Where in VSCS | Operator checkpoint | Required result before continuing |
|---|---|---|---|
| 1 | Project / Story | Open correct project, create/import Story; analyse; human-review and approve source | Current approved Story, stable IDs and intended Episode scope |
| 2 | Story → Automation, where applicable | Review/accept Episode, Scene, Shot proposals and **compile accepted proposals** | Persisted governed Episode/Scene/Shot plans; proposal-only success is insufficient |
| 3 | Story → Episode Planner → Scene Planner… → Shot Planner… | Select Episode, Scene and each Shot; inspect budgets, duration, continuity and **Mark Ready** | Current Ready Episode, Scene and Shot(s) |
| 4 | Shot Planner → **Asset Resolver… → Production Preparation** | Assess shot-driven requirements; review classifications/viewpoints, register required MASTERs, inspect references, prioritize correction/reuse; then return to Asset Resolver and complete actual authority | Current advisory review evidence and no unresolved/Draft/stale **visible** bindings; approved Asset + CAP + references for every visible binding |
| 5 | Shot Planner → **Camera Planner…** | Review suggested camera plan, edit, **Mark Ready** | Current Ready Camera Plan; Asset Resolver must already be ready |
| 6 | Shot Planner → **Lighting Planner…** | Review/prepare light, time and continuity; **Mark Ready** | Current Ready Lighting Plan, no stale upstream authority |
| 7 | Shot Planner → **Environment Planner…** | Review physical conditions/setting; **Mark Ready** | Current Ready Environment Plan |
| 8 | Shot Planner → **Planning Review…** | **Start Review**, inspect all checks, notes, **Approve Planning** | All planning checks Ready; current approved review and integrated renderer-neutral planning package |
| 9 | **Production Packages** workspace | Complete **Action & Performance**, **Assets**, **Universal Description**, **Provider Output**, **Production Review** tabs | Current compiled package and explicit **Approve for Production**; no stale tab or provider draft |
| 10 | Same workspace → **Production Tasks** | Compile Tasks, refresh readiness and check Shot/authority scope | Correct READY video ProductionTask; no obsolete task or false-ready marker |
| 11 | Same workspace → **Scheduling** (if queue-backed) | Register/select resource, refresh, create revision, review and **Approve Schedule**, **Compile Approved Queue** | Governed queue for the intended job; distinguish this from H3's separate direct-orchestration launch |
| 12 | **Production Execution** (queue-backed) or **Production Packages → Production Tasks → H3 qualification** (direct H3) | Select current task and applicable provider/profile; compile/validate exact inputs and verify route-specific readiness | READY with correct plan, required keyframes, current refs and resource; **no job yet** |
| 13 | Same applicable route — separately authorized | One-use confirmation, run one real GPU job, reconcile job/output/recovery | Actual playable video, frame count/duration/provenance verified |
| 14 | **Generated Media** | Technical validation, **Submit for Review**, independent human **Approve**, **Select** | Approved, selected Shot-scoped GeneratedMedia; no candidate automatically approved |
| 15 | **Production Packages → Production Tasks → Task workflow → Episode / Video Shots Complete…** (AP2 compatible full-Shot scope); **Episode Assembly** for draft/timeline inspection | Verify complete governed Shot set and selected media, independently review continuity, publish immutable timeline, separately authorize CPU assembly and final visual QC; use existing timeline inspection when needed | Persisted scoped qualification and verified output; multi-Shot AP3 and mastering remain pending until demonstrated |
| 16 | Post-Production / audio and delivery stages | Voice/dialogue, lip-sync where applicable, sound/mix, QC, final export | Reviewed synchronized mastered episode; do not treat architecture-only features as implemented |

**Execution rule:** Repeat steps 3–14 **per Shot** as appropriate; do not assume an Episode's one Ready Shot means the entire Episode is Ready. Refresh downstream artifacts whenever their upstream Shot/Asset/CAP/Camera/Lighting/Environment contracts change. Buttons disabled by policy are a signal to inspect the predecessor, **not** to bypass validation.

## A. Start a real Episode

**AP2 specialist integration:** After accepting proposals and compiling the structure, create suggested specialist drafts from the governed Shot. The compilation authority map links automation targets to their governed Shot IDs. An existing draft is not automatically replaced; inspect it, and only discard an unapproved obsolete test draft with operator confirmation before creating a new suggested draft. Verify transferred fields and current dependencies before Mark Ready. Continuity retains the governed package identities and asset-state checks. No new AI request is required.

**AP2 Performance review:** A silent Shot must carry empty `spoken_content`. For an existing Proposed explicit no-dialogue placeholder backed by the current Shot, use **Normalize No Speech (Offline)…** in Automation Proposal Review, enter the operator and confirm. Inspect the corrected proposal before marking Reviewed and Accepting. No regeneration or GPU job is needed.

**AP2 hardware observation:** On desktop startup, VSCS observes local NVIDIA and configured ComfyUI hardware independently of the project. In Settings → Production Renderer, click **Refresh Hardware** after starting ComfyUI; confirm both inventories and observation time. This is read-only and advisory. Unknown hardware does not block provider-neutral planning; verify the selected provider's live execution readiness before any separately authorized generation. Do not re-plan a Ready Shot because its earlier hardware snapshot was absent.

1. Start VSCS and open the intended project. Confirm project path, Story title, Episode ID and whether you are in a disposable test project or genuine production. Preserve existing audit and approved-media history.
2. In **Story → Workspace / Story Definition**, create/import and analyse the Story. In the resulting **Story Analysis** window, click **Review AI Entities**; inspect each proposed production entity and use **Approve Candidate** or **Reject Candidate** as appropriate. Approval of a new entity creates a Draft asset, not production authority. Verify review counts, close the entity dialog, click **Validate Story**, inspect graph integrity and diagnostics, then close Story Analysis. In Story Workspace verify Analysed, complete metadata and Ready to approve: Yes; click **Approve** and confirm Approved. See [detailed Story walkthrough](VSCS_User_Manual.md#321-review-ai-entities-and-validate-the-story-ap1-operator-walkthrough). When automation reports planning proposals created, **human-review and compile** accepted proposals into actual plans; no amount of proposal review makes a persisted Shot by itself.
3. In **Story → Episode Planner**, select the correct Episode and inspect duration/Ready/current. Open **Scene Planner…**, verify the Scene's allotted duration and Ready state, then **Shot Planner…** and inspect the individual Shot's duration, framing, continuity and Ready state. If any plan is Draft or stale, resolve it at its owning editor first.

## B. Asset Resolver and Production Preparation

### B.0 Prepare references before binding readiness

Open **Asset Resolver → Production Preparation** and follow the [current Production Preparation operator workflow](VSCS_User_Manual.md#current-operator-workflow--production-preparation-w26w27): enter reviewer, Assess / Refresh, resolve classifications, review shot-specific viewpoint attribution, investigate missing MASTER coverage, register approved images from Assets, and finish planning/reference edits before visual assessments. Use cache-first/manual review; paid AI is optional and requires explicit consent. Use **Generate required shot view…** where supported for a missing reviewed shot orientation, with one-job consent. Compare the resulting Supplementary Candidate to the locked MASTER, use the gallery **Approve** action if justified, then refresh Production Preparation and review the actual shot suitability. The older local Candidate review/correction controls are not part of this route. Select by Asset + Shot + View, not row number; a console MASTER review is distinct from its front-left review even when using the same file. Confirm the actual selected row transitions as expected. P4 is advisory only; continue with the actual binding readiness procedure below. Issue #67 has an offline prompt/evidence preparation increment under qualification: Canonical Profiles → Prepare Visual Identity… → Prepare OpenAI MASTER Prompt (Offline)…; see the User Manual. The practical [OpenAI MASTER Candidate Workflow](VSCS_User_Manual.md#issue-67--openai-master-candidate-workflow-pending-qualification) is implemented pending qualification; do not execute a paid trial before separate authorization and consolidated CI/Windows checks. Existing manual import remains supported. Current status is maintained exclusively in the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md).


**CAP preparation update (W2.4):** Before resolving visible assets, open **Canonical Profiles → CAP → Edit Selected → Structured Production Knowledge → Prepare from Reviewed CAP (Offline)…**. Review the proposed Visual Identity and Production Notes together with Facts, Capabilities and Constraints. Accept the proposal and then **Save** the CAP. Existing text is preserved; unresolved/deferred design decisions remain non-authoritative. Follow the [full W2.4 procedure](../engineering/Issue_61_W2_4_Automated_CAP_Guidance_Completion.md) for CAP-PRP-001 and CAP-LOC-001.

Open **Shot Planner → Asset Resolver…** for the selected Shot. The upper summary distinguishes (a) actual production-ready visible bindings, (b) unresolved/Draft/stale visible bindings and (c) independently reviewed **nonvisual** requirements. Press **Analyze Requirements** to review suggested canonical mappings; these are advisory. Each mapping must be evaluated on its own current Shot evidence.

1. For each **visible physical asset**, select its row and **Edit** if enabled. Confirm production role, category, requirement, project asset and the **Current resolution** diagnostic. Save correct mapping as Draft. *Merely* matching a CAP ID or seeing `Partial` in the table is **not** production-ready.
2. For every visible requirement, VSCS resolves an **approved Asset**, approved CAP and governed references; check and correct the originating **Assets / Canonical Profiles** records if the diagnostic is Partial, missing, changed or not approved. The default remains strict canonical references. For an explicitly cinematic Shot, the Draft binding editor now offers **Use human-accepted cinematic views for video (not canonical approval)**; this uses only fresh, human-reviewed cinematic references and still requires approved Asset/CAP and production readiness. Preserve locked MASTER authority. A human may approve valid canonical references under their own governance, but must never approve or invent unseen geometry merely to clear a dependency. [W2.3 acceptance procedure](../engineering/Issue_61_W2_3_Cinematic_CAP_Asset_Resolver_Integration.md).
3. Use **Review Visibility…** only for genuinely off-screen viewpoint instructions or surrounding setting context. Review actual Shot evidence, enter a reason and check the operator confirmation. This is a specific nonvisual classification, **not** a shortcut for a visible prop. Reopen if the Shot changes or the stored evidence becomes stale.
4. For each eligible **visible** Draft binding, use **Mark Ready** only when the required authority is genuinely Resolved/current. Do not create duplicate requirements to mask an unresolved one. After every change, **Refresh/reopen** and record summary counts and blockers.
5. Only proceed when **no required visible binding remains unresolved/Draft/stale** and the downstream Camera Planner permits readiness. Reviewed nonvisual entries may remain counted separately, without pretending that they are approved visible asset references.

**Historical CAP-PRP-002 first-shot checkpoint (2026-11-26 screenshot; not current status):** five declared bindings; **zero production-ready**, **three unresolved/Draft/stale**, **two reviewed nonvisual**. Visible physical assets are `CAP-LOC-001` (engineering bay), `CAP-PRP-002` (diagnostic console) and `CAP-PRP-001` (maintenance workstation); all show `Partial`/Draft. `CAP-SHP-001` is reviewed *setting context*, `CAP-TEC-001` is reviewed *camera viewpoint*. These latter classifications are existing human-review evidence; don't reset them without reason. **This Shot is NOT ready to advance merely because its upstream Shot Plan says Ready.** Next operator action: inspect the **Current resolution** diagnostic for each of those three visible Draft rows and resolve the specific CAP/Asset/reference authority gaps.

## C. Camera, Lighting, Environment and Planning Review

1. Return to **Shot Planner → Camera Planner…**. For an absent plan choose **Create Suggested Draft** (or **Create Blank Draft**), review Shot size, angle, movement, lens, height, screen direction, composition, focus and continuity. Edit the Draft if needed. **Mark Ready** is only enabled when the upstream Shot **and** Asset requirements are Ready. The previous imperfect Left/Right orthographic images do not by themselves authorize bad camera/planning inputs; prioritize cinematic proof once scope is valid.
2. Open **Lighting Planner…**. Prepare its suggested/blank Draft; inspect lighting conditions and continuity, then **Mark Ready**. If a dependency is blocked or stale, return to the prior gate.
3. Open **Environment Planner…**. Prepare its suggested/blank Draft; inspect setting, atmosphere, time, surfaces, motion and hazards; **Mark Ready**. It consumes Lighting authority without redefining the lighting plan.
4. Open **Planning Review…**. Click **Start Review**, inspect each Planning Area / Result / Detail, record reviewer notes, **Save Notes**, and only when every required check is ready use **Approve Planning**. This action also performs governed **Planning Integration** when available. Confirm **CURRENT** integrated renderer-neutral package. An approved but **Stale** review must be returned/reassessed before production compilation.

**AP2 Windows qualification (2026-12-09):** Use **Create Suggested Draft** for the accepted proposals. Camera → **Mark Ready** → **Lighting Planner…** → **Create Suggested Draft** → **Mark Ready** → **Environment Planner…** → **Create Suggested Draft** → **Mark Ready**. Return to Shot Planner and choose **Planning Review… → Start Review → Save Notes → Approve Planning**. All five checks passed for Instrument Inspection; Review is Approved and Planning Integration is CURRENT (`PIP-EP-001-SCN-001-SHT-001-094DF8A61FE9`). See [verified specialist walkthrough](VSCS_User_Manual.md#ap2--governed-specialist-planners-and-planning-integration-windows-verified-2026-12-09) for the actual values. This establishes Phase 19.4 input authority only; downstream compilation and video remain open.

## D. Story → Production Packages / Production Planning

**Navigation note (CU-01 source-confirmed):** the visible hierarchical sidebar displays **Production Packages**; the hidden flat controller retains **Production Planning**. Open the production-package compiler workspace, not the Story → Episode Planner again. The approved future W8.1-NAV design is not implemented.

For each integrated Shot, select the Shot on the workspace's left and complete the right-hand tabs in order:

1. **Action & Performance** (tab **Action Performance**): **Create from Shot** → inspect all fields, including empty spoken content for a silent Shot → **Save Draft** if edited → **Mark Ready Compile** (Windows displayed label). Current accepted Draft needs no rebase or rebuild. The observed UI offers **Rebase / Preserve** and **Rebuild from Current Shot** for upstream changes; inspect diagnostics and preserve authored content when appropriate, never silently keep a stale package. Windows 2026-12-09 verified accepted Draft content; downstream Assets workspace opened on a Compiling package.
2. **Assets:** **Create from Package** → inspect every compiled asset binding/reference, **Save Review Notes** if entered → **Mark Ready Compile**. Windows 2026-12-09 confirmed Ready/compiled CAP-PRP-001 with MASTER and front-left production view. An unresolved visible asset must be fixed at Asset Resolver/CAP, not hidden by downstream notes.
3. **Timed Asset Presence:** confirm FPS, frame count, use, asset ID, inclusive From/Through, introduction/removal and required status. For Instrument Inspection: 24 FPS, 360 frames, 0–359, present throughout, required. **Review Reference Suitability…** → select intended provider/profile → inspect each governed reference and actual dimensions, set explicit readiness/priority/coverage only if justified → **Save Explicit Review** → **Approve Suitability & Persist Plan**. Verify a passing ReferencePlan before **Save Timed Presence Authority**. The first AP2 screenshot showed only the MASTER; the compiled front-left production view must also be offered, with a distinct review ID and no automatic readiness. Both rows were verified on Windows; AP2-REF-02 corrects the aspect-policy blocker. MiniMax H3 explicitly supports independently sized reviewed canonical supporting pictures, so keep the square 1024×1024 MASTER and front-left view unchanged, use the prop role, and review at least one required picture. Frame anchors still require exact target dimensions; LTX and unknown providers keep existing constraints. Do not misclassify references or alter tolerance. Re-save and explicitly approve the reviewed plan, including current provider capacity. See [AP2-REF-02 operator procedure](VSCS_User_Manual.md#ap2-ref-02--provider-aware-reference-dimensions); corrected Windows approval remains to be qualified.
   - **H3 opening image (AP2-OPEN-01 / AP2-OPEN-02):** For a first Shot/new composition, after current supporting-reference approval, explicit timed presence and specialist production authority, open Reference Suitability → **Verify Opening Readiness (No Generation)** → **Generate / Review Opening Candidate…**. Reuse a current candidate or obtain separate named consent for one local Qwen still-image attempt; verify actual dimensions and visually review every required frame-zero asset, no future introductions, canonical identity, composition and illumination. Approve only the exact reviewed candidate with named reviewer and notes as `start_frame_reference`; generated candidates do not consume direct canonical reference slots and are not automatically approved. **Add Opening Frame…** is exception/recovery import, not the normal path. A continuous Shot retains verified prior-boundary authority. Keep timed presence bindings unchanged unless actual timing changes. Refresh affected downstream authority after approving a changed ReferencePlan. The Qwen graph still needs Windows GPU/visual qualification; AP2-RES-01 remains separate. See the [operator procedure](VSCS_User_Manual.md#ap2-open-01--governed-shot-opening-frame-authority-h3). Inspect **Show Details** in the no-generation readiness dialog before consent: confirm the precise governed camera composition, separate physical pose/support state, and each ordered MASTER/derivative purpose. Resolve ambiguous orientation through governed Action & Performance/Continuity, never manual prompt changes. A technically valid but visually incorrect opening is not approved or reused; changed request policy preserves prior attempts while making them stale for current use. Require separate authorization for any new still attempt.
   - **AP2-OPEN-03 reference-anchored opening:** When a single required prop already has an approved supplementary exact viewpoint with a suitable neutral background, use **Compose / Review Reference-Anchored Opening (CPU)…** instead of repeatedly generating Qwen candidates. Confirm source/view, proposed bounds and governed subject-height preview; consent to save an isolated unapproved candidate. Inspect and explicitly approve in existing suitability before recompiling downstream. Inherited continuity and complex scene routes are unchanged. [Qualification and limitations](../AP2_OPEN_03_Governed_Reference_Anchored_Opening_Composition.md).
4. **Universal Description:** **Assemble from Governed Authority** → inspect generated, renderer-neutral description → optional review notes → **Mark Ready & Compile**. Correct the governed source rather than overriding source truth in prose.
5. **Provider Output:** select the intended provider → **Compile Provider Draft** → inspect prompt, slots, duration and limitations → **Mark Ready & Compile**. This is compilation only; it does **not** submit ComfyUI work.
6. **Production Review:** **Validate Package**; read readiness/blockers; enter human reviewer and notes; **Approve for Production** only after the actual package is current and complete. **Request Changes** returns work for correction; no automatic approval follows a technical PASS.
7. **Production Tasks:** Use **Task workflow** for task compilation, readiness, priority and completion; **H3 qualification** for H3 actions; **Recovery and exceptions** for obsolete or legacy recovery. **Compile Production Tasks** from the current READY UPD. Inspect lifecycle and **Authority Freshness** separately. If a prior active task is Obsolete, select it and explicitly confirm **Supersede Obsolete Task** using the newly persisted current replacement; historical provenance is retained. Then **Refresh Task Readiness**, select the Current READY task, inspect the correct Episode/Scene/Shot, type, revision, package and GPU resource; optionally **Verify H3 Readiness (No Generation)**. Obsolete or unavailable authority blocks readiness and scheduling; do not manually edit JSON. See [AP2-TASK-01](../AP2_TASK_01_Governed_Production_Task_Authority_Refresh_and_Supersession.md). **AP2-RES-01:** Verify the expected native and governed output dimensions in H3 readiness. Current baseline 608x352 -> 1280x720 uses a 1244x720 fit and 18px black side padding each; native size remains unverified until an authorized render is probed. Do not change ResolutionSelector megapixels or use a different aspect ratio without separate qualification. [Spatial policy](../AP2_RES_01_Governed_Resolution_Qualification.md). **AP2-HW:** Current H3 no-generation readiness separately observes endpoint VRAM/RAM, runtime, nodes, exact model choices, idle queue, disk and FFmpeg/ffprobe; inspect governed/native frame counts. Compare with Settings and Shot Planner; inventory PASS is not proof of GPU fit or authorization. [Hardware qualification](../AP2_HW_Centralised_Hardware_Qualification.md). **AP2-EXEC-01 (first single-span H3 qualification only):** Select Current READY task → **Review Controlled H3 Execution…** → inspect authority and fresh inventory → **Cancel (No Generation)** for UI qualification. After separate explicit live consent, re-open, enter the fresh one-use phrase and click **Authorize and Run ONE H3 GPU Qualification**. One attempt only; durable receipts and sampled hardware evidence. Success is GENERATED pending visual QC, not approval or completion. Do not retry an unresolved attempt. [Procedure](../AP2_EXEC_01_Controlled_Governed_H3_Video_Execution_Qualification.md). **AP2-PROG-01:** Optional **Tools → Settings → Production Renderer → Automatically show live feedback** enables the shared read-only ComfyUI terminal/queue/hardware window; **Tools → ComfyUI Live Feedback** opens it manually. New active prompt observations auto-show the window. Close to hide, disable setting to stop monitoring. H3 phase/elapsed activity remains visible even if feedback is disabled. Provider completion is not media approval. [Feedback procedure](../AP2_PROG_01_Centralised_Provider_Execution_Progress_Monitoring.md). **AP2-MOTION-01:** For a current READY full-shot single-span push-in select **Review H3 Motion (No Generation)**; inspect exact provider text, guide SHA, ordered references, model/workflow fingerprints, duration and resolution. Close without generation. Do not re-run a task with an existing claim or generated video; separately authorize corrective execution and visual QC. [Motion qualification](../AP2_MOTION_01_Governed_Camera_Motion_and_Temporal_Consistency_Qualification.md).
8. **Scheduling:** for queue-backed production select/register resource, **Refresh Readiness**, **Create Schedule Revision**, review and **Approve Schedule**, then **Compile Approved Queue**. H3 direct-orchestration also has its own provider readiness and launch-claim route; **do not** conflate compiling a schedule or queue with successful video generation.

## E. Video generation, review, multi-shot assembly, delivery

1. In **Production Execution**, choose the correct ProductionTask, execution profile and approved provider policy. **Compile Production Package**, then **Validate Provider Readiness**. A current `READY` state must still be rechecked against real Windows ComfyUI workflow/models, approved Introduction Keyframe, active project and GPU. See [W2.2 controlled first-video acceptance](../engineering/VSCS_W2_2_First_Governed_Video_Windows_Acceptance.md).
2. Only with **new explicit one-job authorization** use **Run Automated Span Orchestration** (for the selected H3 governed route) and the exact, copyable one-use phrase. Running H3 once is not automatic permission to retry, batch candidates, download models or change protected sources.
   For the AP2 corrective path, explicitly record first-candidate FAIL in **Review H3 Temporal Visual QC...**, review **Review Corrective H3 Execution...** without generation, then require separate one-use consent for the distinct corrective claim. After generation perform full-clip temporal QC before normal media approval. See [AP2-MOTION-02](../AP2_MOTION_02_Governed_Corrective_H3_Execution_and_Temporal_Visual_QC.md).
3. In **Generated Media**, confirm scope and provider provenance; complete technical checks; **Submit for Review** and independently **Approve** or **Reject** the correct file; then **Select** approved media for its Shot. Preserve old candidates and review history. Reconcile the ProductionTask against accepted media only through the governed UI.
4. For **Episode Assembly**, **Resolve Episode Shot Set**, stage *approved* media per Shot, use **Read Approved Media & Auto-Fill Frames** where appropriate, verify selected in/out frame ranges, request any required immutable planning snapshot, **Review and Publish Immutable Draft**, inspect/verify persisted revision, and **Play Verified Timeline**. An assembly page or draft does not itself constitute final mastered video.
5. **Post-Production** follows actual available UI/provider features for voice, dialogue, lip-sync (when a speaking face is visible), SFX/ambience, mixing, captions and export. These capabilities may still be roadmap items: follow their own current acceptance evidence rather than presuming the whole chain is operational. Reopen/verify the final episode export and manifest before human delivery approval.

## F. Per-Episode operator record (copy into the episode acceptance log)

| Gate | State / evidence to record |
|---|---|
| Project, Story approval, Episode/Scene ID | ID, approval, source revision, date |
| Each Shot | ID, duration, Ready/current, continuity, accepted scope |
| Asset Resolver | Declared / visible Ready / visible unresolved / reviewed nonvisual; exact blockers |
| Camera, Lighting, Environment | Plan ID, Ready/current, reviewer notes |
| Planning Review / Integration | Approved/current, integrated package ID |
| Production Package tabs | Action, Assets, Universal, Provider, Review PASS/current |
| Tasks / Schedule | Task ID, READY revision; schedule/queue authority where applicable |
| GPU job | Separate authorization, plan/job ID, result or blocker |
| Generated Media | File ID/hash, fps/frames/duration, technical QC, human decision, Shot selection |
| Assembly and export | Approved Shot coverage, persisted revision, timeline/playback QC, exported master |

**If a gate fails:** stop at that gate, preserve saved records, report the exact diagnostic, repair the owning upstream authority, and then revalidate affected downstream steps. Do not substitute tests, generated images, draft rows or screenshots of an enabled button for persisted production acceptance.

**Verification level:** original downstream UI sequence inspected 2026-11-26; Production Preparation procedure updated from source and operator screenshots on 2026-12-07. The Asset Resolver counts are from Neill's real Windows screenshot. AP2 specialist plans and Planning Integration are Windows UI verified on 2026-12-09 for the instrument Shot. Other gate states not expressly evidenced here are **instructions**, not claims of current Windows acceptance. Validate the entire first-episode walkthrough during the next operator session and correct mismatched labels in this living manual.

### AP2-MOTION-03 — Governed H3 trajectory review (no generation)

After both earlier H3 candidates have explicit failed temporal QC, select the current READY video task in Production Tasks and choose **Review H3 Trajectory (No Generation)**. Inspect the four CPU composition proxies, unchanged reference inputs and exact guide conditioning graph. Enter the human reviewer, observations, and explicit decision; attest inspection of the stationary single-prop composition and record. This creates review-only evidence, never a GPU submission, media approval or task completion. Preserve prior claims and media. See [qualification procedure](../AP2_MOTION_03_Governed_Camera_Trajectory_and_Viewpoint_Control.md).

### AP2-MOTION-04 — Governed multi-anchor H3 execution and temporal visual qualification

After AP2-MOTION-03 accepted composition review and both earlier video rejections, select the current READY video task in Production Tasks. Click **Review Multi-Anchor H3 Execution…**; inspect the new plan/job and actual workflow/reference/model fingerprints, accepted review and frame guides 0/12/180/359 (the original opening is unchanged), hardware inventory and 360/362-frame workload. **Cancel (No Generation)** for Windows qualification. Only separate explicit operator consent permits re-opening the dialog, entering the fresh one-use phrase and clicking **Authorize and Run ONE Multi-Anchor H3 GPU Qualification**. Existing live progress/feedback remains available. Additional guide memory fit and physical camera motion are not proven by readiness. One exclusive distinct attempt; never retry failed/ambiguous submissions, never overwrite rejected predecessors. On technical success, open **Review Multi-Anchor Temporal QC…**, watch the exact managed full clip, inspect all anchors and between-anchor intervals, record the seven explicit criteria, reviewer, notes and full-clip attestation. FAIL rejects without retry. PASS is required for separate normal Generated Media approval; no automatic selection or task completion. See [AP2-MOTION-04 procedure](../AP2_MOTION_04_Governed_Multi_Anchor_H3_Execution_and_Temporal_Visual_Qualification.md).

### AP2-UI-01 — Production Task Workflow Layout

In **Production Tasks**, select the required persisted task row in the shared
table. The action tabs above it change only which controls are displayed; the
selection, status, governed context and task data stay shared.

- **Task workflow** (default): **Compile Production Tasks** and **Refresh Task
  Readiness** under Prepare tasks; scheduling priority is separate. Use
  **Reconcile Task Completion** for the selected task after approved,
  authoritative Generated Media selection. **Episode / Video Shots Complete…**
  opens the independent shot-set completion gate, not task reconciliation.
- **H3 qualification**: use the read-only readiness/motion checks first. Initial
  and corrective execution each require explicit authorization; after either,
  use **Review H3 Temporal Visual QC…**. Only with the required predecessor
  evidence, review trajectory (no generation), then multi-anchor execution
  and its separate temporal QC. These are controlled qualification procedures,
  not required actions for every task.
- **Recovery and exceptions**: **Supersede Obsolete Task** only with the current
  governed replacement; **Reconcile Accepted Provider Production** only for
  exact qualifying legacy provider evidence, not ordinary H3 media binding.
  Disabled actions retain their existing eligibility rules.

Earlier procedures that identify an H3 action in Production Tasks now locate
it within **H3 qualification**; supersession and accepted-provider recovery
are in **Recovery and exceptions**. No change to commands, approvals, task
states or authorization. See [AP2-UI-01](../AP2_UI_01_Production_Task_Workflow_Layout.md).

### AP2-MEDIA-01 — Governed Generated Media authority binding and task completion

After successful multi-anchor temporal QC, use **Generated Media** > **Submit for Review**, **Approve**, then **Select** for the exact qualified candidate. Keep rejected predecessors. New H3 records retain the verified task authority fingerprint; historical evidence-only imports without original compiled authority remain unbound. For a previously approved and selected AP2-MOTION-04 candidate whose binding is absent, return to the current READY/RUNNING Production Task and click **Reconcile Task Completion** once. VSCS verifies the original launch claim, task authorization, provider receipt/technical outcome, accepted trajectory, passed full-clip temporal QC and exact managed/original video checksums before recording the missing binding and proof hashes. The ordinary completion gate then re-assesses the selected media. A real mismatch, missing/changed evidence or non-multi-anchor record is not repaired. Do not edit JSON, recompile or rerender; do not use the legacy accepted-provider reconciliation for this case. If blocked, preserve evidence and report the message. Verify the current task is COMPLETED, selected media remains APPROVED and unchanged except added provenance, and historical task/candidates remain intact. **Refresh Task Readiness** to release eligible dependent tasks. See [AP2-MEDIA-01 procedure](../AP2_MEDIA_01_Governed_Generated_Media_Authority_Binding_and_Completion_Reconciliation.md).

### AP2-EP-01 — Governed Episode completion, assembly and final output qualification

Use **Production Tasks > Task workflow > Episode / Video Shots Complete…** for
the selected Shot's governed Episode. This path starts with **Verify Episode
Readiness (Read Only)**. It resolves all planned Shots (not the currently
visible task table), verifies current completed tasks, authoritative selections,
human approvals, persisted completion evidence, exact media checksums and
decoded source lengths. Every planned Shot must pass.

**AP2-EP-01A — governed Scene identity:** A fully qualified planned Scene
(`EP-001-SCN-001`) and identical stored task/media Scene IDs (`SCN-001`)
may reconcile only after the exact Episode and fully qualified Shot hierarchy
prove they refer to the same Scene. The original media/task scope remains
unchanged. After updating to the qualified correction, reopen this dialog and
click **Verify Episode Readiness (Read Only)** again; no task recompilation,
media reselection or GPU generation is needed. If blocked, capture the
expected/reported Episode, Shot and Scene IDs; stop rather than editing stored
JSON or accepting a different source.

1. Inspect the reported Shot order, exact media IDs, source and timeline ranges,
   continuity-in/out and total frames. Use **Open Verified Selected Shot** for
   every source; inspect adjacent boundaries where applicable.
2. Enter a named reviewer and substantive continuity notes, confirm that every
   full source and boundary was inspected, and click **Publish Immutable
   Timeline & Declare Shots Complete…**. Confirm explicitly. The complete
   Shot-set declaration is distinct from Episode closure.
3. Click **Assemble Verified Episode (CPU Only)…** and confirm. This baseline
   accepts only full-length silent H.264 yuv420p, 1280x720 at 24 fps. One Shot
   is copied byte-for-byte; multiple Shots are stream-copied, with every
   decoded frame compared in authoritative order. No GPU submission, automatic
   approval or mutation of source media or Production Tasks.
4. **Open Exact Episode Candidate**, watch the entire output, inspect all
   boundaries and intended silence, enter reviewer and QC notes, attest to
   full viewing, choose Pass or Fail and click **Record Explicit Final Output
   QC Decision…**. A pass qualifies these exact output bytes under this policy;
   the timeline remains a Draft revision and the workflow does not claim master
   delivery, audio post-production or general Episode closure.
5. Reopen and verify the same evidence. Output and immutable evidence are under
   `Media Output/episode_qualification/<qualification fingerprint>/`. A
   missing, stale, ambiguous, rejected or changed selection blocks progression;
   preserve evidence and report the blocker. Never edit JSON or regenerate
   an accepted Shot to get past the gate. See [AP2-EP-01](../AP2_EP_01_Governed_Episode_Output_Qualification.md).

**Qualified baseline (owner accepted 2026-12-21):** AP2-EP-01A read-only
Scene identity reconciliation and AP2-EP-01 controlled Episode qualification
passed in `VSCS_AP1_MASTER_QUALIFICATION`, EP-001. Neill Payne reviewed the
selected source and complete output, published the immutable timeline, authorized
CPU assembly, recorded explicit final QC PASS and verified the decision after
reopening. The 15-second silent candidate is 1280x720 at 24 fps, 360 frames;
the episode SHA-256 equals the exact selected source. The technical receipt
remains immutable with status `generated_pending_final_qc`; the separate
`final_qc.json` holds the final decision. Single-Shot copy does not require a
decoded-frame fingerprint. Do not edit either receipt to combine their states.
Use this qualified workflow for eligible compatible full-length silent Shots;
actual multi-Shot commercial production and continuity, trims/transitions and
audio/mastering still require qualification. See the [acceptance record](../AP2_EP_01_Governed_Episode_Output_Qualification.md#windows-owner-acceptance--2026-12-21).

### AP3 — Commercial teaser rough cut

**AP3-01 (owner authorized 2026-12-21; creative scope approved 2026-12-22):** Follow the [scope and production readiness record](../AP3_01_Commercial_Teaser_Scope_and_Production_Readiness.md) and its [plain-text Story source](../production/XORIX_AP3_The_Perimeter.txt). XORIX — The Perimeter: three 15-second continuous exterior orbital Shots (Arrival → Encounter → Containment), 45 seconds, 1080 frames at 1280x720/24 fps, intentionally silent. Reuse the original XPD in a fresh project rather than migrate the older project. The former qualification instrument episode is not teaser content and must remain untouched.

1. Create a fresh current-version Xorix project using File → New Project. Recommended unused project name VSCS_XORIX_PRODUCTION, root D:\VSCS\VSCS_XORIX_PRODUCTION (reuse for later Xorix production). Verify Dashboard → Active Project and an empty Assets register; preserve the older Xorix project and AP1/AP2 instrument project.
2. **Reuse the approved-scope XPD identity catalogue before Story Analysis.** Open Assets → Import / Synchronise XPD → Select Workbook; choose the original local `Xorix_Production_Database_XPD_v1.1(7).xlsx`. Click Validate / Preview. Expected on empty project: 156 New, 0 Update/Unchanged/Conflict/Invalid. If unexpected, stop and inspect. If matched, review rows, Import → Yes, confirm Created 156, no updates/skips; verify CAP-SHP-001, CAP-PLN-002 and CAP-SHP-006 and capture readbacks. Preserve original workbook; XAR_Master is imported one-way with row/hash provenance; Dependency_Matrix is not imported. Legacy XPD Locked maps to generic Asset Approved (154 entries); this does not create approved CAP/MASTER/reference or production readiness. All rows PRL-0. Retain full identity catalogue; develop only actual visible Shot requirements. Locate old matching .md/.png files if available; register/review existing references using the current governed workflow, otherwise generate only when separately authorized.
3. In Story → Story Definition, use New Story (or Import Story…) and the readable local Plain Text source; save title, author, synopsis, genre, themes, audience and applicable metadata. Verify the actual Story ID/source. Use separate authorization before any paid analysis, and follow the existing entity review, Validate Story and explicit approval sequence.

   **Observed AP3-01 checkpoint (2026-12-22):** Import completion showed 156 created, zero updated/unchanged/conflicts/invalid; Story Analysis completed (six AI proposals). A quoted chapter title (“Orbit Above Xorix”) was extracted as one dialogue record, although the approved teaser is silent. Use Review AI Entities for actual human decisions, compare exact XPD identity matches rather than raw extracted graph labels, and inspect Validate Story. Do not create a false speaker, approve incidental tokens or rerun analysis merely to clear this diagnostic. If the false title blocks Story approval or reaches governed dialogue requirements, resolve the specific blocker before approval/compilation; verify empty Shot dialogue requirements and Performance spoken content. Exact active project/Story IDs and review/approval are still pending.

4. Review/accept/compile real Episode/Scene/Shot proposals and confirm actual persisted IDs, ordering and 15-second durations in the governed planners. Inventory the approved Asset/CAP/MASTER/relevant references for the Mauritania, Xorix and required Zagkron vessel identities. Image filenames are not approval or identity evidence. Correct material gaps only; complete actual Asset Resolver, specialist plans, Planning Review, production package and per-Shot task/provider readiness through the existing runbook. Do not dispatch any job from this planning checkpoint.
5. Record the project's actual source/plan/readiness and outstanding requirements; seek the owner's AP3-01 acceptance. Subsequently authorize required executions separately; review, approve, select and reconcile each exact Shot.
6. Reuse Episode Assembly Workspace and AP2 Episode Qualification for compatible full-length silent sources. Verify all three selected clips and both actual boundaries, publish immutable timeline, separately authorize CPU assembly and explicitly QC the exact output. Verify persisted PASS after reopen. M2/AP3 rough-cut completion requires live multi-Shot evidence; no claim based solely on automated multi-Shot tests. Trimming/transitions, sound/music/titles and mastered export remain future scope. AP4 includes W4/W5 actual governed voice/dialogue and visible speaker lip-sync qualification; the silent orbital teaser cannot pass spoken performance. A separate short dialogue scene is recommended if needed.

Do not add unnecessary new assets, duplicate the timeline, or rerun qualifying jobs merely to create evidence. Follow the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) for active status.
