# VSCS — Master Delivery Backlog and Decision Register

| Document control | Value |
|---|---|
| ID / version | VSCS-DELIVERY-MASTER / 2.0 |
| Status date | 2026-12-23 (Africa/Johannesburg) |
| Owner / decision authority | Neill Payne |
| Operational baseline | **OWNER APPROVED — 2026-12-06.** Permanent operational source of truth; Accelerated Production Delivery Mode approved 2026-12-07. |
| Repository | [npayne10/video_series_studio](https://github.com/npayne10/video_series_studio) |
| Development branch | `issue-61-governed-master-workflow` |
| Active PR | [#66 — open, draft, unmerged](https://github.com/npayne10/video_series_studio/pull/66) |
| Last verified application baseline | [`9b8f60c`](https://github.com/npayne10/video_series_studio/commit/9b8f60c6e7052a0122468cacc85814fb2c48dbd7) — AP2-EP-01A; exact-head CI and Windows qualification accepted 2026-12-21 |
| Prior version / history | [Version 1.0 at prior commit](https://github.com/npayne10/video_series_studio/blob/597e6f6da4a7df52d230836afcb042fb5f5a9a22/docs/roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) |

> **START HERE in every development or production session.** This is the single operational source of truth for priority, current work, dependencies, acceptance status and next actions. Architecture specifications govern technical invariants; the Episode Runbook governs in-app execution order. They do not create competing operational queues. Where evidence is absent, status is unverified, not complete.

## 1. Target, milestones and status rules

**Target:** VSCS can take an approved Story through governed automated planning, canonical assets, references, preview/production rendering, cinematic QA, selective repair, speech/lip-sync, sound/music, timeline, mastered export and publishing. Prove a short production first, then a representative episode, then repeatable series production. The operator manages meaningful exceptions and creative approvals, not the internal engineering pipeline.

| Gate | Outcome | Status |
|---|---|---|
| G0 | Current integrated development baseline and qualification evidence | Partial: exact-head GitHub CI and Windows regression/production evidence PASS for scoped AP2; explicit cache reuse and wider release qualification outstanding |
| G1 | First shot prepared, all actual authority gates READY | PASS (qualified instrument Shot, scoped AP2) |
| M1 | First governed playable 15–20 s clip or documented approved provider-limited span | ACCEPTED 2026-12-21 (15 s instrument Shot and controlled one-Shot episode) |
| M2 | At least two approved shots, persisted playable rough cut | Pending |
| M3 | Spoken sequence with synchronized voice and lip-sync where applicable | Pending |
| M4 | Reviewed, reopenable synchronized final export and manifest | Pending |
| M5 | Representative complete pilot episode and publishing validation | Pending |
| M6 | Repeatable series-ready release with recovery, usability and owner approval | Pending |

Checklist convention: `[x]` means the **specific stated outcome** is evidenced; `[ ]` means outstanding even if code exists. Status labels: ACCEPTED (owner acceptance within stated scope); IMPLEMENTED (code exists, acceptance open); ACTIVE; PENDING; BLOCKED; DEFERRED (explicit revisit condition); VERIFY (evidence missing). Do not count a code-only task as production accepted. Do not report percentages of the whole product from checklist counts; work packages differ in size. A conditional task can close only by explicit owner-approved disposition, not by hiding it.

### Accelerated Production Delivery Mode — owner approved 2026-12-07 (D-030)

**Commercial priority:** deliver a usable Xorix Trilogy marketing teaser (30–60 seconds), then a cinematic trailer (2–3 minutes), followed by longer promotional films and Cordrex Trilogy marketing. Qualify the existing production pipeline with real outputs rather than pursuing feature completeness first. Retain all original W-items, historical decisions, acceptance gates and phase mappings below; these packages group execution, not replace or close requirements.

| Consolidated package | Existing requirement mapping | Exit outcome |
|---|---|---|
| AP1 — Automated MASTER and reference readiness | W0.2, W1.3, W2.6-Q1–Q3, W2.7.1A (67-A–G) | Practical governed candidate review, reject/regenerate, explicit locking and required-reference integration; one consolidated qualification |
| AP2 — Executable shot | W2.2, W2.4–5, W2.7.2–6 | Actual approved playable first clip; specialist plans, binding, queue, provider and output QA gates retained |
| AP3 — Commercial teaser rough cut | W3, applicable W7.1–4 | 30–60 s Xorix teaser using approved shots and persisted timeline |
| AP4 — Finished commercial export | W4–6, applicable W7.4–6 | Reviewed voice/dialogue and lip-sync for visible speakers (live W4/W5 proof, separate dialogue scene if teaser has no speakers), sound/music, titles, mastering, manifest and publish-ready export |
| AP5 — Trailer and representative pilot | remaining W7, M5 | 2–3 minute Xorix trailer, then representative episode; use measured production findings |
| AP6 — Series readiness and release | W0.3, W8, M6, all retained deferred items | Repeatable Xorix/Cordrex workflow, release qualification and explicit disposition of remaining requirements |

W2.7.1A practical first-MASTER AP1 qualification passed on 2026-12-08; AP2 follows from W2.7.2. For Issue #67, practical candidate review, reject/regenerate, approval/lock and existing derived integration are essential; sophisticated automated visual scoring, ROI-specific correction and extensive correction-history UI may be deferred until after the first commercial export if the simple workflow is safe and usable. Preserve the full specification and original 67-D requirement; record remaining enhancements as deferred, not completed. No reduction of consent, provenance, hash, freshness, human approval, atomicity, dependency or production gates. Existing manual import remains supported. First teaser may use music and titles without visible dialogue where the approved creative plan permits; W4/W5 spoken proof remains outstanding until actually demonstrated.

Prioritisation: unblock production 40%, material quality/continuity 30%, operator effort/time 20%, production cost 10%. Use these as decision guidance, not fabricated progress percentages. One consolidated GitHub development and exact-head CI cycle, then one local update and integrated operator qualification per functional package. Reopen deferred refinements on material production failure or after first commercial export. Do not invent defects or require redundant generation. Owner-approved 2026-12-08 workflow clarity principle: when a new production workflow supersedes another, retire, consolidate or restrict obsolete operator-facing entry points to their valid use cases; preserve historical evidence and necessary recovery functions. Resolve materially ambiguous production procedures before acceptance; dependency-audit wider removal rather than deleting working capabilities. No spending, GPU execution, publication or merge is authorized by this strategy alone.

**D-036 (owner approved 2026-12-22):** conduct CU-01 to CU-03 application audit and consolidation planning now as a bounded parallel workstream. AP3-01 remains the primary production delivery task under D-030. CU-04 onward are candidate later packages requiring explicit implementation authorization; pull forward only evidence-backed material blockers. Before adding a menu, workspace, dialog or service, identify the existing authoritative implementation and reuse/extend it where practical; never introduce an independent second authority for the same production object.

## 2. Current position and next action

**Current position: AP1 practical first-MASTER qualification PASS (2026-12-08); AP2 executable first clip and controlled one-Shot Episode scope ACCEPTED (2026-12-21); AP3-01 commercial teaser scope and production readiness is active under D-030.** Neill Payne formally accepted AP2-EP-01A and AP2-EP-01 after the Windows readiness, immutable timeline, CPU assembly, final visual QC, reopened persisted PASS, output hash and regression readbacks. M1 is closed within the demonstrated 15-second instrument Shot scope. Qualification project `D:\VSCS\VSCS_AP1_MASTER_QUALIFICATION` and its complete one-Shot EP-001 remain preserved; do not add Shots to it merely to manufacture multi-Shot proof. This is not closure of all Issue #61/#67 capabilities, M2, broader Episode mastering, or a product release. MASTER replacement, interrupted-approval recovery, live cache evidence and deferred enhancements remain outstanding where applicable. AP3-01 owner authorized on 2026-12-21; the [bounded commercial teaser brief and readiness plan](../AP3_01_Commercial_Teaser_Scope_and_Production_Readiness.md) records the owner-approved (2026-12-22) XORIX — The Perimeter (Chapter 4 orbital encounter; 3 × 15 s, 1080 frames, silent 720p24). The owner prefers a fresh current-version Xorix project with legacy XPD reuse. Supplied XPD verified read-only: 156 unique identities; 154 legacy Locked, all PRL-0. Use verified XPD preview/one-way import in a distinct new project (recommended VSCS_XORIX_PRODUCTION); preserve the older Xorix project and instrument qualification. Windows XPD import completion (156 created, no updates/skips) and intended Story Analysis (six AI candidates) evidenced 2026-12-22; reopened Canonical XPD Resolution confirms five existing IDs and Guild Scene Continuity (one intentional no match); Story Validation confirms valid graph, one false chapter-title speaker diagnostic, zero low-confidence nodes and one timeline event. Windows STORY-001 shown Approved and Metadata 100% after manual synopsis/themes completion; no governed plan created. Confirm exact active project and current canonical bindings, then verify actual governed plan (three silent 15-second Shots; no false dialogue) and asset/Shot readiness. Owner requests automated synopsis/themes preparation (W8.1-META; current analysis metadata already available, implementation deferred/proposed). No reanalysis merely to remove the diagnostic. Existing planner and assembly capabilities will be reused; no new application implementation identified at this assessment. No new GPU/paid work without separate owner authorization. See the [AP2 qualification and acceptance record](../AP2_EP_01_Governed_Episode_Output_Qualification.md#windows-owner-acceptance--2026-12-21).

**AP3-01A update (2026-12-23; owner-approved D-037):** planning proposal generation reported one Episode and three Scenes; batch acceptance reported five accepted, six blocked/excluded, zero rejected. CAP-SHP-001 existing match is partial (Asset approved, legacy Locked tag, cap.not_found, no references); Edit Asset and Open Canonical Profile confirm missing MASTER/CAP. Operator reports copying the original image to the new Xorix project; registration/hash/origin and approvals remain unverified. The proposed single orbital Scene versus three generated Scene proposals requires explicit review of actual timing and hierarchy before compilation. Earlier five reviewed XPD identities and Guild Scene Continuity must survive automation refresh; cached AI rematch currently shows only two existing matches. See the [AP3-01A approved scope and qualification](../AP3_01A_Existing_XPD_Asset_Migration_and_Canonical_Authority_Reconciliation.md). Next: verify Route A existing MASTER registration and CAP, then qualify/use the existing Issue #67 first-MASTER route only for an evidenced genuinely required missing asset; integrate only proven gaps, retain all gates. This is not acceptance of AP3-01 or authorization for new paid/GPU calls.

| AP1 qualification item | Verified evidence (2026-12-08) |
|---|---|
| Project | `D:\VSCS\VSCS_AP1_MASTER_QUALIFICATION` |
| Shot / asset | EP-001-SCN-001-SHT-001 / CAP-PRP-001 Portable Diagnostic Instrument |
| Canonical authority | Approved, locked API-origin MASTER CAP-PRP-001-REF-0001; independently approved locked Supplementary front-left view |
| Shot review | Both MASTER and front-left at P4 (reuse reviewed reference); 0 unresolved classifications, 1 saved classification review, 2 saved visual reviews, no current coverage warnings |
| Selective invalidation | Operator confirms MASTER automatically returned to P4; front-left independently reviewed |
| Protected MASTER SHA-256 | Operator PowerShell comparison PASS: expected and actual `f3c1dd0eaa052b740b21829bd32d86528cd835a2f5e5c55b749af7ad5d382bc3` |
| Application CI | [Run 48133689786](https://github.com/npayne10/video_series_studio/actions/runs/48133689786), HEAD `1fb75f398dd39c3cd6c617758d5d059a70d6e8e5`: 3,289 tests passed; Ruff lint/format and mypy passed |
| Windows | 3,287 passed, 2 expected symlink skips, 1 existing Pydantic warning, 43.97 s; Ruff lint/format (1,835 files) and mypy (756 files) passed |
| Next gate | 2026-12-09: current Ready Scene and Ready 15-second Shot, full 15-second scene allocation verified; Asset Resolver shows 1 declared, 0 production-ready, CAP-PRP-001 Partial/Draft. Current resolution: Asset not approved for production use; CAP not approved. Complete reviewed CAP knowledge, approvals and binding readiness; no additional references required absent new evidence. No GPU/paid authorization. |

### Prior W2.7.1 qualification baseline (2026-12-07; separate project)

| Item | Historical evidence / status |
|---|---|
| Project | `D:\VSCS\C4B2B_DISPOSABLE_GPU_01` (disposable qualification) |
| Story / Episode / Scene / Shot | STORY-001 / EP-001 / EP-001-SCN-001 / EP-001-SCN-001-SHT-001 |
| Shot | Automated Console Inspection; 18 s planned, unoccupied engineering bay, advancing three-quarter front-left camera, one status tone, final console hold |
| Production Preparation | 2026-12-07 consolidated screenshot: 6 requirements; 0 unresolved classifications; 3 saved classification reviews; 4 current saved visual reviews; P0=0, P1=0, P2=0, P3=0, P4=6; reference coverage warnings: None. Four visible reference requirements reuse, two contextual requirements no work. |
| Model | Settings-sourced configured OpenAI model shown as `gpt-6.1-terra` in operator screenshot; successful live visual assessment. Do not assume availability on another account. |
| Latest GitHub | [Run 47633253312](https://github.com/npayne10/video_series_studio/actions/runs/47633253312): 3,264 passed, Ruff and mypy green on application baseline above |
| Windows evidence | W2.6.5: 3,225 passed, 2 expected symlink skips, 104 targeted, Ruff/mypy clean. W2.6.6C expected 3,262 + 2 skips, actual result not supplied. |
| AI cache | Mocked cache regression passed; explicit live visual cache hit after revised policy not confirmed |
| Asset Resolver | Current visible-ready counts not yet reverified. Preparation P4 is advisory and does not confer CAP/Asset/binding readiness. |
| CAP-LOC-001 | Registered locked MASTER CAP-LOC-001-REF-0017; dedicated bay viewpoint dismissed; current MASTER cinematic review P4, reuse within this shot. CAP/Asset binding readiness remains separately unverified. |
| CAP-PRP-001 | Current MASTER review reconfirmed P4, reuse within this shot. No material defect reported. |
| CAP-PRP-002 | Approved locked MASTER in legacy `references\CAP-PRP-002_CHATGPT_MASTER_v1_20261123.png`; console MASTER and separate front-left both P4 after independent shot-scoped reviews. Operator selected existing approved CAP-PRP-002-REF-0003 (MASTER) for front-left; no additional image generation required. |
| Nonvisual | CAP-SHP-001 survey vessel, CAP-TEC-001 camera: E/P4 no visual work |
| Release | No merge, issue closure, paid call or GPU authorization implied |

**Parallel CU workstream:** Owner approved CU-01–CU-03 on 2026-12-22. [Source audit, capability reconciliation, preservation map and runtime evidence protocol](../engineering/VSCS_CU01_CU03_Application_Audit_and_Preservation_Map.md) complete at source-proposal level. CU-01 enhanced the existing read-only test-mode inventory (schema 1.1; no operational workspace changes); exact-head CI and Windows JSON/actual tree comparison remain pending. CU-02 reconciles scoped AP1/AP2 statuses without closing unverified requirements. CU-03 proposed preservation map awaits Windows discrepancies/review and formal acceptance. No change to AP3 production order or authority.

### Historical completion and restart checkpoints (through AP2; current next action is AP3-01 above)

1. **COMPLETE:** owner approved Master Delivery Backlog Version 2.0 as the permanent operational baseline on 2026-12-06 and agreed to complete W2.7.1 and settle Issue #67 placement before progressing beyond it. No implementation or spending authorization for Issue #67 is inferred.
2. **COMPLETE W2.7.1-03:** operator registered bay MASTER; post-registration screenshot verifies recognized locked coverage and P0 cleared. Do not move locked legacy MASTERs.
3. **COMPLETE W2.7.1-04:** operator reviewed bay viewpoint applicability; screenshot confirms separate requirement removed and 6 rows remain. **COMPLETE W2.7.1-05:** front-left review saved using existing approved MASTER, P2→P4, both console requirements now P4. No new image required.
4. **COMPLETE W2.7.1-06 (functional worklist acceptance):** operator supplied final screenshot in response to refresh/reopen request; all six rows P4 and four saved visual reviews, no coverage warnings. No further reference refinement needed for the shot. Separate explicit reopen sequence and protected-file SHA comparison not supplied; retain this limitation for consolidated verification (W0.2/W2.6-Q2).
5. **COMPLETE — owner approved W2.7.1 → W2.7.1A (Issue #67) → W2.7.2.** Implement governed offline preparation, provider/consent, candidate persistence and separate approval before progressing. Any change to this approved order requires a recorded owner decision. W2.7.2–3 must complete actual Asset Resolver, specialist planning, package, task, keyframe and provider gates using the Runbook. W2.7.4 requires separate one-job consent.
6. **COMPLETE — AP1 practical first-MASTER qualification:** operator provided consolidated Windows regression, P4 restoration and exact protected MASTER SHA-256 match on 2026-12-08. Outstanding live cache/replacement/recovery evidence is retained, not silently marked complete.
7. **HISTORICAL — AP2 / W2.7.2-01–04 (2026-12-09 checkpoint; AP2 later accepted within instrument scope):** operator screenshot confirms Ready/current Scene and Ready Shot at 15 seconds; verify any remaining Story/Episode authority, complete CAP/Asset approval and binding readiness.
8. **Owner-approved AP2 targeted correction (2026-12-09):** centralised machine GPU observation before video execution qualification. Implement read-only NVIDIA and configured ComfyUI inventories, background desktop startup detection, Settings refresh and shared Shot Planner display; CI and Windows live observation required. Keep historical LTX-specific capability authority and cinematic planning duration unchanged. Do not launch GPU or paid generation.

### W2.7.1 live requirement ledger (2026-12-07 consolidated qualification)

| Asset | Class | Requirement | Priority | State |
|---|---|---|---|---|
| CAP-LOC-001 | B | MASTER | P4 | Reviewed MASTER reuse |
| CAP-PRP-002 | B | Front-left | P4 | Reviewed MASTER reused for this specific shot viewpoint |
| CAP-PRP-002 | B | MASTER | P4 | Current review reconfirmed; retain unless evidence changes |
| CAP-PRP-001 | C | MASTER | P4 | Reviewed MASTER reuse |
| CAP-SHP-001 | E | Context | P4 | No visual work |
| CAP-TEC-001 | E | Viewpoint context | P4 | No visual work |

## 3. Permanent engineering and production principles

- Story and approved Canon are authoritative. Do not infer authority from a generated image, AI proposal, draft plan or test result.
- Production before perfection: every change must materially improve audience-visible quality, continuity, reliability, throughput or cost. Reuse before creation; defer low-value refinements.
- Shot-driven asset criticality and reference demand; evaluate the correct scope: asset appearance, asset-relative viewpoint, scene composition, then temporal/audio/video requirements.
- Central Settings controls provider/model/credentials. Dedicated image model belongs in Settings, not a second workflow-specific store. Cache-first, offline-first where possible; isolate recoverable AI deficiencies and preserve valid evidence.
- AI proposes, human approves; explicit current evidence and provenance, immutable source files and historical media; no silent fallback, auto-approval, automatic paid retries or hidden GPU launches.
- GitHub-first: inspect exact branch and PR; implement and test a consolidated increment; fix Ruff lint/format, mypy and regression failures in GitHub; verify full CI on exact final head before issuing local update commands. Then one focused Windows regression/real-world/UI acceptance.
- No unnecessary isolated development or approval cycles; seek approval at meaningful gates. Owner authorization required for paid calls, live GPU jobs, protected project changes, merges and releases.
- Keep this register updated with implementation AND acceptance evidence in the same PR/commit whenever state changes. Never silently renumber, delete or override decisions. Record proposed scope/priority changes separately until accepted.
- Maintain the [User Manual](../user_manual/VSCS_User_Manual.md), [operator help index](../user_manual/README.md) and [Episode Runbook](../user_manual/VSCS_Episode_Production_Runbook.md) for every material user-facing capability or changed step in the same PR/commit; record scope/verification level and link the current procedure. If no operator change, record that documentation impact was assessed. The backlog alone governs current status/next work; the manual governs how to operate, not a second live backlog.

## 4. Ordered delivery checklist

### W0 — Baseline and integration reconciliation

- [x] W0.1 Engineering baseline and protected-data reconciliation (historical accepted scope; [evidence](../engineering/VSCS_W0_Integrated_Delivery_Starting_Baseline_v1.md)).
- [ ] W0.2 VERIFY latest Windows code baseline, clean tracked tree, protected data and current project IDs; preserve known untracked audit files.
- [ ] W0.3 VERIFY outstanding older PR ancestry/integration and actual default-branch merge state before release; no blanket merges.

### W1 — Governed canonical references (Issue #61)

- [x] W1.1 MASTER registration, locking/version governance and derived candidate route implemented; actual console MASTER locked.
- [x] W1.2 Cross-view cinematic-use acceptance demonstrated on Windows, 2026-11-27; separate from strict canonical geometry approval.
- [ ] W1.3 VERIFY current CAP/Asset/required-view approval and freshness for first-shot bindings; no universal readiness claim.
- [ ] W1.4 DEFERRED precision angle / unseen geometry / Qwen workstation refinement (W2.5.3.7C.6): reopen only for material cinematic failure or strict explicit geometry requirement.

### W2 — First governed video / production preparation

- [x] W2.1 Provider source reconciliation: governed MiniMax H3 Ref2VA 15 s single-span first trial candidate; LTX-2.5 ~18 s multi-span fallback subject to qualification. [Provider decision](../engineering/VSCS_W2_1_Video_Generation_Capability_Reconciliation.md).
- [x] W2.2 ACCEPTED for first actual governed 15-second instrument clip (M1, 2026-12-21; W2.7.6 and AP2-MOTION-04/AP2-MEDIA-01/AP2-EP-01). The original blocked/failed attempts remain preserved. Every new Shot still requires independently current readiness and fresh consent; this is not blanket approval of another provider or Shot.
- [ ] W2.3 DEFERRED H3 timed multi-frame enhancement (#52); consider only after actual clip continuity evidence. Historical Issue #61 W2.3 cinematic CAP/Asset Resolver is a distinct implemented capability; its live readiness verification is W2.7.2.
- [ ] W2.4 IMPLEMENTED automated CAP prose/structured knowledge proposals; verify actual accepted fields for first shot in W2.7.2. [W2.4 procedure](../engineering/Issue_61_W2_4_Automated_CAP_Guidance_Completion.md).
- [ ] W2.5 VERIFY remaining CAP quality/correction acceptance only as needed; do not resume suspended refinement without production impact.

#### W2.6 — Production-driven quality governance

- [x] W2.6.1 ACCEPTED automated asset criticality, authoritative evidence, contextual and hybrid classification. Live semantic proposal + cache qualification; explicit operator approval.
- [x] W2.6.2 ACCEPTED shot-driven reference requirements; reviewed scope and specific view demand.
- [x] W2.6.3 ACCEPTED proportional cinematic acceptance; preserve uncertain/material distinctions.
- [x] W2.6.4 ACCEPTED correction prioritisation.
- [x] W2.6.5 ACCEPTED integrated Production Preparation; [CI 3227](https://github.com/npayne10/video_series_studio/actions/runs/47395216056), Windows 3225 + 2 skips; workstation P2→P4 on completed review.
- [x] W2.6.6 FUNCTIONALLY ACCEPTED AI-assisted assessment, explicit confirmation, cache and UI enhancements; no further engine development requested.
- [x] W2.6.6A FUNCTIONALLY ACCEPTED context-aware evaluation of isolated MASTER versus scene/video; console live 6/6, correct viewpoint N/A.
- [x] W2.6.6B FUNCTIONALLY ACCEPTED central model configuration; real inference using configured model.
- [x] W2.6.6C FUNCTIONALLY ACCEPTED resilient quotation validation; live response succeeded and regression covers partial response preservation. [Final application CI](https://github.com/npayne10/video_series_studio/actions/runs/47633253312).
- [ ] W2.6-Q1 VERIFY final Windows Ruff, mypy, targeted/full regression on final code.
- [ ] W2.6-Q2 VERIFY live visual cache hit (0 requests / 1 hit) and completed reviews across reopen, using unchanged evidence where possible.
- [ ] W2.6-Q3 VERIFY real material/minor-defect workflow only if genuine findings occur; controlled regression already covers both. Do not invent defects or spend to force outcomes.

#### W2.7.1 — FUNCTIONALLY QUALIFIED Resolve outstanding production references

- [x] W2.7.1-01 Identify missing bay locked MASTER and inventory files/library; no existing candidate found.
- [x] W2.7.1-02 Generate one external ChatGPT bay candidate with two existing prop references; operator saved image.
- [x] W2.7.1-03 Register approved locked bay MASTER in Assets. Operator selected generated candidate; 2026-12-06 post-registration screenshot confirms CAP-LOC-001-REF-0017, no reference coverage warnings and P0→P2. Environmental candidate suitability reviewed; detailed cinematic review remains W2.7.1-06. No application changes or paid calls.
- [x] W2.7.1-04 Resolve bay-specific viewpoint applicability. Operator 2026-12-07 screenshot confirms separate bay viewpoint row removed; 7→6 requirements, P2 5→4, P0/P1 remain zero, no reference coverage warnings. Bay MASTER retained. No new image generation or code.
- [x] W2.7.1-05 Console front-left qualification: 2026-12-07 operator selected approved MASTER CAP-PRP-002-REF-0003 and saved separate front-left review. Screenshot confirms both console rows P4, 2 current visual reviews, no coverage warnings. Existing reference reused without generating a new image. Exact orthographic geometry and video continuity are not established by this review.
- [x] W2.7.1-06 Consolidated worklist qualification: 2026-12-07 final operator screenshot shows six requirements all P4, four current saved visual reviews, three saved classification reviews, zero unresolved classifications and no coverage warnings. All four reviewed references reuse; two contextual assets no work. Final screenshot supplied after request for refresh/reopen; independent reopen sequence and protected-file hash audit not separately supplied (W0.2/W2.6-Q2 remain open). No full CAP/Asset binding or production execution acceptance inferred.

#### W2.7.1A — Issue #67 automated MASTER generation (practical AP1 accepted; residual requirements retained)

**Historical placement approved 2026-12-07: W2.7.1A before W2.7.2.** Practical first-MASTER scope accepted 2026-12-08 and progressed through AP2 under D-030; residual requirements below remain open and must not be reimplemented just because the original checklist is unchecked. Manual import remains supported; all new paid generation requires separate consent. [Approved target specification](../engineering/Governed_OpenAI_MASTER_Generation_Specification_V1.md), [Issue #67](https://github.com/npayne10/video_series_studio/issues/67).

- [ ] 67-A IMPLEMENTED and exercised in the practical AP1 workflow (2026-12-08); verify broader source/context variants only when needed. Offline Story/CAP/shot-driven prompt and related-reference selection, source fingerprints, reviewed constraints and unresolved design blockers.
- [ ] 67-B IMPLEMENTED editable image model dropdown (shared Refresh Models, GPT Image name filter, manual/empty option, no inference), dedicated Settings and one-call adapter, bounded per-asset attempt/consent. Practical in-app API attempt demonstrated in AP1; explicit live cache/cost, broader compatibility and full qualification outstanding. Central Settings dedicated image-generation model, parameters, credentials, provider compatibility, consent, budget and one-attempt guard.
- [ ] 67-C IMPLEMENTED internal exclusive attempt reservation, isolated PNG and provenance, stale/failure handling and offline integrity inspection; practical persistence/registration demonstrated in AP1; detailed interrupted-attempt recovery remains outstanding. Image generation/edit request and immutable candidate persistence, SHA-256, origin/provenance, standardised new MASTER paths, restart/idempotency and failure handling.
- [ ] 67-D IMPLEMENTED practical candidate preview, human field review, reject/defer and separately consented regeneration; practical AP1 workflow accepted within demonstrated scope, remaining enhancement and exceptional-path qualification retained. Advanced context-aware scoring, ROI correction and extensive history UI deferred under D-030; preserve all attempts and original requirements.
- [ ] 67-E IMPLEMENTED and practical first-MASTER lock/source-hash qualification accepted 2026-12-08, with honest API provenance and current reviewed context. Existing/historical authority blocks replacement. Explicit approval/lock/version registration, dependent-reference protection and atomicity remain acceptance requirements; interrupted multi-store recovery and replacement not yet qualified.
- [x] 67-F ACCEPTED (practical first-MASTER/shot-reference integration scope): initial API-origin MASTER integration with existing derived generation, approval and shot-driven coverage/readiness hash checks; manual import retained. CI and live integration accepted for the tested scope. Windows operator evidence 2026-12-08: API MASTER CAP-PRP-001-REF-0001 persisted locked with matching source hash and was recognized in Production Preparation, MASTER review P4, no coverage warnings. Generate Production References explicitly reports MASTER authority verified. Remaining shot-specific front-left demand P2: Prop category generation UI exposes only category-template views; controlled multiple-angle qualification supports cardinal views only. Targeted gap: provide an explicit governed three-quarter front-left request from the locked MASTER with orientation-specific prompt, candidate provenance and independent visual review. Do not generate unrelated cardinal views or alter the approved Shot to hide this gap. No GPU submission performed at this checkpoint. Targeted implementation now committed: direct one-view action on reviewed Production Preparation row; explicit front/rear-left/right orientation, current MASTER hash and shot evidence, distinct orientation metadata, provider job lineage, duplicate prevention and Candidate-only registration. Tests added for orientation dispatch, stale/forged authority, cancellation, candidate lineage and source preservation. Exact-head generation CI passed (3,283 tests). Windows screenshots on 2026-12-08 show one local Qwen front-left Candidate, independent gallery approval to Supplementary/Approved — Locked/Production View — Approved and original API MASTER still Approved/Locked. Subsequent consolidated qualification passed: protected MASTER SHA-256 exact match, independent shot suitability, both P4 and selective MASTER review restoration, full Windows regression and GitHub CI; see Section 2. Operator approved a targeted workflow-clarity correction: restrict B.5.26 local Candidate controls and older XCIC feedback regeneration to their managed lineage; provider-neutral guidance and shot-driven entry point; preserve historical evidence and correction functions. No repeated generation required. Under D-030, fundamental quality/continuity defects and ambiguous operator procedures remain production-critical; defer only refinements that do not materially affect the output or safe execution.
  - AP1 selective visual review validity (owner approved 2026-12-08): Windows HEAD df2955654d433a43c5ee35cd45ae640093e02ea4, Ruff/mypy pass, 3,283 passed, 2 expected Windows symlink skips. Reference approval persistence and legacy control restrictions confirmed. Operator observed both requirements P2 after derived approval; global report fingerprint invalidated earlier MASTER review, and current front-left review reports mandatory viewpoint observation. Targeted correction: independently bind saved observations to exact reviewed requirement, authoritative shot/planning evidence, verified MASTER and selected approved image identity/version/hash. Retain unaffected reviews and all history; expose stale reasons. Legacy MASTER-only report recovery requires exact reconstructed fingerprint and no conflicting historical observation. No provider calls, automatic approval or mandatory readiness changes. GitHub CI and Windows selective validity qualification pending; complete independent front-left suitability and MASTER hash check before AP2.

- [ ] 67-G Consolidated GitHub CI and Windows tests passed; authorized real first-MASTER API image trial, registration, approval and AP1 shot-reference qualification demonstrated. Downstream first instrument execution and scoped Episode acceptance later demonstrated in AP2. Remaining: explicitly evidenced live cache/cost behavior, reopens/replacement/recovery where applicable and broader production scope; preserve these gaps.

#### W2.7.2 — Integrated production readiness (after W2.7.1)

**AP2-SPEC (2026-12-09):** Operator qualification reproduced a generic Camera Draft after accepted proposal compilation. The authoritative compilation map translates automation `SC` target IDs into governed `SCN` Shot IDs; all five specialist lookups must use that map, Story revision and project scope. Existing drafts remain untouched; re-create the unapproved Camera Draft and verify accepted values before marking Ready. Continuity keeps governed package identities, asset state and conflicts rather than overwriting them with proposal snapshots. Exact-head CI #1742 passed (3,306 tests, Ruff/mypy clean); Windows UI verified accepted Camera, Lighting and Environment values and CURRENT Planning Integration on 2026-12-09. Performance and Continuity live integration still to qualify; no provider submission authorized.

**AP2-REF (2026-12-09):** Windows Asset Compiler shows Ready/compiled CAP-PRP-001 with primary MASTER and shot-specific production view. Timed Asset Presence shows correct unsaved defaults (24 FPS, 360 frames, 0–359). Governed Reference Suitability Review only offered the MASTER because its path parser omitted the Asset Compiler's `file_path` field. Targeted fix carries supplementary candidates forward with distinct review IDs and explicit human provider-readiness review; no automatic approval, changed aspect tolerances or provider submission. Baseline CI #1745 passed (3,307 tests); both rows and previews verified on Windows. ReferencePlan and timed presence remain unapproved; AP2-REF-02 addresses the next dimension blocker.

**AP2-REF-02 (owner approved 2026-12-13):** Implemented a provider-policy capability for independently sized supporting canonical MASTER/derivative pictures under verified MiniMax H3, shared by suitability and XPC reference resolution/selection. Local ComfyUI source lines 284–285 and 314–329 confirm `match` uses independent aspect-preserving area scaling, grid rounding and disabled cropping. Square CAP-PRP-001 MASTER and supplementary images can be reviewed for 1280×720 without altering bytes or tolerance. Exact anchors, LTX, unknown-provider constraints, human approval, identity, coverage, freshness and capacity remain. New H3 policy fingerprint requires fresh explicit suitability review of prior projections. Windows review passed on 2026-12-14 with both square references explicitly approved and retained in the persisted UPD; exact-head CI #1746 passed (3,338 tests). No GPU/provider submission. [Operator procedure](../user_manual/VSCS_User_Manual.md#ap2-ref-02--provider-aware-reference-dimensions).

**AP2-OPEN-01 (owner approved 2026-12-14; implemented, Windows qualification and exact-head CI pending):** Operator evidence for EP-001-SCN-001-SHT-001: AP2-REF-02 explicit suitability persisted PASS (two square canonical prop references, 2/5 direct), Timed Asset Presence persisted 24 FPS / 360 frames / 0–359, UPD compiled and Phase 19.4 Approved for Production, ProductionTask compiled and Ready. After supplying session H3 connection settings, no-generation preflight reached opening authority and blocked on previous-Shot inheritance for a series-entry Shot. New composition must resolve exactly one required, explicitly reviewed `start_frame_reference` Shot composite, exact target dimensions, project-local image, current checksum, provider profile and frame-zero coverage (exclude future/inactive assets). Existing continuous/legacy boundary routes retained; a new composition cannot silently fall back to a previous frame. New Add Opening Frame import control reuses Reference Suitability; XPC rejects changed reviewed H3 opening file facts, the opening is excluded from direct picture slots, H3 frame-zero guide remains checksum-pinned. Existing canonical images untouched. Offline Instrument Inspection-shaped regression compiles 360 governed / 362 native temporal frames, 2 direct pictures + 1 opening guide using the actual committed workflow; this does not qualify native spatial dimensions or GPU fit. Windows qualification completed and formally accepted on 2026-12-16 using the AP2-OPEN-03 reference-anchored composition and current replacement task; see AP2-TASK-01. [Manual](../user_manual/VSCS_User_Manual.md#ap2-open-01--governed-shot-opening-frame-authority-h3). No live provider requests/generation authorized.

**AP2-OPEN-02 (owner approved 2026-12-14; offline adapter and authority/UI implementation 2026-12-15):** Automated Governed Shot Opening Frame Generation is the next AP2 functional package before completing AP2-OPEN-01 Windows qualification. Generate a shot-specific opening candidate inside VSCS from current governed planning, explicit frame-zero presence and approved canonical references, using central image-provider configuration, isolated candidate provenance, technical/visual evaluation and explicit human suitability approval. Preserve the inherited closing-boundary route and existing exception/recovery import. No external manual image generation as a mandatory normal workflow step. Use D-031 bounded LADE work plus ChatGPT/Codex core-authority integration. [Approved scope and regression gates](../AP2_OPEN_02_Governed_Opening_Frame_Generation.md). LADE reported architecture gaps but the authorized checkout remained non-writable; ChatGPT/Codex implemented the offline request/consent/candidate contract with fake-provider tests. Existing supporting-only ReferencePlan approval then persisted timed presence resolves the presumed circular dependency. Dedicated local Qwen adapter, suitability freshness at approval/UPD re-resolution and persisted H3 execution gate, and candidate review UI are implemented with offline tests. Windows node/model preflight and first candidate technical generation passed; composition/pose correction and visual qualification plus configured automated visual evaluation remain open; do not use manual import as the normal route. No live image/video execution or spend authorized; AP2-RES-01 remains independent.

**AP2-OPEN-02 — Governed Opening Composition and Viewpoint Correction (owner approved 2026-12-15):** First controlled Qwen still successfully produced a 1280 × 720 unapproved candidate, but the operator preview revealed incorrect flat-lying pose, substantially elevated camera and unintended connector reveal. Technical generation PASS; visual qualification FAIL. Preserve candidate and canonical files. Correct the shared provider-neutral prompt policy: separate physical opening state/support from specific camera composition (takes precedence over coarse labels), distinguish MASTER identity and reviewed derivative framing by actual input order, include frame-zero canonical identity, expose exact request in no-generation readiness. Revised fingerprint invalidates earlier attempts for current approval/reuse; no hardcoded upright pose or asset-specific viewpoint. Resolve ambiguous source pose through governed planning and specialist refresh. Continue with exact-head CI and Windows no-generation review, then a separately approved single still attempt. Automated semantic visual evaluation and AP2-RES-01 remain outstanding. No new live provider submission/merge authorized.

**AP2-OPEN-03 — Governed Reference-Anchored Opening Composition (owner approved 2026-12-15):** Qwen attempts 2–3 remained wrong-side and overfilled despite corrected governed viewpoint and framing. Implement the bounded CPU route using reviewed full-coverage supplementary viewpoint evidence, automatic contrast bounds proposal, explicit source/placement confirmation, deterministic full-source resampling and neutral edge extension, named consent and existing isolated candidate/freshness/approval gates. [Scope and qualification](../AP2_OPEN_03_Governed_Reference_Anchored_Opening_Composition.md). No fourth Qwen attempt or video execution authorized. Windows reference-anchored visual qualification and persisted H3 no-generation preflight passed; owner formally accepted AP2-OPEN-01 and AP2-OPEN-03 on 2026-12-16.

**AP2-TASK-01 — Governed Production Task Authority Refresh and Supersession (owner approved 2026-12-16):** AP2-OPEN-01 and AP2-OPEN-03 formally accepted after governed reference-anchored review, current Phase 19.4 approval, replacement task and one-span H3 no-generation preflight. The prior READY task retained old UPD authority with two prop references and no opening; explicit replacement/supersession succeeded. Implement derived task freshness, successful compilation-only persistence, current replacement validation, operator readiness/scheduling/queue safeguards, and early H3 stale-authority rejection. [Scope and qualification](../AP2_TASK_01_Governed_Production_Task_Authority_Refresh_and_Supersession.md). Windows qualification passed and formally accepted 2026-12-16: Current/Historical rows persisted, historical preflight disabled, deterministic recompilation retained exactly two rows, one-span current H3 no-generation preflight passed. No live job authorized.


**AP2-RES-01 — Governed Resolution Qualification (owner approved 2026-12-16):** Bind expected native 608×352 from the historically observed 0.20 MP selector baseline to the current governed 1280×720 output without raising the GPU pixel budget. Validate the native resolution route, preserve the whole raster using explicitly disclosed 1244×720 fit + 18px black side padding each, independently probe source/normalized/final dimensions and preserve the existing temporal frame grid. [Scope and qualification](../AP2_RES_01_Governed_Resolution_Qualification.md). Offline implementation and synthetic CPU media tests; Windows no-generation UI qualification passed and owner formally accepted 2026-12-16. Installed/runtime dimensions and GPU fit remain unverified. AP2-HW and separate live authorization remain required.

**AP2-PERF (2026-12-09):** Correct explicit no-speech placeholders in Performance proposals for Shots with an empty dialogue requirement. Existing current Proposed records can be repaired offline with operator confirmation and original text retained in metadata; review and acceptance remain independent. Genuine dialogue is preserved. Live operator qualification pending; no provider or GPU execution authorized.

- [ ] W2.7.2-01 Verify current approved Story and persisted Ready Episode/Scene/Shot, correct duration/continuity and source revisions; accepted proposals actually compiled.
- [ ] W2.7.2-02 Complete reviewed CAP knowledge, Visual Identity, Production Notes, Facts, Capabilities, Constraints for visible assets; preserve deferred facts.
- [ ] W2.7.2-03 Verify actual approved Asset + CAP + required reference authority; use explicit cinematic binding opt-in only where warranted; retain two reviewed nonvisual scopes.
- [x] W2.7.2-04 Mark eligible visible Asset Resolver bindings Ready; record fresh counts, no unresolved/Draft/stale visible dependencies. Windows UI evidence 2026-12-09 for the instrument Shot.
- [x] **AP2-HW — Centralised Hardware Qualification (owner implementation approval 2026-12-16):** Extend shared Settings/Shot Planner inventory with endpoint RAM and version; H3 current-task no-generation readiness separately reports exact governed/native frames and fresh endpoint-specific CUDA, VRAM/RAM, exact loader models, required nodes, idle queue, disk and media-tool observations. Existing live execution probe enforces the inventory gates; no inference of memory fit from short historical jobs. [Implementation and Windows qualification](../AP2_HW_Centralised_Hardware_Qualification.md). Exact-head CI passed and Windows Settings/current-task hardware screenshots supplied; owner formally accepted 2026-12-17. Inventory only; no job or media approval authorized.
- [ ] **AP2-EXEC-01 — Controlled Governed H3 Video Execution Qualification (owner implementation approval 2026-12-17):** Current READY one-span task review, one-use explicit consent, shared exclusive production launch claim, fresh authority/inventory, durable provider receipts and hardware samples, independent native/final validation, GENERATED-only managed video pending visual QC. [Scope and operator procedure](../AP2_EXEC_01_Controlled_Governed_H3_Video_Execution_Qualification.md). Exact-head CI passed and owner authorized one live attempt 2026-12-17. Technical PASS: 608x352/362 native frames; 1280x720/360 final frames at 24 fps; 713.824 s; sampled endpoint peak VRAM 15.62 GiB and RAM 28.57 GiB. Visual FAIL: crop, invented faceplate component, viewpoint drift and abrupt cut. GENERATED only, approval and task completion explicitly withheld. Preserve claim and video; no retry authorized.
- [x] **AP2-PROG-01 — Centralised Provider Execution Progress Monitoring (owner implementation approval 2026-12-17):** Opt-in persistent Settings toggle; endpoint-wide read-only real terminal log buffer, queue/history/GPU/RAM observation, auto-open shared modeless feedback window; H3 indeterminate activity, elapsed and execution-phase callbacks. [Procedure](../AP2_PROG_01_Centralised_Provider_Execution_Progress_Monitoring.md). Exact-head CI passed (3449 tests); Windows no-generation manual window/actual ComfyUI 0.48.0 terminal and Settings toggle qualification PASS confirmed by owner 2026-12-19. Windows live auto-show verified by owner during separately authorized AP2-MOTION-02 correction on 2026-12-20. No media approval.
- [ ] **AP2-MOTION-01 — Governed Camera Motion and Temporal Consistency Qualification (owner implementation approval 2026-12-19):** Correct explicit full-shot single-span push-in conditioning, preservation of reviewed camera/shot constraints, guide-vs-reference semantics and exact workflow prompt review (no generation). [Scope and Windows qualification](../AP2_MOTION_01_Governed_Camera_Motion_and_Temporal_Consistency_Qualification.md). Preserve the opening, underlying task authority, baseline workload, prior generated evidence and exclusive claim. Windows no-generation exact conditioning review evidenced 2026-12-19; live visual result remains pending.
- [x] **AP2-MOTION-02 — Governed Corrective H3 Execution and Temporal Visual QC (owner implementation approval 2026-12-19):** Separate human rejection of the first technically qualified candidate, one exclusive successor claim and distinct one-use consent; verify unchanged package/model/seed/reference/guide/workload, changed motion conditioning and immutable predecessor evidence. Explicit full-clip human per-criterion QC; reject failures, gate corrective approval on PASS, no automatic production approval, selection or completion. [Scope and qualification](../AP2_MOTION_02_Governed_Corrective_H3_Execution_and_Temporal_Visual_QC.md). Windows execution/governance formally accepted 2026-12-20; corrective technical generation succeeded but explicit temporal QC FAIL; both rejected candidates retained, no media approval.
- [x] **AP2-MOTION-03 — Governed Camera Trajectory and Viewpoint Control (owner implementation approval 2026-12-20):** Review-only native chained timeline guides derived from approved opening, exact rejected predecessor provenance, fixed 15-second stationary single-prop scope; explicit composition-only review. No third launch or media approval. Exact-head CI PASS (3468 tests); Windows previews and persisted composition review evidenced 2026-12-20, owner authorized AP2-MOTION-04; runtime must check the explicit accepted decision. [Scope and Windows qualification](../AP2_MOTION_03_Governed_Camera_Trajectory_and_Viewpoint_Control.md).
- [x] **AP2-MOTION-04 — Governed Multi-Anchor H3 Execution and Temporal Visual Qualification (owner implementation approval 2026-12-20):** Rapid delivery of the existing H3 route with accepted timeline guides, distinct provider plan/job/claim, fresh hardware and authority verification, preserved rejected predecessors, exact graph and review-bound receipts, generated-only candidate and explicit seven-criterion full-clip temporal QC. [Scope and Windows qualification](../AP2_MOTION_04_Governed_Multi_Anchor_H3_Execution_and_Temporal_Visual_Qualification.md). Exact-head CI PASS (3480 tests); separately authorized live execution 2026-12-20 completed in 704.369 s, 608x352/362 native and 1280x720/360 final at 24 fps, sampled endpoint peak VRAM 15.61 GiB/RAM 29.26 GiB. Exact final checksum matched uploaded clip; explicit temporal visual QC PASS and owner acceptance 2026-12-21. Candidate approved and selected via normal Generated Media workflow; completion blocked by missing task-authority provenance (AP2-MEDIA-01).
- [x] **AP2-MEDIA-01 — Governed Generated Media Authority Binding and Completion Reconciliation (owner implementation approval 2026-12-21):** Bind new directly orchestrated H3 media to proven task authority; exclude historical evidence-only imports without original compiled package; recover only missing binding on the already human-approved and selected multi-anchor candidate using matching persisted claim, authorization, outcome, receipt, temporal QC, composition review and media bytes. Preserve approval, selection, all evidence and rejected predecessors; reject genuine mismatches. Normal completion follows recovery; no GPU/recompile/re-review. [Windows qualification](../AP2_MEDIA_01_Governed_Generated_Media_Authority_Binding_and_Completion_Reconciliation.md). Exact-head CI PASS (3498 tests); Windows UI 2026-12-21 reported original H3 authority binding recovered and verified and two governed lifecycle transitions to COMPLETED, historical task remained superseded. Owner formally accepted 2026-12-21; complete Windows regression/provenance readback has not been supplied.
- [x] **AP2-UI-01 — Production Task Workflow Layout (owner requested 2026-12-21):** Separate normal task workflow, H3 qualification and exceptional recovery into labeled action tabs above the shared task table/status. Keep existing action labels, command wiring, persisted authority and every approval/eligibility gate; no execution or state migration. [Windows layout qualification](../AP2_UI_01_Production_Task_Workflow_Layout.md). Exact-head CI PASS (3499 tests); owner supplied Windows screenshots of all three grouped tabs and formally accepted 2026-12-21. Complete Windows regression logs not supplied.
- [x] **AP2-EP-01 — Governed Episode Completion, Assembly and Final Output Qualification (owner authorized 2026-12-21):** Read-only resolution of the full approved Episode/Scene/Shot hierarchy, current completed video tasks and exact authoritative media selections with persisted completion proof, approved bytes and decoded duration. Explicit human continuity review, immutable planning snapshot/timeline/Shot-set completion declaration, separately authorized CPU-only full-shot silent H.264 1280x720/24 fps assembly with source-frame verification and explicit final visual QC. No provider submission, approval migration, post-production mastering or episode closure by inference. [Scope and qualification procedure](../AP2_EP_01_Governed_Episode_Output_Qualification.md). Windows readiness, full-source continuity review, immutable timeline/complete Shot-set declaration, CPU byte-for-byte copy, technical PASS, explicit human final QC PASS and reopened PASS evidenced 2026-12-21. EP-001: 1 Shot, 360 frames, 24 fps, 1280x720, 15 s, intentionally silent; output SHA-256 `ecc04fb6b1d0abd18a4a6c0ee91bf700fd6df944c279328375eb612f715efa08` exactly matches selected source. Neill Payne formally accepted 2026-12-21. Scope is controlled single-Shot episode qualification, not editorial closure, multi-Shot live qualification or mastering.
- [x] **AP2-EP-01A — Governed Scene Identity Reconciliation (owner implementation approval 2026-12-21):** Windows read-only AP2-EP-01 readiness blocked on Scene ID representation: governed plan `EP-001-SCN-001`, completed task and selected media `SCN-001`; all three exact Shot IDs matched `EP-001-SCN-001-SHT-001`. The Production Task compiler retains episode-relative Scene IDs and Generated Media inherits that scope. Reconcile at the Episode qualification boundary only: require identical stored task/media Scene IDs, exact Episode/Shot scope, and a fully qualified planned Episode/Scene/Shot hierarchy proving the short ID is its exact relative component. Preserve exact matching legacy scopes, reject incorrect or mixed stored identities, retain all original records and timeline source Scene IDs, and report expected/actual IDs on failure. No migration, recompilation, approval changes, GPU or source rewrite. [Scope and Windows qualification](../AP2_EP_01_Governed_Episode_Output_Qualification.md#ap2-ep-01a--governed-scene-identity-reconciliation). Linux development validation PASS: Ruff lint/format, mypy (793 source files), focused AP2-EP-01 suite (20 passed), complete regression (3,519 passed); [Exact-head CI PASS](https://github.com/npayne10/video_series_studio/actions/runs/50869236084): 3,519 tests, 75% coverage. Windows Ruff lint/format (1,884 files) and mypy src (780 files) PASS, 3,517 passed/2 expected Windows symlink skips/2 non-blocking Pydantic warnings in 75.48 s. Windows readiness PASS with the original completed task, approved selected media revision 3 and exact source checksum. Neill Payne formally accepted 2026-12-21. Historical rejected-media preservation covered by automated tests; no separate latest Windows historical-record hash comparison supplied.
- [x] W2.7.2-05 Camera Planner Ready/current (framing, movement, lens, focus, continuity). Windows UI evidence 2026-12-09 for the instrument Shot.
- [x] W2.7.2-06 Lighting Planner Ready/current. Windows UI evidence 2026-12-09 for the instrument Shot.
- [x] W2.7.2-07 Environment Planner Ready/current. Windows UI evidence 2026-12-09 for the instrument Shot.
- [x] W2.7.2-08 Planning Review approved, integrated renderer-neutral package current. Windows UI evidence 2026-12-09 for the instrument Shot. Package PIP-EP-001-SCN-001-SHT-001-094DF8A61FE9; all five PASS.

#### W2.7.3 — Prepare governed generation inputs (after W2.7.2)

- [ ] W2.7.3-01 Production Packages: Action & Performance → Create/Review/Mark Ready & Compile. Historical Windows UI 2026-12-09: current Draft correctly seeded with accepted 15-second stationary inspection narrative, empty spoken content, performance direction and opening/closing/timing states; package `PP-EP-001-SCN-001-SHT-001-52E76D213F4D`, Foundation, valid PIP source. Later AP2 accepted current UPD / task execution; independent Action & Performance Ready/compile step evidence and spoken/general case remain VERIFY, not a first-clip blocker.
- [x] W2.7.3-02 ACCEPTED scoped instrument Shot: compiled approved bindings and refs evidenced by AP2-REF / AP2-REF-02 and accepted downstream task; repeat per new Shot.
- [x] W2.7.3-03 ACCEPTED scoped instrument Shot: current reviewed/compiled UPD persisted and consumed by completed task (AP2-OPEN-01/03, AP2-TASK-01, AP2-EP-01A); repeat per new Shot.
- [ ] W2.7.3-04 Existing provider compilation implemented; direct H3 exact plan/slot/workload compiled and exercised in AP2-MOTION-04. Generic Provider Output/queue-backed routes remain VERIFY; do not repeat the accepted H3 job solely to close this row.
- [x] W2.7.3-05 ACCEPTED scoped instrument Shot: AP2-OPEN-01/03 and AP2-TASK-01 explicitly evidenced current Phase 19.4 approval.
- [x] W2.7.3-06 ACCEPTED scoped instrument Shot: AP2-TASK-01 current replacement/supersession and deterministic recompilation, AP2-MEDIA-01 completion.
- [ ] W2.7.3-07 For queue-backed route, resource registration, schedule revision/approval, Compile Approved Queue; H3 direct orchestration remains distinct.
- [x] W2.7.3-08 ACCEPTED for instrument opening/guide and multi-anchor H3 route (AP2-OPEN-03, MOTION-03/04); generalized multi-asset introductions and other routes still require their own evidence. Separate scene composition from asset review.
- [x] W2.7.3-09 ACCEPTED scoped 15-second H3 instrument route: AP2-TASK-01/HW/RES/MOTION-04 evidenced no-generation readiness and actual workload; repeat all gates and obtain owner duration/route decision for each new provider-limited Shot. Other routes remain VERIFY.

#### W2.7.4 — Controlled first video (after W2.7.3; separate consent)

- [x] W2.7.4-01 ACCEPTED instrument H3 authorized attempt scope: exact authority/plan, source hashes, provider/model/workload and one-use consent evidenced in AP2-EXEC/MOTION-04. No authorization extends to a new Shot or attempt.
- [x] W2.7.4-02 ACCEPTED instrument H3 route: AP2-MOTION-04 authorized job, measured duration/hardware, delivered verified playable clip and durable claim/receipt; rejected prior distinct attempts preserved. No automatic retry.
- [ ] W2.7.4-03 Scoped persisted task completion/reopen and exact selected output verified in AP2-MEDIA-01/AP2-EP-01; broader failure/restart/recovery and independent historical-record hashes remain VERIFY. Failures stop at owning gate.

#### W2.7.5 — Actual generated-video QA and repair

- [x] W2.7.5-01 ACCEPTED instrument silent clip technical QA (AP2-MOTION-04/AP2-EP-01: playable H.264, 1280×720, 24 fps, 360 frames, 15 s, intended silence). Audio/generalized media QA remains required where relevant.
- [ ] W2.7.5-02 Instrument visual/intent QA accepted in AP2-MOTION-04 with explicit full-clip review. Earlier console/workstation-specific requirements and more representative cinematic scenarios remain VERIFY when actually relevant; no repeat of instrument job required.
- [ ] W2.7.5-03 Instrument temporal QC PASS accepted AP2-MOTION-04, rejected predecessors preserved. Actual adjacent-Shot continuity and dialogue/audio where applicable are still pending AP3/AP4; do not claim generalized temporal proof.
- [ ] W2.7.5-04 Scoped H3 rejection, corrective attempts and explicit criterion-level QC demonstrated AP2-MOTION-02–04; verify broader Phase 21 findings/repair only for actual unmet needs, preserve attempt limits and evidence. Do not redevelop the existing QC controls.
- [x] W2.7.5-05 ACCEPTED instrument scoped selection and preserved rejected candidates: AP2-MOTION-04 and AP2-MEDIA-01. Repeat independent approve/select or reject for each new Shot and attempt.
- [x] W2.7.6 ACCEPTED for first governed playable clip (M1) on 2026-12-21: approved/selected H3 instrument video, current completed task, owner-accepted temporal QC and scoped AP2 episode qualification. Provider qualification/observed workload retained in AP2-EXEC/MOTION records; broader provider yield/throughput measurements remain W7.6. No general episode closure or unqualified model/route approval.

### W3 — Multi-shot timeline and scene assembly (M2; Phase 23 foundation)

- [ ] **AP3-01 — Commercial Teaser Scope and Production Readiness (owner authorized 2026-12-21; D-030; IN PROGRESS):** [Scope/readiness record](../AP3_01_Commercial_Teaser_Scope_and_Production_Readiness.md) and [importable Story](../production/XORIX_AP3_The_Perimeter.txt) prepared. Owner approved **XORIX — The Perimeter** on 2026-12-22: Chapter 4 orbital encounter, Arrival → Encounter → Containment, ISG Mauritania/Xorix/Zagkron fleet, one orbital Scene, 3 × 15 s, 1080 frames, 1280x720/24 fps, silent full-source hard-cut rough cut. Owner reported older Xorix project and prefers fresh project with XPD reuse. Supplied XPD v1.1 contains 156 unique IDs, 154 legacy Locked but all PRL-0, no embedded media; exact identity candidates CAP-SHP-001 Mauritania, CAP-PLN-002 Xorix, CAP-SHP-006 Zagkron Battleship, CAP-ENV-004 Xorix Orbit. Existing importer verified in source; one-time read-only preview then explicit registry import into a fresh current-version project; Windows completion screenshot confirms 156 created, zero updates/unchanged/conflict/invalid. Story Analysis screenshot confirms one section, 28 spans, 12 extracted entities, one false dialogue record (quoted chapter title), six AI-proposed entities, 40 graph nodes/11 edges; OpenAI provider used. AI Entity Review evidenced six proposed, two existing (IDs clipped), four new classifications (Zagkron formations, Guild, Kallambar System, Orbit above Xorix); no decisions. Source confirms current separate Canonical Library Resolve Story Entities → Review XPD Matches supports cached deterministic proposals, Choose Existing Asset and explicit Location→Environment corrections; preserve CAP-SHP-006 (if suitable), CAP-ENV-011, CAP-ENV-004; Guild recommended Scene Continuity in actual runtime. Final screenshot confirms five resolved existing IDs (CAP-SHP-001, CAP-PLN-002, CAP-SHP-006, CAP-ENV-004, CAP-ENV-011) and Guild Scene Continuity, two Location→Environment corrections; no new identity indicated. Static summary retained initial 2/4 counts despite updated rows; reopened review now confirms 5/1 match counts and all six saved dispositions (Guild no_match intentional). Cached Story Validation: graph valid, one unresolved speaker (quoted chapter title, not actual speech), zero low-confidence nodes, one timeline event. The narrow graph pane with unreadable initial scale is a CU presentation finding, not a production blocker; use splitter/Fit/Zoom as workaround. No duplicate creation necessary; exact project/registry/provenance readback still pending. Windows STORY-001 Approved, metadata 100%, Missing None after operator manually added synopsis/themes; no governed production plans. Owner requested automatic metadata preparation (W8.1-META, below). Legacy status projection is not current CAP/MASTER/reference/production approval. Verify exact local project/Story identity, imported canonical matches/provenance, reviewed entity decisions and Story validation/approval; verify persisted plan and Shot readiness before acceptance; only develop visible assets and needed views. Preserve older Xorix and instrument projects. Existing assembly routes retained; live multi-Shot continuity/rough cut/M2 still open. No code, GPU, paid request or publication authorized by this planning increment.

- [ ] **AP3-01A — Existing XPD Asset Migration and Canonical Authority Reconciliation (D-037; owner approved 2026-12-23; IN PROGRESS):** [Refined scope, route contract and acceptance plan](../AP3_01A_Existing_XPD_Asset_Migration_and_Canonical_Authority_Reconciliation.md). Reuse existing XPD metadata import, CAP services, missing-MASTER attachment, Issue #67 OpenAI first-MASTER generation/review/lock, reference library and resolver. Scope covers safe project-local discovery/preview and routing for required assets only, Route A existing reviewed MASTER, Route B current reviewed CAP and separately consented first-MASTER API candidate where justified, preservation of operator-reviewed identities/categories/scope (including Guild continuity), idempotence, provenance/hashes and dependent proposal refresh. No competing canonical authority, duplicate engine or automatic approvals; replacement/recovery remain separate.
  - [x] AP3-01A-01 — User Manual, GitHub source and AP1 evidence assessment; combined scope approved.
  - [ ] AP3-01A-02 — Qualify Route A with CAP-SHP-001: existing image copied by operator, verify actual path/bytes/origin, missing Draft CAP creation and locked MASTER/reopened evidence, independent CAP review and approval as appropriate.
  - [ ] AP3-01A-03 — Qualify Route B with a genuinely required first-MASTER asset lacking suitable prior media and existing/historical authority, or evidence-backed no-new-image decision; separate paid consent; structural proposal scope and actual Draft Shot bindings before CAP Batch. Reuse AP1 evidence and existing mocks; no redundant spend.
  - [ ] AP3-01A-04 — Reproduce and implement only proven integration gaps: discovery/reconciliation routing using existing surfaces; preserve saved human match/category/scope decisions and refresh only affected proposals with current dependency authority, no paid re-analysis. Respect CU-01–03 and avoid duplicate UI/service.
  - [ ] AP3-01A-05 — Consolidated exact-head CI, local regression and UI qualification; update Backlog/User Manual/Runbook, seek explicit owner acceptance; return to AP3-01.

- [ ] W3.1 VERIFY existing timeline/assembly capability and approved media-selection contracts; reconcile proposed postproduction architecture with existing workflow, no silent migration.
- [ ] W3.2 Produce at least a second governed shot through W2.7 per-shot gates, approve and select; assess cross-shot identity, camera, screen direction and narrative continuity.
- [ ] W3.3 Resolve episode shot set; stage approved media, in/out frames, order, trim/transitions, duration, handles and immutable revision; no rewrite of approved originals.
- [ ] W3.4 FFmpeg/assembly execution, persisted playable rough cut, preview/verification, restart and revision comparison.
- [ ] W3.5 Scene/sequence/episode assembly operator review; timeline timing baseline for dialogue. Close M2 with two or more accepted shots, not an empty UI.

### W4 — Voice, narration and dialogue (Phase 22.1–5)

- [ ] W4.1 Audit existing audio/voice capability; define canonical voice identity, speaker rights/consent and pronunciation/performance profiles.
- [ ] W4.2 Compile dialogue/narration tasks from approved script and rough-cut timing, per-speaker text, language, emotional direction, pauses.
- [ ] W4.3 Configure governed TTS provider and explicit budget; generate approved voice samples/takes, save provenance and immutable source audio.
- [ ] W4.4 QA intelligibility, identity, pronunciation, timing and performance; select accepted takes, revise only affected segments.
- [ ] W4.5 Persist synchronized dialogue/narration tracks with timeline and revision dependencies. Owner approves voice/timing.

### W5 — Shot-level lip-sync (Phase 22.6–8; M3)

- [ ] W5.1 Identify visible speaking faces and dialogue segments; no lip-sync on narration/offscreen/non-speaking shots.
- [ ] W5.2 Validate provider capability, masks/tracking, frame ranges, multiple speakers where required, source identity and approved audio.
- [ ] W5.3 Authorize controlled lip-sync run; register new derived media with exact source and audio lineage.
- [ ] W5.4 QA audiovisual synchronization, identity, expressions, unwanted motion, technical quality and continuity; reject/repair selectively.
- [ ] W5.5 Select approved synchronized media without destroying rough-cut/source clips; verify timeline timing and owner acceptance of spoken proof (M3).

### W6 — Sound, music, finishing, mastering and export (M4)

- [ ] W6.1 Generate/select ambience and SFX including shot-specific events; rights, timing and provenance.
- [ ] W6.2 Music cue plan, provider/asset selection, license/rights, approved music takes and transitions.
- [ ] W6.3 Dialogue/SFX/music mixing: balance, timing, fades, clipping/loudness, audio QA and synchronized tracks.
- [ ] W6.4 Postprocessing, color/continuity finishing, titles/credits and subtitles/captions when required; keep non-destructive source linkage.
- [ ] W6.5 Final episode timeline and playback review, complete coverage, no stale media, technical and editorial QA.
- [ ] W6.6 Human episode approval; MasterProfile, actual mastered file, export profiles (delivery dimensions, codec, audio, captions).
- [ ] W6.7 DeliveryArtifact, checksum/manifest, archive, reopen/verify final export and human delivery acceptance (M4).
- [ ] W6.8 Publishing pathway: metadata, thumbnails, titles/descriptions, rights/attribution, delivery platform requirements; explicit publication consent, verify uploaded/delivered result where applicable.

### W7 — Representative complete pilot episode (M5)

- [ ] W7.1 Agree pilot scope and current accepted shot list (69 planned E01 shots are not automatically approved); confirm measurable production requirements.
- [ ] W7.2 Complete in-app MASTER generation automation #67 if still outstanding, or obtain explicit scoped decision on MVP manual alternative; full automation target remains tracked to W8.
- [ ] W7.3 Execute actual episode workflow per shot, scene, dialogue, audio and assembly; use reusable assets and incremental production.
- [ ] W7.4 Demonstrate end-to-end quality loop: technical/visual/intent/continuity findings, prioritized repair, selective re-render, persistent QA and human decisions; verify any Phase 21 gaps exposed by pilot.
- [ ] W7.5 Prove coherent approved mastered episode, subtitles/music/SFX where relevant, exports and publishing validation.
- [ ] W7.6 Measure actual shot yield, time, GPU/VRAM, provider costs, regeneration/review overhead and manual interventions; compare quality and production goals, prioritize only material gaps.
- [ ] W7.7 Owner pilot acceptance; record outstanding release blockers, not unbounded perfection work.

### W8 — Production-grade UX, hardening, series readiness and release (M6)

- [ ] W8.1 Consolidate workflow coordinator, continuous readiness, issue/decision UI, dashboard, workspace registry, Story and canonical library navigation. Batch/exception-led operator workflow, consolidated approvals where safe, no redundant configuration.
  - [ ] **W8.1-META — Automated Story Metadata Preparation and Review (owner requirement 2026-12-22; implementation scope/authorization pending):** Runtime AP3 Story Analysis completed with metadata still 67%, missing synopsis and themes; operator manually populated them and achieved Approved/100%. Existing AI narrative metadata (summary/themes; also tone/setting/production notes), persisted Story Intelligence, dashboard and semantic interpretation already supply candidate values; reuse current-revision cached analysis rather than add another provider call or an independent proposal authority. Integrate reviewed missing-field preparation into existing Story Analysis/Story approval workflow and StoryMetadataService. Present proposed synopsis/themes with source revision/provenance, allow operator edit/confirm/decline, never overwrite nonempty human values or invent absent fields; other required metadata remains explicitly supplied or reviewed when trustworthy. Preserve existing source/entity decisions; no status bypass, approval automation, stale-cache application or modification of locked/approved records outside explicit revision policy. Handle metadata-only status restoration safely from matching analysis, verify relevant downstream freshness and idempotence, no redundant reanalysis. Acceptance: tests for missing/both/partial fields, existing metadata preservation, stale/wrong Story/cache, empty summary/themes, cancel, approved/locked, unchanged source/cached reuse/no paid calls, approval gate and persisted Windows reopen. Recommended after current AP3 rough cut and before next new production project, coordinated with CU-08; not a current AP3 blocker or implemented feature.
  - [ ] **W8.1-NAV — OWNER APPROVED / DEFERRED: numbered production workflow navigation** (Neill Payne, 2026-12-09). Revisit under AP6/W8.1 after the first commercial export, or earlier if real operator errors materially impede delivery. Organize the entire menu by production tasks, not internal subsystem names: Story/Analysis; Planning and Shot Proposals; specialist proposal generation and review/acceptance; Canonical Assets and Production Preparation; governed Asset, Camera, Lighting and Environment planners; Planning Review/Integration; Production Packages, Tasks and Scheduling; Execution/Media QA; Episode Assembly and Post-production/Export. Present the Automation substeps (including Performance, Environment, Camera & Lighting, Continuity and Gap Detection) in dependency order, with clear completion/current/blocked/optional state and contextual next-action guidance into the existing governed planners. Distinguish proposal generation, review/acceptance, compilation and Ready authority; reuse current accepted results and avoid duplicate paid requests. Preserve direct specialist navigation, existing prerequisite gates, explicit approvals and provider consent. Approved high-level menu sequence: (1) Project & Story, (2) Planning Proposals, (3) Production Proposals, (4) Proposal Review & Acceptance, (5) Canonical Asset Library, (6) Production Preparation, (7) Governed Shot Planning, (8) Planning Review & Integration, (9) Production Packages, (10) Production Scheduling, (11) Production Execution, (12) Media Review & Assembly, (13) Post-Production & Export. Add context-sensitive User Manual access, clear mandatory/optional distinction and consolidated approval only where governance permits. The design must support returning to earlier tasks and incremental proposal review/compilation where prerequisites require it. Validate against the accepted Episode Production Runbook and representative Windows workflow; approval of future scope does not authorize implementation during AP2.
  - [ ] **W8.1-H3-CONFIG — OWNER APPROVED / DEFERRED: centralised MiniMax H3 connection settings** (Neill Payne, 2026-12-14). AP2 operator evidence: a Ready video ProductionTask was blocked by missing `VSCS_H3_COMFYUI_ENDPOINT`, `VSCS_H3_COMFYUI_INPUT_DIR` and `VSCS_H3_COMFYUI_OUTPUT_DIR`; no provider request was sent. Add persistent endpoint and input/output directory fields to the existing central VSCS Settings interface, with folder selection and explicit read-only connection/path validation, actionable diagnostics and no silent fallback. Use one resolved configuration for readiness checks and the execution binding; preserve existing environment variables for session/automation compatibility with documented precedence (proposed: explicit environment overrides saved settings). Do not persist machine-local paths into governed production authority or change provider execution authorization. Acceptance: settings survive restart, missing/invalid configuration blocks safely, valid settings enable no-generation preflight subject to all other gates, environment overrides work, existing users remain compatible, and User Manual covers setup, precedence and troubleshooting. Schedule under AP6/W8.1 after first commercial export, or earlier only by explicit approval if the workaround materially impedes delivery. AP2 continues with session configuration; AP2-RES-01 remains separate.
- [ ] W8.2 Retire/migrate SSIE, ACPP authority, legacy shot planning, redundant asset resolution and obsolete UI only after replacement parity, persisted data compatibility and regression proof; explicit scoped decision for retained legacy paths.
- [ ] W8.3 Production scheduling/orchestration and provider robustness: resources, graph, queue, worker claims/leases, retry policies, cancellation, monitoring, capability registry, prompt/task integration, output registration, take selection and frame extraction. Verify existing implementation; fill only real gaps.
- [ ] W8.4 Failure injection and recovery certification: provider unavailable, GPU failure/OOM, invalid output, cancellation, stale authority, missing reference, QA failure, app restart, partial write, duplicate execution; no lost or fabricated state.
- [ ] W8.5 Performance and operational measurement: large registries, DB, queue/UI, historical duration/cost estimates, batching, memory/throughput and cost controls using pilot data. Optional cost-tracking/optimization scope decided by owner, not silently dropped.
- [ ] W8.6 Production memory and multi-episode/season coordination; shared asset/version/voice continuity, dependency invalidation, approved source preservation and scheduling.
- [ ] W8.7 Project archive/restore and portability, backup/migration (including legacy MASTER path standardization if justified), credential handling, security/privacy, reproducible install and dependency/model preflight.
- [ ] W8.8 Complete user documentation, first-run setup, troubleshooting, operator guides, current Runbook, known limitations; validate clean Windows installation on supported hardware.
- [ ] W8.9 Consolidated system/regression/UAT with real representative workflows, fix critical/high blockers, document owner-accepted nonblocking limitations. Reconcile open issues and historical PRs by evidence, no automatic closure/merge.
- [ ] W8.10 Release candidate: version, changelog, distribution artifacts, integrity checks, rollback, compatibility, acceptance record. Explicit merge/release approval, production lock and final v1.0 release.
- [ ] W8.11 M6 final product acceptance: independent creator can import Story, approve plans, handle meaningful exceptions, produce and review a complete episode, export and publish repeatably, without manual internal pipeline operation. Owner signs off; subsequent enhancements enter platform evolution.

### CU — Application Consolidation and Cleanup (D-036; subordinate to W0/W8)

**Owner approved CU-01–CU-03 only on 2026-12-22.** Evidence and proposed preservation map: [CU source audit](../engineering/VSCS_CU01_CU03_Application_Audit_and_Preservation_Map.md). AP3/AP4 continue using existing authority; after first finished commercial export, assess production-led UX consolidation before undertaking broader AP6 technical retirement. CU-04–20 are proposed candidate delivery packages, not implementation authorizations.

| ID | Scope / acceptance target | Existing mapping | Status / trigger |
|---|---|---|---|
| CU-01 | Runtime inventory: source, visible hierarchy, recursive menus, tabs/controls, action destinations, conditional dialogs; compare isolated JSON to actual Windows | W8.1 | ACTIVE — enhancement implemented, CI and Windows comparison pending |
| CU-02 | Reconcile current backlog, accepted AP1/AP2 scope, existing code, open issue inventory and sample PR ancestry; no false completion | W0.3, W8.9 | ACTIVE — source reconciliation recorded; runtime findings/owner acceptance pending |
| CU-03 | Workflow authority, preservation and disposition map; review against runtime; no deletion/migration | W8.1–2 | ACTIVE — source map proposed; runtime comparison/owner acceptance pending |
| CU-04 | One authoritative XPD import dialog; preserve row preview, conflicts, explicit import/save and registry semantics | W8.1 | PROPOSED — AP3 only if measured blocker and separately approved |
| CU-05 | Asset-centric UI consolidates registry, CAP, reference and behaviour access while retaining distinct approvals | W8.1 | PROPOSED — after AP4 |
| CU-06 | MASTER, required view, correction experience; restrict legacy correction by lineage, protect immutable evidence | W8.1–2 | PROPOSED — after AP4 |
| CU-07 | Rationalise Story/Scene editor layers; prove dependency and feature parity | W8.2 | PROPOSED — AP6 |
| CU-08 | Single coordinated proposal/review/compilation workflow with cache reuse and required explicit decisions; review Story Analysis graph readability, misleading canonical summary and quote-title dialogue diagnostic with CU-12; integrate W8.1-META reviewed cached synopsis/themes preparation | W8.1 | PROPOSED — after AP4 (material dialogue blockers before AP4 as needed) |
| CU-09 | Unified normal Production Execution entry; retain route-specific qualification, consent/claims/queue and recovery | W8.3 | PROPOSED — after AP4 |
| CU-10 | Connect Generated Media, technical/temporal QC, selection and task completion navigation without conflating gates | W8.1, W8.3 | PROPOSED — after AP4 |
| CU-11 | Consolidate Episode output qualification under Assembly; preserve independent immutable timeline, CPU assembly, final QC and partial-draft/inspection functions | W8.1 | PROPOSED — AP3/AP4 only if material blocker; otherwise after AP4 |
| CU-12 | 13-step named workflow navigation registry, statuses and contextual next action; useful aliases route to same authority | W8.1-NAV | Previously approved future scope; implementation deferred until after AP4 |
| CU-13 | Central Settings, H3 config, advanced provider diagnostics and shared feedback | W8.1, W8.1-H3-CONFIG | Previously approved future H3 config scope; deferred until after AP4 |
| CU-14 | Retire superseded SSIE/ACPP/legacy Shot planning and redundant resolution only after dependency/data/replacement proof | W8.2 | PROPOSED — AP6 |
| CU-15 | Remove or redirect obsolete controls and unused placeholders; retain required AP4 Post-Production | W8.2 | PROPOSED — AP6 |
| CU-16 | Code dependency, inheritance and unused-service audit; no name-based deletion | W8.2 | PROPOSED — AP6 |
| CU-17 | Historical project portability, migration/restore, source hashes and authority parity | W8.7 | PROPOSED — AP6 |
| CU-18 | Reconcile all historical issues, PR tips, merged/default branch state and dispositions; separate owner merge/closure decision | W0.3, W8.9 | PROPOSED — before release |
| CU-19 | Manual, Runbook and contextual help alignment; current labels vs historical procedures | W8.8 | Continuous for every material change; broader cleanup after AP4 |
| CU-20 | Consolidated exact-head CI, Windows/UAT, compatibility, regression and owner release qualification | W8.9–11 | PROPOSED — AP6 |

Before any cleanup removal: current action/handler/service/persistence map; replacement parity and negative tests; preserve historical immutable authority, evidence and recovery; exact-head full CI; Windows regression/operator acceptance; manual/Runbook/readiness updates; explicit owner authorization. Do not create a second approval, a second provider store or a duplicate paid execution path.

## 5. Open issue and conditional backlog reconciliation

GitHub open issue inventory refreshed 2026-12-22 during CU-02: 9 open issues and 48 open PRs. These are dispositions, not administrative closures.

| Issue | Scope | Disposition / trigger |
|---|---|---|
| [#67](https://github.com/npayne10/video_series_studio/issues/67) | Governed in-app OpenAI MASTER generation | W2.7.1A practical first-MASTER accepted; residual cache/replacement/recovery and deferred enhancements remain |
| [#61](https://github.com/npayne10/video_series_studio/issues/61), PR #66 | Governed MASTER/derived reference workflow | W1/W2.6/W2.7; keep draft pending current acceptance and merge consent |
| [#55](https://github.com/npayne10/video_series_studio/issues/55) | C4B.2B production qualification and fix backlog | W2.7.2–6, then pilot; reconcile actual blockers |
| [#54](https://github.com/npayne10/video_series_studio/issues/54) | Story-grounded CAP fields/evidence | W2.4/W2.7.2; verify existing offline and reviewed automation |
| [#58](https://github.com/npayne10/video_series_studio/issues/58) | Correlated multi-field correction | W2.5/W2.7.5; only genuine evidence-backed material defect |
| [#53](https://github.com/npayne10/video_series_studio/issues/53) | Qwen mask-provider qualification | Deferred until actual material defect warrants GPU qualification |
| [#52](https://github.com/npayne10/video_series_studio/issues/52) | H3 multi-frame | Deferred until actual temporal continuity evidence warrants |
| [#59](https://github.com/npayne10/video_series_studio/issues/59), [#60](https://github.com/npayne10/video_series_studio/issues/60) | Candidate evaluation reopening, CAP UI feedback/focus | Verify against actual workflow, consolidate with W8.1 unless blocking |
| Legacy MASTER storage layout | Old references/ vs canonical asset folders | W8.7 housekeeping; no manual movement/rename of registered files |
| Whole-report review invalidation | AP1 selective visual review validity implemented and accepted within tested MASTER/derived workflow | Observe remaining actual cross-scope invalidations; verify before further work |
| Per-reference AI requests / synchronous UI | Batch exception review and responsive UI | W8.1/W8.5, pull forward only measured need |

Older open PRs #3–49 (47) and the active #66 remain open. CU-02 verified that sampled tips #9, #23, #33, #48 and #49 are ancestors of 813e1af; GitHub reports active head 4,599 ahead of main, zero behind at audit time. Ancestry is not full functional acceptance or merge into main. Full per-PR scope and disposition remains CU-18/W0.3/W8.9; no blanket merge or closure.

## 6. Architecture coverage index (not a second checklist)

Every adopted Architecture vNext numbered subphase below maps to the operational packages that will verify or deliver it. Implementation status of every legacy subphase has **not** been independently audited in this documentation increment. Existing capability should be verified/reused rather than redeveloped; expand a task into bounded implementation work when its gate exposes a gap.

| Architecture subphase | Delivery package(s) |
|---|---|
| 19.6.1 — ProductionTask Domain & Governance | W2.7.2–3, W8.3 |
| 19.6.2 — ProductionTask Compilation | W2.7.2–3, W8.3 |
| 19.6.3 — Production Pipeline Stage Modernisation | W2.7.2–3, W8.3 |
| 19.6.4 — ProductionGraph Integration | W2.7.2–3, W8.3 |
| 19.6.5 — Production Resource & Capability Model | W2.7.2–3, W8.3 |
| 19.6.6 — Production Scheduler | W2.7.2–3, W8.3 |
| 19.6.7 — ProductionSchedule Persistence & Review | W2.7.2–3, W8.3 |
| 19.6.8 — ProductionQueue Generalisation | W2.7.2–3, W8.3 |
| 19.6.9 — Worker, Claim, Lease & Retry Integration | W2.7.2–3, W8.3 |
| 19.6.10 — Scheduling Monitoring & Recovery | W2.7.2–3, W8.3 |
| 19.6.11 — Production Scheduling UI | W2.7.2–3, W8.3 |
| 19.6.12 — Production Readiness Integration | W2.7.2–3, W8.3 |
| 19.6.13 — Integration & Functional Acceptance | W2.7.2–3, W8.3 |
| 20.1 — Provider Capability Registry | W2.1–2, W2.7.3–6, W8.3 |
| 20.2 — Live ComfyUI Connectivity | W2.1–2, W2.7.3–6, W8.3 |
| 20.3 — PromptGraph → ProductionTask Integration | W2.1–2, W2.7.3–6, W8.3 |
| 20.4 — Provider Compilation Orchestration | W2.1–2, W2.7.3–6, W8.3 |
| 20.5 — GeneratedMedia Registry | W2.1–2, W2.7.3–6, W8.3 |
| 20.6 — Take / Candidate Management | W2.1–2, W2.7.3–6, W8.3 |
| 20.7 — Automated Output Registration | W2.1–2, W2.7.3–6, W8.3 |
| 20.8 — Frame / Reference Extraction | W2.1–2, W2.7.3–6, W8.3 |
| 20.9 — Live Production Monitoring | W2.1–2, W2.7.3–6, W8.3 |
| 20.10 — Integration & Functional Acceptance | W2.1–2, W2.7.3–6, W8.3 |
| 21.1 — QualityFinding Domain | W2.6, W2.7.5–6, W7.4 |
| 21.2 — Technical Media QA | W2.6, W2.7.5–6, W7.4 |
| 21.3 — Visual QA | W2.6, W2.7.5–6, W7.4 |
| 21.4 — Production Intent QA | W2.6, W2.7.5–6, W7.4 |
| 21.5 — Continuity QA | W2.6, W2.7.5–6, W7.4 |
| 21.6 — Observed Production State | W2.6, W2.7.5–6, W7.4 |
| 21.7 — RepairAction Domain | W2.6, W2.7.5–6, W7.4 |
| 21.8 — PRE/CIEE Migration | W2.6, W2.7.5–6, W7.4 |
| 21.9 — Automated Repair Loop | W2.6, W2.7.5–6, W7.4 |
| 21.10 — Quality Workspace | W2.6, W2.7.5–6, W7.4 |
| 21.11 — Issues & Decisions Foundation | W2.6, W2.7.5–6, W7.4 |
| 21.12 — Integration & Functional Acceptance | W2.6, W2.7.5–6, W7.4 |
| 22.1 — Canonical Voice Profiles | W4–W6 |
| 22.2 — Dialogue Task Compilation | W4–W6 |
| 22.3 — TTS Provider Adapter | W4–W6 |
| 22.4 — Pronunciation & Performance Profiles | W4–W6 |
| 22.5 — Dialogue Takes & QA | W4–W6 |
| 22.6 — Lip-Sync Task Integration | W4–W6 |
| 22.7 — Multi-Speaker Lip-Sync | W4–W6 |
| 22.8 — Lip-Sync QA | W4–W6 |
| 22.9 — Ambience & SFX | W4–W6 |
| 22.10 — Music Cue Model | W4–W6 |
| 22.11 — Music Provider Integration | W4–W6 |
| 22.12 — Audio Mix | W4–W6 |
| 22.13 — Integration & Functional Acceptance | W4–W6 |
| 23.1 — Timeline Domain | W3, W6 |
| 23.2 — Approved Media Selection | W3, W6 |
| 23.3 — FFmpeg Provider/Executor | W3, W6 |
| 23.4 — Shot Post-Processing | W3, W6 |
| 23.5 — Scene Assembly | W3, W6 |
| 23.6 — Episode Assembly | W3, W6 |
| 23.7 — Titles & Credits | W3, W6 |
| 23.8 — Subtitle / Caption Pipeline | W3, W6 |
| 23.9 — Episode Audio Mix | W3, W6 |
| 23.10 — Post-Production Workspace | W3, W6 |
| 23.11 — Integration & Functional Acceptance | W3, W6 |
| 24.1 — Episode-Level QA | W6–W7 |
| 24.2 — Episode Review | W6–W7 |
| 24.3 — Episode Approval | W6–W7 |
| 24.4 — MasterProfile | W6–W7 |
| 24.5 — Master Generation | W6–W7 |
| 24.6 — DeliveryArtifact | W6–W7 |
| 24.7 — Export Profiles | W6–W7 |
| 24.8 — Checksums & Delivery Manifest | W6–W7 |
| 24.9 — Archive | W6–W7 |
| 24.10 — Delivery Workspace | W6–W7 |
| 24.11 — Integration & Functional Acceptance | W6–W7 |
| 25.1 — ProductionWorkflowCoordinator | W8.1–2 |
| 25.2 — Unified Issues & Decisions | W8.1–2 |
| 25.3 — Continuous Production Readiness | W8.1–2 |
| 25.4 — Dashboard vNext | W8.1–2 |
| 25.5 — WorkspaceRegistry | W8.1–2 |
| 25.6 — Story UX Consolidation | W8.1–2 |
| 25.7 — Canonical Library UI Consolidation | W8.1–2 |
| 25.8 — Production Navigation Refactor | W8.1–2 |
| 25.9 — Legacy ShotPlanningService Retirement | W8.1–2 |
| 25.10 — SSIE Retirement | W8.1–2 |
| 25.11 — ACPP Authority Retirement | W8.1–2 |
| 25.12 — Asset Resolution Consolidation | W8.1–2 |
| 25.13 — Legacy UI Removal | W8.1–2 |
| 25.14 — Integration & Functional Acceptance | W8.1–2 |
| 26.1 — Real Episode Production | W7–W8 |
| 26.2 — Failure Injection | W7–W8 |
| 26.3 — Recovery Certification | W7–W8 |
| 26.4 — Performance Profiling | W7–W8 |
| 26.5 — Scheduling Optimisation | W7–W8 |
| 26.6 — Production Cost Tracking | W7–W8 |
| 26.7 — Production Memory | W7–W8 |
| 26.8 — Multi-Episode Coordination | W7–W8 |
| 26.9 — Project Archive / Restore Certification | W7–W8 |
| 26.10 — Product Acceptance | W7–W8 |

## 7. Definition of done and maintenance procedure

**Each increment:** exact task ID and agreed scope; source/evidence review; code + unit/integration/UI tests as applicable; GitHub exact-head Ruff lint/format, mypy and full regression; focused Windows and actual provider/UI qualification where relevant; owner acceptance; update status, evidence and next action. No tests need to be invented for an operator-only decision. Documentation-only commits record their own CI applicability separately. For any live action: explicit fresh bounded authorization and proof of resulting persisted state.

**Each production milestone:** actual reviewed output, correct scope/version/hash/provenance, restart/freshness and recovery evidence, owner approval. Production readiness means all mandatory gates and deliverables, not all possible enhancements; deferred items need explicit disposition and must not compromise mandatory readiness.

**Every session starts with §2 and §4.** For user-facing changes, read and update the affected User Manual/Runbook sections before handoff. Verify navigation, exact control names, prerequisites, save/confirm actions, expected result, evidence and troubleshooting; separate historical records and planned features from current operating instructions. Confirm repository head, actual current project and latest evidence. No work outside active package without documenting a material blocker and owner-approved sequencing change. Every handoff records:
- active ID, completed tasks and actual results;
- exact commit/PR and CI run, Windows/UI evidence if available;
- unresolved blockers and decisions/limitations;
- next exact task, authorization requirements and local commands only after relevant full CI;
- updated checklist in this same file (do not rely on chat memory for status).

When new chats begin, reference this file first. On accepted completion, tick only the outcome demonstrated and add dated evidence. Use Git history for old versions; never create a second active master backlog.

## 8. Historical binding decisions (retained verbatim except heading)

| ID / date | Decision | Consequence and revisit trigger |
|---|---|---|
| **D-001 / 2026-11-25** | Adopt accelerated, production-first delivery as provisional baseline | One functional capability, CI and one integrated Windows acceptance; maintain scoped consent and human authority |
| **D-002 / 2026-11-25** | W0 repository reconciliation accepted as engineering starting point | Baseline protection and code-route evidence; Windows project truth must be rechecked before real video |
| **D-003 / 2026-11-25** | Issue #61 Fast/Detailed camera qualification enabled; qualified output stays Candidate | Separate GPU consent; image plausibility never establishes unseen canonical geometry |
| **D-004 / 2026-11-25** | Separate viewpoint PASS from independent geometry VERIFIED on qualified views | Do not approve unverified Rear/Left/Right Candidates merely to unblock downstream video |
| **D-005 / 2026-11-26** | **Stop further camera-angle refinement** after Front/Rear/Left/Right evidence | Imperfect side elevations provisionally acceptable for cinematic-video *experimentation*, not strict reference approval. Reopen only on material video identity/continuity failures or precise orthographic deliverable need |
| **D-006 / 2026-11-26** | **Prioritize 15–20 s video → shot assembly → voice → lip-sync → audio/mix → episode export** | Operational W2–W8 sequence now supersedes older package order; first real clip becomes the primary delivery gate |
| **D-007 / 2026-11-26** | **Re-evaluate MiniMax H3 multi-frame during W2** alongside existing LTX routes | Do not treat source workflow as validated API graph or assume 20 s support; implement only when provider evidence justifies it |
| **D-008 / 2026-11-26** | Establish **this** file as the single day-to-day MASTER backlog | Every new change to scope, priority, acceptance, estimate or status updates this register in the same PR, with evidence links |
| **D-009 / 2026-11-26** | **W2.1 source-level reconciliation: select governed 15 s MiniMax H3 Ref2VA single-span as first W2.2 trial candidate** | H3 15 s is a source limit, **not** verified Windows execution; Windows Ready/approved keyframe/models and one-use consent are mandatory. LTX-2.5 ~18 s multi-span is fallback; experimental H3 multi-frame deferred until demonstrated need. [Evidence](../engineering/VSCS_W2_1_Video_Generation_Capability_Reconciliation.md) |
| **D-010 / 2026-11-26** | **W2.2 execution safeguard: require a fresh, copyable, exact-match authorization phrase before UI-submitted automated video GPU execution** | Added in Draft PR #66 with focused Qt tests. Readiness and backend launch claims still apply; actual Windows inference and GeneratedMedia QC remain operator-held acceptance, not code-completion evidence. [Procedure](../engineering/VSCS_W2_2_First_Governed_Video_Windows_Acceptance.md) |

| **D-012 / 2026-11-26** | **Automate reviewed CAP-to-structured knowledge preparation (offline first)** | Review-audit and field-value-verified proposals from saved human-reviewed Facts/visible affordances/Constraints; explicit human acceptance, merge without replacing prior entries; AI provider only behind separate cost confirmation. CAP and reference approval remain independent. [Procedure](../engineering/VSCS_Automated_Structured_CAP_Knowledge_Completion.md) |
| **D-013 / 2026-11-26** | **Accept valid persisted CAP reviews after MASTER prompt reconstruction** | Historical audit result hashes precede a reviewed MASTER prompt rebuild. Verify review decisions and exact current canonical fields through the shared review validator; reject altered/unreviewed or deferred content. No bypass of CAP/Asset/image approvals. |
| **D-014 / 2026-11-26** | **Make qualified-view approval interruptions explicit** | Operator observed the Rear approval flow returning to Candidate after camera confirmation. Compare Qt confirmation values explicitly and show a precise nonapproval notice for camera, geometry, or final-confirmation decline. Keep independent geometry evidence required and preserve Candidate state on interruption. |
| **D-015 / 2026-11-27** | **Improve qualified-view evidence entry without weakening approval** | Replace fixed-width Qt input boxes with wrapped, resizable review dialogs. Long typed observations are audit evidence, not generation controls. Future operator-effort reduction should prefill only verifiable metadata, never fabricate independent design evidence or approve a reference automatically. |
| **D-016 / 2026-11-27** | **Automated reference-approval context preparation** | Show persisted asset ID, requested view, reference ID, file, lifecycle and source MASTER version in a selectable, read-only panel for both qualified-view approvals. Explicitly label camera/geometry as unverified; keep operator observations blank and distinct, and maintain independent Yes/No decisions. No AI, GPU, status mutation or inferred geometry evidence. |
| **D-017 / 2026-11-27** | **Cross-view cinematic-use acceptance distinct from canonical approval** | Explicit operator QC compares MASTER, approved Front and candidate cardinal views, records cross-view/image-hash evidence with freshness checks and offers an opt-in cinematic readiness/projection API. Strict readiness remains unchanged; no default video-execution bypass, automatic canonical promotion or GPU authorization. [Acceptance](../engineering/Issue_61_Cross_View_Cinematic_Acceptance.md) |
| **D-011 / 2026-11-26** | **Restore the actual end-to-end Episode sequence as W2.2 prerequisite; halt video trial until planning and package authority are current** | Screenshot shows 5 asset bindings, 0 Ready, 3 visible unresolved/Draft/stale and 2 reviewed nonvisual. Complete Asset Resolver → Camera → Lighting → Environment → Planning Review → package compiler tabs → Tasks/Readiness. Keep H3 code ready but no GPU. [Runbook](../user_manual/VSCS_Episode_Production_Runbook.md) |

## 9. Current decision log (December reconciliation)

| ID / date | Decision / evidence |
|---|---|
| D-018 / 2026-12-06 reconciliation | W2.6.1–5 owner accepted; W2.6.6/A/B/C functionally accepted by live console/workstation review and owner instruction not to develop further. Latest Windows and explicit cache evidence remain open; end-to-end video not accepted. |
| D-019 / 2026-12-06 | Adopt context-aware evaluation: canonical asset vs viewpoint vs scene composition vs video; centralized model configuration; recoverable response deficiencies isolated; proportional correction. Already implemented in W2.6.6A–C. |
| D-020 / 2026-12-06 | W2.7.1 active by owner approval; one bay candidate created externally and saved; registration unverified. Continue without new code until actual blocker. |
| D-021 / 2026-12-06 | Issue #67 proposed for earlier automation delivery, no implementation/spend approval yet. Existing 23-Nov target remains approved; timing decision pending. |
| D-022 / 2026-12-06 | Owner requested single truth and stability. Reconcile this existing register to version 2.0, preserve historical decisions, map all remaining deliverables to release. |
| D-037 / 2026-12-23 | Owner approved refined AP3-01A, combining existing XPD MASTER reuse and integration of the already implemented Issue #67 OpenAI Images API first-MASTER workflow; AP3 remains primary under D-030. Qualify existing routes first and extend only proven integration gaps. Preserve current human identity/category/scope decisions, existing authority, provenance and independent approvals. No duplicate engine, automatic approval, new paid/GPU action, replacement/recovery expansion, merge or release inferred. |
| D-036 / 2026-12-22 | Owner approved CU-01 through CU-03 application audit and consolidation planning alongside AP3. Source map, scoped backlog reconciliation and read-only runtime inventory expansion; no operational UI/service consolidation, retirement, migration, paid/GPU/spend, project mutation, merge or release authorization. CU-04 onward proposed/subject to separate implementation approval and production-led sequencing. Reuse existing authoritative responsibility before adding new UI or services; retain every historical and recovery gate. |
| D-035 / 2026-12-14 | Owner approved AP2-OPEN-02 automated governed shot opening generation before AP2 qualification continues: integrated provider-neutral preparation, configured reference-conditioned image candidate generation, provenance/current authority, technical/visual review and explicit human approval; existing manual import only an alternative, inherited continuity preserved. One consolidated implementation/qualification package under D-031. No live provider request, GPU execution, spend or merge authorized. |
| D-034 / 2026-12-14 | Owner approved AP2-OPEN-01 implementation: governed opening-frame authority for first Shots/new compositions, preserve continuous-boundary semantics, review/import using existing suitability workspace, strict exact dimensions and freshness, no live provider submission authorized. |
| D-033 / 2026-12-14 | Owner approved deferred W8.1-H3-CONFIG: manage MiniMax H3 ComfyUI endpoint and input/output directories centrally in VSCS Settings. Existing environment-variable configuration remains the AP2 workaround; no implementation or live generation authorized. |
| D-032 / 2026-12-13 | Owner approved AP2-REF-02 implementation after installed H3 independent-picture scaling was verified; AP2-RES-01 separate, strict frame anchors and no generation authorization retained. |
| D-031 / 2026-12-13 | Owner approved VSCS–LADE Integrated Development Model v1.1: quality and total delivery cost first; ChatGPT/Codex leads architecture and critical implementation, LADE handles bounded work and operations only after qualification. Primary Windows checkout `D:\LADE\workspace\video_series_studio` at baseline de8b4bab232bdc53ff4bd16e5a957e77af52764c: Ruff/format/mypy PASS, 3,305 tests passed and 2 expected Windows skips, application launched and existing AP1 project opened. Fallback `D:\VSCS\video_series_studio` retained at baseline; old LADE snapshot preserved, no development against it. LADE-WS-01B agent access to new checkout deferred/non-blocking; do not elevate or bypass restrictions. Shared ComfyUI/production projects remain in existing locations. No automatic approval, merge or provider execution. |
| D-030 / 2026-12-07 | Owner approved Accelerated Production Delivery Mode and consolidated AP1–AP6 delivery sequence. Preserve every outstanding requirement; first commercially usable Xorix teaser/export is the immediate outcome. No paid/GPU/merge authorization inferred. |
| D-029 / 2026-12-07 | Owner approved Issue #67 implementation before W2.7.2. Initial 67-A offline prompt/evidence increment; remaining provider, candidate, review, approval and derived integration remain open. No paid execution authorised. |
| D-028 / 2026-12-07 | W2.7.1 consolidated reference worklist functionally qualified: final operator screenshot shows 6/6 P4, 4 saved visual reviews, 3 classification reviews, zero unresolved classifications, no coverage warnings. No extra view or refinement justified. Explicit reopen sequence and protected-file hashes not independently evidenced; existing verification tasks retained. Issue #67 placement decision next; no implementation, spend, GPU, merge or release authorized. |
| D-027 / 2026-12-07 | W2.7.1-05 accepted from operator screenshots: approved MASTER selected for separate front-left review; both console rows P4. 6 requirements, 2 visual reviews, 3 classification reviews, zero unresolved classifications, P0/P1/P3=0, P2=2, P4=4, coverage warnings None. W2.7.1-06 next. Manual example updated to reflect live verification. |
| D-026 / 2026-12-07 | Operator screenshot: console MASTER P4 reconfirmed, front-left remains P2; 6 requirements, 1 current visual review, P0/P1=0, P2=3, P4=3. W2.7.1-05 remains active. Owner raised User Manual maintenance: update current operator procedures with every material workflow change alongside backlog; repaired W2.6–W2.7 documentation gap. No code changes or paid calls. |
| D-025 / 2026-12-07 | W2.7.1-04 completed based on operator post-viewpoint-review screenshot: 6 requirements, 0 unresolved classifications, 3 saved classification reviews, 0 current saved visual reviews, P0=0/P1=0/P2=4/P3=0/P4=2, coverage warnings None. Dedicated bay viewpoint removed; retain bay MASTER. W2.7.1-05 next; no paid call or generation authorized. |
| D-024 / 2026-12-06 | W2.7.1-03 completed based on operator screenshot: 7 requirements, 0 unresolved classifications, 3 saved classification reviews, 0 current saved visual reviews, P0=0/P2=5/P4=2, coverage warnings None, CAP-LOC-001-REF-0017. Prior visual reviews no longer current after coverage revision; complete viewpoint decisions first, then reconfirm unchanged evidence. No new code or paid calls required. W2.7.1-04 next. |
| D-023 / 2026-12-06 | **Owner explicitly approved Master Delivery Backlog Version 2.0 as the permanent operational baseline.** Complete W2.7.1 and agree Issue #67 placement before progressing beyond it. Current next task W2.7.1-03; no further software development, paid calls, GPU work, merge or release authorized by this decision. Recommended Issue #67 placement after W2.7.1 and before W2.7.2; precise sequencing to be confirmed at the gate. |

## 10. Supporting documents (not competing operational backlogs)

- [Architecture vNext Roadmap](VSCS_ARCHITECTURE_VNEXT_ROADMAP.md) — adopted long-term architectural sequencing and dependency constraints.
- [Production MVP Roadmap](../engineering/VSCS_Production_MVP_Roadmap.md) — product and commercial objectives.
- [Accelerated Completion Assessment v1](../engineering/VSCS_Accelerated_Completion_Assessment_v1.md) — original backlog estimates, risks and issue reconciliation; old W-number assignments superseded here.
- [W0 Integrated Delivery Starting Baseline](../engineering/VSCS_W0_Integrated_Delivery_Starting_Baseline_v1.md) — source and protected-hash authority.
- [W2.1 Video Generation Capability Reconciliation](../engineering/VSCS_W2_1_Video_Generation_Capability_Reconciliation.md) — first-video provider decision, real duration limits, Windows readiness contract and GeneratedMedia checkpoints.
- [Automated Structured CAP Knowledge Completion](../engineering/VSCS_Automated_Structured_CAP_Knowledge_Completion.md) — offline reviewed source proposals and explicit human acceptance; paid AI is optional.
- [Per-Episode Production Runbook](../user_manual/VSCS_Episode_Production_Runbook.md) — authoritative UI order for each Episode, including all planning and package gates.
- [W2.2 First Governed Video Windows Acceptance](../engineering/VSCS_W2_2_First_Governed_Video_Windows_Acceptance.md) — exact operator steps, one-use authorization boundary and live-result ledger.
- [Issue #61 W1 Governed Multiple-Angle Acceptance](../engineering/Issue_61_W1_Governed_Multiple_Angle_Operator_Acceptance.md) — reference governance and Windows acceptance.
- [H3 Multi-Frame Assessment](../PHASE_20_H3_MF_MULTIFRAME_REFERENCE_WORKFLOW_ASSESSMENT.md) — exact source-workflow findings and qualification gates.
- [Episode Assembly and Postproduction Architecture](../PHASE_20_18_2_3_7_EPISODE_ASSEMBLY_TIMELINE_POSTPRODUCTION_ARCHITECTURE.md) — proposed timeline/voice/lip-sync architecture; architectural changes still require approval.
- [Decision register](DECISIONS.md), [Milestone tracker](MILESTONE_TRACKER.md), [Release plan](RELEASE_PLAN.md) — retained historical and specialist records; their stale snapshots do not override §2–5 of this file.
- [Issue #67 MASTER generation specification](../engineering/Governed_OpenAI_MASTER_Generation_Specification_V1.md) — approved full target; practical first-MASTER accepted, residual scope open.
- [CU-01–CU-03 source audit and preservation map](../engineering/VSCS_CU01_CU03_Application_Audit_and_Preservation_Map.md) — source evidence and runtime protocol, not an independent backlog.
- [W2.6.5 workflow integration](../Issue61_W2.6.5_Production_Workflow_Integration.md), [W2.6.6 automation](../Issue61_W2.6.6_End_To_End_Production_Acceptance.md), [W2.6.6A context](../Issue61_W2.6.6A_Context_Aware_Cinematic_Evaluation.md), [W2.6.6B configuration](../Issue61_W2.6.6B_Centralised_AI_Configuration.md), [W2.6.6C quotation validation](../Issue61_W2.6.6C_Resilient_Visual_Quotation_Validation.md) — implementation and qualification details.

**Immediate AP3-01A trigger (2026-12-23):** record Mauritania existing-image registration pilot (actual origin, project-local path, SHA-256, CAP/readback), reconcile accepted structural proposal scope and saved entity decisions, then decide actual need for first-MASTER API pilot and targeted integration; use [AP3-01A checklist](../AP3_01A_Existing_XPD_Asset_Migration_and_Canonical_Authority_Reconciliation.md). Retain all prior outstanding gates.

**Next update triggers:** CU-01 exact-head CI and Windows runtime JSON/visible navigation comparison (no provider or project mutation), and AP3-01 imported XPD 156-created/zero-skips and Story Analysis readbacks received; five existing canonical IDs and Guild Scene Continuity shown in final review; reopen Review XPD Matches (not regenerate) for persisted readback; static header count discrepancy to CU audit, inspect cached Validate Story (false title-as-dialogue diagnostic), verify exact active project and approved Story, governed plan and local approved-asset/Shot readiness evidence (see [AP3-01 checklist](../AP3_01_Commercial_Teaser_Scope_and_Production_Readiness.md#5-ap3-01-evidence-checklist)). Creative scope accepted 2026-12-22; scope acceptance is not AP3-01 closure. Then resolve actual dependencies proportionately; separately authorize production and qualify three approved Shots, both adjacent boundaries and persisted 45-second rough cut. AP2-EP-01A and AP2-EP-01 formally accepted 2026-12-21. Remain on D-030. Preserve both earlier projects, rejected predecessors and prior evidence. M2 and generalized post-production/publication remain open; no GPU/paid work or publication without explicit authorization.
