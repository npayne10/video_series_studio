# Video Series Studio (VSCS) — User Manual

**AP1 status (scoped):** Practical first-MASTER in-app workflow accepted 2026-12-08, including approved/locked source and shot-reference integration. Existing or historical authority blocks replacement on the first-MASTER route; broader replacement, interrupted-approval recovery, explicit live cache/cost evidence and advanced scoring/ROI correction remain open under D-030. New paid requests and GPU work always require separate explicit authorization. AP2 accepted 2026-12-21 for the controlled 15-second instrument Shot and one-Shot Episode; AP3-01 is active. See the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) for current scope and status.

> **For every new Episode, follow the [End-to-End Episode Production Runbook](VSCS_Episode_Production_Runbook.md) in order.** Its Stage B Asset Resolver, Camera, Lighting, Environment and Planning Review gates must be completed **before** Production Packages, ProductionTask preparation or GPU video generation. The historical phase acceptance sections below are reference material, not permission to skip those gates.

**Document status:** Living user/operator manual; current navigation clarification and CU audit instructions added 2026-12-22.  
**Last updated:** 2026-12-23 (AP3-01A existing/new MASTER routes clarified; no production UI changes). Historical phase-specific sections retain their dated acceptance states and do not describe current readiness.
**Audience:** VSCS operators, reviewers, authors, technical acceptance testers  
**Scope:** Actual VSCS framework workflows, not aspirational features. Screens and controls are marked **Verified**, **Code-confirmed**, **Pending UI validation**, or **Planned**. This is **not yet a complete user manual**.  
**Primary operating principles:** Automation; continuity of narrative/assets; low cost/free local generation when feasible; ease of use; explicit governance; evidence-based acceptance.

This manual lives in the VSCS repository and must change with each material UI or workflow change. The source of truth for a feature's actual behavior is the current working-branch code and a successful operator UI acceptance. Do not present a planned feature as available, and do not assume a proposed item is production authority.

## CU-01 — Read-only runtime UI inventory (audit, not a production step)

Owner approved CU-01–CU-03 on 2026-12-22. The existing read-only inventory command has been enhanced to schema 1.1; exact-head CI and Windows comparison must be verified before CU-01 acceptance. This adds no production menu, workflow, provider calls or approvals. Continue AP3 using the current existing UI, not the proposed W8.1-NAV design.

After the relevant GitHub CI and local Windows regression pass, in the activated VSCS checkout run:

```powershell
New-Item -ItemType Directory -Path "D:\VSCS\UI_AUDIT" -Force
python -m vscs.presentation.runtime_ui_inventory --output "D:\VSCS\UI_AUDIT\runtime-ui-inventory-CU01.json"
```

Choose a new filename if it already exists. The command uses temporary test configuration and no open project or optional plugins; expected status is INVENTORY_CREATED_NO_PROVIDER_SUBMISSION. It records the visible hierarchical tree, flat controller slots, recursive menus, instantiated tab pages and labelled or named buttons (including hidden/disabled controls), not entered values or unopened dialogs. Never select a destination inside any production project. Provide the JSON and exact local HEAD and compare the ordinary Windows application's visible navigation. During real AP3 use, record project-dependent screens only as they are naturally encountered; do not trigger generation, approval, migration, assembly or re-import for inventory evidence. See the [audit and preservation map](../engineering/VSCS_CU01_CU03_Application_Audit_and_Preservation_Map.md).

**Current route clarifications:** The actual sidebar displays **Production Packages** (the internal controller retains the old label Production Planning). **Story → Episode Planner** is the governed hierarchy, not the compiler workspace. XPD import for AP3 uses **Assets → Import / Synchronise XPD** with detailed preview. Use **Production Execution** for scheduled H3 review and generation. For a verified compatible full-shot Episode, use **Episode Assembly → Episode / Video Shots Complete…**. Timeline inspection, playback and draft controls remain available.

## AP3-01A — Reuse an existing MASTER or generate a necessary new first-MASTER

**Existing UI, source-confirmed:** the XPD importer creates registry metadata, not a CAP or MASTER. An Asset Approved / XPD Locked tag is not proof of current canonical reference or production authority. Follow the [approved AP3-01A scope](../AP3_01A_Existing_XPD_Asset_Migration_and_Canonical_Authority_Reconciliation.md) and [Runbook](VSCS_Episode_Production_Runbook.md); the batch reconciliation/routing enhancement remains pending qualification/implementation, not a new button.

- First verify active project/current Approved Story, reviewed entity ID/category/scope, and actual visual requirement. Reuse valid locked references. Do not generate for continuity-only or incidental entities. For XORIX, earlier Canonical Library review showed five matched existing IDs and Guild as Scene Continuity; reconcile any differing automation proposal readback without guessing or reanalyzing the Story.
- **Route A — existing approved ChatGPT MASTER:** for CAP-SHP-001, operator reports copy to `D:\VSCS\VSCS_XORIX_PRODUCTION\assets\ships\CAP-SHP-001\MASTER\CAP-SHP-001.png`. Verify identity, original provenance, original/copy SHA-256 and active project; use **Assets → Edit Selected → Browse** and truthful approved ChatGPT MASTER confirmation, then explicitly Save. Existing service ensures missing Draft CAP, registers, approves and locks the reference. Reopen Edit Asset and CAP; verify locked gallery/library, file/hash, no duplicates. If not genuinely approved ChatGPT-authored, do not tick this checkbox; use the applicable governed route or document blocked provenance. A historic XPD tag alone is not enough. Independent CAP design approval is still required.
- **Route B — no usable first-MASTER:** only for a required visual asset without active/historical authority. Establish approved-scope structural planning and current Draft Shot asset requirements first; use **Canonical Profiles → Story → CAP Batch… → Discover Shot Assets / Prepare CAP Context (Offline)** and reviewed Draft CAP creation or Edit Existing Draft CAP. Check reviewed field decisions and current context. Then **Prepare Visual Identity… → OpenAI MASTER Candidate Workflow…**, select Approved/Locked Story, inspect offline readiness. Configure image model/quality/attempt limit under Settings → AI Generation. Generate One MASTER Candidate only under separate explicit one-call authorization; review exact candidate, retain rejects, Approve & Lock MASTER only after independent per-field acceptance. No automated CAP Canon or Production Approval follows.
- Both routes: inspect existing approved references and current CAP status; qualify only needed views and independently approve CAP based on evidence. Refresh **Story → Canonical Library → Resolve Story Entities** from current cached Story evidence, review actual current status and diagnostics; preserve accepted structural and human canonical scope decisions. A locked MASTER alone is not fully resolved. If one route is unnecessary because all required assets have adequate references, do not generate a redundant image merely for testing.
- AP3 live checkpoint: one Episode and three Scene proposals were generated, five proposals accepted and six canonical proposals blocked; no compilation evidenced. Inspect actual duration/count relative to approved one-orbital-Scene proposal/three 15-second silent Shots before compilation. Structural compilation is independent of full Asset Resolver readiness; do not force an incomplete visible binding Ready. If asset resolution disagrees with saved scope, stop and capture evidence. AP3-01A-04B adds deterministic refresh preservation; follow the current reconciliation instructions below. No paid call is implied.

**AP3-01A-04A clarification (2026-12-23):** Mauritania Route A reopened MASTER is Primary/Approved–Locked, missing CAP was created in Draft v1.0, detailed specification absent. The supplied original CAP-SHP-001.md is a legacy ChatGPT-generated v2.0 package (historical creation conversation retrieved 2026-07-11), not the recognized DOCX import format. Do not merely change its extension, create a duplicate CAP, or press paid AI Proposal to reconstruct known design. Preserve original bytes and source provenance; owner confirmed ISG Mauritania (International Space Guild), not GSS. The previous DOCX-only limitation is addressed by the AP3-01A-04A code submission; workflow below is pending exact-head CI and Windows qualification. Prepare from Reviewed CAP (Offline) needs a reviewed specification first. Preserve locked reference, keep CAP Draft pending sufficient human review, compare visually material source constraints independently; no new API image request. Independent MASTER file and reference checksum verification remains pending.

## Current operator workflow — Production Preparation (W2.6–W2.7)

**Verification:** implementation inspected on current development branch; hybrid classification and live AI MASTER review functionally accepted; bay MASTER registration and viewpoint dismissal demonstrated in Windows screenshots; console MASTER reconfirmed on 2026-12-07. Specific front-left reuse was demonstrated on 2026-12-07: existing approved console MASTER selected for separate front-left review, both console rows P4, two current visual reviews. Consolidated preparation worklist qualified on 2026-12-07: 6/6 P4, four saved visual reviews, three saved classification reviews, zero unresolved classifications and no coverage warnings. The final operator screenshot was provided following the refresh/reopen procedure request; a separate reopen trace and protected-file hash audit were not supplied. This does not establish full Asset Resolver, CAP, downstream production or video readiness. Consult the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) for live progress; this is an operator procedure, not a competing status register.

### Issue #67 — Prepare OpenAI MASTER Prompt (Offline)

Practical first-MASTER route qualified in AP1 on 2026-12-08; repeat readiness checks for each new asset. From **Canonical Profiles → Prepare Visual Identity…**, choose the scope and click **Prepare OpenAI MASTER Prompt (Offline)…**. Select an Approved or Locked Story only when the scope calls for one. The dialog displays the reviewed CAP fields, source fingerprints, deferred fields, blockers, prompt and related approved MASTER reference IDs/hashes for explicitly related location props. Production Shot requires current Story and CAP review context. Review the output; no API calls, candidate registration or MASTER approval occur. The Images API adapter, candidate storage, review and first-MASTER approval/lock were implemented and practically qualified in AP1; broader replacement/recovery and explicit live cache/cost evidence remain open. In Settings → AI Generation, the separate OpenAI image model field (empty by default), MASTER image quality and per-asset attempt limit configure the candidate workflow; they do not trigger generation. Paid candidate generation is exposed only through a separate affirmative confirmation in the candidate workflow. API billing is separate from ChatGPT. The current qualified manual import route remains available.

### Issue #67 — OpenAI MASTER Candidate Workflow (AP1 practical first-MASTER qualified; per-asset readiness required)

1. In Settings → AI Generation, select OpenAI, click **Refresh Models**, then select an API-visible GPT Image model ID from the editable **OpenAI image model** dropdown. Manual entry is supported; an empty value disables image generation. Configure quality and per-asset attempt limit. Discovery is a model-list request, not image generation, and name filtering does not guarantee endpoint compatibility. The image model is empty by default. API billing is separate from ChatGPT; the request cost is currently unknown.
2. In Canonical Profiles select the asset, then **Prepare Visual Identity… → OpenAI MASTER Candidate Workflow…**. Use the same scope and optional Story as the offline inspection. Inspect the offline prompt, evidence, blockers and related MASTER IDs/hashes. Continue only with current reviewed CAP evidence.
3. Enter a named operator; click **Generate One MASTER Candidate** and inspect the exact model, quality, size, prompt and cost disclosure. Confirm only when specifically authorised for one paid request. The output is an isolated candidate, not Canon or production authority.
4. Select the saved attempt; click **Review Selected Candidate**. Compare its preview with each accepted CAP field. Enter explicit Accept/Reject/Defer decisions and specific visual evidence. Save the human review; no provider request is made.
5. For a mistaken decision use **Revise Human Review…** on the saved attempt. For a genuine image defect retain the rejected or deferred attempt. **Regenerate Rejected / Deferred Candidate** creates another attempt with fresh consent and the same reviewed prompt; its lineage and the original review remain. Attempt limits include failed attempts.
6. If all fields pass, select **Approve & Lock MASTER**, enter the approver name and confirm the separate action. The candidate stays archived; the MASTER copy, review hash, API origin, legacy Primary/Approved/Locked record and library Locked entry must agree. This route refuses existing or historical MASTER authority; use the governed replacement process instead.
7. Return to Production Preparation and refresh. Reuse the locked MASTER for shot-required reference coverage, generate only missing shot-specific views via **Generate required shot view…** in Production Preparation where supported, with separate consent; use **Generate Production References** for category library coverage. Independently review/approve supplementary candidates. A modified MASTER fails the source-hash checks; investigate, do not overwrite.
8. Before any live trial, verify exact-head GitHub CI and complete the consolidated disposable Windows qualification. Reopen current candidate/review without a provider call; check original and MASTER hashes, persisted approval and derived lineage. A failed or interrupted approval retains its intent/source for investigation; no automatic retry or video generation.


### Open and assess

1. Open the intended project, approved Story, and persisted Episode/Scene/Shot via **Story → Production Planning / Episode Planner → Scene Planner → Shot Planner → Asset Resolver → Production Preparation**. Use the correct Episode, not a different test project.
2. Enter the reviewer name. **Configured OpenAI model** is read-only and sourced from VSCS Settings; configure provider/model/credentials there, not in the review dialog. Manual assessment works without paid AI.
3. Click **Assess / Refresh**. Read the counts, the selected row's evidence and current coverage warnings. Classifications are shot-scoped, not a permanent asset rank: A Hero, B Featured, C Supporting, D Background, E Contextual. Review classifications and viewpoint attribution before commissioning images.

| Priority | Meaning / operator response |
|---|---|
| P0 | Mandatory preparation or material blocking deficiency: inspect the actual authority/coverage or defect. |
| P1 | Material correction: correct only the evidenced impact on shot or continuity. |
| P2 | Obtain missing evidence / review; uncertainty is not evidence of a defect. |
| P3 | Defer minor, non-impacting or optional work as justified. |
| P4 | Reuse reviewed reference or no visual preparation. This is advisory, not Asset Resolver READY. |

### Visual review validity after reference changes

Approving an additional reference does not by itself invalidate a previously saved visual review. Production Preparation independently checks each review against the current shot, reviewed classification and applicable viewpoint request, verified MASTER identity/version/hash, and selected approved reference identity/version/hash. Only current reviews contribute to the advisory worklist. Select a row to see why a saved review became stale. If the referenced image, MASTER authority or relevant shot/requirement evidence changed, perform a new independent inspection. A new supplementary Candidate's approval does not establish its shot suitability.

Historical review files remain unchanged. For a legacy MASTER-only review, the application can recover the earlier review only when that exact report fingerprint is reproducible from current MASTER coverage and identical planning evidence, with no conflicting historical review. Other legacy reports that cannot be proven current require manual review. Recovery is read-only until the next explicit visual-review save and never invokes a provider.

### Review classification and viewpoint demand

- Select the intended Asset + Shot + View; priority sorting can change row numbers after every Save. For unresolved classifications, inspect actual evidence with **Review classification…**. Check the offline suggestion first. Use **Read cached proposals** if needed, and **Request semantic proposals…** only if a necessary unresolved classification merits an explicitly confirmed paid request. Proposals are advisory; save reviewed evidence. **Import reviewed planning…** imports existing reviewed JSON for the matching snapshot after confirmation; it is not required for ordinary operation.
- Select the row with a dash in View and open **Review viewpoint…**. Check the selected Shot evidence, the proposed view, orientation and editable reason together. Use **Confirm and save** if they agree. **Cancel** leaves the question open. For uncertain wording, choose the field and decide manually. An approved view candidate still needs inspection for the intended angle.
- Example: the three-quarter front-left approach targets the diagnostic console, not the entire inspection bay. If the bay MASTER establishes the necessary environment, record no dedicated bay viewpoint. The separate unspecified-view row disappears; the bay MASTER remains. Do not exempt the console's explicit viewpoint.

### Register a missing MASTER (current manual route)

1. Select the mandatory MASTER row and inspect warnings; **Open CAP preparation…** opens its CAP where available. Check existing gallery, registration and files first. A missing unique locked MASTER warning does not automatically justify new image generation.
2. If no suitable reference exists, prepare the image using approved Story/CAP constraints and related authoritative reference images. Generate externally in ChatGPT and review the result; retain original bytes. Copy to an unused project-local canonical path, preferably `Canonical Assets/<asset-id>/Images/MASTER/<versioned-name>.png`. Verify original and copied SHA-256 match. Do not overwrite or manually relocate a registered locked reference (legacy `references/` paths may remain valid).
3. **View → Assets → Edit Selected → Master Canonical Reference → Browse…**. Select the actual approved image inside the project. Tick the confirmation that it is the approved ChatGPT Master Canonical Reference only if true and reviewed, then Save. Existing service registers, approves and locks the reference; verify via CAP gallery and refresh Production Preparation. A missing-coverage P0 should clear when locked coverage is recognized; cinematic review remains separate.
4. Local requalified candidates use the separate local MASTER confirmation and reviewer/rationale workflow, not the ChatGPT-origin checkbox. In-app OpenAI image API MASTER generation (Issue #67) has demonstrated first-MASTER creation, review and locking on Windows; see the separate candidate workflow above. Production reference integration remains under qualification.
5. Finish any necessary reference registration and viewpoint changes before entering visual reviews. The report fingerprint includes all planning and coverage; a change can make prior saved reviews no longer current, including unchanged assets. Prior files remain historical; re-inspect/reconfirm valid observations instead of automatically regenerating or paying again. Do not edit review JSON to bypass freshness.

### Generate a required shot-specific three-quarter reference (AP1, implementation under qualification)

Production Preparation determines actual shot demand; the category-template Generate Production References window describes library completeness. Do not generate all missing category views simply because one shot needs a specific orientation.

1. Open Production Preparation and Assess / Refresh. Resolve classification and attribute the shot viewpoint using current evidence. Review existing approved images first. If the required orientation is not supported, select the exact Asset + Shot + View row (not a remembered row number).
2. For a reviewed three-quarter orientation of front-left, front-right, rear-left or rear-right, **Generate required shot view…** opens an explicit confirmation for one local ComfyUI Qwen Derived Reference v2.1 GPU job (seed 0). It binds the current reviewed Shot and locked MASTER ID/SHA-256. No batch, no automatic retry, no paid OpenAI request. Confirm only if existing references are unsuitable and the local GPU job is separately authorized. Other orientations are not enabled by this increment.
3. The output is a Supplementary Candidate, not an approved reference. The request uses the asset's own left/right convention, prompt-guided camera orientation (not a verified 3D transform), and preserves the locked MASTER. The reference records requested orientation, parent MASTER/version, source hash, shot/report fingerprint and ComfyUI job lineage. Existing active candidate for the same orientation blocks duplicates; opposite orientations remain distinct. The requested orientation is not proof that the image actually matches it.
4. Open Canonical Profiles, inspect the generated candidate against the MASTER and the reviewed design. Do not approve invented geometry or mirrored controls. Select the governed Candidate and use the gallery's **Approve** button (not **Review Visual Candidate…**, which applies only to managed B.5.26 local candidates). Approve only if independently justified, confirm the lock and Supplementary role, then return to Production Preparation and refresh; separately inspect/review the exact shot viewpoint. Approved coverage changes may make previous cinematic reviews stale; reconfirm unchanged observations rather than regenerate. P4 is advisory; actual Asset/CAP/binding readiness remains separate.
5. If the provider output is unsuitable, retain/reject the candidate via governance and investigate the smallest material correction. Do not change the approved shot to hide the mismatch or commission unnecessary views. A failed freshness check blocks registration; preserve provider runtime evidence and investigate before any repeat.

**Observed AP1 evidence (2026-12-08):** CAP-PRP-001 reference CAP-PRP-001-REF-0001 was recognized in Production Preparation; classification A, zero unresolved, one saved classification review, MASTER P4 after a saved cinematic review, front-left P2. The category generation dialog explicitly reported MASTER authority verified but offered only Prop template cardinal/optional views; controlled qualification was cardinal-only. The new direct action addresses this missing connection. The operator subsequently confirmed exactly one local Qwen Candidate and supplied screenshots of its front-left image, independent gallery approval (Production View — Approved, Supplementary, Approved — Locked) and preserved Approved/Locked API MASTER. Exact-head CI for the generation increment passed with 3,283 tests; post-generation MASTER hash verification, independent front-left shot suitability, Windows regression and consolidated acceptance remain open. Do not regenerate the approved image for the targeted workflow-clarity correction. The local B.5.26 controls and legacy XCIC feedback regeneration remain available only within their respective managed image scopes; disabled controls do not indicate a defect in a governed reference.

### Cinematic visual review and reference reuse

1. Select the exact **Asset + Shot + View** requirement. **Do not use a remembered row number.** Click **Inspect / review image…**, choose an approved reference. For MASTER identity use the locked MASTER; for an explicit reviewed orientation, an approved MASTER or other approved view may suffice if the actual image meets that orientation and the requirement permits reuse. This is not a canonical view relabelling or approval of unseen geometry.
2. Check the review window title: **Cinematic review — <asset ID> / <view>**. For a front-left orientation, the title uses the underlying view enum (e.g. three-quarter), not necessarily the orientation string; verify the selected worklist's View column before opening. A MASTER review cannot satisfy a separate front-left requirement. Inspect the actual image; **Toggle full-size image** if needed. Read local technical evidence (advisory), shot context and scope.
3. Evaluate six criteria: Identity, Geometry, Viewpoint, Detail, Continuity, Technical. Choose Unknown, Pass, Minor — no shot, continuity or requirement impact, Material — shot impact, Material — continuity impact, Material — explicit requirement violation, or Not applicable. Each non-Unknown finding needs a specific observation of at least 12 characters. Unknown/partial remains unresolved; don't invent a pass to clear the worklist.
4. Optionally click **Load cached AI assessment** (zero paid calls). If no current cache, manually inspect, or use **Propose assessment with AI…** only with explicit confirmation of one paid request. The configured model is read from Settings; no silent model substitution. AI suggestions fill unknown criteria only. A bad or unverified shot quotation may leave an individual criterion Unknown; inspect it manually rather than automatically resubmitting. Review/edit every suggestion. Model or evidence changes can require reopening; no automatic retries.
5. Scope matters: judge isolated asset appearance and applicable asset-relative view. Do not fail a console MASTER because a workstation is absent from its isolated image, nor claim camera movement, sound, temporal or cross-shot continuity from a still. MASTER viewpoint can be Not applicable when no independent angle is required. A required non-MASTER viewpoint must explicitly pass for reuse; Not applicable or minor waiver does not qualify it. Identity, technical viability and continuity require evidence.
6. Tick **I inspected this reference and confirm these observations.** Click **Save**. Verify the intended row, not only the review count: adequate explicit observations allow P2→P4 reuse. Reopen/refresh to confirm persistence. If a different row moved to P4, keep that valid review and review the intended row separately. Material defect stays in correction workflow; no generation is authorized by this review.
7. Example: diagnostic console MASTER shows its front and left side, three buttons and recessed dial. If adequate for the required front-left camera approach, use the same approved file for two distinct reviews (MASTER and explicit front-left). For MASTER viewpoint use Not applicable if justified; for front-left assess the actual orientation as Pass only if supported. Save the front-left review separately. No exact orthographic angle is implied.
8. After all relevant planning and reference changes, consolidate current reviews and refresh. Reuse unchanged suitable references, record uncertainty or material problems honestly. Return to Asset Resolver and verify actual approved Asset/CAP/binding readiness before specialist planners. Production Preparation is advisory and never overrides existing readiness or execution gates.

### Troubleshooting and evidence

| Symptom | Action |
|---|---|
| P0 missing MASTER | Check unique approved locked reference, underlying file exists inside project, CAP match; use Assets workflow for legitimate attachment. |
| P2 with approved image | Inspect actual evidence; approval alone is not cinematic suitability. |
| Separate viewpoint row for scene/prop | Attribute based on shot text; dismiss only if unnecessary. |
| Review count increased but wrong row moved to P4 | Select correct Asset + Shot + View and save that review; sorting changes. |
| Saved reviews reset after coverage/viewpoint edit | Current report changed; prior observations are historical, not current. Finish edits, then reconfirm without automatic API calls. |
| AI disabled or cache miss | Use manual review or configure Settings; paid request requires separate confirmation. |
| P4 but Asset Resolver not Ready | Resolve actual Asset/CAP/reference/binding gates; do not bypass. |

For acceptance, record current requirement counts, selected reference IDs, actual review evidence, coverage warnings, reviewed scope, current priority and any separately authorized generation. The [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) tracks qualification and remaining milestones.

## Issue #61 — governed ChatGPT MASTER and derived references (Stage A accepted; Stage B pending)

> Historical 2026-11-23 qualification record. The console and bay MASTERs have since been registered. Use the current workflow above and the Master Delivery Backlog for current status.

**Scope:** Verify the actual MASTER-to-derived-reference path; the application must never treat a local ComfyUI/Qwen supplementary Candidate, an AI quality score, gallery Primary status or an unreviewed file path as an approved ChatGPT-origin MASTER. The Issue #61 code fixes the gap between the Gallery's legacy approval and the governed production-reference library. **Stage A was operator accepted on 2026-11-23:** Windows Ruff/format/Mypy, 19 focused tests, 2,993 full tests (2 expected symlink skips), four real UI screenshots, GitHub CI, and a fresh 9-entry before/after SHA-256 snapshot with zero changes. Stage B requires separately reviewed source files and intentional project writes. The [engineering audit](../engineering/Issue_61_Governed_MASTER_Workflow_Audit.md) explains the authority model.

### A. Safe offline Windows acceptance (start VSCS; no writes to project)

1. Completely close VSCS. Update the Issue #61 test branch from GitHub as instructed with the PR; check `git status --short` first and preserve any unrelated local modifications. Run `python -m ruff check .`, `python -m ruff format --check .`, `python -m mypy src`, the focused Issue #61/MASTER/readiness/gallery tests and `python -m pytest -q`. **Stop on any failure.** Do not move or delete the existing historical evidence.
2. In PowerShell set `$project = 'D:\VSCS\C4B2B_DISPOSABLE_GPU_01'`. Capture SHA-256 **BEFORE** for `planning\asset_resolutions.json`, existing `.vscs\cap_reference_library.json` if present, the current Console and Workstation Candidate PNGs, historical Console Candidate 4, old C2/C2.1 masks and sessions, and existing saved semantic review JSON. Capture current CAP/readiness/reference counts. The protected files must remain unchanged during this **offline** phase.
3. Launch VSCS (`vscs` in the activated environment), then **File → Open Project** and open the *existing* disposable project. Confirm the project name/path and do not create or clone assets.
4. Go to **View → Assets**, select the existing Diagnostic Console (`CAP-PRP-002`), then click **Edit Selected**. Read **MASTER Status**. An Asset `file_path` alone must display **“Asset file present — not a locked MASTER”**; an empty path must display **“Missing — select a MASTER”**. Only an actually governed, approved and locked MASTER may display **“Locked canonical authority.”** Take a screenshot and click **Cancel**. **Do not Browse, confirm, or Save** for this offline acceptance.
5. Go to **View → Canonical Profiles**, select `CAP-PRP-002`, and inspect **CAP Readiness**. Record `Approved ChatGPT MASTER is not locked`, missing category-required views and the other still-blocking CAP/structured authority gaps. A score, reference count or gallery image must not remove them.
6. With the CAP selected, click **Generate Production References** to open the dialog only. If no genuine consistent locked MASTER exists, expect **“BLOCKED — A locked ChatGPT MASTER is required…”** (or a specific authority mismatch/missing file), and both **Generate Selected** and **Generate Missing Required Views** must be disabled. Confirm Prop required views are MASTER, Front, Rear, Left, Right; recommended Top and Detail remain distinct. Take a screenshot; **Cancel** without generating.
7. Open **Canonical Profiles → Edit Selected → Canonical Reference Gallery**. Select the existing local Supplementary Candidate 1. Confirm its `Role=Supplementary`, `Status=Candidate` and **Governance: Unregistered gallery reference — not MASTER or governed production-view authority** where applicable. This image is not an approved MASTER, even if its technical or semantic score is high. **Do not click Set as Primary, Approve, Unlock, Archive or Generate.** Capture a screenshot and close without saving.
8. If needed, inspect **Open Saved Candidate Review…** (offline, no new AI charge). Do not click **Review Visual Candidate… → Yes**, which authorizes a separate paid semantic call. A review score never approves or locks any reference.
9. Close VSCS and capture **AFTER** SHA-256 over the same protected inventory. All existing hashes, CAP/Asset Resolution, reference counts, MASTER and production approvals, and correction-attempt counters must match BEFORE. Record screenshots and expected/actual results. Any mutation, enabled generation despite missing MASTER, incorrect locked label, new reference, provider call or premature readiness is **FAIL**.

**Operator accepted Stage A:** The offline UI reported real missing authority, prevented generation and preserved the project, with matching protected SHA-256 snapshots over 9 monitored entries. The automated tests used a synthetic fake MASTER and test-only offline derived provider. **This does not mark Stage B or Issue #61 fully accepted.**

### B. Separately authorised genuine MASTER creation and derived-view cycle

Complete these steps only after Neill deliberately approves the **actual** ChatGPT image, human review and project writes. This phase is **not authorised by the offline audit**.

1. Use an **authentic ChatGPT-origin image** of the agreed, distinctive physical design. Review it independently against the accepted CAP geometry, materials, colours, proportions, controls and required structure. Correct/regenerate it **before import**, each invocation with separate consent; reject any failed version. Preserve the ChatGPT source, prompt/result, explicit operator decision, reviewer, timestamp and SHA-256. The VSCS confirmation checkbox is a human provenance declaration, not an automatic proof of ChatGPT origin. **Never reclassify a ComfyUI, XCIC or Qwen supplementary Candidate as ChatGPT MASTER.**
2. Save the selected approved image as an immutable, **new versioned filename inside the active project**, without overwriting an existing locked file. For a new Asset use **Assets → Add Asset**; for the existing `CAP-PRP-002`, use **Assets → Edit Selected → Browse…**. Verify Asset ID/category, select the exact approved image, check **“I confirm … approved ChatGPT Master Canonical Reference”**, then **Save**. This single explicit action creates/ensures a Draft CAP and registers, approves and locks the MASTER. It does not approve CAP Canon or Production. Take screenshots and check production-library and legacy reference states, audit reviewer and file hash.
3. If replacing a MASTER, archive/review its dependent derived views first. **Assets → Edit Selected → Browse…** uses a new versioned source file and archives the prior MASTER only when the dependency gate allows it. Locked MASTERs cannot be silently edited or unlocked through the gallery. Verify old version/history remains recoverable. The current system does not independently seal a MASTER's bytes at registration: preserving the file and its recorded SHA is an explicit human safety obligation.
4. Inspect **Canonical Profiles → Generate Production References**. It must show **MASTER authority verified**, plus required/recommended/optional category views. Choose one or the specifically authorised missing required views, provider, model settings, size and seed. **Generate Selected / Generate Missing Required Views actually initiates image generation**; do not press without a new explicit provider/cost/GPU consent. Generated views have **Role Supplementary, Status Candidate**, and governed `origin=vscs_derived`, parent MASTER/version, exact view and provider provenance. No automatic approval follows.
5. For each Candidate, inspect its image and independent technical/semantic evaluation, compare details with the MASTER and accepted CAP, and **Approve only after a human decision** in **Canonical Profiles → Edit Selected → Canonical Reference Gallery**. A registered derived Approve now also writes governed **Production View — Approved** and the legacy locked approval. If a historical image shows legacy Approved but governed Candidate, use **Confirm Governed Approval** only after renewed review; never silently reconcile. Reject/return or archive wrong images, then regenerate with new consent and a distinct version. Do not make a derived reference Primary.
6. Reopen **CAP Readiness**. Confirm required views are *approved* rather than merely *present*, the original MASTER remains LOCKED and both databases agree, and any missing CAP Approved status, structured functional capabilities/constraints, visual identity, production guidance, and downstream Asset Resolution are still enforced. Resolve each through its separate human-reviewed authority workflow. Only then continue Production Planning—**stop before actual video clip creation**.

**Acceptance screenshots:** initial Asset MASTER status; provenance attestation before Save (if authorised); locked MASTER in Assets/gallery; generation view template and provider settings; one unapproved derived Candidate with parent/version; a deliberately approved/rejected view; reopened lifecycle/readiness; before/after hashes and expected changes. Do not equate the synthetic automated tests with this complete real-world visual acceptance.

### B.1 Approved Diagnostic Console source — exact Stage B handoff

Neill approved the ChatGPT-conversation-generated physical design of `CAP-PRP-002`
on **2026-11-23**, including the visually recessed dial, three buttons, blue
display and ribbed graphite housing; numeric scale is still unresolved. The
approved original PNG is **1024 × 1536**, SHA-256
`C9741D39D1713E7EDDB600A15DD8D8D1B7A5C353225445CE2E4444589B9A3A38`.
The file has **not** yet been moved into the Windows project or registered as
MASTER. Do not substitute the local supplementary Candidate or a resaved,
visually similar image. A downloaded PNG must match this exact SHA or be
re-reviewed before importing.

The [full controlled Stage B Console handoff](../engineering/Issue_61_Stage_B_Console_Reference_Handoff.md)
provides copy/verification PowerShell, a new versioned project filename, the
single **Assets → Edit Selected → Browse → explicit confirmation → Save**
registration, read-back of both statuses, and the stop before separately
authorised local GPU derived-view generation. Capture an intentional-change
inventory: new MASTER/source/database records may change; historical
Candidate 4, C2/C2.1 masks/reviews and old attempts must not change.

For **routine future production**, Neill has approved the architecture of an
in-app **Generate OpenAI MASTER Candidate → Review/Correct → Approve & Lock**
workflow. It is a **specification, not an existing VSCS button**; see
[Governed OpenAI MASTER generation v1.0](../engineering/Governed_OpenAI_MASTER_Generation_Specification_V1.md)
and [Issue #67](https://github.com/npayne10/video_series_studio/issues/67).
The human ChatGPT-browser import path remains supported during this test.
The full remaining-fixes/UAT/end-to-end production backlog will be reconciled
after the real MASTER and derived-reference lifecycle is proven, before any
authorised first video generation.

## Issue #58 — correlated Stage B / C1 field failures (PR #65 merged, 2026-11-22)

**Engineering-verified; operator UI accepted and PR #65 merged.** The reviewed Candidate may truthfully fail more than one accepted CAP field for the *same physical defect*. A shared Stage C1 correction is permitted only after a human supplies a source-quoted correlation for each affected CAP field and reviews the exact same defect and ROI for all of them. Separate failures must remain FAILED, with explicit acknowledgement that they need separate corrections. No false PASS, automatic image generation, CAP/Canon/MASTER approval or attempt reservation is permitted.

### Issue #58 safe operator test — from starting VSCS

1. From `D:\VSCS\video_series_studio`, update to the Issue #58 test branch when provided, activate `.venv`, and run Ruff lint, Ruff format check, Mypy, focused Issue #58 tests and the full `python -m pytest -q` suite. **Stop on failure.** Record `git status --short` before and after; do not modify the protected historical Candidate 4.
2. In PowerShell, capture a **BEFORE** SHA-256 of the disposable project's `planning\asset_resolutions.json` and of the existing Console Candidate 1 source PNG and all previously saved masks/reviews being protected. Keep the original historical Candidate 4 and governed attempt 2/2 untouched.
3. Start the installed VSCS GUI with `vscs`, open the **existing** disposable project `D:\VSCS\C4B2B_DISPOSABLE_GPU_01`, and verify the active project and `CAP-PRP-002` (Diagnostic console). **Do not click Generate, Regenerate, paid Review Visual Candidate, ComfyUI POST, or an execution/attempt button.**
4. Navigate to **Canonical Profiles** and the existing Console supplementary Candidate 1. Open its **saved semantic review** using the offline/saved review action; avoid consenting to any new paid semantic evaluation. From the report, choose **F5.4.2 Review General Visual Correction (No Generation)**.
5. In **Finding and classification**, select `geometry`. Inspect **Saved semantic hints (not verified)**: they are report excerpts and cannot mark a field PASSED or FAILED. If relevant, click **Copy Saved Finding for Human Review (No AI)**, verify the wording against the actual Candidate image, and edit the observation to identify the dial surface raised above the shelf plane.
6. In **Stage B**, select `FAILED`, choose **protruding instead of recessed**, select the source-image ROI with **Select ROI on Source Image (No Generation)** around the dial defect, then click **Inspect Stage B Evidence / ROI**. Record the exact ROI and current Candidate SHA. The issue's historical ROI (`x≈.573, y≈.699, w≈.134, h≈.190`) is a reference only: **draw and inspect the real current source image yourself**.
7. Select `components` and independently repeat Step 6: `FAILED`, its own observation of the same dial defect and the same defect class. To prevent drawing-rounding differences, after checking the image use **Reuse Existing FAILED ROI (Confirm)** and explicitly answer **Yes** to bind the *exact existing* `geometry` ROI, then click **Inspect Stage B Evidence / ROI**. This action rechecks the current source SHA and does not automatically review the components field. Alternatively, use the source ROI selector again for a distinct unrelated defect, which must have its own C1 scope. Select `materials` (or another accepted field) and independently mark **VERIFIED BY OPERATOR** only after truly confirming that field. The live progress label should show two FAILED and the verified field separately, with zero UNKNOWN when all required fields have been reviewed.
8. In **Stage C1**, enter a meaningful **Shared constraint** describing one physical fact (for example, *the existing rotary dial outermost surface stays below the shelf plane*). Under **Field|CAP-source excerpts**, enter one `field|verbatim excerpt` line per correlated FAILED field, copying exact phrases from the read-only **Exact accepted CAP source** panel. For example:

   ```text
   geometry|<exact excerpt from the accepted geometry field>
   components|<exact excerpt from the accepted components field>
   ```

   Replace the angle-bracket guidance with actual existing source wording; **do not include the brackets literally**. Excerpts must be at least 12 characters and occur exactly in their own accepted field's requirement. A fabricated source quote, different ROI, different defect, or UNKNOWN field must block the joint handoff.
9. If another failure is **unrelated**, omit it from the correlated source lines and check **Other FAILED fields are still FAILED and require separately scoped corrections**. Without this explicit acknowledgement, C1 blocks. Do not change that unrelated field to PASS to progress.
10. Inspect the original image/ROI again; check **I inspected the ROI against the source image**, then click **Inspect Stage C Governed Handoff (No Generation)**. Verify the scoped FAILED list includes both `geometry` and `components`, their verbatim CAP quotes, each independent review and the single bounded ROI; there should be **no new image or GPU call**.
11. Click **Save Human Review Session (No Generation)**. Confirm the persistent inline **SAVED immutable C2.1** message, reopen the same session through **Resume Selected Human Review**, and verify both FAILED statuses, the independently verified third field, the shared constraint and source quotes. **ROI confirmation must be cleared** on restore. Re-inspect the source and confirm ROI before producing a fresh C1 handoff. Saved C1/C2 consent is never restored.
12. Optionally preview **Stage C2 Editable Region** and inspect its white-editable/black-protected mask *offline*. The mask is not proof that any generated output preserved black pixels. Do not use the isolated GPU runner without separately authorized current C1/C2 evidence and the Issue #53 preflight.
13. Close the dialog. Compare the **AFTER** hashes with BEFORE and confirm the planning asset resolution file, Candidate PNG and protected historical Candidate 4, old C2 masks, saved paid semantic report, CAP/Canon/MASTER states and attempt counters are unchanged. The only permitted new file from Step 11 is the **new immutable C2.1 review JSON** under this Candidate's `Canonical Assets\CAP-PRP-002\.metadata\human_visual_reviews`; saving C2 explicitly may create a distinct new mask and requires a separate logged action.

**PASS:** Two independently reviewed FAILED fields share one human-source-quoted C1 scope; the third field retains its honest status; all other failures remain outstanding; no generation or authority is gained; the persisted C2.1 session reopens without restoring operator consent. **FAIL:** The workflow requires a false PASS, groups different ROIs/defects, silently accepts report suggestions, silently executes GPU work, or mutates protected evidence.

Issue #58 has been **accepted in operator UI testing and merged**. Retain the screenshots of Stage B, exact source excerpts, C1 scope, session save/reopen, and before/after protected hashes as regression evidence; no generation or approval was granted by that sign-off.

## 1. Read this first: objects, authority and safe operation

VSCS contains **different kinds of records**. Confusing them creates false failures and can cause unsafe downstream generation.

| Object | Meaning | What it does NOT automatically establish |
|---|---|---|
| Story source (.txt/.docx/etc.) | Narrative supplied to Story Analysis | Analysis, approved Canon, Episode/Scene/Shot plan |
| Story metadata | Author, synopsis, genre, themes, audience, etc. | `Analysed` or `Approved` status |
| Story Analysis result | Structured analysis, entity candidates, knowledge graph and cached evidence | Human approval |
| Approved Story | Governed Story approved after analysis and metadata completion | Governed production plan or approved CAP |
| Automation proposal | AI/deterministic suggested Episode, Scene, Shot, environment, etc. | Governed planning authority |
| Reviewed proposal | Human review recorded | Compiled plan |
| Accepted proposal | Explicitly authorised for governed compilation | Creation of final production authority before compilation |
| Compiled accepted proposal | Passed into existing governed planning services | Universal readiness of every dependent asset, CAP or provider |
| Registered asset | Project asset identity and category | Approved canonical profile or image |
| CAP | Canonical asset specification / design profile; may be Draft | Canon approval or a production-ready reference |
| CAP cached proposal | Reusable, potentially provider-inferred design suggestion | Canon, current context verification (legacy cache), or approval |
| Canonical production reference | Governed asset visual reference | Generated by planning or CAP draft saving |
| Production package | Approved production execution material | Permission to run live H3 without separate readiness gates |

**Never** change `planning/*.json`, the project SQLite database, approved asset statuses or source hashes manually to pass acceptance. Use the application's governed controls or isolated automated fixtures.

### 1.1 Lifecycle guardrails

1. Story: **Draft/Imported → Analysed → Approved → optionally Locked**.
2. Automation: **Generate Proposal → Review → Accept → Compile Accepted**; inspect the compiled, governed result separately.
3. CAP: **Discover Asset → Prepare Context (Offline) → Prepare Queue (Offline) → Review Cached Proposal / explicitly generate if needed → Review attributes → Save reviewed Draft**. Reference generation and Canon approval are separate.
4. Execution: production asset readiness, Shot/package authority, provider readiness, and the H3 live-generation hold are separate checks.

Do not treat a green test fixture as proof of real-project production readiness. Record which project, Story revision, assets, statuses, reference paths and operator confirmations were actually checked.

## 2. Getting started and projects

### 2.1 Create a disposable acceptance project — UI verified

1. Open VSCS.
2. Choose **File → New Project**.
3. Select an unused directory and a distinct name.
4. Confirm the project appears in the top title/tab and **Dashboard → Active Project**.
5. Keep pre-existing acceptance baselines separate. For the current end-to-end CAP test use `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, stored under `D:\VSCS\B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`. Do not use `B5_19A_ACCEPTANCE`.

**Acceptance check:** Verify the project folder shown in the dashboard before generating, approving, deleting or saving anything.

### 2.2 Main navigation — operator observed

Current left sidebar groups include **Story** (Workspace / Story Definition, Automation and related planning), **Canonical Library**, **Assets**, **Canonical Profiles**, **Behaviour Profiles**, **Production Planning**, **Production Execution**, **Generated Media**, **Provider Validation**, **Episode Assembly**, and **Post-Production**. Other commands exist and change with development; sections below mark the current validation level.

### Graphics hardware detection (AP2)

VSCS initiates a read-only graphics inventory on desktop startup. Open **Settings → Production Renderer → Graphics hardware** to see the local NVIDIA inventory (from `nvidia-smi`) and the GPU(s) advertised by the configured ComfyUI endpoint (GET `/system_stats`). **Refresh Hardware** repeats the observation in the background. Start ComfyUI first if its endpoint was initially unavailable. The label includes model, total/free VRAM in GiB where reported and the UTC observation time. Missing or disabled sources explicitly report unavailable/unknown; no assumed 8 GB device is presented as detected hardware. ComfyUI may be remote or use a different GPU, so the two inventories remain separately labelled. Free VRAM is a sample, not an allocation guarantee.

The Shot Planner displays the same machine observation, including in new projects. Its 20-second provider-neutral cinematic ceiling is unchanged. This diagnostic does not write project authority, approve provider duration, reserve a job, allocate VRAM, generate media, or replace provider-specific execution preflight. Refresh before execution qualification and verify the chosen provider's actual readiness separately.

## 3. Story definition and analysis — operator verified

### 3.1 Create or import the Story

**Story → Story Definition** (Story Workspace):
1. Select **New Story** (or **Import Story…**).
2. Enter the Story title and description.
3. Set or browse a genuine **Source path**, choosing the correct source type (e.g. **Plain Text**). **Important:** a description alone is not a readable Story Analysis source; attempting analysis without a source produces *This Story has no source file*. This is a documented UX/automation issue, not an analysis-service failure.
4. Supply metadata: synopsis, genres, themes, target audience, author. Language and other fields may also be available.
5. Save and select the Story; verify the Story ID, source type and metadata completeness.

The B.5.22 disposable Story:
- `STORY-001` — **The Quiet Console — CAP Persistence Acceptance**.
- Story source: Plain Text; author: **VSCS Acceptance Test**.
- 100% metadata completion has been observed.

### 3.2 Analyse Story

**Story → Story Definition → Analyse Story** (or **Story → Automation → Story Analysis** if routed to the same action).
1. Confirm Story source file exists and is readable.
2. Click **Analyse Story** once. A provider-backed call may incur cost.
3. The UI now shows **Story Analysis — Running**, an indeterminate progress dialog and elapsed seconds; this progress fix passed 2,405 automated tests and was observed in the real UI.
4. On completion, the **Story Analysis** review window shows source text, structured analysis, knowledge graph, validation & diagnostics. Buttons include **Reload Cached Analysis**, **Reload Cached Graph**, **Validate Story**, **Review AI Entities**, **Story Intelligence**, **Integration Acceptance**, and **Reanalyse Story**.
5. Review analysis and close the workspace. Verify the Story is **Analysed**. Approval cannot proceed from Draft/Imported solely because metadata is 100% complete.

**Observed B.5.22 analysis:** 1 story section, 7 sentence spans, 8 AI-proposed production entities, knowledge graph with 9 nodes. These are specific to the disposable Story, not general expectations.

**Cost caution:** Do not repeatedly click Analyse/Reanalyse while a previous provider call is running. **Reload Cached** actions should not trigger new provider generation.

### 3.2.1 Review AI Entities and validate the Story (AP1 operator walkthrough)

1. In the completed **Story Analysis** window, click **Review AI Entities** (between Validate Story and Story Intelligence).
2. Inspect the **AI Entity Review** table: Status, Type, Name, Confidence, Resolution, XPD Match and Description. AI confidence is a proposal signal, not human approval. Existing XPD matches may link to Canon; approving a new entity creates a Draft canonical asset, not an approved CAP or MASTER.
3. Select the relevant entity row and click **Approve Candidate**. For incidental context that does not need separate asset identity, select its row and click **Reject Candidate**. Do not reject an entity merely to bypass a genuinely required visible asset. **Reset to Proposed** is for deliberate review reconsideration.
4. Check the footer counts; resolve the intended candidate decisions before leaving. Close AI Entity Review to return to Story Analysis.
5. Click **Validate Story**. Review Graph integrity, Unresolved dialogue speakers, Low-confidence graph nodes and Timeline events. Resolve meaningful errors before approval. A valid graph does not establish production readiness.
6. Click **OK**, close Story Analysis and return to the Story Workspace. Select the analysed Story. Continue to section 3.3.

**AP1 disposable example (2026-12-07):** Project `VSCS_AP1_MASTER_QUALIFICATION`, Story `STORY-001`, Portable Diagnostic Instrument — Engineering Inspection. The screenshot shows one section, ten sentence spans, one extracted entity, zero dialogue records, two AI-proposed production entities, twelve graph nodes and two graph edges. The AI review table proposes Portable Diagnostic Instrument (prop) and Inspection Surface (location), both new. For this isolated MASTER test, approve the instrument and reject the surface as a separate canonical entity (retain the surface in the Story as incidental background); expected footer: one approved, one rejected, zero awaiting review. The operator's final review footer has not yet been independently evidenced. The supplied Story Validation screenshot confirms valid graph integrity, zero unresolved dialogue speakers, zero low-confidence graph nodes and one timeline event. The next supplied Story Workspace screenshot confirms Analysed, Metadata 100%, Missing None, Ready to approve Yes. The operator subsequently reported the Story changed to Approved; see the AP1 planning sequence in section 4.

**Qualification design:** stationary handheld diagnostic instrument, 220 mm high × 120 mm wide × 45 mm deep, rounded rectangular enclosure, matte dark-grey polymer, brushed aluminium faceplate, recessed upper rectangular display, three horizontal circular black buttons, one lower amber identification stripe, one recessed right-side data connector. Neutral grey surface, three-quarter front-left camera advance, approximately 15 seconds. These are disposable Story facts, not Xorix/Cordrex Canon. Do not promote the surface or individual instrument components merely to increase asset coverage.

### 3.3 Approve Story

After analysis and full metadata:
1. Confirm **Status: Analysed**, **Metadata: 100%**, **Ready to approve: Yes**.
2. In the Story Workspace toolbar, click **Approve** (immediately right of **Duplicate**).
3. Confirm Story status becomes **Approved** in both the selected Story row and the detail pane. Do not proceed on an Analysed status alone. Locking is optional for the CAP Batch prerequisite; **Approved** and **Locked** are accepted source statuses in the existing batch service.

**B.5.22 observed:** `STORY-001` is **Approved**. Do not lock it just to advance the test.

## 4. Story Automation — code-confirmed and partially UI-verified

### 4.1 Common workflow

In the current hierarchical sidebar, **Story → Automation** exposes **Story Analysis**, **Planning Proposals**, **Shot Proposals**, **Performance**, **Environment**, **Camera & Lighting**, **Continuity**, and **AI Review & Gap Detection**. **Story → Canonical Library → Resolve Story Entities** invokes the existing Resolve Assets action. **Story → Proposal Review** opens Automation Proposal Review & Acceptance. These actions operate on the current selected Story and its current cached analysis/revision, where applicable. Legacy internal button names used in historical sections are not current sidebar labels; see `Automation_Progress_Audit.md` for historical progress integration.

**Do not assume any Generate action creates governed planning.** Its result is reviewable proposal data.

### 4.2 Planning Proposals — UI verified

1. Select the **Approved** Story with current cached analysis.
2. Click **Planning Proposals…** once.
3. For the disposable Story, VSCS reported: **Generated 1 Episode proposal(s) and 1 Scene proposal(s)**; **No governed planning authority was created**.
4. Next navigate to **Story → Proposal Review** and check the proposed Episode and Scene content.
5. Enter the reviewer name; use **Mark Selected Reviewed** and **Accept Selected** for explicit selection, or **Review & Accept Eligible Set…** only after inspecting the complete set and confirming its scope.
6. Use **Compile Accepted…** to pass accepted proposals into the existing governed planners. Reopen **Production Planning** and verify actual persisted Episode and Scene identities/statuses. Do not claim planning is complete solely from a successful compilation popup; inspect the resulting records.

**B.5.22 latest observed checkpoint:** 1 Episode + 1 Scene proposal generated; compilation/authority **not yet verified**.

### 4.3 Shot Proposals — C4B.2B operator workflow verified; duration correction pending local acceptance

The **Shot Proposals…** action produces reviewable Shot proposals. The completion message explicitly says **No governed Shot Plan was created**. Review and accept, compile accepted proposals through the proper workflow, then inspect **Story → Episode Planner → Scene Planner… → Shot Planner…** for actual persisted Shot records. The older B.5.22 test had a separate 35-second Scene; do not carry its duration into the C4B.2B Story.

<a id="xorix-two-compilations"></a>

#### 4.3.1 XORIX — The Perimeter | From accepted Scenes to governed Shots

**Resume point for STORY-001 on 27 December 2026** — The three Asset Resolvers have no outstanding rows. Continue with the viewpoint review below. The operator accepted Arrival, Encounter and Containment and completed both compilations. Shot Planner confirmed one Ready Shot in each Ready and current Scene. Each allocated 0:15 of 0:15 with 0:00 remaining. Arrival (EP-001-SCN-001-SHT-001) shows 3 declared, 2 production-ready, 0 unresolved, Draft or stale and 1 reviewed nonvisual. Xorix (CAP-PLN-002) and ISG Mauritania (CAP-SHP-001) are Resolved and Ready. Kallambar System (CAP-ENV-011) remains Draft / Visibility Reviewed as travel context. It needs no separate image for this Shot.

**Reading the preview** — The offline preview counts suggested scopes independently of saved decisions. Check the binding and the reviewed nonvisual total. If the current decision is recorded, leave the system row unchanged. Revisit [Review Visibility](#system-context) if the Shot evidence changes or the review becomes stale.

**Encounter procedure** — In Scene Planner select Encounter, open **Shot Planner…**, select **EP-001-SCN-002-SHT-001** and open **Asset Resolver…**. Inspect the saved rows and offline preview first. If the table is empty, review the proposed requirements through **Analyze Requirements** before applying Drafts. Semantic analysis may call the configured provider.

**Encounter checkpoint, 27 December 2026** — Select **No** if the preview offers CAP-CHR-017 (Zagkron Ambassador) for “Zagkron warship formations”. This cancels the proposed batch before Draft creation. Keep Arrival unchanged. Check the Story mapping to CAP-SHP-006 (Zagkron Battleship) for the vessel design, alongside CAP-PLN-002 and CAP-SHP-001. Preserve formation layout as Shot direction. Review any environment requirement against the Shot evidence. Verify Containment independently.

**AP3-AUTO-03 retest** — Close any old inference prompt with **No**. Reopen Encounter in **Asset Resolver…** after updating. Inspect the offline preview first. If Drafts are needed, use **Analyze Requirements** and check the individual IDs before confirming. Expect CAP-SHP-006 for the vessel design with Xorix and Mauritania. If the ship is missing, check the current Story revision, the exact formation wording in the Shot and the existing ship mapping in **Review XPD Matches…**. A faction name alone cannot identify a vessel. Keep conflicting or missing matches under human review. Applying inference creates or updates Drafts. Review each binding and its reference readiness separately.

**Windows preview verified, 27 December 2026** — The Encounter preview for EP-001-SCN-002-SHT-001 showed three resolved visible assets at 100% each. Xorix (CAP-PLN-002), Mauritania (CAP-SHP-001) and Zagkron Battleship (CAP-SHP-006) were present. The Ambassador (CAP-CHR-017) was absent. With three new Drafts, zero refreshes and zero retirements shown, choose **Yes**. Check the three resulting rows. Select each resolved Draft, verify the identity and role, then use **Mark Ready** individually if satisfied. Reopen the resolver and check for three production-ready bindings and zero outstanding. If any remain blocked, inspect their resolution details before continuing to Containment.

**Encounter verified, 27 December 2026** — The reopened Encounter resolver showed 3 declared, 3 production-ready and 0 unresolved, Draft or stale. CAP-PLN-002, CAP-SHP-001 and CAP-SHP-006 were each Resolved and Ready.

**Continue with Containment** — In Scene Planner select Containment, open **Shot Planner…**, select **EP-001-SCN-003-SHT-001** and open **Asset Resolver…**. Inspect saved bindings and the offline preview. If the table is empty, use **Analyze Requirements** to inspect the proposals before applying Drafts. Check for Xorix and the Zagkron Battleship design. Keep the inward-facing layers as Shot direction. Check any additional subject against the Shot evidence. Continuity alone does not establish that Mauritania appears in frame.

**Containment preview verified, 27 December 2026** — The Containment preview (EP-001-SCN-003-SHT-001) showed two resolved visible assets, Xorix (CAP-PLN-002) and Zagkron Battleship (CAP-SHP-006), each at 100%. It proposed two new Drafts, zero refreshes and zero retirements. Choose **Yes** for this batch. Review the planet and vessel design separately. If each is correct, select its row and choose **Mark Ready**. Close and reopen the Asset Resolver. Verify two production-ready bindings and zero outstanding before recording completion.

**Episode asset resolution verified, 27 December 2026** — The reopened Containment resolver showed CAP-PLN-002 and CAP-SHP-006 as Resolved and Ready. Across EP-001, the three resolvers showed eight declared requirements, seven production-ready visible bindings and one reviewed nonvisual context binding. No resolver items remain outstanding.

**Production Preparation for EP-001** — Open **Production Preparation…** from any of the three Asset Resolvers. Enter the reviewer and click **Assess / Refresh** once. Check the episode in the title bar. The EP-001 assessment on 28 December 2026 covered all three Shots in one window. Seven P2 rows showed unresolved classifications, with zero saved classification reviews and zero saved visual reviews. Xorix appears in all three Shots, Mauritania in Arrival and Encounter, and the Zagkron Battleship in Encounter and Containment. Kallambar System in Arrival showed P4, Class E, no visual work. The selected Xorix row showed no current coverage warnings. Reference suitability remains open.

1. After updating, cancel any older open input dialog and reopen **Production Preparation…**. Enter the reviewer and click **Assess / Refresh**. Offline suggestions appear in the detail pane for supported rows. A question mark remains in Class until a review is saved.
2. Select CAP-PLN-002 for EP-001-SCN-001-SHT-001 (Arrival) and open **Review classification…**. Compare the required action, production objective and continuity evidence. Classify the visible role in this Shot. Verify the asset and Shot IDs after each save because rows can reorder.

   **AP3-AUTO-04 — Automated Asset Classification and Evidence**. In **Review classification…**, compare the suggested role with the source excerpt and the other Shot fields. For Arrival, expect B — Primary for Xorix with the required action establishing the destination. If correct, select **Confirm and save** without retyping. To revise, edit the reason or change the role and explain the exception. Switching back restores that role’s draft while the dialog is open. **Cancel** discards unsaved edits. If no reliable suggestion exists, choose the role and supply evidence or leave it unresolved.

   **Windows prefill verified, 28 December 2026** — Xorix in Arrival displayed B — Primary with the destination explanation and required action already filled in. No typing was necessary. From the original seven unresolved pairs, the first confirmation should give one saved classification and six unresolved. Reopen Production Preparation and verify that CAP-PLN-002 in EP-001-SCN-001-SHT-001 retains B. Check each remaining pair by ID as rows can move after saving. Existing saved reasons take priority. **Read cached proposals** is optional and can supply a semantic suggestion for an unsaved pair. No provider request is needed for offline suggestions. If the Shot changes, refresh and review its current evidence.
3. Review the remaining six P2 pairs individually. Leave the reviewed Class E context unchanged. Reassess and inspect required viewpoints, MASTER coverage and reuse options before considering generation. Record any unresolved evidence. No final Production Approval follows from classification.

**Classification checkpoint, 28 December 2026** — EP-001 showed seven saved classification reviews, zero unresolved classifications and zero saved visual reviews. Six Class B pairs each produced a MASTER row and a separate viewpoint question. Xorix in Encounter (C) produced one MASTER row. Kallambar in Arrival (E) retained its no-work row. This accounts for 14 rows across eight bindings. The six questions do not imply six new images.

4. **AP3-AUTO-05 — Automated Viewpoint Requirement and Evidence**. Select **CAP-PLN-002 / Arrival** with a dash in **View**, then **Review viewpoint…**. Verify **required_action**, the full excerpt, **No dedicated viewpoint required**, the approved MASTER ID and the editable reason. Xorix is the destination. Arrival specifies no particular planetary angle. Use **Confirm and save** if correct. No typing is needed. Verify that the viewpoint question clears and the MASTER row remains. Inspect CAP-PLN-002-REF-0002 separately for suitability.

   **Preview verified, 28 December 2026** — The Windows preview for Xorix in Arrival showed the required action, approved MASTER CAP-PLN-002-REF-0002, **No dedicated viewpoint required** and an editable reason identifying Xorix as the destination. After the first confirmation, expect 13 rows if nothing else has changed. Reopen and refresh to check that the decision persists and the seven classification reviews remain saved.

   For a required angle, compare the suggested view and orientation against the Shot. The dialog lists matching approved candidates for the selected asset. A generic three-quarter image cannot prove front-left coverage. Changing the field, view or orientation separates the reason from the earlier choice. Returning to the same combination restores its draft while the dialog stays open. For conflicts or missing attribution, review manually or cancel. Refresh if source evidence changes.
5. Review the other five viewpoint questions against their own Shot evidence. If all six decisions retain MASTER only, expect eight rows after refresh, seven MASTER checks and one Class E row. Use asset and Shot IDs because row order can change. Assess the existing MASTERs before requesting additional imagery.

   **Viewpoint checkpoint, 28 December 2026** — The refreshed EP-001 list fell from 14 requirements to 8. All six viewpoint questions cleared. Seven MASTER rows and the Class E Kallambar context remain. The header shows seven saved classification reviews, zero unresolved classifications and zero saved visual reviews.

6. Select the **Xorix / Arrival** MASTER row for EP-001-SCN-001-SHT-001. Click **Inspect / review image…**. In **Inspect approved reference**, choose **CAP-PLN-002-REF-0002 — master** and click **OK**. This opens the image for inspection. Check whether Xorix will remain recognisable as the distant blue-green destination under stable starlight. Assess each Shot separately. Opening the image does not save a visual review or request generation.

7. In **Cinematic review**, use **Toggle full-size image** to inspect the edge of the planet, clouds and surface. For Arrival the preview cuts off the lower limb. Check whether this affects the intended distant view. Preserve the southern city ruins. The black space around the planet contributes to the extreme-pixel count. Inspect actual detail before judging technical suitability.
8. In **Inspect / review image…**, check the asset, Shot, classification, saved viewpoint reason and actual reference. Use **Toggle full-size image** to inspect the edges and fine detail. AP3-AUTO-06 prepares editable evidence offline.
   - **First inspection.** Technical measurements come from the displayed image. Technical remains Unknown until assessed. A saved decision of **No dedicated viewpoint required** can draft **Not applicable** with its reason for the MASTER. A missing decision leaves the question open.
   - **Repeat inspection.** Check the source Shot, reviewer and class in the evidence panel. A current, complete review of the same approved MASTER can supply Identity and Geometry drafts. Compare the framing and scale with the new Shot. Assess Detail, static Continuity and Technical again. A saved review for this Shot takes precedence.
   - **Operator decision.** Select **Pass** only for findings you can verify. Check the suggested wording and edit it as needed. For a defect, select the impact and describe what you see. Hover over a long note to read it. Each assessed criterion needs at least 12 characters. **Load cached AI assessment** checks the cache without a paid request. **Propose assessment with AI…** is optional. AI fills untouched Unknown criteria only.
   - **Save.** Confirm inspection and select **Save**. Changing a finding or note clears confirmation. Partial reviews remain unresolved. **Cancel** discards the draft. Refresh after changes to the image, approval, classification or Shot requirements and inspect any stale findings again.
   - **EP-001 example.** Start with Xorix in Arrival (class B, CAP-PLN-002-REF-0002). Check whether the cropped lower limb permits the planned distant view. After saving a complete suitable review, open Xorix in Encounter (C) and Containment (B). Compare how much of the planet must be visible in each. Repeat for Mauritania in Arrival and Encounter and the Zagkron Battleship in Encounter and Containment. The reviewed Kallambar setting needs no visual work. Seven Shot reviews cover three assets. Each requires its own confirmation.
9. Select **Assess / Refresh** and check the episode totals. In the 28 December EP-001 run, all eight rows reached P4. Seven saved classifications and seven saved visual reviews left zero unresolved classifications. Xorix had three **reuse reviewed reference** rows, Mauritania had two and the Zagkron Battleship had two. Kallambar remained **no work**. Count reviews per asset and Shot, even when the MASTER is shared.
10. Check the **Reviewer** field before the next review. The Arrival evidence displayed **Operator** while planning displayed **Neill Payne**. Verify attribution before saving. Preserve existing review history.
11. Close **Production Preparation** and **Asset Resolver**. For the automated workflow, open **Story → Proposal Review** first. Check the current Story revision and each Shot for Performance, Environment, Camera and Lighting proposals. Under **Story → Automation**, generate missing proposals in order — **Performance**, **Environment**, then **Camera & Lighting**. Performance covers visible action even in silent Shots.
    - In EP-001, Performance produced three proposals with no supported spoken content. Environment produced three, each preserving unspecified core physical values as unknown. Camera & Lighting produced three Camera and three Lighting proposals. These 12 proposals leave existing governed plans unchanged.
    - Select **Story → Automation → Continuity** before accepting proposals. Each Shot needs all four specialist proposals for the same Story revision. Expect one Continuity proposal per Shot. If a prerequisite is missing, check the affected Shot and revision before regenerating anything.
    - EP-001 generated three Continuity proposals, with zero inherited openings and zero shots flagged for conflict review. The counter includes only openings copied from a previous closing state or explicitly directed to preserve it. A matching opening or an explicit transition can also be valid. In **Proposal Review**, compare `previous_closing_state` and `effective_opening_state` for Encounter and Containment and check `opening_resolution`.
    - Run **Story → Automation → AI Review & Gap Detection**. Read the blockers, warnings and suggested repairs before accepting proposals. The report is advisory and leaves governed plans unchanged.
    - **EP-001 gap report.** The review covered 29 proposals and reported one blocker (CAP-ENV-011, Kallambar System) and zero warnings. Arrival’s reviewed setting context removes the need for a separate system image in that Shot. The gap report checks the Story asset proposal independently.
    - Close the report. Open **Story → Proposal Review → Canonical Entity & Asset Resolution → Environment — Kallambar System**. Inspect the matched ID, canonical status, resolution note and diagnostics. Compare the identity and scope in **Story → Canonical Library → Review XPD Matches…** if needed. Distinguish a missing or mismatched identity from incomplete profile or reference coverage. Preserve the existing match and visibility decision during inspection. Do not create a duplicate, change Story scope or generate imagery just to clear the report. Recheck the report after resolving the cause.
    - **Kallambar diagnostic example.** AUT-ASSET-2023F113C4A4 matched approved project asset CAP-ENV-011. The only reported error was `cap.not_found`. The proposal was still proposed, with partial canonical status. A legacy Locked tag does not establish that VSCS loaded a Canonical Asset Profile. Check the existing asset’s profile and legacy import records before considering creation. Keep the project identity and Arrival’s reviewed nonvisual scope intact. An empty reference list alone does not justify generating a MASTER.
    - **AP3-AUTO-07 verification.** Reopen the same Story revision and run **AI Review & Gap Detection** again. No new analysis or generation is needed. For an approved project asset with a human-confirmed identity, a missing profile or missing approved reference can appear as **INFO · canonical_maintenance** when every current use has a valid nonvisual review. Check the Shot ID and reviewer in the evidence. The XPD workbook importer stores the Locked label as metadata. Only the profile service can confirm whether a VSCS CAP exists.
    - **Verified EP-001 result.** The Windows rerun reviewed 29 proposals with zero blockers and zero warnings. The single informational entry for CAP-ENV-011 cited Arrival (EP-001-SCN-001-SHT-001), setting_context and Operator. Keep the Kallambar proposal unaccepted. Close the report and open **Story → Proposal Review**. Expand Arrival and inspect the Camera proposal against the existing Draft before accepting any specialist set. Check that it establishes the direction of travel for Encounter.
    - **If the blocker remains**, read the diagnostic first. Check the compiled Shot mapping, the current Shot text and bindings, and the reviewed scope in Asset Resolver. A visible use, missing review, changed asset or incomplete coverage keeps the blocker. Resolve the reported cause. Never reclassify a visible asset to suppress a warning.
    - **Proposal Review** displays the reason above the asset details. Leave deferred assets unaccepted. After reviewing the remaining eligible proposals, **Review & Accept Eligible Set…** and **Compile Accepted…** report canonical maintenance separately. Neither action creates a CAP or grants visual approval. Recheck the gap report after changing a Shot, asset or visibility decision.
    - **Approved episode workflow (29 December 2026).** Generate all proposal types, run **AI Review & Gap Detection** and resolve blockers. In **Story → Proposal Review**, inspect the entire current Story revision together. Check for unintended dialogue, invented action, inconsistent travel direction and lighting changes across Shots.
    - Enter the reviewer name. Use **Review & Accept Eligible Set…** once when satisfied with every eligible item. It covers the entire current Story revision, including eligible items outside the selected branch. Use individual decisions if any eligible item needs to remain pending. Check the summary for exclusions, rejections and deferred maintenance.
    - Use **Compile Accepted…** when structural Episode, Scene or Shot authority needs creation or reconciliation. An unchanged structure with a current Story revision and valid Shot mappings can reuse its compilation report. Camera and Lighting read accepted proposals directly through that mapping. If a mapping warning appears, investigate it before proceeding.
    - Complete governed specialist plans, then run integrated planning review before production compilation and execution. Proposal acceptance leaves plan readiness, Production Approval and provider submission as separate decisions.
12. In **Shot Planner**, select Arrival and open **Camera Planner…**. Confirm Shot and asset readiness. Verify that the accepted Camera proposal from the episode review is available. **View Proposal Source** shows the proposal ID, version, Story revision, model, reviewers and saved field history. Confirm the automation Shot maps to this governed Shot. A missing or ambiguous mapping, stale revision or invalid proposal must be resolved before transfer. With no matching accepted proposal, **Create Default Draft** uses planner settings. **Create Blank Draft** opens manual entry without loading a proposal.
13. **AP3-AUTO-09 — Camera and Lighting proposal reconciliation.** For an absent plan choose **Create from Accepted Proposal**, review the values and confirm creation. For an existing Draft choose **Compare Accepted Proposal**. Bold rows differ. Leave all boxes clear for **Apply Accepted Proposal**, or tick the values to replace and use **Apply Selected Changes**. Select both height and frame when both differ. The same rule applies to lens family and focal length. Review the confirmation list. Cancel leaves the plan unchanged. If the plan or its source changed, reopen the planner and compare again.
    - **Ready plans** allow comparison only. Use **Return to Draft** only for an intended revision. Changes require a separate **Mark Ready** decision. Recheck downstream dependencies.
    - **Lighting** requires a current Ready Camera Plan. Open **Lighting Planner…** and use the same transfer steps with the accepted Lighting proposal. Verify the camera source, key, fill, colour temperature (1,500–20,000 K), exposure, shadow detail and subject readability. Reassess linked environment and planning reviews after changes.
    - **Camera height and reference frame (AP3-AUTO-08).** In Camera Planner → Edit choose **Height reference**. Ground / floor allows 0.05–100 m. Ship centre and Environment datum allow 0–100 m. Zero means level with the chosen datum. A frame change preserves the number. Correct any range warning before saving. Existing plans retain their saved interpretation. Check the displayed frame before marking Ready.
    - **AP3-AUTO-11 — Camera proposal height.** For older proposals without a frame, inspect the explanation in **Create from Accepted Proposal** or **Compare Accepted Proposal**. A declared datum takes precedence over contextual inference. In a verified space exterior, tracking a carrier with a local height reference can establish **Ship centre**. Framing a formation against a local datum can establish **Environment datum**. Zero alone is insufficient. Check the linked Environment proposal if the planner reports a missing, outdated or unaccepted dependency.
    - If the exterior datum is ambiguous, use **Choose Height Reference…** after checking the source. In Proposal Review this returns a pending proposal to proposed status for fresh review. For an already accepted proposal, use **View Proposal Source** in Camera Planner and check the comparison before saving a Draft. The original accepted proposal stays unchanged. Keep approved shots intact. Never raise a zero offset to clear a ground range warning.
    - **AP3-AUTO-13 — Orbital spatial composition.** Arrival's second Qwen still corrected the heading but showed Earth-like geography, artificial lights, three extra bodies and a ship filling the frame. Leave both stills unapproved. In **Production Packages → Timed Asset Presence → Review Reference Suitability…**, clear **Use** on the old start frame only. Keep the approved supporting plan and timing. Choose **Compose Orbital Layout (CPU)…**. The dialog reads persisted frame-zero evidence. Unsaved reference edits do not add eligible sources.
    - Select one reviewed, complete source per asset. X and Y are centre percentages from the left and top. Use Xorix 78 / 40 / 30 (height), Mauritania 32 / 55 / 50 (width) as initial proposals. **Source bow** records what the selected view shows. Enter **Left** for the left-facing MASTER. Click **Preview layout**. A guide alone cannot be saved. For Arrival, a left-facing view must block saving. Select an approved right-facing oblique view with the original markings and use a complete planetary disc. If missing, resolve those views upstream through governed references, review and persist suitability and timing again, and recheck affected downstream approvals. Never flip the MASTER or change the recorded heading to clear a block.
    - Inspect isolation, scale, starfield, lighting, heading, markings and clear margins. Close on wrong views, clipped sources or visible matte artefacts. The CPU route supports one planet and one to four distinct ships with separate bounds. It uses transparency or estimates an outline against dark space. It cannot reconstruct missing geography, relight assets, create new viewpoints or infer a formation. For several ships inspect every heading against the shot. Changes reset review. Confirm the preview and enter a name, then **Continue to consent**. An exact cached candidate can reopen. Otherwise **Yes** saves one unapproved local PNG. Review it separately as a required start frame, including visible asset IDs. No GPU, API or video job runs.
    - **AP3-AUTO-14 — OpenAI Opening Frame…** (external, paid, optional). For Arrival, the CPU route blocked an incomplete planetary outline. Keep both failed Qwen candidates unapproved. In Settings enable OpenAI and configure the image model, quality and secure credential. Use the existing AI extra. Keep the approved MiniMax H3 supporting plan and timed presence. In **Production Packages → Timed Asset Presence → Review Reference Suitability…** clear **Use** on any previous start frame. Choose **OpenAI Opening Frame…**. Qwen and both CPU routes remain separate.
    - The layout guide uses desired screen positions. Enter Xorix 78 / 40 / 30 (centre X / Y / height %) and Mauritania 32 / 55 / 50 (centre X / Y / width %). Select **Right** under **Target bow** for Arrival, even with a left-facing MASTER. The CPU dialog still records the actual source bow. Inspect the proposed centres, sizes and heading. **Review OpenAI request…** prepares a local preview only. **AP3-AUTO-15 — Layout-Guided OpenAI Opening Frame Generation** adds a locally rendered, label-free 1280 × 720 PNG after all identity inputs. The labelled editor stays local. Verify the preview in the consent dialog. The tapered block points toward the bow and marks ship width only. The disc marks the planet’s diameter. Check the empty gap, margins and direction. The model can still deviate.
    - Check model, quality, endpoint, ordered file list and prompt. The complete opening reference set is sent, including embedded image metadata. The layout dropdown identifies the primary guide for each asset. For Arrival verify Xorix first, Mauritania second and **layout-guide.png** third. This additional image is billable. One of 16 slots is reserved for it. VSCS blocks excess references. The guide is excluded from canonical assets and the MiniMax reference set. Its SHA-256 and placements bind the request to the preview. Earlier unguided attempts stay on disk and cannot satisfy a guided cache lookup. The standard [pricing](https://developers.openai.com/api/docs/pricing/) example is illustrative. Charges depend on input text, image inputs and output tokens. Check account access and current pricing. **Review saved candidate (no charge)** only searches matching local attempts. Cancel to stop.
    - A named operator must tick the external transfer and cost confirmation and click **Send one paid request**. One Images edit requests one 1280 x 720 PNG. No automatic retry, resizing, cropping, provider fallback or video submission. A changed request, invalid result or failed review needs investigation. Check usage before authorising another attempt. Keep the candidate unapproved until the separate visual review checks orientation, markings, silhouette, full disc, geography, lighting and absence of extra bodies or city lights. Record visible IDs and notes and use the normal suitability and persistence controls only after passing review.
    - **AP3-AUTO-16 — Targeted Opening Frame Refinement**. In **Review Reference Suitability…**, clear **Use** on every start frame. Select the original guided candidate row by clicking its filename. Choose **Refine OpenAI Opening…**. If absent, restore it through **OpenAI Opening Frame…** with the same layout, model and quality and **Review saved candidate (no charge)**. Only a current, verified AP3-AUTO-15 parent is eligible. For another repair, start from that original to avoid accumulating changes.
    - Drag tight rectangles over the defects. Use **Undo last box** to correct the selection. Enter the repair instructions and choose **Review OpenAI request…**. For Arrival, select the central lettering and bow registry separately. Preserve the insignia and surrounding panels. Avoid changing propulsion without an approved view resolving engine placement.
    - Verify the amber boxes, prompt, operator and cost. Image 1 is the full original opening. The governed identity files follow in order. A separate PNG mask marks the correction areas. No layout guide is sent. **Send one paid request** requires fresh named consent. Matching saved repairs can be reviewed without a charge.
    - VSCS restores pixels outside the boxes locally and saves the result as a separate unapproved candidate. Keep the original and its attempt record for validation. Inspect lettering, box edges, lighting, identity and continuity at full resolution. Reject seams or unwanted changes. A failed or unchanged edit can still cost money. No automatic retry, approval or video job.
    - **AP3-AUTO-17 — Deterministic Asset Markings** is a planned, non-blocking improvement. The current refinement tool can distort small lettering. Inspect the registry at delivery resolution and playback size. Record any discrepancy in the review notes and keep provider readiness unchecked while identity is unresolved. Avoid repeated paid edits for the same lettering defect.
    - **AP3-AUTO-12 — Arrival opening review.** In **Timed Asset Presence → Review Reference Suitability… → Verify Opening Readiness (No Generation) → Show Details…**, confirm 1280 × 720, Xorix first and Mauritania second. The orbital prompt filters labelled ship interiors, mission and defensive specifications while preserving the original evidence. A recognised single-ship approach uses the named planet ahead and matching screen direction. Review other phrasing manually. Resolve conflicting directions upstream before generating.
    - For Arrival, check the oblique carrier left of centre, bow right towards a distant complete Xorix disc, engines left and stable starlight. Reject mirrored markings, invented lettering, changed hull geometry or substituted geography. Keep the failed seed-1 still unapproved. The changed prompt produces a new request fingerprint. Use **Generate / Review Opening Candidate…** with seed 1 only after checking the revised request. Consent covers one local still. Compare before separate approval. Inventory success alone leaves GPU fit and visual quality unverified.
    - **Arrival review checkpoint.** AUT-CAMERA-A67A0809DE31 proposes a wide 50 mm track with the Mauritania on the left and Xorix ahead on the right. Its ship-centered framing declaration supports Ship centre at 0 m without regenerating the proposal. Compare Encounter’s direction with Arrival’s left-to-right approach. If Ground / floor rejects zero, the editor preserves the value. Select Ship centre for this proposal or Cancel to keep the existing 28 mm Draft unchanged. Compare the accepted proposal directly with the saved Draft. Keep the Draft in place and review the result before marking Ready.
14. Review Arrival as one continuous 15-second approach. Check that the ISG Mauritania’s silhouette and distant blue-green Xorix are both readable, with a clear direction of travel that Encounter can preserve. Check the proposed framing, movement, lens, composition and focus before selecting **Mark Ready**. Repeat for Encounter and Containment using each Shot’s objective. P4 applies to reference preparation only. Production Approval and provider submission remain separate.
    - **Windows verification, 29 December 2026.** Neill Payne formally accepted AP3-AUTO-09 after reconciling the existing Arrival Camera Draft and creating its Lighting Plan from an accepted proposal. Both plans were Ready/current. The saved source history showed all 14 Camera fields and 13 Lighting fields.
    - **AP3-AUTO-10 — Environment Planner.** Once Shot, Assets, Camera and Lighting are Ready/current, open **Environment Planner…**. Choose **Create from Accepted Proposal** to preview a new Draft or **Compare Accepted Proposal** for a saved plan. **View Proposal Source** shows the accepted source and saved history. If no proposal matches, **Create Default Draft** and **Create Blank Draft** offer explicit alternatives. Investigate mapping or revision errors before transferring a proposal.
    - **Arrival recovery.** Leave the existing Draft in place. Compare the accepted proposal. For Orbital Space, the comparison explains how Unknown becomes Vacuum. Tick **Atmosphere state** and choose **Apply Selected Changes** to keep other edits. Include Weather state if necessary. Confirm the list, check the saved values, then **Mark Ready**. If the saved plan is already correct and Ready, leave it Ready. To replace the entire Draft, leave the boxes clear and choose **Apply Accepted Proposal**. No regeneration is needed.
    - **Physical conditions.** Orbital Space and Deep Space require Vacuum. Underwater requires Submerged. These states use None for weather. Clear resolves to None in these contexts. Conflicting evidence such as rain or positive pressure in vacuum blocks transfer. Resolve the conflict at its source. Keep unspecified gravity, pressure, temperature and visibility blank. A distant planet’s surface conditions do not define local space. The original accepted record stays intact. No change automatically marks the plan Ready.

**First compilation — Episode and Scenes**

1. Select the correct Story and revision. If you have just run **Story → Canonical Library → Resolve Story Entities**, close the fixed summary with **OK**. Open **Story → Proposal Review**. Under **Canonical Entity & Asset Resolution**, select individual rows to read their diagnostics. Record any unresolved identity for follow-up.
2. Check the Episode and Scene proposals in **Automation Proposal Review & Acceptance**. For a new plan, use **Story → Automation → Planning Proposals** once if proposals are missing, then review and accept the intended records. For this teaser, Story Interpretation, EP-001 and all three Scenes already showed **accepted**. Reuse them.
3. If the accepted plans are missing from the planners, choose **Compile Accepted…**. Read **Compile Accepted Proposals**, verify the scope and select **Yes**. Inspect **Accepted Proposal Compilation Complete**, including **Blockers / exclusions**. This run created one Episode and three Scenes, created zero Shots and reported four Ready promotions. One canonical asset still required human review. Record that issue even when the Episode and Scenes were created successfully.
4. Open **Story → Episode Planner**, select **EP-001 — XORIX — The Perimeter** and choose **Scene Planner…**. Check **Upstream Episode: Ready**, each Scene status and the runtime budget. The verified planner showed 0:45 allocated against 0:45, with 0:00 remaining.

| Scene Planner ID | Scene | Runtime | Status |
|---|---|---|---|
| EP-001-SCN-001 | Arrival | 0:15 | Ready |
| EP-001-SCN-002 | Encounter | 0:15 | Ready |
| EP-001-SCN-003 | Containment | 0:15 | Ready |

**Generate Shot proposals once**

5. Check for existing Shot proposals and Shot Plans before making a provider request. If absent and authorised, close the planners and choose **Story → Automation → Shot Proposals** once. In this run, **Shot Proposals Generated** reported three Shot proposals across three Scene proposals and **No governed Shot Plan was created**. Click **OK**. The proposals are ready for inspection.

**Second compilation — Shots**

6. Return to **Story → Proposal Review**. Expand **EP-001** and each Scene. Select each Shot and confirm its parent Scene, duration, subject, action, viewpoint and continuity. For this teaser, check the approach direction from Arrival through Encounter and the stable ending for the title in Containment. Verify the proposed timing against each 15-second budget. The generation count alone cannot confirm the distribution or duration.
7. Enter the reviewer name and any required notes. For each satisfactory Shot, use **Mark Selected Reviewed** and **Accept Selected**. Leave unresolved proposals for correction. Review the accepted set before choosing **Compile Accepted…** again. Confirm only the intended scope.
8. Read the created and reused counts, promotions and blockers. For this teaser the compiler reused one Episode and three Scenes, created three Shots, reused zero Shots and reported three Ready promotions. It deferred zero specialist proposals and excluded one unresolved asset. Reopen **Story → Episode Planner → Scene Planner…**, select each Scene and open **Shot Planner…**. Verify the saved Shot IDs, parent Scenes, runtimes and statuses. Investigate any missing or duplicate records before requesting more proposals.
9. To identify an exclusion, open **Story → Proposal Review → Canonical Entity & Asset Resolution**. Select the entity whose **Proposal ID** matches the compiler message (here `AUT-ASSET-2023F113C4A4`). Read the matched asset ID, canonical status and diagnostics. The proposal ID identifies a review record. Use the matched CAP ID for the asset.

10. Select the same Story and choose **Story → Canonical Library → Bind Shot Assets…**. Record the three counts in **Canonical Shot Asset Bindings**. This summary matches names and aliases in current Shot proposals and counts unique Shot/asset pairs. A match count cannot establish complete coverage or asset readiness. The action creates no governed Asset Plan.
11. Return to **Shot Planner**, select the Shot row and open **Asset Resolver…** for that Shot. Compare the required assets with the accepted action and continuity. Use the planner IDs below when recording results. The proposals use SC while these planner records use SCN.

    | Scene | Verified Shot Planner ID | Runtime | Status |
    |---|---|---|---|
    | Arrival | EP-001-SCN-001-SHT-001 | 0:15 | Ready |
    | Encounter | EP-001-SCN-002-SHT-001 | 0:15 | Ready |
    | Containment | EP-001-SCN-003-SHT-001 | 0:15 | Ready |

    All three showed **Coverage Role** as **Unspecified**.

12. In **Asset Resolver** for Arrival, compare the two summary lines. The initial view showed zero declared requirements and three automated proposals, all matched. An empty table is expected until bindings are saved. The initial proposal preview uses local evidence. **Analyze Requirements** can call the configured semantic provider before Draft confirmation. Existing Ready AI bindings can require separate freshness checks.
13. Choose **Analyze Requirements** once to open **Automated Asset Requirement Inference**. Compare each role, category, matched ID, status and suggested visibility with the Shot action. Check the proposed create, refresh and retire counts. Choose **Yes** only for a correct set. Verify saved Drafts separately before marking any requirement Ready.

<a id="system-context"></a>

##### AP3-AUTO-02 — Review a system used as travel context

1. In **Shot Planner → Asset Resolver…**, read the diagnostic above the table or hover over the Resolution cell. A Partial result describes the missing authority for a visible asset. It cannot establish whether the system is visible.
2. For Arrival select the existing **CAP-ENV-011 — Kallambar System** Draft and click **Review Visibility…**. Skip **Analyze Requirements** when these Drafts already exist. Review the governed action, planet ID and suggested classification. This inspection uses local evidence.
3. If **Offline suggestion** shows **visible_asset**, read **Current governed Shot evidence** before proceeding. For a named system, the dialog identifies the field or identity check that prevented a context suggestion. If the evidence is ambiguous, cancel and inspect the indicated field. Do not force a change or rerun the proposal workflow. A matching location in the Scene setting can corroborate a route. It cannot supply a missing Shot action or override a visible system view.

   A passage through one named system toward a uniquely identified approved planet can suggest **Setting context — no separate system image**. The planet and ship retain their visible requirements. If the system itself must be depicted, keep it visible and resolve its dependencies. Ambiguous or unsupported evidence cannot authorise an exemption.
4. Check any related orbital reference IDs. An explicit planet association and a name-only match have different evidence. These are comparison suggestions only. Decide separately whether this Shot needs an orbital environment. No automatic substitution, attachment or new image occurs.
5. If the route is contextual, review the reason, tick the Operator confirmation and **Save**. Cancel preserves the prior state. A successful review shows **Setting context (reviewed)** and **Visibility Reviewed**. The row stays Draft and counts as reviewed nonvisual. A changed Shot or lost destination evidence can invalidate the review. Reopen to verify.
6. Inspect the visible planet and ship separately. The decision applies only to this Shot. It grants no CAP approval and cannot clear the global Story exclusion. Never use the contextual classification solely to bypass a missing CAP.

**Observed Story summary, 27 December 2026** — Three Shots inspected, eight distinct Shot/asset pairs, zero unresolved global identities. The identity check does not establish CAP completeness. Keep the compilation exclusion under review until the exact proposal diagnostics are checked. Resolve the outstanding identity before any use that depends on it. Document a deferral if it has no Shot or continuity impact. Verify references and readiness in Production Preparation. Compilation grants no final Production Approval and submits no media request.

#### 4.3.2 Earlier Shot workflow qualification

**C4B.2B observed checkpoint (2026-11-18):** For Story `STORY-001`, `EP-001`, `EP-001-SC-001`, the operator accepted the 18-second AI Shot proposal `AUT-SHOT-D7FC62B73D16`, compiled it and independently observed `EP-001-SC-001-SHT-001` as **Ready, 0:18**, within a Ready 0:18 Scene and Episode. The compiler reported **Shots: 1 created**, **Ready promotions: 1**, **Blockers: 5** (the five unresolved Draft canonical assets); no final Production Approval or provider generation submission occurred.

**Governed Shot-duration rule (GitHub correction; Windows acceptance pending):** AI Scene/Shot proposals already require **15–20 seconds** per proposed Shot. The provider-neutral governed Shot Planner default now permits **up to 20 seconds**, so the legitimate 18-second Ready Shot is within policy. A Draft Shot exceeding 20 seconds cannot be promoted Ready. At the default 20-second ceiling, a cinematic replan of semantic source beats at least 15 seconds only proposes splits whose segments each fit the 15–20-second window; if that is impossible without changing approved runtime, it stops for human revision. A 35-second semantic Shot may propose 18+17 seconds. Legacy shorter governed Shots may remain in the project; actual provider direct-generation limits are separate, provider-specific and checked downstream.

**Do not click “Re-plan Scene from Story” merely to test the duration correction:** that is an acceptance-affecting operation that can archive/replace governed Shot authority. Confirm the label says **maximum governed Shot 20s** and that the existing `EP-001-SC-001-SHT-001` stays **Ready, 0:18**, then proceed to the separate five-asset CAP readiness workflow.

### AP1 disposable qualification — verified planning sequence (2026-12-07)

Project `VSCS_AP1_MASTER_QUALIFICATION`, Story `STORY-001` (Portable Diagnostic Instrument — Engineering Inspection).

1. In Story Workspace click **Approve**; the operator reported the Story changed to Approved.
2. Navigate **Story → Automation → Planning Proposals**. The observed completion reports one Episode and one Scene proposal, no governed planning authority.
3. Navigate **Story → Proposal Review**. The observed Automation Proposal Review & Acceptance window lists Story Interpretation, EP-001 and EP-001-SC-001 (Instrument Inspection). Review each item against the source, enter a named reviewer and appropriate notes. Use **Review Accept Eligible Set…** after inspecting the eligible set, then **Compile Accepted…**.
4. The observed compilation reports one Episode created, one Scene created, zero Shots, two acceptance-authorized Ready promotions, zero deferred specialist proposals and zero blockers. No final Production Approval or provider submission.
5. Close the review window and navigate **Story → Automation → Shot Proposals**. The observed completion reports one Shot proposal across one Scene proposal; no governed Shot Plan created yet.
6. Return to **Story → Proposal Review**, expand EP-001 and EP-001-SC-001, select the Shot and inspect duration, subject, viewpoint, movement and dialogue against the approved Story. Enter reviewer and notes, **Mark Selected Reviewed**, **Accept Selected**, then **Compile Accepted…**.
7. The observed second compilation reports one Episode reused, one Scene reused, one Shot created, one Ready promotion, zero deferred specialist proposals and zero blockers. This proves governed compilation, not the exact persisted Shot duration, asset binding or final production readiness. Verify the intended diagnostic instrument binding and 15-second target in the owning planner as needed.
8. Next use **Canonical Profiles → CAP Batch…**, select the Approved Story and **Discover Shot Assets**. If the instrument is absent, inspect the governed Shot asset binding; do not repeat planning or Story generation to repair missing bindings. CAP Batch discovery subsequently succeeded after creating the Draft asset binding through Asset Resolver; see section 6.0. CAP preparation and MASTER generation remain to be qualified.

### 4.4 Other Automation actions — source-confirmed scope

- **Story → Canonical Library → Resolve Story Entities** (formerly Resolve Assets): refreshes proposed canonical-entity/asset matches using the current cached Story evidence; the UI says no canonical authority was created. Inspect results through **Story → Proposal Review**.
- **Performance Proposals…**: proposed action/dialogue/performance; not an approved or Ready performance plan.

  The persisted compilation map connects automation and governed Shot identifiers. Use Create from Accepted Proposal or Compare Accepted Proposal for Camera and Lighting. Verify the transferred values before marking Ready. Continuity annotations preserve governed package identities, asset-state checks and environment authority.

  For a Shot explicitly requiring no dialogue, `spoken_content` must be empty rather than a phrase describing silence. When an existing Proposed Performance record contains a recognized silence placeholder, select it in **Story → Proposal Review**, enter the reviewer name, and click **Normalize No Speech (Offline)…**. Confirm the repair, verify the empty field and retained original in metadata, then independently mark Reviewed and Accept. This does not regenerate proposals, create governed plans, or submit any provider job.
- **Environment Proposals…**: preserves unknown physics fields as unspecified; does not create a Ready Environment Plan.
- **Camera & Lighting Proposals…**: suggested camera and lighting; not governed final plans.
- **Continuity Proposals…**: deterministic proposals and conflict flags; not a compiled/approved Continuity directive.
- **Review Gaps…**: advisory blockers, warnings and repair suggestions; does not modify proposals or governed authority.

These sections need screenshots and actual operator acceptance before being marked UI-verified.

### AP2 — Governed specialist planners and Planning Integration (Windows verified 2026-12-09)

Use the [Episode Production Runbook, section C](VSCS_Episode_Production_Runbook.md#c-camera-lighting-environment-and-planning-review) after accepted Automation proposals have been compiled into the governed structure and all visible Asset Resolver bindings are Ready/current. Proposal acceptance is not the same as governed Ready or production approval.

1. From Shot Planner open **Camera Planner…** for the intended Ready Shot. Use **Create from Accepted Proposal** or **Compare Accepted Proposal**. Review the fields and select **Mark Ready** when satisfied.
2. Open **Lighting Planner…** from Camera Planner, choose **Create from Accepted Proposal** or **Compare Accepted Proposal**, inspect the accepted lighting intent, key, colour temperature, fill, exposure, shadows and continuity, then **Mark Ready**.
3. Open **Environment Planner…** from Lighting Planner. Choose **Create from Accepted Proposal** or **Compare Accepted Proposal**. Review physical conditions, motion, hazards and continuity before **Mark Ready**. See AP3-AUTO-10 for existing Draft recovery.
4. Close the specialist dialogs, return to Shot Planner and select the same Shot. Open **Planning Review…**, click **Start Review**, inspect Shot, Assets, Camera, Lighting and Environment. All five must pass and current planning must report **READY FOR APPROVAL**. Enter human reviewer observations and click **Save Notes**. Click **Approve Planning** only once the operator is satisfied. Planning Integration was Pending before approval; confirm it becomes **CURRENT** with an integrated package ID and Review: Approved afterwards.
5. Close the review and proceed to the downstream **Production Packages / Production Planning** compiler workspace, not the Episode Planner. Select the same Shot; begin with **Action & Performance → Create from Shot**. Inspect and compile before continuing the remaining tabs per Runbook section D. No generation or final Production Approval follows from Planning Integration alone.

Verified test project: `VSCS_AP1_MASTER_QUALIFICATION`, Shot `EP-001-SCN-001-SHT-001` (Instrument Inspection, 15 seconds). The automation target uses SC while the governed Shot uses SCN; accepted proposal lookup now uses the persisted authority map. No repeat AI generation is needed.

| Gate | Windows evidence on 2026-12-09 |
|---|---|
| Camera | Close Up, High, Push In, Portrait/65 mm, 0.16 m, Neutral; complete enclosure, controlled 15-second approach, no forced connector reveal |
| Lighting | Naturalistic, Front Side/Soft, 5000 K, 40% fill, Protect Highlights; stable illumination and readable faceplate |
| Environment | Interior, Not Applicable time, unknown atmosphere/gravity/pressure/temperature/visibility, no weather, neutral grey surface, stationary instrument |
| Planning Review | Approved; all five checks PASS; reviewer notes persisted in the screen |
| Planning Integration | CURRENT — `PIP-EP-001-SCN-001-SHT-001-094DF8A61FE9` |

Exact code-head GitHub CI #1742 passed: 3,306 tests, Ruff and mypy clean (771 source files), commit `5b19a21b3e242ab71bc2033ba53b06d9710b7d18`. The above UI observations qualify the three specialist planners and integration for this Shot; Action & Performance Draft content is also verified (see below). Ready/compiled Action & Performance, Continuity, complete package compilation and live video execution remain unverified. No independent new Windows regression log was supplied for this code head.

**AP2 Action & Performance Draft — Windows UI verified (2026-12-09):** In Production Packages (workspace heading **Production Planning**), select `EP-001-SCN-001-SHT-001`, open **Action Performance**, click **Create from Shot** if absent. Current Draft was correctly seeded with a 15-second slow inspection approach, stationary instrument, no forced right-side connector reveal, empty spoken content, unhurried performance, neutral grey opening surface, stationary closing state and matching timing. Package `PP-EP-001-SCN-001-SHT-001-52E76D213F4D` is Foundation and cites the current PIP above. Do not insert a silence placeholder into the dialogue field. If the current Draft is unchanged and satisfactory, click **Mark Ready Compile** (displayed label); verify the compiled state before proceeding to Assets. **Rebase / Preserve** and **Rebuild from Current Shot** are different upstream-change actions, not necessary for the current Draft. No compilation result or final Production Approval has yet been evidenced.

**AP2 Assets and Timed Asset Presence (Windows evidence, 2026-12-09):** In **Assets**, inspect the governed binding and every compiled reference, save review notes, and use **Mark Ready Compile**. The Instrument Inspection Asset authority is Ready/compiled for CAP-PRP-001, including both the locked primary MASTER and the approved front-left production view. In **Timed Asset Presence**, the full-shot default is 24 FPS, 360 frames, 0–359 inclusive, present through the Shot, required. These values are review-only until a passing governed ReferencePlan is persisted. Click **Review Reference Suitability…**; select the intended provider and output profile, inspect each governed source and its actual dimensions and coverage, explicitly decide priority and readiness, then **Save Explicit Review** and **Approve Suitability & Persist Plan** only if the evidence supports it. Do not use a composition/helper import to replace a governed production view. The AP2 screenshot exposed a compiler-to-suitability handoff defect: the compiled `file_path` production view was omitted. The correction surfaces both sources as independent candidates; a derivative class suggestion is not provider-ready approval. The MASTER's 1024×1024 dimensions do not match the 1280×720 output aspect, but AP2-REF-02 makes this valid for explicitly reviewed supporting canonical pictures when MiniMax H3 is selected. Do not change tolerance or fabricate dimensions to bypass validation. Both rows were verified on Windows before the aspect-policy correction; the corrected approval path still requires Windows qualification. Return to Timed Asset Presence and **Save Timed Presence Authority** only after a passing plan is persisted. Saving changes governed authority; rebuild stale downstream Universal/Provider/ProductionTask authority. No provider execution is authorized by these actions.

### AP2-REF-02 — Provider-aware reference dimensions

**Preconditions:** current approved Planning Integration, compiled Asset authority, the approved locked MASTER and supplementary front-left production view for CAP-PRP-001, and a selected installed provider. Do not edit the canonical files, regenerate images, or change the Story/Shot to satisfy a dimension check.

1. In **Production Planning → Timed Asset Presence → Review Reference Suitability…**, select **MiniMax H3 — minimax-h3-ref2va**. Retain the production target **1280 × 720**, profile `production-video-16x9`, and aspect tolerance 0.030. The target describes delivery rather than a requirement to stretch every input image.
2. Inspect the MASTER and `primary_three_quarter.png` separately. Confirm both actual previews, 1024 × 1024 dimensions, matching CAP-PRP-001 identity and distinct reference IDs. Keep role `prop_reference`; use the appropriate canonical MASTER or provider-ready derivative reference class. Do not relabel a supporting picture as a shot/frame anchor.
3. Explicitly select the references to use. The instrument is required throughout this shot; choose **Required** for at least one suitable supporting picture, and **Preferred** for the supplementary view if it adds useful evidence. Inspect the actual required features, identity and full required asset coverage before checking those fields and **Explicitly approved as provider-ready**. Record the prop ID in Contains props and substantive review notes. Canonical approval alone is not provider readiness.
4. **Save Explicit Review**, then **Approve Suitability & Persist Plan**. Expected: the square supporting pictures do not produce `REFERENCE_ASPECT_MISMATCH`; the five-direct-reference capacity projection and all other suitability gates still apply. Stop if any reference or capacity is blocked. Existing H3 capacity projections created before this policy change are stale: reopen, recheck the evidence, and explicitly save and approve again. Do not edit JSON or increase tolerance.
5. Reopen the review and confirm the passing plan, actual files and approved coverage. Return to **Timed Asset Presence**, confirm 24 FPS, 360 frames, 0–359 inclusive and required throughout, then **Save Timed Presence Authority**. Rebuild downstream Universal/Provider/Production Task authority when marked stale. Downstream compilation rereads image dimensions and checks reviewed file facts for H3 independent canonical references; changes require renewed review. A passing plan is not final Production Approval or provider submission.

MiniMax H3's installed `MiniMaxH3ReferenceToVideo` node (`nodes_minimax_h3.py`, lines 284–285 and 314–329, operator evidence 2026-12-13) processes each picture independently using pixel-area scaling and canvas-grid rounding with cropping disabled. The original files are untouched. Scene composition, continuity, start-frame and end-frame anchors always require exact target dimensions. Other reference roles/classes and providers without this explicitly installed capability retain existing aspect tolerance; LTX-2.5 retains its governed keyframe workflow. Native generation resolution, final output normalization and the temporal 17k+5 frame rule are separate; AP2-RES-01 follows. No workflow settings, GPU or paid generation are authorized by this update.

### AP2-OPEN-01 — Governed Shot Opening Frame Authority (H3)

The first Shot of a series, and every explicitly governed `new_composition` (including a cut after an earlier Shot), needs its own approved opening image. A continuous Shot instead uses the published preceding-Shot boundary (or its previously established legacy continuity frame); a new-composition reference does not override that route. Do not change continuity mode merely to obtain a green preflight. The opening guide is separate from MiniMax H3's five direct supporting-reference slots and from an internal Introduction Keyframe.

**Instrument Inspection example — EP-001-SCN-001-SHT-001:**

1. Complete current Action & Performance, Assets, Camera, Lighting, Environment and Continuity authority; approve a supporting-only ReferencePlan and explicitly save Timed Asset Presence (24 FPS, 360 frames, frames 0–359 in this example). The Style/UPD/Provider Output/Production Task need not already exist for opening preparation. Do not alter the two approved square supporting references or use them as an opening composition.
2. **Production Planning → Timed Asset Presence → Review Reference Suitability…**. Keep MiniMax H3 and the exact 1280 × 720 target. Click **Verify Opening Readiness (No Generation)**: this prepares the governed frame-zero request and checks the configured local ComfyUI node/model inventory without submitting. A PASS is not proof of GPU fit or image quality. **Generate / Review Opening Candidate…** is the AP2-OPEN-02 normal route: select a seed (default 1), reuse an existing exact current candidate when offered, or explicitly authorize one new local Qwen still-image attempt. Read Show Details (prompt, reference paths/checksums, exact target and workflow/settings), then confirm and enter the named operator. The workflow uses the central ComfyUI URL, the dedicated versioned Qwen Image Edit 2511 template and up to three governed reference inputs. It does not submit video jobs or silently fall back to a different provider. Live still generation requires separate operator authorization and hardware/quality qualification. Results are isolated under Shot References/<shot>/Opening Candidates/<request-and-provider-fingerprint>/<attempt-id>/, not written into Canonical Assets. A technically valid candidate appears as an unapproved required `start_frame_reference` Shot composite. No independent automated visual evaluation has run. If blocked, correct the governed source or local configuration; no automatic retry. If a submitted job fails or times out, inspect the ComfyUI queue/history before giving fresh retry consent; a timeout does not cancel the job.

   **Opening composition review (AP2-OPEN-02 correction):** In the inventory-pass dialog, open **Show Details** before requesting a new image. Verify the governed physical opening state separately from the camera composition, the ordered MASTER and supplementary viewpoint evidence, lighting/environment, target and request fingerprint. Specific composition takes precedence over a coarse camera angle label; the subject must not be reoriented to achieve the camera view. For Instrument Inspection, confirm the governed opening state explicitly says the instrument stands upright on its base on the neutral grey surface (front face vertical), remains stationary, and the camera is slightly elevated three-quarter front-left. If ambiguous, resolve the Action & Performance opening/closing state through governed authoring and refresh affected Continuity and stale downstream authority before repeating readiness. Do not edit the provider prompt or canonical image. The first technically valid but visually incorrect flat-lying candidate must remain unapproved; the revised request policy makes old attempts ineligible for current reuse. Remove/unselect the incorrect opening row if still present in the review (preserve the attempt files). Only after inspecting the new request and receiving separate single-attempt generation authorization should you generate again. Reject a technically valid candidate if it violates governed pose, viewpoint, framing or canonical identity.

   **Reference-anchored opening (AP2-OPEN-03):** For a single required frame-zero prop with an approved full-coverage supplementary viewpoint on a compatible neutral background, use **Compose / Review Reference-Anchored Opening (CPU)…** in the same suitability window. Remove/unselect any failed opening row without deleting its attempt. Confirm the proposed source actually matches the governed viewpoint, physical state, lighting and environment; review the subject-height range and name, the orange subject-bounds overlay and the transient composition preview. Cancel if the bounding rectangle is wrong, background unsuitable or viewpoint conflicts. For Instrument Inspection, require the upright front-left view with the right connector occluded and 70–75% height (504–540 pixels at 720p). Consent to save one unapproved CPU candidate; no model/GPU or video job. Review and explicitly approve only if all visual checks pass. See [AP2-OPEN-03 qualification](../AP2_OPEN_03_Governed_Reference_Anchored_Opening_Composition.md).

   **Exception/recovery only:** **Add Opening Frame…** imports an independently reviewed project-local exact-target Shot still. Do not copy, crop, stretch or relabel the 1024 × 1024 MASTER/supplementary view to force readiness. The actual opening should show the full stationary diagnostic instrument standing upright on its base on the neutral grey surface, from a slightly elevated three-quarter front-left camera viewpoint, front face dominant with room for the slow push-in, natural soft lighting, canonical geometry/materials, three buttons/amber stripe. No unplanned screen state, extra objects, people or forced right-side connector reveal.
3. Inspect the entire opening image against the approved Shot, Camera, Lighting, Environment and timed opening state. Select the appropriate framing (e.g. Scene composition) and coverage **Start frame**. Explicitly verify required features, identity-critical detail and complete required coverage. Enter `CAP-PRP-001` in **Contains props**; record relevant subjects/environments only when they are actually governed and visible at frame zero. No future introduced asset may appear in the opening; required frame-zero assets must be represented. Retain `production-video-16x9` as the provider profile. Add human review notes and check **Explicitly approved as provider-ready** only after reviewing.
4. **Save Explicit Review → Approve Suitability & Persist Plan**. For a generated candidate, enter the named human reviewer when prompted; the review requires actual frame-zero asset IDs and notes. The exact request, candidate manifest and image bytes are revalidated at approval, UPD compilation and H3 persisted-authority readiness. Exactly one selected opening frame is permitted for this H3 review. It must be a required, eligible, project-local Shot composite with exact target dimensions, not an asset MASTER/derivative. Verify the ReferencePlan includes both direct supporting references and one separate `start_frame_reference`; the instrument case should still project 2/5 direct references. A replaced image or changed dimensions require a fresh explicit review; do not overwrite the old approved image or edit persisted JSON.
5. Return to **Timed Asset Presence** and confirm CAP-PRP-001 remains required from 0 through 359 at 24 FPS (360 frames). The opening frame is not a new asset presence or canonical reference ID on the timed row; retain both supporting IDs. Save timed authority only when necessary. The ReferencePlan change makes downstream Universal/Provider/ProductionTask authority stale; refresh/recompile the affected **Universal Description** (including current human approval provenance), **Provider Output**, and **Production Review**, and compile/refresh the current ProductionTask. Use governed supersession for obsolete tasks when needed; do not alter the accepted Shot, canonical files or specialist plans to make this work.
6. In the same PowerShell session set `VSCS_H3_COMFYUI_ENDPOINT`, `VSCS_H3_COMFYUI_INPUT_DIR`, and `VSCS_H3_COMFYUI_OUTPUT_DIR`, then launch `vscs`. Select the current Ready video task in **Production Execution → Readiness & Preview → Verify H3 Readiness (No Generation)**. The adapter checks the exact image, SHA-256, profile, reviewed coverage and frame-zero asset presence; the compiler separately refuses to refresh a stale opening-image approval. Success is a governed execution plan, not an authorization to submit a job. AP2-RES-01 and hardware/readiness qualification remain independent before explicitly authorized live generation. Central settings for these connection parameters are deferred under W8.1-H3-CONFIG.

Implementation/offline regression evidence only until Windows operator qualification. No opening image has been generated or approved for the live Instrument Inspection Shot by this software change.

**Future navigation (owner approved 2026-12-09; deferred to AP6):** W8.1-NAV in the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) will arrange the menu in numbered production-task order and make the next valid task and gate status clear. It is planned, not implemented; follow the current menu paths in this manual/runbook until released.

### 4.5 False-failure avoidance checklist

Before reporting *missing planning/asset/CAP*:
- Is the correct disposable project open?
- Is Story source and analysis current?
- Is the Story approved?
- Were proposals merely generated, or reviewed/accepted and compiled?
- Does **Production Planning** list actual Episode, Scene and Shot records?
- Are Shot asset bindings actual records and what are their Draft/Ready statuses?
- Is the asset registered, category correct, and CAP specified?
- Is a cached CAP proposal legacy/current/stale/invalid?
- Is the operation explicitly offline, paid, Draft-only, reviewed, or production-authoritative?

Do not create artificial assets or promote Draft bindings just to satisfy a green UI check.

## 5. Governed Production Planning — source-confirmed; current UI pending

Use **Production Planning** to inspect actual governed Episode, Scene and Shot records and their statuses. Production Planning is **not** equivalent to the upstream proposal list. The Story Workspace overview can show 0 containers/Scenes/Shots even when proposals were generated successfully.

For B.5.22, after reviewing and compiling the accepted Episode and Scene, validate those records before proceeding to Shot proposals and governed Shot planning. Any conversion/compilation blockers must be resolved with their operator diagnostics, not manual JSON edits.

### 5.1 Distinguish Episode Planner from Production Packages (UI naming corrected 2026-11-04)

The earlier visible navigation contained **two different entries both named Production Planning**. This caused a real operator routing error during B.5.22: the Story-level item opened the **Episode Planner — The Quiet Console** dialog, whereas the top-level item selected the downstream **production-package workspace**.

The hierarchical sidebar is now relabelled (without changing action IDs or internal page selection):
- **Story → Episode Planner** — opens the governed Episode Planner for the selected Story; click **Scene Planner…** from a selected Episode to inspect the compiled Scene. This was the correct location for the verified **EP-001 Ready, 0:35** checkpoint.
- **Production Packages** (top level) — downstream compilation/production-task workspace; do **not** use this to verify whether the Episode/Scene proposals were compiled.

**Actual B.5.22 operator screenshot:** `EP-001` was persisted in the Episode Planner at **Ready** with **0:35** runtime. Scene verification is still pending. The naming improvement is committed to GitHub but **must pass local Ruff/Mypy/full regression and restarted-app UI inspection** before being counted as accepted.

**Next operator action:** In the currently open Episode Planner, select `EP-001`, click **Scene Planner…**, and verify `EP-001-SCN-001` is present and Ready. Do not create another Episode or manually alter the 35-second accepted runtime.

### 5.2 B.5.22 governed Episode and Scene compilation — UI verified 2026-11-04

**Actual operator evidence:** `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, `STORY-001` Approved. One Episode and one Scene proposal were generated and explicitly human-reviewed/accepted. Their compilation popup reported **Episodes 1 created, Scenes 1 created, Shots 0 created, Ready promotions 2, Blockers 0**. The Episode Planner independently showed `EP-001` Ready at **0:35**. The Scene Planner independently showed `EP-001-SCN-001` Ready at **0:35**, with the entire Episode budget allocated and **0:00 remaining**.

The current direct button path into the Scene is **Story → Episode Planner → select EP-001 → Scene Planner…**. The two similarly named navigation entries were relabelled in GitHub as **Story → Episode Planner** and **Production Packages**; update local VSCS and verify before reporting the label change as accepted.

**Important 35-second Scene rule:** The Scene is 35 seconds, but target *individual generated Shots* at 15–20 seconds. VSCS must allocate the complete 35-second Scene to its proposed Shots without truncating or inventing narrative action; two shots totaling 35 seconds (e.g. 17+18 seconds) could be appropriate if approved by the Shot proposal/review path. Never change approved Episode/Scene runtime merely to force a single provider-compatible Shot.

**Next step:** create Shots by **Story → Automation → Shot Proposals** (not the manual Shot Planner). This command is provider-backed; avoid rerunning after success. Review, accept and compile accepted Shot proposals, then verify their governed identities/statuses in the actual Shot Planner.

**Accidental rejection note:** The operator accidentally rejected the Story Interpretation proposal while reviewing. `AutomationProposalService.reject` records Rejected, and the ordinary UI has no direct revert to Reviewed. This did **not** prevent the Episode+Scene compilation (0 blockers). Avoid manual editing of automation JSON; the planned UX fix should add explicit rejection confirmation and audited recovery.

### 5.2A Shot asset visibility review — Issue #56 (Windows UI accepted 2026-11-21)

For a **Ready governed Shot**, open **Story → Episode Planner → Scene Planner… → Shot Planner… → Asset Resolver…**. The existing Shot Asset Resolver now has **Review Visibility…**. First click **Analyze Requirements** to inspect the optional offline source-grounded suggestions. An inferred camera mention is **not** automatically an in-frame robot: "camera advances/holds/moves" can mean the invisible filming viewpoint. Likewise, a survey vessel enclosing an interior setting need not appear as an exterior ship silhouette in that Shot. Suggestions never approve a change.

1. Select the existing **Draft** binding for `CAP-TEC-001 — Automated inspection camera`. Do **not** delete it or alter the approved Story/Shot text. Click **Review Visibility…**.
2. Check the current governed **Shot evidence**. If the camera is described as the offscreen viewpoint, select **Offscreen camera viewpoint — Camera Planning**, enter or inspect the reason, check the explicit Operator confirmation, then **Save**. The service refuses an offscreen exemption if the current Shot evidence depicts a **visible robot, camera housing or wheels**.
3. Verify the binding stays in the resolver, remains **Draft**, and shows **Viewpoint-only (reviewed)** and **Visibility Reviewed**. It is excluded from physical CAP/MASTER/reference readiness for **this Shot only**, not approved or deleted. Its source evidence, current Shot/Scene fingerprints, reviewer, timestamp and superseding reviews persist as audit history. **Mark Ready** is unavailable for such a nonvisual binding.
4. Review `CAP-SHP-001 — Deep-space survey vessel` separately if the vessel is merely the enclosing setting. **Enclosing setting context — no exterior reference** requires its own human decision and explicit interior evidence; it does **not** excuse a genuinely exterior ship Shot.
5. Proceed with the three genuinely visible assets' CAP/visual-reference governance independently: **engineering inspection bay**, **diagnostic console** and **maintenance workstation**. All five original bindings remain traceable. The Shot and later Camera Planning remain blocked until the genuinely visible requirements are resolved. A reviewed camera viewpoint is offered as a **Draft Camera Plan movement suggestion**, which the operator must inspect before approving Camera Planning.

Changing the governed Shot invalidates the prior nonvisual exemption. The saved decision stays auditable but becomes stale; refresh/edit the Draft binding and perform a new visibility review. The action is local/offline and does **not** call AI, generate images, grant asset/CAP/MASTER approval, or start video production. A new semantic analysis, if explicitly requested elsewhere, remains a separate provider-cost action. On `C4B2B_DISPOSABLE_GPU_01`, preserve the historical Candidate 4 baseline and all unrelated references.

**Windows operator acceptance (2026-11-21):** Neill verified `CAP-TEC-001` as `Viewpoint-only (reviewed)` and `CAP-SHP-001` as `Setting context (reviewed)` in the original five-row Asset Resolver. The final counters were **5 declared, 0 production-ready, 3 unresolved, 2 reviewed nonvisual**. A new Draft Camera Plan displayed **Push In** and retained the reviewed camera-motion excerpt in movement notes. A full VSCS restart retained both reviewed classifications and their human review histories (reviewer, reason, timestamp and Shot hash). Global Ruff/format/Mypy passed on Windows; the full regression reported **2,937 passed, 2 skipped** (both skips were Windows symlink-privilege limitations). This accepts Issue #56's real-world camera/setting scope workflow, **not** CAP/reference approval or video-generation readiness.

### 5.3 Shared Automation Progress (first integration slice — code committed, local acceptance pending)

The Story Automation actions **Planning Proposals…** and **Shot Proposals…** now use `AutomationProgressRunner` in `src/vscs/presentation/widgets/automation_progress.py`. It displays an indeterminate, modal **[Action] — Running** progress window, the selected Story ID, elapsed seconds, and a truthful provider-cost caution. The worker performs the existing proposal operation off the GUI thread; the dialog cannot pretend to cancel the paid operation. A second attempt while the runner is active is rejected.

The new progress window does **not** generate planning authority, auto-accept proposals or run an extra paid call. It is a UI execution wrapper around the existing services. In particular, re-running Planning Proposals on an already accepted Story revision is **not** required to test the new progress widget.

**Historical first-slice exclusions:** Resolve Assets (now **Story → Canonical Library → Resolve Story Entities**), Performance, Environment, Camera & Lighting, Continuity and Review Gaps. They still require threading/SQLite safety checks. Full test acceptance and real Windows UI confirmation of the two migrated actions are pending; the prior baseline of **2,405 passed** predates these new changes.

## 6. Assets, CAPs and the canonical workflow — UI verified through read-only acceptance

### 6.0 Establish governed Draft Shot asset bindings before CAP discovery

After compiling the accepted Episode, Scene and Shot proposals, create the actual Shot asset requirement records before opening CAP Batch. A Ready Shot Plan alone does not establish asset resolution.

1. Navigate **Story → Episode Planner → Scene Planner… → Shot Planner…**; select the intended Episode, Scene and Shot.
2. Open **Asset Resolver…**, then click **Analyze Requirements**.
3. Inspect the **Automated Asset Requirement Inference** confirmation: asset ID, name, category, visibility suggestion, confidence and current resolution. Verify that the inferred requirements correspond to the approved Story and current Shot.
4. Click **Yes** only when the proposed Draft bindings are correct. Manual bindings are preserved. Do not mark an incomplete visible binding Ready.
5. Close the planning dialogs; navigate **Canonical Profiles → CAP Batch…**, select the Approved Story and click **Discover Shot Assets**.
6. If discovery reports `Governed planning source missing: ...\planning\asset_resolutions.json`, return to the Asset Resolver and establish the governed binding through the UI. Do not manually create the JSON file, regenerate the Story or duplicate Shot proposals.
7. Select the discovered asset and click **Prepare CAP Context (Offline)**. Verify current approved Story evidence, physical design details and provenance before any separately consented paid CAP proposal generation.

**AP1 observed evidence (2026-12-07):** In disposable project `VSCS_AP1_MASTER_QUALIFICATION`, initial CAP discovery reported the missing `planning/asset_resolutions.json` source. The inference confirmation for `EP-001-SCN-001-SHT-001` proposed exactly one visible Prop/Technology requirement mapped to `CAP-PRP-001 — Portable Diagnostic Instrument`, deterministic confidence 88%, Partial resolution, one new Draft binding and zero stale bindings. Following application of the inferred binding and return to CAP Batch, the operator supplied a screenshot showing Approved Story `STORY-001`, selected `CAP-PRP-001`, and “Missing CAP — will require explicit creation”. This confirms discovery recovery; CAP creation, review, MASTER registration and production readiness remain outstanding. No manual JSON edits or repeat planning generation were needed.

### 6.1 Asset discovery and context

**View → Canonical Profiles → Story → CAP Batch…** (available in the project's navigation):
1. Select Approved Story.
2. Click **Discover Shot Assets**. Discovery is Story-scoped to governed Shot bindings, not free-text mention of a prop.
3. Select an asset and click **Prepare CAP Context (Offline)**.
4. Check `approved_story_context` versus `unverified_shot`, source fields, fingerprints and warnings; Draft Shot bindings must remain unverified.
5. Click **Prepare Queue (Offline)** to inspect all discovered assets without provider calls, CAP writes or Canon approval.

**Resizable CAP Context inspection (UI-only):** **Prepare CAP Context (Offline)** opens a resizable 1,000 × 700 pixel inspection window (minimum 650 × 400), with a scrollable, read-only view of the same provenance, source text, fingerprint and warnings shown in the underlying summary panel. Drag its edges/corners to enlarge or shrink it, use **Copy Context** to place the complete text on the clipboard, or choose **Close**. Resizing, scrolling, copying and closing do not contact AI, write CAP records or approve canonical authority. The full Story source and unverified Shot labels remain visible exactly as assembled by the offline service.

**C4B.2B CAP provider-context correction (GitHub; Windows validation required):** For a Story with a configured text, Markdown, DOCX or FDX source, CAP context preparation reads that full source using the same reader as Story Analysis, alongside the brief Story description. The offline manifest must show `approved_story_context` for `STORY-001.source_text`; the governed Shot's `shot_constraints` are also included but stay `unverified_shot` while bindings are Draft. The paid CAP worker receives both, explicitly labelled, whereas canonical design expansion and grounding validation use the approved Story material only. The provider is instructed not to treat unverified Shot content as established canonical geometry. The source content is included in the Story/context cache fingerprints; changing the source invalidates old proposals, and an unreadable configured source blocks submission. No offline preparation contacts the provider or creates/approves a CAP.

For `Blue Signal — Diagnostic Console Inspection`, inspect `CAP-PRP-002` (Diagnostic console) before consenting to generation: the offline source must contain exactly three circular buttons, one cobalt-blue display, a rotary dial whose outermost surface stays **below** the shelf plane, a separate maintenance workstation and the no-extra-controls rule. If any detail is missing or marked only as unverified Shot intent, **STOP**; do not spend a CAP-generation call. Re-read the paid confirmation carefully because the provider may make additional corrective billable calls. Re-running Story/Planning/Shot AI is not required for this correction.

**AP1 observed CAP context and proposal checkpoint (2026-12-08):** Offline context for STORY-001 / CAP-PRP-001 showed the complete approved Story source, including dimensions, geometry, materials, screen, three buttons, amber stripe and right-side connector. The governed Shot was separately labelled unverified because its asset binding remained Draft. This warning did not prevent Story-grounded CAP preparation. After the paid CAP proposal operation, the operator supplied the Review Story CAP Draft screen: design intent included enclosure and dimensions; the canonical attributes editor had grouped materials and components under geometry, and completeness identified missing materials. For this disposable example, redistribute only the approved Story facts into one key=value line each for geometry, materials, components and scale. Retain the existing correct design intent and continuity; leave optional variants, unrelated dependencies and typed geometry empty when not needed. Do not adopt AI-invented material additions or a numerical corner radius. Use Save Review & Continue, then inspect the separate field-level review and explicitly accept/edit only supported values. This correction is operator-edited provenance, not automatic Story-source extraction, and requires no new AI request. Final field decisions, Draft persistence and MASTER eligibility remain unverified at this checkpoint.

### 6.2 Cache-first queue

- `cached_current`: context-bound cached proposal exists; **still unapproved**.
- `legacy_cached`: Story/asset/provider match, but governed Shot context was not fingerprinted at original generation; full review required.
- `missing`, `stale`, `invalid`, `context_blocked`, `already_specified`: different decisions/blockers, not synonyms for approved production readiness.

**Known operator example:** B5_19A had four missing CAPs and a legacy cached control-room proposal, but those are not B.5.22 current project assets. Never copy that status to the new project.

### 6.3 Reviewed Draft save

**Issue #54 — offline Story-grounded required-field suggestions (operator validation pending):** When a current CAP proposal already exists in the local proposal cache, **Review Cached Proposal** now extracts narrowly scoped physical claims from the *approved Story source* into missing required fields without another AI call. For the diagnostic console, the approved Story's matte graphite-coated housing belongs under **materials** and its display, exactly three buttons, recessed dial and ribbed grips under **components**. Those candidates retain the exact Story record/field, source fingerprint and excerpt. Previously generated provider design ideas stay visibly separate as **AI** alternatives; unspecified physical scale, location geometry and ship dimensions remain unresolved. The bay can obtain supported **layout** and **lighting** wording, but grey panels do not establish their underlying construction material. A nearby workstation cannot inherit the console's physical attributes, and a containing vessel cannot inherit an interior bay's dimensions. Numeric design proposals lacking this asset's exact approved Story measurement receive a warning.

The **Review Story CAP Draft** dialog displays a read-only **Field provenance / AI alternatives** panel. You can edit the working proposal and click **Save Review & Continue**; that click writes the *proposal cache*, even if you later cancel. The following **Review CAP Detail Decisions** window displays provenance beneath each field. Its **Apply Story-Source Suggestions** button merely preselects **Accept** on Story-source candidates and **Defer** on AI-only/unresolved values; it neither saves nor approves anything. Review each field, and leave unsupported attributes deferred or rejected. **Save** creates only a review package, and a second confirmation controls persistence. A zero-eligible review follows Issue #57's review-only audit path. A nonzero reviewed set can create only a Draft CAP, never Canon, MASTER or Production Approval. `verified_ready_shot` and `unverified_shot` facts are shown separately, never automatically promoted to permanent Story-backed CAP design. Locally edited values are recorded as `operator_edited` rather than mislabeled Story quotations.

**Existing Draft integration (Issue #54 extension):** An asset with an existing reviewed Draft CAP, such as `CAP-PRP-002`, **does not appear in the upper new-CAP proposal dropdown**. Select it under **Existing Draft CAPs**, then click **Edit Existing Draft CAP…**. The editor locks every previously Accepted/Edited field. Select one previously **Deferred/Rejected** field, then click **Review Approved Story Field Suggestion (Offline — No AI Charge)**. If its value is supported by the current approved Story, the proposed text and its Story ID, source field, SHA, context fingerprint and excerpt appear read-only. This step invokes **no AI**, writes **no CAP or cache**, and leaves **Save** as a separate operator-confirmed action. A field without such source evidence remains unresolved. For an intentional Draft update, the operator must enter a rationale explaining the asset/field scope and confirm the single-field save; current Story/Shot context and unchanged Draft metadata are checked again before a conditional database write. The changed field's audit records the Story provenance while all earlier accepted field decisions and unrelated metadata are preserved; only a Draft is produced. After one save the editor closes: reopen it for another deferred field. An already accepted but incorrect value cannot be overwritten through this action; use a separately governed correction, not a new duplicate CAP. To test without modifying the real project, inspect the suggestion then **Cancel** before saving.

1. **Review Cached Proposal** first; only if necessary use **Generate / Regenerate Using AI (Paid)** with explicit provider/cost confirmation (one call per confirmation).
2. Review the specification. **Save Review & Continue** writes a working cached proposal; cancelling after it is **not** a zero-write cache test.
3. Review all required and populated attributes, selecting Accept/Edit/Reject/Defer deliberately.
4. The final **Save** rechecks Story, asset, provider and governed context fingerprints inside the existing service.
5. A successful reviewed save creates or updates a **Draft CAP only**. No Canon, MASTER image, asset approval or H3 permission is granted automatically.
6. Reopen the project and verify CAP Draft status, specification metadata and review provenance before describing this as end-to-end durable persistence.

**AP1 observed reviewed Draft creation (2026-12-08):** After correcting the four canonical attributes in Review Story CAP Draft, Save Review & Continue opened Review CAP Detail Decisions. The observed rows were geometry, materials, components and scale, initially Defer with operator-edited provenance. Compare each against approved STORY-001 and choose Accept only for the displayed supported value. Replace inherited AI rationales with specific human Story evidence. Geometry: rounded rectangular handheld enclosure. Materials: matte dark-grey polymer and brushed aluminium front faceplate. Components: recessed rectangular upper display, three circular black buttons horizontally below it, one amber stripe and one recessed right-side connector. Scale: 220 mm high, 120 mm wide, 45 mm deep; do not accept the earlier proposed corner radius. The older numerical-dimension warning must be evaluated against the actual corrected value and approved source, not ignored generally. Click Save; the observed Create Reviewed Draft CAP? confirmation explicitly rechecks Story, asset and governed Shot context, creates a missing CAP in Draft status, and grants no Canon, reference, image or production approval. Confirm Yes. The subsequent CAP Batch screenshot shows CAP-PRP-001 — Portable Diagnostic Instrument (prop): Already specified, and the instrument appears under Existing Draft CAPs instead of the new proposal selector. This is successful Draft creation; independent reopening of the four saved field decisions and MASTER eligibility still remain to be verified. Next close CAP Batch, select CAP-PRP-001 in Canonical Profiles, open Prepare Visual Identity… → OpenAI MASTER Candidate Workflow…, select approved STORY-001 and inspect offline readiness before any separately consented image request. Do not grant Canon approval merely to qualify the workflow.

**AP1 observed offline MASTER readiness (2026-12-08):** The Prepare OpenAI MASTER Prompt (Offline) screenshot for the disposable Portable Diagnostic Instrument reports READY FOR REVIEW, with no listed blockers. The prompt contains reviewed components, geometry, materials and scale; the field evidence records all four Accept decisions and operator-edited provenance, with canon_approved=false and image_authorized=false. No related locked MASTER is listed or required for this standalone prop. Close the offline inspection to continue into the candidate workflow when launched via OpenAI MASTER Candidate Workflow…; if launched via the offline-only button, return to Prepare Visual Identity and use the candidate workflow button instead. Check the displayed model, quality, size and attempt limit; enter a named operator, click Generate One MASTER Candidate, and confirm only if separately consenting to the paid request. Actual candidate dialog, API compatibility, generated image, review, locking and persistence remain to be verified.

**AP1 observed Windows attempt-lock incident (2026-12-08):** The first real image generation reported WinError 5 on the temporary `.active-attempt` directory. A subsequent read-only directory listing showed this lock marked ReadOnly, and attempt `a0d186813b4e4bb5bb6b0e2cc7a6c2a5` contained reservation.json, candidate.png (1,452,365 bytes) and result.json, with reservation and result timestamps 18 seconds apart. This is evidence of a saved candidate, not yet proof of current candidate status, matching SHA-256 or human visual acceptance. Do not retry or regenerate: inspect result.json and verify image SHA-256 and byte count against the record, then reopen the existing candidate offline. Preserve all attempt files. A stale lock may be removed only after VSCS is fully closed, the attempt is reconciled, and the exact lock is confirmed to be an ordinary empty non-linked directory; clear ReadOnly on that lock alone, never on candidate images or parent directories. The shared generation/approval lock cleanup now attempts normal removal first and, on PermissionError, clears the read-only attribute on the empty lock only if the filesystem reports it; unrelated permission errors fail closed. Regression tests added; CI and Windows qualification pending. No additional paid attempt is required for recovery. Do not approve a MASTER until the lock fix is qualified and the image has been independently reviewed.

**AP1 observed Windows recovery and candidate reopening (2026-12-08):** Exact-head GitHub CI at e26de4673bfd7a9c32b3a004ba2ec61f6f0451b4 passed (3,280 tests, one warning). Operator Windows regression reported Ruff lint PASS, 1,835 files formatted, Mypy clean across 756 source files, 3,278 passed, two expected symlink skips, one existing Settings serialization warning, 48.27 s. The closed-app reconciled recovery removed only the empty temporary lock; LockRemoved=True and ImagePreserved=True, original SHA-256 f3c1dd0eaa052b740b21829bd32d86528cd835a2f5e5c55b749af7ad5d382bc3. The operator reopened the existing candidate a0d186813b4e4bb5bb6b0e2cc7a6c2a5 via OpenAI MASTER Candidate Workflow; screenshot confirms the stored image, gpt-image-2.6-sunburst, medium, 1024x1024, two-attempt limit, Candidate only — human review required, Review Selected Candidate available and Approve & Lock MASTER disabled. No repeat paid generation is needed. Enter a named reviewer, click Review Selected Candidate, assess components, geometry, materials and scale against the reviewed specification, record evidence and select Accept only where justified. Exact dimensions/material composition cannot be measured from a raster; assess visual proportional/material appearance consistency and record that limitation. Save Human Review (not MASTER approval); only then should Approve & Lock MASTER become available. In-app review persistence, approval, automatic lock cleanup on Windows and production reference integration remain pending.

**AP1 human review and MASTER lock checkpoint (2026-12-08):** The operator supplied the saved-review screen showing components, geometry, materials and scale all Accept for attempt a0d186813b4e4bb5bb6b0e2cc7a6c2a5, reviewer Neill Payne; Approve & Lock MASTER enabled, review and regeneration disabled. Select Approve & Lock MASTER and inspect the confirmation identifying CAP-PRP-001 and the separation of CAP Canon and Production approval; confirm Yes only if the exact image is accepted. The confirmation prompt was independently observed, and the operator subsequently reported receiving the MASTER Locked success message (no screenshot of success). Do not repeat approval to capture a screenshot. Save and restart VSCS, reopen the project and inspect the registered MASTER. Independently verify the original candidate and canonical MASTER copy SHA-256 against the original result, the saved human_review.json, the project-local .vscs/cap_reference_library.json entry (family/view MASTER, origin openai_api_master, lifecycle locked, source_sha256 matching the reviewed image), and absence of the temporary .active-attempt lock. These checks are read-only; no additional generation is required. Persisted authority and downstream shot-required reference coverage are still pending independent evidence. The revised review-layout implementation at 0d8c0cf5279780d897a61813af4b6eab77fe8fa7 passed GitHub CI run 48064546797; local layout verification remains pending and does not require repetition of the immutable human review.

**AP1 observed locked MASTER persistence (2026-12-08):** Operator supplied the reopened Canonical Reference Gallery showing Portable Diagnostic Instrument — OpenAI API MASTER, Primary, Approved — Locked, Governance Master — Locked, version 1.0, approver Neill Payne. Read-only PowerShell verification returned MasterExists=True, CandidatePreserved=True, MasterHashMatches=True, HumanReviewSaved=True and LockRemoved=True. The project reference-library record CAP-PRP-001-REF-0001 has family/view master, origin openai_api_master, lifecycle locked, approved_by Neill Payne and source_sha256 f3c1dd0eaa052b740b21829bd32d86528cd835a2f5e5c55b749af7ad5d382bc3. This verifies first-MASTER approval, persistence, provenance, original image preservation and automatic approval lock cleanup on Windows. Generation lock cleanup after the correction has not been repeated with a paid request. Next navigate Story → Episode Planner → Scene Planner… → Shot Planner… → Asset Resolver… → Production Preparation…, enter reviewer, Assess / Refresh and inspect actual MASTER coverage and shot-specific viewpoint requirements. The MASTER shows the right-side connector; do not assume it qualifies a front-left view. Assess actual orientation and generate only a demonstrably missing required reference after separate authorization. CAP/Asset approval, final binding readiness and downstream reference integration remain separate gates.

**AP1 candidate review readability correction (2026-12-08):** The operator observed that the review field IDs were insufficiently distinguished from their specification text and the single-line evidence editors obscured long comments. The revised dialog uses a separate titled group for each field (Components, Geometry, Materials, Scale in this example), explicitly labelled Reviewed specification, Decision and Evidence / reason, with wrapped specification text and multiline evidence entry. Field IDs, default Defer, required evidence and the existing immutable review/approval rules are unchanged. Save the current completed review before closing; do not repeat a saved review or generate a new candidate for this presentation-only change. A UI regression verifies named groups and multiline evidence persistence using a mocked provider. The revised screen is pending exact-head CI and subsequent local verification; the screenshot shows the original screen, not the revision.

**Issue #57 — review-only outcome (all Reject/Defer):** A decision on every required/populated field is still a valid human review even if **zero** attributes are accepted or edited. In the detail-decision dialog, keep the actual proposed text and evidence, select **Reject** or **Defer** for *every* field, then click **Save**. The separate confirmation says **Save Unresolved Detail Review?**, not Create Reviewed Draft CAP. Confirming saves a versioned, immutable, non-authoritative audit under `production/caps/review_decisions/`; it **does not create a CAP**, fabricate a placeholder attribute, set an asset Ready/Already Specified, approve Canon, or call the provider. Expect **CAP Detail Review Saved — No CAP Created**. The source specification snapshot, human reason/evidence per field, approved Story fingerprint, governed Shot context and source fingerprints are retained.

Use **Inspect Saved Detail Reviews (Offline)** to reopen the preserved decisions, source excerpts and context-current/stale indicator after closing/reopening VSCS. To reconsider a current proposal, use **Review Cached Proposal** again (offline); if the same proposal and Story/asset/Shot context are current, the detail dialog restores prior decisions and reasons. Deliberately reclassify fields based on evidence. A newer correction produces a separate immutable review record; a genuine Accept/Edit can follow the existing Draft creation path, with the CAP's schema still requiring at least one real canonical attribute. If the Story, asset, Shot context or proposal changed, do **not** silently reuse old decisions. Re-review current evidence. Existing Draft CAP revisions remain in their separate governed workflow.

**Historical review compatibility (Issue #57 after #54):** Old immutable review-only decisions for `CAP-TEC-001` were recorded before Story/Shot provenance keys were added to field-level reviews. The offline reader now validates each file against **the exact review payload originally stored**, as well as its original filename/record ID and non-authority constraints; it never rewrites or automatically upgrades the stored file. The pre-#54 records reopen read-only without a paid request. If **“Stored CAP decision history is invalid; do not overwrite it”** still appears, stop and keep the record intact; this means a remaining validation or data-integrity issue needs investigation, not an invitation to remove the historical record. For a no-write confirmation, hash all files under `production/caps/review_decisions/` before and after the offline inspection. This inspection is separate from Issue #58's Candidate Stage B/C1 visual review.

**Safe on-project acceptance:** In a disposable test project with an eligible current cache for `CAP-TEC-001`, choose `geometry=Defer`, `materials=Defer`, `components=Reject`, `operating_states=Reject`, and state the observation that the Shot describes an **offscreen camera viewpoint**, not a new on-screen robot. Save the unresolved review. Confirm the fifth CAP is still absent, the decision inspection works after restarting, the proposal cache remains usable without a fresh paid request, and the existing four other asset bindings and reviewed viewpoint/setting-context decisions are unchanged. Test one-attribute Accept only on a separately authorized disposable fixture with a genuinely supported value; it must create a Draft, never an approval. **Do not run paid generation, GPU image editing, reference approval or video execution as part of this regression.**

Automated disk-backed acceptance B.5.22 passed **5 targeted tests and 2,403 full regression**. Actual desktop operator save/reopen remains pending.

## 7. Reference creation, production and downstream work — documentation coverage pending

Full user-manual chapters will be completed from source and operator evidence for:
- Canonical Profiles and asset specification, reference generation, published MASTER selection and approval
- Character, Ship, Location, Environment, Prop identities and cross-asset relationships
- Behaviour Profiles, spatial/geometry acceptance and continuity
- Production Planning, production-package generation, human review and approved queues
- Provider Validation, internal ComfyUI versus hybrid/external generation routing and controlled cost
- Production Execution / H3 readiness, live-generation hold and failure recovery
- Generated Media, source references and media reuse
- Episode Assembly, Post-Production, audio and export
- Project preferences, data storage, backups and troubleshooting

**Do not infer an operator procedure from an aspirational architecture document alone.** Every final instruction requires a current UI control, its source action/authority, expected persisted output, an explicit negative case, and a known safe recovery.

## 8. Operator acceptance record template

For each test, record: project name/path; branch/commit; UI screenshot; Story ID/status/revision; expected and actual steps; whether provider paid; proposal IDs/status; governed IDs/status; CAP/asset statuses and hashes; observable output; whether rollback/cancellation was attempted; targeted/full regression counts; unresolved blockers.

**Acceptance grades:** `UI verified`, `automated test only`, `code-confirmed`, `not yet evidenced`. An artifact generated by a test fixture proves only the fixture's tested contract.

## 9. Known issues and development follow-ups

1. **Automation progress visibility**: seven proposal-generation UI actions invoke services synchronously on the Qt GUI thread; no explicit running indicator. Audit and safe solution tracked in `docs/user_manual/Automation_Progress_Audit.md`.
2. **Story source gap**: the New Story workflow permits entered description without a source file; Analyse Story later blocks. Add an opt-in, safe source-document creation action.
3. **Proposal-to-authority navigation**: ensure generated proposals lead operators to Review/Accept/Compile and then to actual governed planning, with explicit status.
4. **CAP navigation**: direct Open Canonical Profile can navigate behind an open modal, creating the impression that it does nothing.
5. **Disk-backed UI persistence**: automated real project reopen passed; live operator Draft save/reopen remains open.
6. Do not unlock H3 production generation based on CAP/Story acceptance alone.

## 10. Updating this manual

Maintain this document alongside UI code in the same GitHub development branch. After every accepted phase, update: control names/screenshots, prerequisites, evidence outcomes, known gaps and rollback procedure. Publish a complete user manual (and context-sensitive Help) only after every material section is verified. README/architecture guides are supplemental, not substitute operating instructions.

### 5.4 Progress runner expansion — code committed, operator acceptance pending

The shared `AutomationProgressRunner` also wraps **Performance Proposals**, **Environment Proposals**, **Camera & Lighting Proposals**, and **Continuity Proposals**. The existing generator services, output proposals and authority boundaries are unchanged. The indeterminate non-cancellable UI is common to these six actions. **Resolve Story Entities** (internal Resolve Assets action) was deliberately excluded pending a thread-safe SQLite service review. **Review Gaps** and other major production modules remain outside this phase. Do not claim the changes are complete until the local Qt, Ruff, Mypy and full pytest gates and representative UI screenshots pass.

## 11. Shot-duration generation policy — B.5.23 (implementation committed, not accepted)

**Observed issue (B.5.22 disposable UI):** The approved 35-second Scene `EP-001-SCN-001` generated one **35-second** Shot proposal (`AUT-SHOT-7B2D66C11E48`). This was correctly withheld from human review/acceptance/compilation. The shared Automation Progress dialog and proposal completion feedback were verified separately.

**Corrected existing Scene → Shot pipeline:** After provider generation and runtime-budget fitting, the new `SceneShotProposalAutomationService._enforce_shot_duration_policy` requires every Shot to last **15–20 seconds** and the full Scene runtime to be accounted for. One 35-second Shot becomes **18 + 17 seconds**, with sequential IDs `...SHT-001` and `...SHT-002`. One-time actions such as the indicator pulse belong to the first segment; the second holds state with an explicit no-replay instruction. Impossible durations are blocked before proposal persistence rather than producing invalid Shot authority.

**Current state:** Source/tests and engineering notes committed in GitHub; local pytest/Ruff/Mypy and operator re-generation still pending. The previous 35-second unaccepted proposal should remain in the disposable project until the new implementation passes validation.

**Operator sequence after passing tests:** (1) restart VSCS (2) open disposable `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` (3) select approved `STORY-001` (4) run **Story → Automation → Shot Proposals** **once** (5) confirm progress and **2** proposal results (6) inspect runtimes, provenance and event uniqueness in **Story → Proposal Review** **before** reviewing/accepting/compiling. Do not rerun Planning Proposals, change the governed 35-second Scene or modify project JSON.

Further technical details and test boundaries: [Phase B.5.23 engineering acceptance](../engineering/Phase_20_19_3B5_23_Shot_Duration_Governance.md).

**Regeneration safety:** The B.5.23 service rejects re-generation over any Shot that has entered Reviewed, Accepted or Rejected, without calling the provider. It permits controlled replacement of **Proposed-only** Shot data, but stops if this would leave stale extra Shot identities. The B.5.22 initial 35-second Shot is Proposed, so it remains eligible **only after all automated tests are green**.

## OpenAI model dropdown — 2026-11-04 (code committed; operator acceptance pending)

**VSCS Settings → AI Generation → OpenAI model** now uses an editable, searchable dropdown instead of a text-only field. The selected model ID persists in the **existing shared** `settings.ai.openai_model` setting; it is not yet a CAP-only model selection. The dropdown preserves previously saved values such as `gpt-6.1-terra`, allows manual entry when an API model is absent from the list, and exposes a **Refresh Models** button. Refresh calls the authenticated OpenAI **Models list** API on a worker thread and displays all model IDs returned to that key. It does not automatically run paid CAP generation or change the model selection. No API request is made merely by opening Settings.

**Caution:** The Models API returns models visible to the key, not a verified list of models compatible with VSCS structured CAP responses. A listed model must still pass **Test Connection** and a controlled structured-generation test. Selecting a new model changes the shared AI model for other VSCS operations after saving and restarting, so do not change the global setting casually. The app's current **Test Connection** checks model retrieval; it does not validate CAP-specific structured output. If refresh fails, the existing selected model and manual-entry fallback remain available.

**Operator acceptance:** Save `gpt-6.1-terra` in VSCS Settings, then restart the application before any new CAP generation. After pulling the code, open Settings, click **Refresh Models**, verify the dropdown displays API-visible model IDs and retains `gpt-6.1-terra`, then **Test Connection**. Run targeted Qt tests, Ruff lint/format, Mypy and full regression before using paid generation. The three CAP Batch assets remain **Missing CAP** and the governed Shot bindings remain **Draft** pending further review.


## B.5.24 — Paid CAP generation progress (operator acceptance pending)

**Navigation:** **Canonical Profiles → Story → CAP Batch… → Discover Shot Assets → select one eligible asset → Generate / Regenerate Using AI (Paid)**.

The explicit per-asset consent dialog must appear **before** any provider submission. Decline with **No** to make no paid request. After **Yes**, the existing shared **Automation Progress** window appears with a running-state title, indeterminate progress bar, live elapsed-time display and warning not to repeat a potentially charged operation. The progress window intentionally does **not** offer cancellation: closing a window must never falsely imply that an in-flight API request was cancelled. Do not invoke the operation a second time.

The CAP pipeline may make **multiple provider requests**, including fact extraction, Canon analysis, structured draft generation, and optional design expansion. The shared progress display covers the entire provider-facing operation without presenting made-up percentages or simulated stages. The UI remains responsive; actual API latency determines the duration. The CAP Batch generator reuses the original `AutomationProgressRunner` rather than building a separate indicator.

**Governance and safety:** All project-scoped Story/Shot/asset discovery and revision fingerprinting occurs before and after the worker, on the UI thread. Only an immutable asset snapshot, approved Story description and configured CAP provider enter the background operation. No CAP record, accepted Canon, approved reference or Ready binding is created by the background worker. Upon success, recheck Story revision, governed Shot context, asset fingerprint, provider configuration and CAP eligibility before updating the proposal cache and opening the existing human review dialogs. On a provider failure or a stale fingerprint, display an error and do not cache that failed/stale result or enter Draft CAP persistence. The preceding cached proposal must remain unaffected. Reviewed Draft CAP saving is still an explicit separate operator decision.

**Controlled desktop acceptance:** With `gpt-6.1-terra` saved and VSCS restarted, open `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, discover the three assets, and select `STORY-LOC-A9ED8B387E` (Engineering control room). Choose paid generation, inspect the one-asset/provider confirmation, then approve. Verify that the running dialog is visible, the elapsed time advances, and the UI is responsive. After the provider completes, review the generated CAP proposal **without granting Canon or Ready approvals**. Governed Shot bindings remain Draft and their spatial evidence remains unverified. Use this test only after full automated regression and Ruff/Mypy checks pass.

**Important distinction:** API model availability alone does not guarantee structured-output compatibility; the CAP generation trial tests actual integration. The shared OpenAI model setting currently applies to several tasks; CAP-specific model selection and detailed token/cost metering remain separate proposed enhancements.


## CAP Generation: persistent asset identity vs Shot events — development update (operator acceptance pending)

**Principle:** AI output is a reviewable proposal, not approved Canon. A high-quality provider should normally produce a usable Draft that requires operator verification, **not repeated manual rewriting**. Stable CAP fields must describe physical identity and repeatable across-Shot constraints. Temporal changes such as `the indicator pulses once and returns to steady` belong to the Shot narrative/Shot plan, not the permanent room's `architecture`, visual identity, Master Reference prompt or CAP continuity rules. An indicator's presence and fixed relation to the console may be described as a stable attribute if supported by approved Story evidence.

The OpenAI CAP pipeline now explicitly differentiates stable asset identity from Shot-specific events in fact extraction, Canon analysis and structured Draft generation. It instructs the model to preserve unambiguous ownership (e.g., a diagnostic console's blue display). This improves guidance but **cannot guarantee** that every model output is correct.

A conservative automated CAP identity-quality gate inspects the generated identity and continuity rules for obvious one-off indicator sequence wording. If detected, the pipeline automatically requests **at most one additional Draft generation** using the same source facts and corrective guidance; a second failure raises an error and never treats the faulty result as an approved specification. The optional extra request is potentially billable, and the existing paid-consent dialog discloses it. The worker remains under the shared Automation Progress window. No silent editing of evidence, CAP acceptance, reference generation or production approval is performed.

**Acceptance:** Pull the updated branch, run targeted tests in `tests/test_phase_20_19_3b5_1_openai_cap_schema.py`, full regression, Ruff check/format and Mypy; review the updated paid-consent wording. Test one disposable Engineering Control Room regeneration using Terra only after quality gates pass. Evaluate the produced architecture, continuity rules and master-reference prompt for stable asset identity and correct console/display ownership. Compare with the previous cached proposal, and retain manual review and Draft approval gates. Previously generated cached proposals are **not retroactively rewritten**.


## CAP source-grounding and relationship preservation — follow-up acceptance

**Purpose:** CAP generation must retain relationships explicitly supported by the approved Story, rather than inventing uncertainty or requiring repeated manual edits. In the disposable `The Quiet Console` project, the source says a diagnostic console stands beside a workstation, *its blue display glowing steadily*. The pronoun can grammatically refer to either object. The generator must not invent certainty about ownership; for explicitly possessive wording (e.g., *the diagnostic console's blue display*), it must also avoid inventing uncertainty. The later Terra Draft exposed this need for stronger source-grounding. This is a **source-grounding defect**, separate from the already-fixed one-time indicator pulse leaking into permanent identity.

**Pipeline correction:** The final structured CAP Draft stage now also receives the approved Story text as a **source-grounding cross-check**, while still using the earlier extracted and analysed facts as authority. The generation instructions forbid adding physical details merely because they appear plausible. A conservative source-relationship check flags the loss of an explicitly stated console/blue-display relationship when the Story uses unambiguous possession and the draft incorrectly declares ownership unspecified. Ambiguous pronouns do not trigger a forced ownership correction. It requests **at most one** corrective Draft pass using the same existing paid consent and Automation Progress infrastructure. If a flagged defect remains, generation fails closed, without caching the unusable new result or creating an approved CAP. Ambiguous text does not justify fabricating an attachment or location for the small indicator.

**Scope:** This is not a universal semantic entailment engine. The deterministic quality gate covers a demonstrated source-pattern failure; future generalisation should use evidence-linked relationship extraction and validation across asset categories. Human review remains required. Previously generated caches are not retroactively changed.

**Acceptance:** Run CAP schema targeted tests, Ruff lint/format, Mypy and complete regression. After all gates pass, discard the old preview (do not save it), restart VSCS, deliberately regenerate the Engineering Control Room with Terra (paid), then verify the output preserves the console's blue display, does not assert the indicator's unspecified mounting as an established fact, and keeps the one-off pulse out of permanent room identity and continuity. Do not mark a CAP Approved or asset Ready based only on model output.


## Canonical Reference Gallery scrolling — UI acceptance pending

**Location:** Canonical Profiles → select an existing CAP → Edit Selected → Canonical Reference Gallery. The gallery is split into a thumbnail list on the left and reference metadata, preview, lifecycle controls on the right.

The thumbnail list now explicitly permits its own horizontal and vertical scrollbars as needed. The right-hand reference-detail pane is independently scrollable, including long metadata and lifecycle controls. The resizable splitter keeps both panes available and prevents either from collapsing completely. Scrollbar changes do not modify CAP or reference records and do not grant approval or change workflow authority.

**Test:** Open an existing CAP and inspect the gallery. For an empty gallery, the scrollbars may be hidden because there is no content to scroll; populate enough **non-approved test references** in a disposable project to exercise both vertical and horizontal scrolling, then confirm that scrolling one pane does not scroll the other and the existing metadata, selection, double-click and lifecycle controls remain accessible. No reference approval should be performed merely for this UI test. Run `tests/test_canonical_reference_gallery_scrolling.py`, Ruff lint/format, Mypy and regression before desktop acceptance. 


## Integrated CAP review inspection — B.5.22 operator acceptance

**Navigation:** Canonical Profiles → select the Draft CAP → **Edit Selected** → scroll to **Reviewed CAP Specification & Decisions**. This read-only section loads the persisted structured specification and design-review audit for the selected project asset. It does not call a provider, regenerate the CAP, modify a review or grant any approval.

The panel displays the reviewer, Story and governed-context fingerprints; each reviewed field's **Accept / Edit / Reject / Defer** decision; the saved final value; the original proposed value; origin, rationale and evidence; and the stored design intent, reviewed master reference prompt, continuity rules and asset dependencies. A deferred or rejected field must not have a persisted final canonical attribute. All displayed master-reference material is **unapproved** until the separate governance process completes.

If the specification or review audit is absent, incomplete or invalid, the panel displays a clear diagnostic instead of implying that a review succeeded. The legacy CAP description and the separate Structured Production Knowledge tabs do **not** replace the governed reviewed-design specification. Changes to ordinary CAP fields in the surrounding editor must never silently rewrite the stored review record.

**Acceptance:** Pull the development branch and run `tests/test_cap_review_inspection.py`, Ruff lint/format, Mypy and full regression. Reopen `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, select `STORY-LOC-A9ED8B387E`, open **Edit Selected**, and locate the review panel. Confirm that accepted **layout, scale and materials** show saved final values, while deferred **spatial_anchors, lighting and architecture** show their explicit decisions and no persisted canonical value. Confirm reviewer/provenance and that CAP remains **Draft**, reference count 0 and production blocked. Close with **Cancel** without editing anything. B.5.22 full disk-backed review persistence should only be marked accepted after this observed result.

**Metadata preservation guard:** The general-purpose CAP editor now preserves the reserved `vscs.structured_cap_specification.v1` and `vscs.cap_design_review.v1` metadata fields when unrelated CAP fields are saved. It also prevents these reserved keys from being injected through the general-purpose metadata table into a CAP that did not already have them. Only the governed CAP review/persistence workflow may write these records. This must be covered by regression tests and checked in desktop acceptance.


## Production Contract two-column workspace and compact CAP decision review

**Navigation:** Canonical Profiles → select a CAP → **Edit Selected**. The editor now has a resizable horizontal workspace. **Left:** registered asset, CAP identity and status, description, Structured Production Knowledge, and read-only Reviewed CAP Specification & Decisions. **Right:** Canonical Reference Gallery, image thumbnails, reference preview, reference metadata and existing governed reference-lifecycle controls. The bottom Save/Cancel actions remain in the dialog; their persistence and approval semantics are unchanged. Each pane retains independent scrolling.

The reviewed decision area uses a compact non-editable table with **Field / Decision / Saved?** columns and fixed-height rows. Select a row to inspect its **persisted final value, original AI proposal, and origin/evidence/rationale** in adjacent read-only text panes. This prevents long proposed descriptions from expanding table rows or forcing wide horizontal scrolling. Deferred/rejected fields show **Saved? No** and **(not persisted)**; this is intentionally distinct from a missing or failed review. Story/context fingerprints and the stored Master Reference prompt remain visible below. The review panel itself must not create approvals, alter CAP status, or submit any provider requests.

**Acceptance:** Run targeted tests `tests/test_cap_review_inspection.py`, `tests/test_cap_production_contract_layout.py`, and `tests/test_canonical_reference_gallery_scrolling.py`, followed by Ruff, Mypy and the full regression suite. Reopen the disposable Engineering Control Room Draft. Verify that the asset panel is on the left, the gallery on the right, and dragging the splitter resizes each while keeping controls accessible. Select the accepted layout, scale and materials to inspect full final values, then select the deferred spatial anchors, lighting and architecture to verify they were *not persisted* as canonical attributes. Verify that CAP status remains Draft and production remains blocked; close with Cancel. No re-generation or paid call is required.

**UI initialization-order correction (2026-11-04):** In the first desktop test after the two-column change, the Production Contract still appeared as a full-width vertical form above a full-width Gallery. Automated layout tests passed because they preconstructed the scroll area, but the real editor initializes the Production Contract wrapper before its Structured Knowledge extension creates `capEditorScrollArea`. The column rearrangement is therefore also invoked immediately after that scroll area is constructed. Regression test `test_editor_wrapper_order_creates_columns_after_scroll_area` reproduces this initialization sequence. Operators should verify the actual left/right arrangement in the desktop application rather than relying only on isolated widget tests.


## Phase B.5.25 — Automated CAP Design-Expansion Quality & Grounding (operator acceptance pending)

**Goal:** The CAP *design-expansion* stage (the later proposed layout, scale, materials, spatial anchors and lighting) must not reintroduce narrative Shot events or unsupported placement of named Story assets after the earlier CAP identity/source-grounding safeguards. This applies to the disposable `The Quiet Console` acceptance Story and to future provider choices.

**Automated design protection:**
- The existing `design_quality` checker now exposes a conservative Story-grounding assessment, separate from advisory visual-quality checks. In particular it flags an indicator pulse/flash/blink that occurs **once** (temporal Shot event) when copied into persistent design attributes. It flags an indicator placed beside a doorway when that named spatial relationship is not expressly supported in the supplied approved Story. The checker is deliberately narrow: it is not a general semantic entailment system.
- The OpenAI CAP design-expansion prompt explicitly differentiates *stable asset design*, *one-time Shot events*, *creative physical proposals* and *approved Story relationships*. Unspecified room dimensions, doors, finishes and lighting may remain legitimate **proposed design choices**, not established Story Canon.
- If the design-expansion response violates these safeguards, the provider requests **at most one** corrective design-expansion call, using the same approved Story context. If the correction still violates the safeguards, the operation fails closed and will **not** deliver that unsafe proposal for review or persistence. A clean proposal does not trigger a paid retry.
- The generic Story-to-CAP assembly performs the same checks on suggestions from **all** CAP design-expansion providers, including future non-OpenAI providers. It refuses ungrounded proposals before returning reviewable/cachable proposals.
- The explicit paid-generation consent message discloses one optional corrective **identity Draft** call plus one optional corrective **design-expansion** call. Existing Automation Progress, project-scoped source checks, human Accept/Edit/Reject/Defer and Draft-only persistence remain unchanged. No design suggestion is self-approving Canon or permission to create images.

**Automated tests:** `tests/test_phase_20_19_3b5_6_design_quality.py`, `tests/test_phase_20_19_3b5_5_provider_design.py`, and `tests/test_phase_20_19_3b4_story_cap_specification.py`. Then run Ruff lint/format, Mypy and the full test suite. No additional CAP production UI or live provider call is required to prove the deterministic offline rules.

**Desktop acceptance:** After all quality gates pass, use the disposable project, select one of the *remaining* eligible assets in **Canonical Profiles → Story → CAP Batch…**, and confirm the updated cost-consent wording before authorizing a new paid proposal. Verify that permanent lighting and spatial details do not prescribe the single indicator pulse or invent attachment to a doorway. Confirm design choices remain labeled proposals pending human review. Do not alter the already accepted Engineering Control Room Draft or generate an extra paid request simply to re-test an existing review. The test project remains Draft-only unless separately reviewed; no Canon, image or provider-submission authority is granted.


## Phase B.5.25 extension — Category-Specific CAP Identity & Relationship Gate

**Motivation:** During the disposable Unmanned Exploration Vessel CAP test, the generated Ship `silhouette` field contained a diagnostic-console blue display, a small indicator and a generic note that exterior appearance was unspecified. These are related *interior asset* facts, **not the ship's silhouette**. They must not contaminate the vessel's canonical physical identity or Master Reference prompt.

**Implementation:** `category_identity_issues(category, asset_name, identity)` now detects clear category substitution in Ship/Vehicle silhouette, Location architecture and Prop/Technology geometry. For a ship, the identity must focus on the vessel's own hull/silhouette/exterior **or explicitly leave the ship's exterior unresolved** when the Story does not establish an appearance. Interior room, console and indicator relationships belong in the CAP's descriptive context or continuity, not in its silhouette. A location describes the room/space rather than only a prop; a prop describes its own physical structure rather than only the containing room. This is a conservative automated safeguard, not a full semantic proof of Story entailment.

**Generation boundaries:** The OpenAI CAP Draft instruction enforces category ownership. The same existing **at-most-one corrective Draft pass** now handles category substitutions alongside temporal-event and explicit relationship checks. A recurring category failure **fails closed** before a proposal is returned or cached. No new paid-request category or extra correction pass is added; the existing explicit CAP-generation consent continues to govern the bounded pipeline. Independently, the generic Story-to-CAP assembler rejects a mismatched identity from *any provider* before design expansion or Master Reference prompt construction. Previously cached review proposals are rechecked before review: bad cached material is refused with a regenerate-with-explicit-consent message, not silently corrected or approved.

**Tests:** `tests/test_cap_category_identity.py` covers Ship/Vehicle, Location, Prop and Technology category boundaries, legitimate separate-asset relationships and deliberately unresolved physical identity. `tests/test_phase_20_19_3b5_1_openai_cap_schema.py` covers a single category correction and a repeated failure. `tests/test_phase_20_19_3b4_story_cap_specification.py` covers cross-provider rejection and an explicit unresolved-vessel Draft that retains interior relationships as continuity. These tests must pass together with Ruff, Mypy and the full regression suite.

**Desktop acceptance:** Keep the two existing disposable Engineering Room and Diagnostic Console CAPs intact. The previously generated *unreviewed* vessel proposal must be **cancelled**; no Draft CAP should be saved from its contaminated silhouette. After local validation, reopen the CAP Batch for `STORY-SHI-B6DF03DB7B` and explicitly authorise a **new paid Terra generation**, not cached review. Verify the Ship's physical identity/silhouette describes only the vessel or explicitly states its exterior is unresolved, that interior relationships appear only as relationships, and that no unsupported hull shape has been presented as established Story Canon. Continue to design-detail review only after inspecting the actual new Draft. No automatic Canon, image or production approval is granted.


## B.5.26A — Offline Visual Identity & MASTER Candidate Preparation

**Objective:** Prepare a repeatable, reviewable canonical MASTER image-generation brief from the accepted fields of an existing governed Draft CAP, without equating the CAP's reviewed design with approved Canon or generating any image automatically. This is the **first implementation increment of B.5.26**, not completion of image generation, MASTER approval, or production reference readiness.

**Navigation:** Open a VSCS project → **Canonical Profiles** → select a CAP → **Prepare Visual Identity…**. The new window reads the saved structured CAP specification, persisted per-field design audit and category reference template; it does not generate or register reference images. It shows the spec/audit fingerprints, accepted physical-design fields, deferred/rejected fields, continuity relationships (kept separate from physical identity), related asset IDs, missing reference views, and a copyable provider-neutral proposed MASTER prompt and negative prompt. The reference plan is derived automatically from the existing category template (e.g. Ship MASTER plus exterior turnaround views). The default execution preference is **local/ComfyUI**, but **no provider is called** in this phase.

**Blockers and authority:** The operator cannot copy the prompt when preparation is blocked. The system fails closed if the persisted specification or decision audit is missing, malformed, contradictory, contains unintended approval flags or does not match the Draft's accepted field values. A deferred, rejected, or literally unresolved core visual identity blocks MASTER-candidate preparation. In particular, the disposable Unmanned Exploration Vessel is expected to show **BLOCKED** because its silhouette remains deferred despite accepted dimensions, hull construction and markings. The Engineering Control Room and Diagnostic Console may have sufficient accepted visual design for a candidate brief, but neither is automatically approved or suitable for production without further reference review.

**Reference-governance boundary:** No CAP status change, approved reference, locked MASTER, published view, image-generation submission or production approval occurs here. Existing **Generate Production References** continues to require a separately approved and locked MASTER, and generated derived views enter the existing Candidate/review lifecycle. This new preparation window does not bypass that gate.

**Acceptance tests:** Run `tests/test_cap_visual_identity_preparation.py`, `tests/test_cap_review_inspection.py`, and `tests/test_cap_production_contract_layout.py`, then the repo's Ruff lint, Ruff format check, Mypy and full regression. With the disposable three-CAP acceptance project, open **Prepare Visual Identity…** for the ship and verify a visible blocked status, deferred silhouette and required MASTER/turnaround coverage. Open it for the room and console and verify the reviewed accepted details and non-authoritative prompts, with all output still labelled candidate. Close each dialog; there is no Save, Generate or API payment action.

**Remaining B.5.26 work after B.5.26B:** Real hardware acceptance of the local XCIC text-to-image candidate path, visually reviewing multiple candidates for identity drift, deliberate governance of promotion to a ChatGPT-originated MASTER (which local candidate generation cannot perform), human MASTER approval/locking, and automated execution of existing MASTER-conditioned derived views. These later steps must not be assumed complete.

**MASTER authority note:** The existing `ReferenceLibraryEntry` domain contract currently requires `CanonicalReferenceOrigin.CHATGPT_MASTER` for the MASTER family. Therefore B.5.26A intentionally **does not** register a locally generated ComfyUI image as MASTER, whether Candidate, Approved or Locked. The existing XCIC text-to-image provider can create image candidates elsewhere in the application, but those cannot be silently promoted through `register_master` without a separately reviewed provenance and lifecycle design. This restriction protects existing reference governance and is explicitly deferred to a later B.5.26 implementation increment. **No ComfyUI generation was invoked** as part of this code change.


### B.5.26B — Explicit local visual image candidates (XCIC/ComfyUI)

The **Prepare Visual Identity…** dialog now also offers **Generate One Local Image Candidate (ComfyUI)**, enabled only when the reviewed CAP passes the offline preparation blockers. The button requires a separate Yes/No operator confirmation before contacting the locally configured VSCS XCIC Qwen text-to-image workflow; it does not call the OpenAI API, bypass acceptance, or run automatically. During rendering VSCS reuses the shared **Automation Progress** UI. Only immutable request and provider execution run on the worker thread; project CAP/reference writes happen on the UI thread *after* the source and review fingerprints, active project and reference state have been checked again.

The generated PNG is stored under `Canonical Assets/<ASSET-ID>/Images/Visual Candidates/` with a SHA256/provenance manifest under `Canonical Assets/<ASSET-ID>/.metadata/visual/`. The result is registered through the existing `CanonicalReferenceService` as a **SUPPLEMENTARY CANDIDATE**, **not** as a reference-library MASTER. There is no implicit approval, lock, publish, derivative generation or Production Approval. Candidate identity, model, seed, prompt and source fingerprints are recorded. Invalid output type, stale source authority, changed project or failed provider calls prevent new reference publication. The local render depends on an installed and configured XCIC API workflow and reachable ComfyUI; automated unit tests use a fake provider, not the live GPU.

**Additional tests:** `tests/test_cap_visual_candidate_generation.py` tests blocked operation, local candidate-only persistence, invalid PNG rejection, stale authority, UI disabled state and explicit operator action. Existing Automation Progress tests protect thread behavior. Real GPU/ComfyUI acceptance remains necessary before claiming the local integration operational.

**Workflow for disposable project:** Engineering Control Room or Diagnostic Console may use this action after confirming their candidate brief. The Unmanned Exploration Vessel remains blocked until an exterior silhouette has been proposed and accepted in the governed CAP Draft review. Generating one candidate will **not** resolve that blocker, and a local candidate cannot silently become a ChatGPT-origin MASTER. The existing MASTER/derived-reference governance contract is unchanged. Operators should inspect and evaluate new images as candidates, then explicitly follow reference review and MASTER lifecycle procedures before generating any governed derived production views.


## B.5.26C — Automated Visual Candidate Quality Review (advisory only)

**Scope:** Select a *locally generated* B.5.26 visual candidate in the **Canonical Profiles → Edit Selected → Canonical Reference Gallery** and click **Review Visual Candidate…**. This integrated review reuses the existing Canonical Image Evaluation Engine (CIEE) and Semantic Image Evaluation Engine (SIEE). Previous **Evaluate Selected Image…** and **Semantic Evaluate Selected…** actions remain available and unchanged. No new provider model or duplicate image-scoring engine is introduced.

**Operator choices:** The review requires explicit operator choice: **No** runs free offline technical checks only; **Yes** additionally runs **one** potentially billable configured OpenAI semantic vision request; **Cancel** makes no request and produces no report. The common Automation Progress indicator reflects whether a provider charge is possible. Offline CIEE alone CANNOT establish that visible objects, doors, displays and materials match the CAP; its report states semantic review has not run. A semantic report assesses visible details against the *accepted, human-reviewed Draft* attributes and clearly distinguishes deferred physical design and related-asset relationships, but remains fallible/advisory.

**Evidence and authority:** Before evaluation and before writing the report, the service independently checks that the selected image is an unlocked **Supplementary Candidate** belonging to the current CAP; that its project-local image file matches the SHA256 in the B.5.26 generation manifest; and that its recorded specification, design-decision review, asset ID and original generation prompt agree with the current governed CAP and selected gallery reference. Any mismatch fails closed. No candidate reference, canonical CAP, approval flag, image file, or lifecycle status is mutated. The report is written to `Canonical Assets/<Asset ID>/.metadata/evaluation/<Candidate Stem>.<Run ID>.candidate_quality.json`, with source fingerprints, scores, visible findings, recommendations and advisory status. A provider-reported PASS is **never** interpreted as approval. After review, an operator may keep/inspect the Candidate, archive an unsuitable Candidate using the existing Gallery control, or explicitly generate a new local Candidate via **Prepare Visual Identity…**. Neither remediation nor approval is automatic.

**Acceptance:** Run `tests/test_cap_visual_candidate_quality.py` plus the existing CIEE, SIEE and progress tests; run Ruff lint/format, Mypy and full pytest. In the B5_22 disposable project, select the Engineering Control Room's supplementary local image Candidate and run the free technical option first. Confirm the report says `SEMANTIC_REVIEW_NOT_RUN` (unless technical checks independently demand regeneration), includes no fictitious visible feature analysis, displays its fingerprints, and does not mark the Candidate approved. With explicit cost consent only, run one OpenAI semantic evaluation and review visible layout/materials/extra doors/console separation against accepted design; check that outcomes remain advisory. Do **not** click Approve, Set as Primary or promote the image to a MASTER based on the numeric score alone.

Each Candidate quality run creates a separate uniquely identified report rather than overwriting previous offline or paid reviews. This preserves comparison history and review provenance.

When a separately governed **Approved Primary** image exists for the selected CAP, the integrated semantic evaluation supplies that reference as a separate comparison image. It never substitutes the primary reference for the reviewed Draft design or treats the new candidate as approved. Without an Approved Primary, the evaluator explicitly reports the absence of a comparison reference.


## B.5.26D — Evidence-grounded Candidate correction & controlled local regeneration

**Entry point:** Select an unlocked B.5.26 local *Supplementary Candidate* in **Canonical Profiles → Edit Selected → Canonical Reference Gallery → Review Visual Candidate…**. Explicitly authorise one Terra/SIEE semantic evaluation. If the saved report includes both `REGENERATE_RECOMMENDED` and a `regenerate` semantic decision, its result dialog offers **Prepare Corrected Local Candidate…**. This action does **not** run generation until the operator reviews and confirms the plan.

**Evidence contract:** The correction service reopens the immutable Candidate quality-report JSON and verifies its CAP/asset ID, source reference ID, original image SHA256, current reviewed CAP specification/review fingerprints, accepted Draft attributes, and advisory governance. Technical-only reports, positive reviews, forged paths and changed/stale source evidence cannot trigger correction. Semantic violations are displayed for operator context **but NEVER inserted verbatim into image-generation prompts as canonical authority**. The corrected provider-neutral prompt is deterministically rebuilt from the original accepted CAP fields, with explicit reminders against invented doors, equipment, extra lighting and deferred design details.

**Generation and limits:** Only one local XCIC/ComfyUI Candidate is generated for each explicit operator confirmation. The default hard limit is **two corrective attempts per original local Candidate**, across branches; attempts are counted from retained provenance manifests, not an in-memory counter, and cannot be reset by restarting the application. The corrected request uses a changed seed, retaining the reviewed CAP, original candidate and all prior images. Before rendering and again before Candidate persistence, VSCS rechecks source review evidence and the attempt budget. In-flight operations use the existing noncancellable **Automation Progress** UI, accurately labelled as local/free. No OpenAI request is made for corrective rendering.

**Persistence and lineage:** Regenerated images enter the same Supplementary Candidate lifecycle as any B.5.26 local image (never MASTER, PRIMARY, Canon or Approved). Their existing SHA256/provenance manifest additionally records original reference ID, immediate parent ID, correction number, source quality-report path/hash, original image hash, and previous technical/semantic scores. No previous source Candidate is overwritten, archived, or altered automatically.

**Re-evaluation:** After a new candidate is created, VSCS automatically performs a **free technical CIEE** check and stores a separate immutable evaluation report. The confirmation compares new and previous *technical* scores, but does not claim semantic design consistency has improved. For true design-quality comparison, select the **new** Candidate and rerun **Review Visual Candidate…** with a separate explicit Terra/SIEE cost approval. The subsequent review includes previous and current semantic and design-consistency scores, with deltas in the stored JSON report when the required source evidence is present. A better score is still not an approval.

**Acceptance sequence for B5_22 disposable project:**
1. Run `tests/test_cap_visual_candidate_regeneration.py` and existing visual quality/generation/progress tests; then Ruff lint/format, Mypy and full regression.
2. Select the existing Engineering Control Room Candidate and run a separately authorised semantic review yielding `REGENERATE_RECOMMENDED`.
3. Click **Prepare Corrected Local Candidate…**. Verify the prompt includes one centred short-wall door, workstation/console layout and reviewed floor markings, while displaying Terra's findings separately.
4. Confirm **one** free local ComfyUI generation and inspect the new supplementary Candidate and its provenance. Confirm original Candidate is unchanged, no approval is granted, and the source report remains in the evaluation history.
5. Confirm the new offline CIEE report is stored and its technical score compared with the previous 82/100 baseline.
6. Separately authorise one SIEE review if desired, compare visual design consistency against the previous score (45/100) and decide whether to retain, archive or request another correction. No automatic regeneration or approval follows from evaluation.
7. Verify the retry cap prevents a third regeneration from the same original Candidate. No operators need to manually rewrite the CAP or paste Terra recommendations into a prompt.

**Remaining boundaries:** This increment uses an intentionally deterministic, accepted-field-grounded correction prompt. It does not redesign a deferred CAP visual identity, automatically edit the Story or CAP, automatically regenerate multiple times, or promote locally generated images into the ChatGPT MASTER reference lifecycle.

**No-repeat semantic review:** You can also close the Candidate Quality Report and later select the same Candidate in the gallery and click **Correct From Saved Review…**. This loads the most recently saved **semantic** (not merely technical) review for that Candidate without contacting Terra or paying again. A latest semantic PASS/REVIEW cannot be bypassed by selecting an older failure. The same strict source fingerprints, failed-decision gate and per-original retry budget apply. The corrected result compares its offline technical score immediately and displays previous versus current semantic and design-consistency scores only after a separately consented new semantic evaluation.


**B.5.26D corrective-generation visibility safeguard (2026-11-07):** On the disposable acceptance project, the first Yes confirmation was followed by no visible progress and no second reference. The control now compares the Qt confirmation value by equality (not Python object identity), blocks duplicate submissions, and reports *all* unexpected Python exceptions at the exact preflight, render, post-render, or reference-persistence stage. It also logs exception traces to the application's configured Python logging service. A preflight failure guarantees no GPU render was initiated; a later failure may already have rendered an image, so inspect the Gallery and ComfyUI history before retrying. The original Candidate and approved-cap authority must be unchanged, and any new Candidate remains non-authoritative. Verify this with `test_clicked_generate_button_reports_unexpected_preflight_failure` and `test_unexpected_qt_slot_exception_is_visible_and_retry_safe`. Do not assume that a silent click constitutes a successful operation.


## B.5.26F — Qwen Image Editing, F5 Hardware Tests and GPU Memory Release (operator procedure)

**Documentation status (2026-11-10):** F5.1 and F5.2 have passed local Ruff, Mypy and automated tests (**2,681 passed, 1 Windows directory-symlink skip**). The operator has verified that the new cache-release button submits an accepted `/free` request and a subsequent read-only F5 preflight reports approximately **14,174 MiB available of 16,311 MiB** on the RTX 5060 Ti. **Actual Qwen-Image-Edit-2511 inference and Candidate registration on this hardware have NOT been accepted.** A successful cache release is not an image-generation test.

### F5.0 Mandatory procedure for every testing recommendation or new VSCS function

All future development recommendations, not just formal test plans, **must include concrete step-by-step instructions for the operator** when they imply creating, choosing, configuring, editing, evaluating, testing or accepting anything. An instruction like *"use a fresh disposable Candidate lineage"* is **incomplete** without the exact project creation, CAP prerequisites, Candidate generation, review, authority and checkpoint actions documented below.

For every feature acceptance update, document and supply:

1. **Purpose and test classification:** read-only, mocked/unit, disposable local hardware, paid-provider or production; never equate one with another.
2. **Actual entry point:** VSCS menu/navigation, exact button label and project/asset/reference identifiers; distinguish code-confirmed screens from operator-verified screens.
3. **Starting state:** GitHub branch, fresh or reused project directory, source and reviewed CAP status, prior Candidate lineage, ComfyUI installation/queue, model inventory, VRAM and cost implications.
4. **Isolation:** what must remain unchanged, what disposable files will be created, and how to avoid using a previously exhausted or final-attempt lineage.
5. **Numbered actions:** one action per step, expected UI response and stop condition. Do not say simply "create a test Candidate" without the prerequisite workflow.
6. **Evidence:** report filename/ID, source and resulting Candidate IDs, source/report hashes, ComfyUI prompt ID where applicable, free/peak GPU memory, elapsed time, screenshots and relevant logs.
7. **Failure and retry policy:** whether a job could already have been submitted, where the once-only journal resides, and how to reconcile uncertainty before retrying.
8. **Pass/fail criteria:** static/automated, real UI, local provider inference, image quality and governance acceptance are separate stages.
9. **Documentation:** update **this living manual and `docs/user_manual/README.md` in the same GitHub branch and implementation increment**; add or update tests and operator screenshots after real UI verification. Mark incomplete/untested details explicitly.

Never fabricate sample CAP evidence, manually edit project SQLite, overwrite approved records, duplicate saved semantic reports as if new, or bypass a governance gate to make a test pass.

### F5.1 Choosing and creating a clean disposable test environment — step by step

**Current preserved example:** `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` contains an Engineering Control Room supplementary **Candidate 2**, with a saved failed semantic report and **correction attempt 2/2**. The operator has visually confirmed this. **Do not use Candidate 2 for the initial hardware qualification or check its final-attempt acknowledgment.** Earlier B5_22 work is an existing acceptance baseline, not a blank project.

**Preferred F5.3 hardware-test setup (some CAP screens still require operator UI verification):**

1. Complete all repository static and automated regression checks before creating or modifying a project. Preserve any existing untracked audit/measurement files.
2. Open VSCS and choose **File → New Project** (project-creation path verified in section 2.1). Choose an **unused directory and distinct project name**, for example `B5_26F_F53_QWEN_DISPOSABLE_01`. Do **not** copy or reopen `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` as the "fresh" test: that may carry existing manifests, review reports and correction budgets.
3. Confirm **Dashboard → Active Project** shows the new project and directory. Stop if VSCS still shows B5_22 or a production project.
4. Create/import a *small, original, disposable* Story source following **section 3.1**, fill genuine metadata, run **Analyse Story** once (provider-backed and potentially billable), review the analysis, then **Approve** it following sections 3.2–3.3. Do not reuse an accepted production Story or assume analysis/approval because a title is visible. **If the CAP test can legitimately be set up with a simpler already-supported path, verify it in the UI rather than inventing a shortcut.**
5. Through the existing **Story → Automation → Planning Proposals**, then **Story → Proposal Review → Compile Accepted…** sequence in section 4.2, create only the governed records genuinely required for the disposable CAP. Confirm actual production-planning records; a generated proposal is not compiled authority. **Do not rerun proposal generation merely to obtain a convenient asset.**
6. Use the documented **asset discovery and reviewed Draft CAP** workflow in section 6 to register/select a new **disposable location asset** such as a simple engineering control room. Prepare the CAP context/queue, inspect the proposed attributes and save a genuine, human-reviewed Draft. Confirm accepted geometry/materials; leave unknown attributes deferred. Stop on CAP blockers. **Do not manufacture accepted values or edit a database/manifest to get past readiness.**
7. Select that new asset in **Canonical Profiles → Edit Selected**, then open **Prepare Visual Identity…** as documented in B.5.26A–B. Verify no unresolved blockers. Select **Generate One Local Image Candidate (ComfyUI)** and approve **one** local rendering only if you intend to create the disposable test input. This is a *separate text-to-image generation*, not yet the Qwen image-edit test. Review the returned **Supplementary Candidate** in **Canonical Reference Gallery**; record its reference ID, asset ID and image path.
8. Select **that Candidate** and click **Review Visual Candidate…** (B.5.26C). **No** executes free technical checks only, **Cancel** does nothing, and **Yes** additionally authorizes one **billable OpenAI semantic review**. An actual F3 governed correction requires a **genuine failed semantic report** with `REGENERATE_RECOMMENDED` and a `regenerate` decision; a technical-only report cannot substitute. Review the result. If the first image passes, **do not falsify a failure**: use a different naturally failing disposable image or stop and report that the prerequisite is not met. Obtain explicit cost approval before selecting Yes.
9. From the failed report click **Prepare Corrected Local Candidate…**, or later select the same Candidate and **Correct From Saved Review…** (no repeat paid review). Verify the correct source image, displayed asset/reference ID, accepted CAP fields and **Attempt 1/2** on a genuinely fresh lineage. If it shows **2/2**, a previous reservation, or a mismatched asset, **stop**; do not click either generation button.
10. Only after passing the read-only checks below and receiving separate operator approval should you perform the **one** F5.3 Qwen image-edit GPU request. Capture the actual output and leave Canon/MASTER unchanged. A new supplementary Candidate is not an approved reference.

**Important:** Steps 4–7 are grounded in documented VSCS workflows but the full new-project-to-CAP route has **not been walked end to end for F5.3**. Treat each screen as a checkpoint. If a button, prerequisite or status differs, **stop and report the exact UI state** rather than creating a false test environment or improvising files. Do not use B5_19A_ACCEPTANCE or an actual Xorix production project as a disposable workaround.

### F5.3 faster alternative: reuse an untouched asset within the existing disposable project

**Operator guidance updated 2026-11-10:** A new *project* is not always necessary. An existing disposable project may contain a separate asset with an **independent original Candidate and correction budget**. This can greatly reduce setup time without reusing a source already at attempt 2/2.

In `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, the operator's CAP list shows Engineering Control Room (`STORY-LOC-A9ED8B387E`), Diagnostic Console (`STORY-PRO-B00D168E43`) and Unmanned Exploration Vessel (`STORY-SHI-B6DF03DB7B`). All are Draft, 12% ready and production-blocked. Those statuses **do not by themselves establish** local Candidate-generation readiness.

**Preferred low-disruption alternative: Diagnostic Console — exact checkpoint sequence:**

1. Keep `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` as the active project; confirm its exact directory in **Dashboard → Active Project**. Do not use Engineering Control Room Candidate 2; its remaining correction is attempt **2/2**.
2. Select **Diagnostic console** (`STORY-PRO-B00D168E43`) from the CAP asset list.
3. Open **Canonical Profiles → Edit Selected** and inspect its current **reviewed Draft CAP**. Check that core physical identity, appearance and materials are genuinely accepted. **Do not create or alter Draft attributes merely to manufacture test eligibility.**
4. Open **Prepare Visual Identity…** and examine its exact preparation result, blockers, or missing required fields. This is a **read-only checkpoint**; **do not generate yet**. If the UI labels the prop blocked, stop and record the actual blocker rather than using another asset's profile or manually editing project files.
5. Inspect **Canonical Reference Gallery** for this Diagnostic Console, recording any *existing* supplementary Candidate ID and origin. An existing genuine local Candidate with **no prior correction reservations/attempts** may be used as a source; a previously corrected or production-approved reference may not be silently repurposed.
6. If eligible but no Candidate exists, make a separately approved **Generate One Local Image Candidate (ComfyUI)** request only after checking local ComfyUI idle status, that the source is the **Diagnostic Console** and that the generator's candidate result is supplementary. It is distinct from the later **Qwen image-edit** GPU test.
7. Run **Review Visual Candidate…** on that Candidate. **No** runs free technical-only checks, **Cancel** does nothing, **Yes** authorizes one potentially **billable** semantic evaluation. Qwen governed correction requires a **real failed semantic report** with the supported regeneration decision. If the image passes, stop rather than inventing a failure or bypassing the gate.
8. From the genuine failed report, select **Prepare Corrected Local Candidate…** or **Correct From Saved Review…**; confirm the **same Diagnostic Console** asset/source reference, accepted fields and **Attempt 1/2**. Check for any existing `guided_edit_attempts` reservation before generation; stop on unexpected attempt numbers.
9. Follow F5.1 read-only inspections and F5.2 idle-queue memory release, then the F5.3 single real Qwen request and evidence collection below. Never click **Generate** during prerequisite inspection.

**Checkpoint required before further actions:** Capture the Diagnostic Console **Prepare Visual Identity…** readiness window and whether its own gallery contains a supplementary Candidate. These results distinguish a usable clean lineage from a false test environment. Do not assume the Unmanned Exploration Vessel is ready; its deferred exterior silhouette has previously blocked visual Candidate preparation.

### F5.3 discovered limitation — existing CAPs cannot be reopened from CAP Batch

**Operator-observed 2026-11-10, source-confirmed:** In **Canonical Profiles → Story → CAP Batch… → Discover Shot Assets**, the three B5_22 acceptance assets are listed as **Already specified**, and the asset dropdown is empty. This is intentional in `src/vscs/presentation/dialogs/story_cap_batch_dialog.py`: `discover()` adds only assets whose `has_specification` flag is false to the selectable dropdown. `review_one()` independently rejects already-specified assets. **This dropdown is for new CAP creation, not revision of existing Draft CAP decisions.**

**Safe steps when this occurs:**

1. Confirm the three assets appear in the discovery summary and each says **Already specified**.
2. Do not repeatedly discover, regenerate paid proposals, delete CAP specifications, or edit the SQLite project database to force a dropdown entry.
3. Click **Close**. Preserve the Diagnostic Console Draft geometry decision as **Defer**, and preserve the Engineering Control Room original Candidate 2 attempt **2/2**.
4. Record a missing-workflow issue: existing reviewed Draft CAP field-level revision is not available from this CAP Batch path. Before asking the operator to edit Geometry, verify and implement a governed existing-CAP revision action with evidence, reviewed change, fingerprint validation and Draft-only persistence.
5. Do not call the Diagnostic Console ready for visual generation until the legitimate revision workflow has resolved its deferred physical identity.

This finding supersedes any earlier F5.3 instruction suggesting that **Review Cached Proposal** in CAP Batch can reopen an already-specified asset. The F5.3 GPU hardware test remains blocked on a valid disposable source lineage; no provider generation has occurred as a result of the unsuccessful dropdown selection.

### Automatic retrieval of project data (D-041)

> Whenever information already exists within VSCS or can be reliably derived from governed project data, the application must automatically retrieve and populate it. Users should only provide information requiring human judgement, creative direction or explicit approval.

This is the project-wide design standard approved on 1 January 2027. A populated field alone never grants approval. For example, identifying the selected clip and authorising publication of its closing frame are separate actions.

### Historical media discovery (AP3-AUTO-25)

Open **Production Execution → Recovery & Exceptions → Historical Approved Media — Closing Boundary**. VSCS looks up completed video tasks in the open project and checks the approved production selection. One match is inspected automatically. For several matches, filter by production, episode, scene, shot or revision and choose the intended video. A single filtered result is inspected automatically. Check the shot, media ID, final frame and checksum.

- **PUBLISHED** identifies the current boundary. No further action is needed.
- **ELIGIBLE** means you can choose **Publish Historical Closing Boundary**, enter your name and explicitly confirm publication. Cancelling leaves the boundary unchanged.
- If blocked or empty, clear the filter, check the indicated task, selection or file issue and use **Refresh Historical Media**. A changed source requires fresh inspection.

### VSCS automation principle — correction to F5.3 acceptance

**Decision 2026-11-10:** VSCS is automation-first. The operator does **not** manually compose or paste a Geometry description to get a hardware test past a readiness gate. The operator reviews, approves, rejects or requests regeneration of an **AI-generated, traceable Draft proposal**. Manual entry may exist as an exceptional explicit override, but it cannot be the default workflow or evidence of automated-generation acceptance.

**Historical limitation, resolved in code but pending acceptance:** The first Edit Existing Draft CAP dialog required manually entered Geometry and is **not** the current automated testing route. The new [Automated Existing Draft CAP Field Regeneration](#b526f--automated-existing-draft-cap-field-regeneration-operator-procedure) section below supersedes that workflow. Do not paste assistant-authored Geometry into VSCS.

### B.5.26F — Automated Existing Draft CAP Field Regeneration (operator procedure)

**Implementation status (2026-11-10):** Code and regression tests committed to the VSCS GitHub development branch. **Windows Ruff/Mypy/full-regression and real paid-provider operator acceptance pending.** The former manual typing/pasting instructions are **superseded**. Do not use hand-written Geometry to qualify the Qwen pipeline.

**Automation-first contract:** VSCS constructs a single-field request from the project-approved Story and verified governed Shot context, accepted CAP fields and its original deferred proposal. The configured OpenAI CAP provider submits **exactly ONE structured generation request per explicit consent**; no automatic retry. Output is an unapproved design proposal, not an established Story fact, approved MASTER, Canon or a production asset. Saved Draft changes require a **separate explicit operator review and approval**. Previously accepted fields remain locked.

**New controls in** `Canonical Profiles → Story → CAP Batch… → Discover Shot Assets → Existing Draft CAPs → Diagnostic console → Edit Existing Draft CAP…`:

- **Generate / Regenerate Field Proposal (AI — Paid):** one explicit provider consent. A numbered `.pending` reservation is stored **before** the provider call; an unresolved reservation prevents further paid requests until reconciled.
- **Load Latest Cached Field Proposal (No AI Charge):** recover a previously completed AI proposal after closing the dialog, provided Story/context/asset/provider fingerprints still match. No provider call.
- **Reject Generated Proposal (Keep Draft):** clears the currently selected proposal and disables Save, leaving the original Draft unchanged. Cached generation audit remains.
- **Generated proposed value (read-only)** and **Generated rationale / provenance (read-only):** these are populated by validated AI output, not manually entered.
- **Save Reviewed Draft Revision:** initially disabled. Only enabled after a generated/cached proposal passes provenance checks. A second Yes/No confirmation saves the single selected field through Draft-only atomic compare-and-swap. A reviewer identity remains operator-controlled.

**Exact first acceptance test — stop before any paid request:**

1. Back up `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` as a complete inactive-project copy before testing any real persistent edit. Do not overwrite the original or production projects.
2. Pull the GitHub development branch and run the focused automated field/provider/UI tests, prior CAP governance tests, full `pytest -q`, Ruff check/format, Mypy, `git diff --check` and `git status --short`. Stop on any failure.
3. Start VSCS and check **Dashboard → Active Project** points to the original disposable `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, not the backup or a production Story.
4. Open **Canonical Profiles → Story → CAP Batch…**; select `STORY-001 — The Quiet Console — CAP Persistence Acceptance`, click **Discover Shot Assets**, then select **Diagnostic console — STORY-PRO-B00D168E43** under the **separate Existing Draft CAPs** selector.
5. Click **Edit Existing Draft CAP…**. Verify Materials, Components and Scale remain read-only. Geometry must read **(defer)**. Check that the previously manually editable value and rationale fields are now **read-only** and blank.
6. Confirm **Save Reviewed Draft Revision** is disabled. Click **Load Latest Cached Field Proposal (No AI Charge)**. On a never-used lineage, expect **No completed cached field proposal**. This must not contact the provider. If an existing result appears, stop and inspect its origin.
7. Click **Generate / Regenerate Field Proposal (AI — Paid)** only to inspect the confirmation, then click **No**. Verify no `.pending` journal, new proposal file or Draft modification was created. Confirm the Save button remains disabled.
8. Capture a screenshot of the dialog showing all three proposal actions and the disabled Save button. **Stop here and provide the static and UI evidence**. No AI call or image generation has occurred.

**Separately authorized paid-provider test — only after the above acceptance passes:**

1. Ensure Settings → AI Generation points to a known, working **OpenAI CAP provider/model capable of structured field responses**; listing a model does not establish compatibility. Do not change unrelated shared model settings merely to force a test.
2. Reopen the same Diagnostic Console **Edit Existing Draft CAP…** dialog, with the same approved Story and no pending field-generation reservation.
3. Click **Generate / Regenerate Field Proposal (AI — Paid)**. Read the disclosure: **ONE potentially billable OpenAI structured field request**, no automatic retry. Select **Yes** only when you consciously authorize this single provider expense.
4. Observe the modal progress panel; do not close VSCS, start a second proposal or alter the project while the request is in flight.
5. On success, check the read-only **Geometry** proposal and rationale, `AI-proposed design; not established Story canon` authority marker, request fingerprint and generated proposal number. Record model, elapsed time, actual output and `production/caps/draft_field_proposals` cache files. Check that the status says **ready for review** and Save is enabled.
6. **STOP before Save.** Inspect whether the generated shape respects the accepted console scale, graphite materials, existing blue display and control placement, and does not invent extra Story Canon or temporal Shot actions. Record whether it is an acceptable *proposed Draft design*.
7. To reject, click **Reject Generated Proposal (Keep Draft)**. To revisit a completed proposal without paying again, click **Load Latest Cached Field Proposal (No AI Charge)**. To regenerate, a new explicit paid consent is required and creates another numbered request. An unresolved `.pending` reservation **blocks** retries; preserve and investigate it, never delete or manually change it to force the gate.
8. Only after a genuinely acceptable generated value is reviewed, click **Save Reviewed Draft Revision**, verify the asset and field in the separate confirmation and choose **Yes**. The service rechecks Story/context, accepted field decisions and Draft metadata. Cancel/No performs no write.
9. Reopen **Canonical Profiles → Edit Selected** and verify Geometry now **Edit / Saved Yes** with the generated value; Materials, Components and Scale unchanged. Confirm the CAP remains **Draft**, original images and Engineering Control Room Candidate 2 correction attempt **2/2** remain untouched.
10. Reopen **Prepare Visual Identity…** and inspect current readiness. Do not automatically generate MASTER or run Qwen. Record any remaining blocker, which may require separate governed remediation.

**Safety limitations:** This workflow uses API-backed AI text generation, which can incur cost, and is not a ComfyUI GPU generation test. Provider-produced design assumptions are **proposals** needing human review. Invalid/ungrounded AI responses are rejected, not silently corrected by further paid requests. Cache files are local unapproved evidence, not authority. If the provider request crashes or times out, an unresolved reservation intentionally prevents blind retries.


### B.5.26F — Operator acceptance evidence: automated Diagnostic Console Geometry

**Observed on 2026-11-10; project `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, asset `STORY-PRO-B00D168E43`.** After successful VSCS automated single-field generation, the operator closed the review dialog, reopened it, and used **Load Latest Cached Field Proposal (No AI Charge)**. The screenshot displayed **Cached generated proposal 1 restored without provider charge**, including the same AI-produced Geometry, rationale and request fingerprint, with proposed fields read-only. This supports successful recoverability of generated content; it does not independently measure provider billing.

The subsequent **Prepare MASTER Candidate (Offline) — Diagnostic console** screen displayed **READY FOR LOCAL VISUAL CANDIDATE — MASTER approval separate; not approved**. Its **Unresolved preparation blockers** and **Deferred / rejected design fields** both displayed **(none)**. The reviewed Draft contained the AI-generated **Geometry** and preserved **Materials, Components and Scale**. The **Generate One Local Image Candidate (ComfyUI)** control was enabled. The Draft persistence/visual-readiness acceptance path has therefore passed its observed operator checkpoint. **MASTER, front, rear, left and right reference views remain missing; none are approved or generated by this checkpoint.**

**Next safe test — local source Candidate, not Qwen edit:**

1. Confirm the VSCS active project is still the disposable B5_22 project, **not** any Xorix production project or a backup.
2. Select the Diagnostic Console asset and reopen **Prepare Visual Identity…**. Verify **READY FOR LOCAL VISUAL CANDIDATE**, **(none)** unresolved preparation blockers and the correct reviewed Draft Geometry; if any value changes, stop.
3. Start ComfyUI on the configured loopback endpoint; ensure there are **zero running or queued jobs** and record GPU free VRAM. Check the local image-creator workflow and chosen model resources before authorizing generation. A Qwen edit workflow is **not** a substitute for the separate local text-to-image initial Candidate generation.
4. If the project backup has not been made, close VSCS and back up the complete disposable project, then reopen and repeat Steps 1–3.
5. Click **Generate One Local Image Candidate (ComfyUI)** **once**, inspect the specific confirmation and cost/attempt implications, and approve only if it identifies the Diagnostic Console and one local supplementary image. Do not use a production reference or Engineering Control Room Candidate 2.
6. Preserve the ComfyUI prompt ID, execution logs, GPU-memory observation, result path and new Candidate reference ID. Confirm the image is the correct prop and the original CAP, MASTER and Canon remain untouched.
7. Open **Canonical Reference Gallery**, select the new supplementary Candidate, and use **Review Visual Candidate…** for the governed quality decision. **No** runs technical-only checks, **Yes** authorizes a billable semantic review, **Cancel** performs no operation. An image that passes does **not** justify inventing a failed review to trigger Qwen.
8. **Stop before initiating any Qwen image edit.** Qwen acceptance additionally requires a real failed semantic review, eligible correction attempt on this new lineage, successful F5 preflight and separate one-shot consent. Record all evidence before continuing.

**Acceptance boundaries:** Automated field generation, cached proposal recovery and resulting Draft visual-preparation readiness are observed. Local source-image generation, quality review and Qwen GPU execution remain separate and not yet verified by these screenshots.


### B.5.26F — Operator evidence: first local Diagnostic Console source Candidate

**Observed on 2026-11-10:** In `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, **Prepare MASTER Candidate (Offline)** was ready for the Diagnostic Console (`STORY-PRO-B00D168E43`), and the operator ran **Generate One Local Image Candidate (ComfyUI)**. VSCS reported **Candidate reference 3 created for review**, and the Canonical Reference Gallery displayed the image with **Role Supplementary, Status Candidate, Version 1.0, Approved by —, Approved at —**. It is **not an approved MASTER, Canon or production reference**. A generated and registered first-source image now exists; **Qwen image-editing, semantic quality assessment and correction-attempt consumption have not been demonstrated** by these screenshots.

**Visual inspection:** the image shows a dark graphite freestanding housing, blue front screen and ribbed side textures. The small control layout and rotary-dial identity need closer inspection, and a protruding element on the right may be incompatible with the reviewed console-only silhouette. These are **observations for independent evaluation**, not a failing semantic report.

**Exact next operator review procedure:**

1. Keep the active disposable project and source Candidate 3 unchanged. Open **Canonical Profiles → Edit Selected** for **Diagnostic console** and identify **Candidate reference 3** in the Canonical Reference Gallery. Record the image file path and Candidate ID. Do **not** click **Approve**, **Set as Primary** or **Generate**.
2. Open **Review Visual Candidate…** for Candidate 3. A confirmation asks **No** for offline technical checks only, **Yes** for **one billable OpenAI semantic review**, or **Cancel** for no action. Choose **No first** if only testing the offline technical path. Record the results without equating technical success with semantic design adherence.
3. For an actual governed **Qwen correction eligibility** decision, obtain explicit operator approval for a separate billable **Yes** review. Use the existing Candidate 3 image and reviewed Draft CAP unchanged; do not alter its semantic score or manually create a failure. Save and inspect the genuine report.
4. If semantic results indicate acceptable quality, **stop**: no genuine failure exists to justify Qwen correction. Do not force `REGENERATE_RECOMMENDED` simply to test GPU inference. If they genuinely indicate regeneration and an eligible fresh lineage, open **Prepare Corrected Local Candidate…** or **Correct From Saved Review…**, and inspect **Attempt 1/2**, source ID, current accepted CAP and F5 hardware readiness without generating yet.
5. For later Qwen acceptance, preserve the ComfyUI queue, output, provider logs, GPU/VRAM readings and provenance, and stop before any charge or GPU inference unless that test has been separately authorized.

This acceptance checkpoint verifies local **initial Candidate creation and registration**, not image quality, validated geometry compliance or Qwen F5.3 hardware completion.


### B.5.26F — Diagnostic Console Candidate 3 semantic outcome and next decision (2026-11-10)

**Operator-observed:** For project `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, asset `STORY-PRO-B00D168E43`, supplementary visual Candidate reference **3**, the separately consented OpenAI semantic review produced **`HUMAN_REVIEW_REQUIRED`**, technical **81/100**, overall semantic **88/100**, prompt adherence **78/100**, category validity **100/100**, Draft design consistency **75/100**, engineering plausibility **87/100** and cinematic quality **89/100**. The report identifies a raised (not recessed) dial, an unreviewed workstation-like tabletop/cabinet, ambiguous console/workstation separation and apparently overly broad proportions (not metrically verifiable from the image).

**Guarded decision:** This is *not* `REGENERATE_RECOMMENDED`. The `Prepare Corrected Local Candidate…` control is correctly disabled by `cap_visual_candidate_quality.py` because the underlying semantic decision is not `regenerate`. Never modify the JSON report or fabricate a failure to open a Qwen correction path. A high overall semantic score also does not automatically approve this Candidate.

**Stepwise next action (no provider call):**

1. Preserve the saved semantic report and Candidate 3 image unchanged; record the reference ID, report path, score details and violations.
2. Close the advisory Quality Review window and inspect Candidate 3 again in the **Canonical Reference Gallery**. Compare the actual image to the reviewed Draft CAP: recessed dial, separate adjacent workstation and consistent prop silhouette.
3. Record the operator's judgment as **acceptable despite advisory findings** or **not suitable for approval**. If uncertain, keep the Candidate in Candidate status; do not Approve, Reject, Archive or Set as Primary merely to progress a test.
4. If unsuitable, preserve the report as advisory evidence and use the governed gallery lifecycle (such as Archive if appropriate) only after an intentional review. Any fresh local image Candidate requires a separate, explicit generation action; the original saved review is never altered into a regenerate report.
5. Treat **Qwen F5.3 hardware qualification** as a separate engineering need. A valid isolated source-conditioned **GPU smoke test** should be designed with a test-only output and no CAP Candidate registration, no correction-budget consumption and no promotion to Canon/MASTER. Only after that isolated test proves real inference should the governed Qwen correction workflow be acceptance-tested with a genuinely eligible regeneration source. This isolated hardware path is **proposed work, not yet implemented or accepted**.

**Acceptance status:** Real text-to-image Candidate generation and real paid semantic review have succeeded; Candidate 3 remains unapproved with human review required. Actual source-conditioned Qwen inference on RTX 5060 Ti **remains untested**.

### B.5.26F F5.3 prerequisite — Edit Existing Draft CAP (new governed revision workflow)

**Status:** Existing Draft-only persistence passed local automated regression (2,695 passed, 1 skipped); automated field generation is a separate later increment, with new regression and operator acceptance pending. This workflow is distinct from CAP Batch's new-CAP proposal dropdown. Do not treat the presence of the button alone as successful revision acceptance.

**Issue #54 addendum for current C4B.2B projects:** The same Draft editor now also has **Review Approved Story Field Suggestion (Offline — No AI Charge)**. This is an independent source-quotation path that requires no provider generation or cache and is available only when the selected deferred/rejected field can be supported by the *current approved Story*. An explicit operator reason, fresh source re-derivation, single-field confirmation and conditional Draft save are mandatory for persistence. The B.5.26F example below exercises the *separate paid AI proposal* path against an older project; do not transpose those project IDs or payment instructions to `CAP-PRP-002` in `C4B2B_DISPOSABLE_GPU_01`. Use Section 6.3 and the current C4B.2B route for Issue #54 acceptance.

**What it does:** The CAP Batch dialog now has a second selector **Existing Draft CAPs (separate from new proposals)** and a button **Edit Existing Draft CAP…**. Discovery lists existing *Draft* CAPs with structured specifications here while keeping the original dropdown reserved for assets missing a specification. The revision dialog displays all previously **Accepted/Edited** fields as **read-only**, permits selecting **one previously Deferred/Rejected field**, and requires a non-empty **reviewed value**, **operator rationale/evidence**, and **reviewer**. An explicit Yes/No confirmation occurs before saving. The application revalidates approved Story and governed context, the current CAP status, existing review provenance, asset category and other design dependencies. The existing Draft metadata is replaced using a **single conditional database update** that fails if it changed after the dialog opened or is no longer Draft. All previously accepted field values, their existing field-review decisions and unrelated CAP metadata are preserved. A revision-history metadata entry records the prior decision, reviewer, reason and fingerprints; the saved Draft proposal prompt is rebuilt from the reviewed accepted fields. No paid provider, image, MASTER or Canon approval occurs.

**Important semantic distinction:** Replacing an incomplete deferred Geometry field with an operator-reviewed physical design is a **new reviewed Draft design decision**, not proof that the design appears in the approved Story. Operator rationale must accurately identify whether it is Story-grounded or a deliberately proposed design choice. Do **not** turn the unrelated original text `The console has a blue display` into the authoritative Geometry value.

**Diagnostic Console walk-through — execute each step and verify before proceeding:**

1. Pull the approved development branch; run Ruff, Ruff format, Mypy, focused UI/service/SQLite tests and full pytest. **Stop on any failure.** Back up the *entire disposable project* before attempting the first real revision; leave `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` and existing Candidate 2 unchanged until you have passed the read-only checks.
2. Open VSCS. Confirm **Dashboard → Active Project** is `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`. Do not select `B5_19A_ACCEPTANCE` or a production project.
3. Go to **Canonical Profiles → Story → CAP Batch…**. Confirm **STORY-001 — The Quiet Console — CAP Persistence Acceptance** is selected.
4. Click **Discover Shot Assets** exactly once. The original new-specification dropdown may be empty because the three CAPs are **Already specified**. Verify a **separate** existing Draft CAP selector appears and includes **Diagnostic console — STORY-PRO-B00D168E43**. The Engineering Control Room may also appear as Draft, but do not edit that asset for this test.
5. In **Existing Draft CAPs**, select **Diagnostic console — STORY-PRO-B00D168E43**. Click **Edit Existing Draft CAP…**. The editor must display **Components**, **Materials** and **Scale** as read-only accepted details and **Geometry (defer)** as the revisable field. **Do not click Save yet.**
6. **Do not manually enter a Geometry design.** Follow the automation-first generation/consent/review procedure above. The field proposal and rationale are generated by the scoped provider and displayed read-only; the operator supplies only reviewer identity and an approval/rejection decision.
7. Click **Save Reviewed Draft Revision** only **after** a valid automatically generated and cached proposal is present and reviewed. Read the separate single-field Draft confirmation; **No/Cancel** performs no write. On **Yes**, expect **Reviewed Draft Revision Saved**. If the Story, governed context, CAP status or stored metadata has changed, VSCS must report a block and refuse the save; reopen the Draft review rather than retrying stale data.
8. Close CAP Batch. Reopen **Canonical Profiles → Edit Selected** for Diagnostic Console. In **Reviewed CAP Specification & Decisions**, confirm Geometry now shows **Edit / Saved Yes**, the reviewed value and rationale. Verify Materials, Components and Scale retain their original decisions and values. Confirm CAP still **Draft**, no image Candidate or approval was created and the existing Engineering Control Room references and attempts were untouched.
9. Open **Prepare Visual Identity…** for Diagnostic Console. Record the new readiness/blocker status. A saved Geometry revision may clear the earlier *prop visual identity unresolved* blocker, but other reference-coverage requirements may remain; **do not infer that MASTER/front/rear/left/right images now exist**. If still BLOCKED, stop and report the actual blocker rather than adding false reference evidence.
10. Capture screenshots of the existing-Draft selector, the Geometry revision window before saving, confirmation/result, reopened persisted review and subsequent Visual Identity readiness. Also record project/asset ID and whether any provider was called (expected **none**). Only after evidence supports the actual Draft revision may F5.3 continue to a separately authorized local image Candidate generation.

**Failure/rollback:** If no existing-Draft asset appears, if previously accepted fields are editable, if Geometry is absent, if current fingerprints fail or if other CAP metadata changes, **stop** without trying to force a status change. Do not edit project SQLite, manually alter `production_metadata`, fabricate a prior review, or delete existing acceptance records. A saved intentional Draft revision is persistent; the UI does not promise undo. Revisions may invalidate earlier Candidate/quality-report fingerprints, so a new quality review is required whenever CAP source authority changes. No protected original Candidate 2 should be reused as an F5.3 source.

### F5.1 Read-only dual workflow and hardware inspection — step by step

1. Start ComfyUI at the configured local endpoint, normally `http://127.0.0.1:8188`. Confirm its console has finished startup and no prompt is queued.
2. Open the governed correction dialog for the intended **disposable** source Candidate; inspect its source ID, attempt number, reviewed CAP fields and advisory findings.
3. Click **Inspect Both Workflows (No Generation)**. The report has **A. LEGACY XCIC — TEXT-TO-IMAGE**, which lacks source-image editing, and **B. MANAGED QWEN-IMAGE-EDIT-2511 — SOURCE-CONDITIONED**, which checks the actual edit graph. It reports that a validated spatial **mask/inpainting path is not available**. The legacy lack of editing nodes must not be interpreted as the managed Qwen workflow failing.
4. Click **Check Qwen F5 Hardware Readiness (No Generation)**. Read the returned status, endpoint, workflow SHA-256, Qwen node/model choices and reported GPU free/total VRAM. A valid **`PREFLIGHT_READY_NO_GPU_INFERENCE`** means only *readiness*—not successful GPU inference. If `BLOCKED` or `ERROR`, stop.
5. For a final attempt **2/2**, the separate unchecked **final-attempt acknowledgement** appears. Do **not** check it for the preserved Candidate 2; use the fresh lineage above.
6. Close/cancel the dialog. Confirm no generated Candidate, ComfyUI prompt or `guided_edit_attempts` journal was created by these two inspection actions.

### F5.2 Release ComfyUI GPU Memory (Idle Queue Only) — step by step

1. Make sure **no ComfyUI job is running or pending**; stop other tools from submitting prompts during the operation. The button checks `GET /queue`, but there is no server-side atomic lock against another client's submission.
2. Open the controlled correction dialog. Click **Release ComfyUI GPU Memory (Idle Queue Only)**.
3. Read the separate Yes/No confirmation. Click **No** to test cancellation (no request) or **Yes** to request cleanup. It **must refuse** a busy/unknown queue.
4. On Yes, VSCS sends a single local `POST /free` with `unload_models=true` and `free_memory=true`. Confirm the **ComfyUI Cache Release Requested** message. A 2xx response confirms request acceptance; it does **not** prove a specific number of MiB was reclaimed.
5. Confirm the F5 status changes to **RECHECK REQUIRED**. Click **Check Qwen F5 Hardware Readiness (No Generation)** again; record the new free/total VRAM and compare against the previous snapshot. In the operator's 2026-11-10 acceptance, the preflight measured **14,174 MiB free / 16,311 MiB total** with Qwen inventory valid.
6. If cleanup fails or the queue is busy, stop and retain the error; do not retry while work is running. The cleanup button does **not** submit any GPU inference, reserve a CAP correction attempt or register an image.

**Status:** F5.2 software regression **2,681 passed, 1 environmental skip**, UI button present, local idle-queue `/free` accepted, and post-cleanup readiness/VRAM observed. The actual RTX 5060 Ti Qwen generation test remains **unperformed**.

### F5.3 Controlled Qwen Image Edit — only after a valid disposable source exists

1. Record the disposable project's project path, asset ID, source Candidate ID, original correction lineage, saved failed semantic report and attempt number. Confirm no existing `Canonical Assets/<asset>/.metadata/guided_edit_attempts/root_<original-id>_attempt_<n>.json` reservation. Do **not** remove a journal file to force a retry.
2. Run **Inspect Both Workflows** and **Check Qwen F5 Hardware Readiness** in the same correction dialog. Optionally release models first while idle, then rerun readiness; cleanup invalidates the prior readiness result.
3. Start `nvidia-smi --query-gpu=timestamp,memory.used,memory.free,utilization.gpu,temperature.gpu --format=csv -l 2` in a separate PowerShell terminal and preserve the ComfyUI console.
4. Verify **Source Candidate**, **Attempt 1/2** (fresh lineage), accepted design constraints and the selected source image. Do not proceed on an exhausted source or mismatched project.
5. Click **Generate ONE Qwen Image-Edited Candidate (Source Conditioned)**. Read the one-shot/VRAM warning. Only **Yes** authorizes one real local GPU request; **No** cancels.
6. Record whether the edit checkpoint and LoRA load, any CPU offloading, generation time and peak observed VRAM. On success, record the ComfyUI prompt ID, output file, resulting supplementary Candidate ID, output dimensions and exact source/provenance linkage. Confirm original image, MASTER, CAP and approved Canon unchanged.
7. Run a **separate** technical review and optional, separately consented **billable** semantic evaluation of the **new** Candidate. Check visible improvements against genuinely accepted CAP constraints. A generated picture or high technical score alone is **not** an F5 semantic success.
8. **If ComfyUI times out, crashes, returns OOM or gives ambiguous transport status:** stop, preserve output, queue/history and the once-only journal; do not click Generate again. The journal intentionally reserves unknown outcomes pending reconciliation.

**Acceptance:** A software test or read-only F5 preflight does not count as F5.3. Final hardware acceptance requires one genuine image-conditioned local render, verified single supplementary Candidate registration, preserved governance, actual GPU/memory/time evidence and a reviewed quality result. Record pass, partial, blocked or untested honestly.

### Feature documentation acceptance rules

For every later feature/change, update the relevant procedure in this manual **in the same GitHub commit series as source and tests**, update the manual index, supply an executable/stepwise operator plan in the ChatGPT handoff, and list any parts still requiring real operator acceptance. Do not close a feature merely because CI, a mock provider or a button press succeeded. Existing protected projects and Candidate correction budgets must not be repurposed for convenient testing.


### B.5.26F F5.3 — Isolated managed Qwen GPU acceptance, no CAP correction

**Implementation status (2026-11-10):** A dedicated offline-preparation and one-shot GPU execution CLI has been committed. **Windows static/full regression and real ComfyUI GPU acceptance are pending.** It is not a governed Candidate correction and is never permitted to register, promote, approve or overwrite images in the CAP project. The existing Diagnostic Console supplementary Candidate **reference 3**, its saved semantic `HUMAN_REVIEW_REQUIRED` report and the Engineering Control Room Candidate 2 final correction **attempt 2/2** are preserved.

**Why this path exists:** Candidate 3 has a real semantic quality assessment (overall semantic 88/100, Draft consistency 75/100) but no `REGENERATE_RECOMMENDED` decision. The correction gate correctly stays closed. Hardware acceptance cannot justify forging that decision. Instead, this utility copies the genuine source PNG to a separate acceptance bundle outside the VSCS project, uses the **exact managed source-conditioned Qwen Image Edit API v2.1 graph** and submits at most one isolated ComfyUI request. All queue, prompt, output and result files stay in the separate bundle, never the project's Canonical Assets or correction journal.

**Precondition and operator checkpoint — do not rush directly into GPU inference:**

1. Complete GitHub pull and validate `python -m ruff check .`, `python -m ruff format --check --no-cache .`, `python -m mypy src`, focused `tests/test_cap_qwen_f53_isolated_acceptance.py`, complete `python -m pytest -q`, `git diff --check` and `git status --short`. Stop if any fails. Baseline before implementation: **2,710 passed, 1 skipped**.
2. Keep the disposable `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` project active. In **Canonical Profiles → Edit Selected → Canonical Reference Gallery**, select Diagnostic Console Candidate **3**, confirm **Role Supplementary / Status Candidate**, and copy the exact PNG path shown by the UI. Do not click Approve, Archive, Set as Primary, Correct, or rerun semantic evaluation.
3. Close VSCS, back up the entire disposable project if needed, then reopen the original. The acceptance bundle must be a **new unused absolute directory outside the project**; never run a test inside `Canonical Assets` or `.vscs`.
4. From the VSCS virtual environment, create the parent directory for test bundles, e.g. `New-Item -ItemType Directory -Force D:\VSCS_QWEN_F53_ACCEPTANCE`. Record the exact original project root and Candidate 3 PNG file path; **do not guess them from the displayed example**.
5. **Offline preparation only:**

   ```powershell
   $project = "ACTUAL_ABSOLUTE_PATH_TO_B5_22_PROJECT"
   $source  = "ACTUAL_ABSOLUTE_PATH_TO_CANDIDATE_3_PNG"
   $bundle  = "D:\VSCS_QWEN_F53_ACCEPTANCE\run_001"
   python -m vscs.application.caps.qwen_f53_isolated_acceptance --prepare --project-root "$project" --source "$source" --bundle "$bundle" --prompt "Retain the console identity and accepted control arrangement; recess the existing rotary dial into the shelf; do not introduce or merge a separate workstation." --seed 43
   ```

   This prepares a copied source image, a queue, derived graph and a checksum manifest without contacting ComfyUI. If the bundle exists, the command **fails instead of overwriting** it. Confirm `source.png`, `acceptance_manifest.json`, `qwen_acceptance_queue.json`, and `qwen_acceptance_graph.json` are in the **external** bundle. There must be **no** `execution_reserved.json`, `qwen_acceptance_output.png` or `acceptance_result.json` yet. Original Candidate 3 image and semantic report must remain unchanged.
6. Perform read-only F5 preflight (`python -m vscs.application.caps.qwen_f5_preflight`) while ComfyUI is running and idle. Record graph SHA, installed Qwen checkpoint/LoRA/text encoder/VAE, GPU total/free VRAM and ComfyUI node status. A ready preflight does **not** prove GPU fit. If model inventory or queue is not ready, stop.
7. **STOP AND SUBMIT EVIDENCE** after preparation and preflight. No GPU request is authorized by the preparation step. Confirm free VRAM and have an independent ComfyUI GPU session without other clients queuing prompts.
8. After separate operator authorization, perform exactly **one** GPU request. This command needs explicit `--confirm-one-gpu-run`:

   ```powershell
   python -m vscs.application.caps.qwen_f53_isolated_acceptance --execute --project-root "$project" --bundle "$bundle" --confirm-one-gpu-run
   ```

   Before submitting it checks the project/source/bundle hashes, workflow identity, exact managed graph, loaded node/model inventory and idle ComfyUI queue. A file `execution_reserved.json` is created **before** the possible ComfyUI POST. No automatic retries, no correction attempt reservation or CAP DB access. If a timeout or unknown result occurs, **do not delete the reservation or re-execute the same bundle**. Inspect ComfyUI logs/history and retain evidence.
9. Collect `acceptance_result.json`, ComfyUI prompt ID/logs, elapsed seconds, decoded PNG dimensions, file SHA-256, output image, GPU memory before/peak/after (separately sampled with `nvidia-smi`) and whether offloading/OOM occurred. The result record reports `gpu_peak_vram_mib: null` unless external monitoring was used; **never claim an invented peak**.
10. Verify the output exists **only** in `D:\VSCS_QWEN_F53_ACCEPTANCE\run_001`. Confirm the original project Gallery still lists Candidate 3 unchanged, no new reference ID is registered, the semantic report unchanged, no CAP/MASTER/Canon changes and no correction attempt consumed. Accept GPU hardware inference only after the actual user GPU run succeeds and the image is verified. A mocked passing test proves software boundaries, **not** RTX 5060 Ti hardware success.

**Critical isolation limits:** The acceptance tool operates on a source copy, produces an external test result and does **not** change CAP authority. It intentionally does **not** claim visual-correction quality, approve Candidate 3, or provide spatial mask/inpainting control. A separate later governed decision is needed to handle operator-confirmed visual defects in a genuine Candidate without forging semantic regeneration recommendations.


### B.5.26F F5.3 — Real RTX 5060 Ti hardware acceptance evidence (2026-11-10)

**Status: PASS — isolated Qwen GPU inference and output validation. CAP-state independent verification and visual-quality review are still pending.**

The operator executed **exactly one** GPU submission for the already prepared external bundle `D:\VSCS_QWEN_F53_ACCEPTANCE\run_001`, using `python -m vscs.application.caps.qwen_f53_isolated_acceptance --execute --project-root "$project" --bundle "$bundle" --confirm-one-gpu-run`. The ComfyUI managed graph returned:

- **Result status:** `GPU_OUTPUT_VERIFIED_NO_CAP_CHANGES`.
- **GPU:** NVIDIA RTX 5060 Ti 16 GB, Windows WDDM, driver 616.64.
- **Elapsed:** **371.54 seconds** (6 min 11.54 s); this is a single observed run, not a throughput benchmark.
- **Real output:** `D:\VSCS_QWEN_F53_ACCEPTANCE\run_001\qwen_acceptance_output.png`; **1392 × 752**, **796,999 bytes**; the runner decoded and validated the PNG.
- **Output SHA-256:** `59832d36eaa59fe3746e91ca29639e2ab2361122b5771607e91692e75d696778`.
- **Source SHA-256:** `ecca865ab45e8dc83d2539c2c776f8120f949bfecee4afe2d7cb7db268a3a22c`.
- **Managed workflow SHA-256:** `d2c7d11a3a8b3a4670f0905fe82c0395909cd4b2a7f4e03e030b752448ec86f7`.
- **ComfyUI prompt ID:** `c3a81ffe-a100-4769-87ac-7cdc4fd689d1`.
- **External bundle files:** original manifest, graph, queue, source copy plus `execution_reserved.json`, `acceptance_result.json` and `qwen_acceptance_output.png`. The reservation timestamp preceded the generated PNG; never reuse `run_001`.
- **Runner result flags:** `candidate_registered: false`, `canon_approved: false`, `correction_attempt_consumed: false`. These reflect the isolated runner design and successful execution; independent project-state verification is still necessary.
- **GPU allocations:** 3,890 MiB / 16,311 MiB before execution; 13,018 MiB / 16,311 MiB in the post-run sample (roughly 3,293 MiB free post-run). `gpu_peak_vram_mib: null`; peak, offload and runtime memory trajectory are **not established**.
- **Last software validation:** Ruff lint passed; Ruff format **1,661 files already formatted**; Mypy **695 source files** passed; focused **32 passed**; full regression **2,721 passed, 1 skipped**. No subsequent code changes were required for this run.

**Immediate operator evidence checks — non-generative, non-billable:**

1. **Do not rerun `run_001`.** Preserve `execution_reserved.json`, `acceptance_result.json`, original copied source, queue, API graph and output image in the external bundle.
2. Independently calculate output hash: `Get-FileHash -LiteralPath "$bundle\qwen_acceptance_output.png" -Algorithm SHA256`; confirm it equals the recorded SHA-256 above. View **both source and Qwen output** side by side; determine whether dial recess and console/workstation separation actually improved. Image integrity is verified; semantic/design adherence is *not*.
3. Inspect the original Candidate 3 in the VSCS Canonical Reference Gallery. Verify it remains **Supplementary / Candidate / unapproved**, with the same original path and **source checksum**. Verify **no new gallery Candidate**, no MASTER or Canon approval, and no correction attempt used.
4. Open the saved original semantic review (without generating a new billable review). Confirm it remains `HUMAN_REVIEW_REQUIRED`, overall **88/100**, Draft design consistency **75/100**, and the genuine recorded violations. Do **not** change or rerun the review to manufacture a correction.
5. Preserve any captured ComfyUI logs, VRAM samples and the exact prompt ID. If no peak VRAM telemetry exists, explicitly record **not measured**.
6. Report whether the new external image visually improves the console. **Never import/promote it directly into the CAP gallery** as a correction without a separately approved governance design.

**Accepted milestone:** Genuine **source-conditioned managed Qwen Image Edit GPU inference** and **isolated PNG output validation** are achieved. **Outstanding:** visual comparison, independent CAP record preservation audit and any future governed operator-overridden correction path. This is not permission to turn a `HUMAN_REVIEW_REQUIRED` report into `REGENERATE_RECOMMENDED`.


### B.5.26F F5.3 — Isolated Qwen image visual inspection (2026-11-10)

**Operator supplied the actual isolated output image** `qwen_acceptance_output.png` for inspection after the single successful GPU run, output **1392 × 752**, SHA-256 reported by the execution runner as `59832d36eaa59fe3746e91ca29639e2ab2361122b5771607e91692e75d696778`. The reviewed Draft called for a graphite freestanding upright console, blue display, three round buttons, a **recessed** rotary dial, ribbed grips, and a **separate** adjacent workstation.

**Visual observations:** The image presents the blue front display, graphite freestanding console, three buttons and ribbed sides clearly. The dial appears **raised on the shelf**, not convincingly recessed. A tabletop and cabinet remain immediately adjacent behind/right and are visually ambiguous as a separate workstation. The output does **not convincingly resolve the two specifically requested geometry edits**. Precise physical dimensions cannot be verified from this single perspective.

**Acceptance separation:** Hardware Qwen inference / PNG transport PASS; preservation of general console identity visually PASS; **specific edit-instruction adherence NOT established**. The test output remains an **external, unregistered** image, not a Candidate, MASTER, Canon or production reference. The operator still needs to independently inspect the original Gallery Candidate 3 and its saved genuine `HUMAN_REVIEW_REQUIRED` semantic report, verify both are unchanged, and confirm no new Candidate, CAP promotion or correction attempt was recorded. Never use the isolated image to replace Candidate 3 or modify the saved report.

**Future engineering priority:** Improve managed Qwen edit instruction fidelity and the human-review disposition path as distinct projects. Do not treat the presence of a valid PNG as evidence that a precise physical design correction occurred; do not force a semantic regeneration result to enable a test.


### B.5.26F F5.4 — Governed Human-Review Correction and Qwen Edit Fidelity

**Implementation committed in GitHub; operator/regression acceptance pending.** F5.4 introduces a separate reviewer-signed correction disposition for a saved `HUMAN_REVIEW_REQUIRED` visual quality report. The original saved semantic report remains immutable, keeps its own model decision and score, and cannot be rewritten to `REGENERATE_RECOMMENDED`. The initial gated `REGENERATE_RECOMMENDED` provider path remains valid without a human disposition; F5.4 adds an independently checked human-review route.

**Operator UI — use existing evidence and avoid duplicate AI charges:**

1. Open the disposable project `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` and select **Diagnostic console**, asset `STORY-PRO-B00D168E43`.
2. In **Canonical Reference Gallery**, select **Candidate 3**; ensure it is **Supplementary / Candidate / unapproved**. Do not modify Candidate 3, its prior evaluation JSON or CAP reviewed fields.
3. Click **Record Human Correction From Saved Review…**. This uses the latest saved semantic report for the selected Candidate **without another OpenAI provider request**. If none exists, it fails closed.
4. A separate **F5.4 — Human-Reviewed Candidate Correction** dialog opens. Select **one already accepted Draft CAP field** (for this console, the expected correction scope is `geometry`). Previously deferred or unreviewed fields are not available. Enter the real **Reviewer identity** and a specific factual **Observed visual discrepancy** of at least 15 characters, e.g. `The rotary dial is raised rather than recessed, and the adjacent workstation is not visibly separate.`. This sentence is human audit evidence only; it does not become new design authority or raw Qwen prompt instructions.
5. Click **Save** only after the reviewer has independently inspected the original image. Cancel makes no decision. Saving writes one **exclusive immutable** `.human_correction.json` record beside the original `.candidate_quality.json` in the asset's evaluation metadata. The decision binds the image SHA-256, original report SHA-256, CAP specification fingerprint, review fingerprint, selected accepted field/value SHA-256, reviewer and observed discrepancy. Saving never approves, archives, promotes or modifies the semantic report, and never generates an image.
6. Click **Correct From Saved Review…** to inspect the existing governed **Controlled Corrected Local Candidate** dialog. This time the service may prepare an attempt when a current, valid human disposition exists. Verify the source image, source report hash, accepted field, lineage and remaining **2 maximum** correction attempts. The existing source Candidate and signed record are revalidated before use; a stale or modified record causes a hard block.
7. Review the automatically assembled edit prompt. F5.4 Qwen source conditioning now specifies the reviewer-selected **accepted field** as the edit target, keeps all accepted fields as preservation constraints, instructs strict control recesses and clear separation of distinct adjacent objects when the accepted CAP requires them, and prohibits invented features. The reviewer free text never enters the model prompt as Canon.
8. **Do not click Generate One Qwen Image-Edited Candidate yet.** First run Ruff/Mypy/pytest and UI inspection, inspect F5 hardware readiness (no generation), compare the prepared prompt with accepted Geometry, confirm attempt budget and preserve a project backup. Generation still needs separate explicit operator consent, durable attempt reservation, current authority and an idle ComfyUI queue.
9. If approved in a later checkpoint, only **one** controlled local correction may be submitted. The worker verifies the sealed reviewer disposition checksum before provider submission and after GPU execution, and the outcome creates a **new supplementary Candidate** (not a MASTER or Canon). Never reuse the F5.3 isolated acceptance bundle as a governed correction.

**Limits:** A saved human disposition is **not** a provider semantic `regenerate` verdict; it is separate operator evidence. It does not grant implied approval, add a missing design attribute, change Candidate 3's existing score (semantic 88 / Draft design 75), override the two-attempt lineage budget or permit altering the original asset. For Candidate 3, the external F5.3 Qwen GPU output was valid but did not convincingly recess the dial or separate the workstation. F5.4 improves instruction fidelity but remains **unverified on real GPU** until a separately authorized governed correction is inspected.

**Local acceptance commands** (run after GitHub pull):

```powershell
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_visual_candidate_regeneration.py tests/test_cap_visual_candidate_quality.py tests/test_cap_managed_qwen_correction_job.py tests/test_cap_managed_qwen_worker_execution.py tests/test_cap_guided_edit_attempt_journal.py tests/test_cap_qwen_f53_isolated_acceptance.py
python -m pytest -q
git diff --check
git status --short
```

**Acceptance boundaries:** New UI entry point, immutable reviewer provenance, scoped plan eligibility, Qwen edit prompt and worker review-record checks are committed; static validation, local tests and operator walkthrough remain pending. The F5.3 GPU hardware inference result itself has already passed separately.


### F5.4 — Real Candidate 4 post-correction quality review (2026-11-11)

**Operator-observed, genuine separately consented semantic assessment:** Diagnostic Console `STORY-PRO-B00D168E43`, corrected supplementary **Candidate reference 4**, **correction attempt 1** sourced from Candidate 3. The saved quality review returns **`REGENERATE_RECOMMENDED`**. It is advisory evidence, not approval and not an instruction to automatically execute the remaining attempt.

| Metric | Original Candidate 3 | Corrected Candidate 4 | Delta |
| --- | ---: | ---: | ---: |
| Technical | 81 | 76 | -5 |
| Semantic | 88 | 81 | -7 |
| Draft design consistency | 75 | 68 | -7 |
| Prompt adherence | 78 | 62 | -16 |
| Engineering plausibility | 87 | 83 | -4 |

Candidate 4 review: technical resolution **78/100**, exposure **79/100**, contrast **100/100**, highlight/shadow clipping **98/100**, local detail **29/100**, aspect ratio **70/100**; semantic category validity **98/100**, text **100/100**, cinematic quality **76/100**. The evaluator reports the **rotary dial still raised rather than recessed**, workstation partially occluded with separation ambiguous, and an unreviewed layered bezel/workstation detailing. The separate Story indicator is not visibly identifiable but has no established placement; **do not invent placement**.

**Disposition:** F5.4 governed human-review eligibility, corrected Qwen Candidate generation and paid semantic assessment were exercised. **Correction fidelity FAILED**: Attempt 1 did not meet the intended geometry correction and quality scores decreased. Candidate 4 must remain unapproved; Candidate 3 and its original `HUMAN_REVIEW_REQUIRED` report remain immutable. **Do not consume attempt 2/2** while inspecting model/workflow capabilities and source-conditioned control. The existing managed graph does **not have a validated region-mask input**; do not claim localized inpainting is already available. Preserve both candidate images, saved reports, correction journal and ComfyUI history, including prompt ID if available. Review whether true masked/region-limited Qwen editing can be supported, and validate any added capability in isolated test-only evidence before authorizing the final governed attempt.



### F5.4.1 — Qwen Spatial Edit Fidelity: first guarded capability assessment

**Implemented in GitHub, but operator and regression acceptance still required.** F5.4.1 arose after a genuine governed edit of Diagnostic Console source Candidate 3 produced Candidate 4 (attempt **1/2**), whose separately paid semantic review returned `REGENERATE_RECOMMENDED`: technical **81 -> 76**, semantic **88 -> 81**, design consistency **75 -> 68**, prompt adherence **78 -> 62**. The rotary dial remained visibly raised rather than recessed and the workstation separation was still ambiguous. **Do not consume attempt 2/2 merely because Qwen can run on the GPU.**

**Confirmed graph facts:** The trusted managed `VSCS_Qwen_Derived_Reference_Workflow_API_v2.1.json` is source-image-conditioned via `XCICQwenReferenceJobLoader -> FluxKontextImageScale -> VAEEncode -> KSampler`. The sampler is configured with **denoise=1.0**. No validated mask/inpainting control reaches the sampler. The image-conditioning context helps retain the source identity, but neither text-only prompts nor a full-frame VAE latent can guarantee a physically bounded change to the dial. A lower denoise value, even if tested later, would **not by itself provide inpainting**.

**New F5.4.1 assessment module:** `src/vscs/application/caps/qwen_spatial_fidelity.py`. The read-only `inspect_qwen_spatial_fidelity` reports:
- exact managed workflow SHA-256, sampler denoise and source-conditioning status;
- whether a mask-related node exists, separately from **whether any mask-based path has actually been validated** (currently **NO**);
- full-frame reinterpretation risk and explicit warnings;
- optionally, hashes, original dimensions, mean absolute RGB difference and fraction of pixels with luminance difference greater than 12 when two complete PNGs have *exactly matching dimensions*; mismatched dimensions refuse pixelwise comparison rather than silently resampling;
- `execution_authorized=False`, `final_attempt_spatially_qualified=False`.

The pixel metrics are **diagnostic only**. Neither high similarity nor low similarity can prove that a recessed dial, separate workstation or dimensional constraint was visually satisfied. This phase does not create a mask, generate a new image, use OpenAI, approve Canon or consume an attempt.

**Operator procedure in VSCS — no GPU request:**

1. Start the original disposable `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` project. In the Diagnostic Console Gallery, keep both Candidate 3 (source) and Candidate 4 (first governed correction) unapproved and preserve both semantic reports.
2. Select **Candidate 4** and click **Correct From Saved Review…** to open its potential final correction plan. Verify **Source Candidate 4**, **Attempt 2/2**, the genuine `REGENERATE_RECOMMENDED` report and the previous negative score deltas. If the application reports a stale CAP or previous attempt journal, **stop rather than bypassing the block**.
3. Click **F5.4.1 Inspect Spatial Edit Fidelity (No Generation)**. The report should show **denoise 1**, source-conditioning **True**, region-limited editing validated **False**, and warnings about a full-frame interpretation. Record a screenshot. The inspection must not reserve an attempt or create an output.
4. When Attempt 2/2 is accompanied by recorded negative correction-effectiveness warnings, **both generation buttons are disabled** by the UI, and direct callback invocation also fails closed. The inspector remains available. Do not attempt to re-enable them by modifying the report, code, lineage or journal.
5. To inspect exact model behaviour outside the CAP, use the optional read-only Python snippet below against two PNG files **that already exist**. These image comparisons do not change images, create references or judge semantic fidelity:

```powershell
@'
from pathlib import Path
from vscs.application.caps.qwen_spatial_fidelity import inspect_qwen_spatial_fidelity
source = Path(r"D:\VSCS_QWEN_F53_ACCEPTANCE\run_001\source.png")
edited = Path(r"D:\VSCS_QWEN_F53_ACCEPTANCE\run_001\qwen_acceptance_output.png")
print(inspect_qwen_spatial_fidelity(source_image=source, edited_image=edited).describe())
'@ | python -
```

**Note:** The F5.3 external input/output images may have different dimensions; in that case the inspector reports hashes/sizes but intentionally leaves pixelwise metrics blank. Do **not** resize them in place to force a numeric comparison.

**Future work, NOT falsely claimed as implemented:** Build, inspect and qualify a real **mask-aware local editing route** in a separate disposable acceptance workflow; obtain a region-of-interest automatically from source visual understanding with operator review; prove which pixels outside the allowed region are held fixed; establish a deterministic mask/graph/seed contract and GPU model fit. Only after this capability is verified should a distinct governance change deliberately release the protected final attempt for a production-compatible Qwen edit. Any new GPU inference must be tested in the external isolated path first, not against Candidate 4's final governed attempt.

**Validation commands after GitHub pull:**

```powershell
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_qwen_spatial_fidelity.py tests/test_cap_visual_candidate_regeneration.py tests/test_cap_managed_qwen_edit_inspection.py tests/test_cap_managed_qwen_correction_job.py tests/test_cap_managed_qwen_worker_execution.py
python -m pytest -q
git diff --check
git status --short
```

**Status:** F5.4.1 read-only capability inspection, pixel-difference diagnostics and degraded-final-attempt guard are committed. No actual localized edit, mask/inpaint-enabled Qwen GPU inference or F5.4.1 Windows acceptance has been established. Keep the genuine Candidate 4 semantic review and all original assets unchanged.


### F5.4.1B — Isolated mask-aware Qwen workflow qualification

**Development implementation committed; local Ruff/Mypy/pytest, live node compatibility and real RTX 5060 Ti GPU inference are NOT yet verified.** This phase is **disposable experimental qualification**, not the governed Candidate 4 Attempt 2/2. Do not change Candidate 3/4 images, reviews, CAP decisions, MASTER, Canon, or the existing correction-attempt journal.

**Experimental graph topology (separate derived API graph):**

- Trusted source/reference conditioning is retained, including `XCICQwenReferenceJobLoader`, `FluxKontextImageScale`, the Qwen image-edit checkpoint/LoRA and original prompt conditioning.
- A **LoadImageMask** node (red channel, white means eligible edit, black means protected) feeds **SetLatentNoiseMask**, which feeds the existing **KSampler** latent_image. This constrains sampler noise *if* supported by the installed ComfyUI runtime, but by itself does not prove exact outside-region preservation.
- Decoded Qwen output goes to **ImageCompositeMasked**, whose destination is the original scaled source, source is the decoded image, and mask is the same reviewed mask. This is a second preservation boundary: outside the mask, the source pixels should remain unchanged. The output then goes to the experimental `XCICSaveReferenceCandidate` path, **external to CAP**.
- Original checked-in `VSCS_Qwen_Derived_Reference_Workflow_API_v2.1.json` and the successful F5.3 `run_001` are not modified.
- **Hard qualification limit:** mask/image dimensions, mask semantics, installed node schemas, VAE/sampler compatibility, real GPU execution, any required resizing, and exact pixel preservation must be demonstrated before considering production integration. An API graph with nodes wired is **not** sufficient evidence of working spatial editing.

**Stage A — local software validation after GitHub pull:**

```powershell
cd D:\VSCS\video_series_studio
git pull --ff-only origin phase-20.18.2.3.6.3-local-r2v-provider-evaluation
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_qwen_mask_aware_qualification.py tests/test_cap_qwen_mask_gpu_qualification.py tests/test_cap_qwen_spatial_fidelity.py tests/test_cap_managed_qwen_edit_inspection.py tests/test_cap_qwen_f53_isolated_acceptance.py tests/test_cap_managed_qwen_correction_job.py tests/test_cap_visual_candidate_regeneration.py
python -m pytest -q
git diff --check
git status --short
```

Stop on *any* failure. Previous validated baseline (before F5.4.1B additions) was **2,737 passed, 1 skipped**. The existing untracked architecture audit and Qwen preflight result are to be preserved.

**Stage B — offline, disposable ROI preparation; absolutely no GPU work:**

1. In VSCS, select the original disposable project `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`, Diagnostic Console **Candidate 4** (not Candidate 3). Confirm status **Supplementary / Candidate / unapproved**. Copy the **exact absolute Candidate 4 image path** from its gallery. Confirm the previous Candidate 4 semantic review remains `REGENERATE_RECOMMENDED`, with semantic **81** and design consistency **68**. Do not save, archive, approve or otherwise change Candidate 4.
2. Close the correction dialog with **Cancel**. Create a completely new external parent directory `D:\VSCS_QWEN_F541B_ACCEPTANCE`. Avoid overwriting the F5.3 `run_001` archive.
3. Set `$project` to the **exact** disposable project root and `$source` to Candidate 4's actual PNG file; test both as a directory/file. **Never use New-Item on the source PNG filename.**
4. Review Candidate 4 visually and define one bounded, rectangular test region around its raised dial. The `--roi` values are **pixel coordinates in the original source image**: `LEFT TOP RIGHT BOTTOM`; the right/bottom edges are exclusive. This is an operator-reviewed *experimental test mask*, not an automatically approved CAP spatial mask. For now, the code refuses regions larger than 25% of the image. Future automated mask proposal and human review are separate requirements.
5. Example, **replace ALL placeholders with grounded paths/coordinates**:

```powershell
$project = "D:\VSCS\B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI"
$source = "ACTUAL_ABSOLUTE_PATH_TO_CANDIDATE_4_PNG"
$bundle = "D:\VSCS_QWEN_F541B_ACCEPTANCE\run_001"
New-Item -ItemType Directory -Force "D:\VSCS_QWEN_F541B_ACCEPTANCE"
Test-Path -LiteralPath $project -PathType Container
Test-Path -LiteralPath $source -PathType Leaf
Test-Path -LiteralPath $bundle
# First two checks TRUE; final check FALSE.
python -m vscs.application.caps.qwen_mask_aware_qualification --project-root "$project" --source "$source" --bundle "$bundle" --roi LEFT TOP RIGHT BOTTOM
```

6. The `--prepare`-equivalent CLI above creates only `source.png`, `mask.png`, `roi_preview.png`, `experimental_masked_api.json` and `qualification_manifest.json` in a **new, exclusive external** bundle. It does not upload anything to ComfyUI or send GPU work. The graph retains a non-executable `__F541B_REVIEWED_COMFYUI_INPUT_MASK_FILENAME__` placeholder.
7. Inspect both `mask.png` and the automatically generated `roi_preview.png` visually. The dial region must be **white** in the mask and **red-tinted** in the overlay; all other parts of the image must stay protected (black mask). If wrong, **do not edit the mask in place**; preserve evidence and prepare a new separately named bundle with reviewed bounds. Record mask SHA, region coordinates, source SHA, graph SHA and screenshot. Confirm no `execution_reserved.json`, `runtime_graph.json`, `masked_qwen_output.png` or `qualification_result.json`.
8. With ComfyUI running, first run the separate **read-only node/model inventory** check below, which uses only `/system_stats` and `/object_info` plus local graph validation. It **does not upload the mask, reserve a GPU attempt, or generate an image**:

```powershell
python -m vscs.application.caps.qwen_mask_gpu_qualification --inspect-nodes-only --project-root "$project" --bundle "$bundle"
```

   Expected: `MASKED_NODES_AND_MODELS_READY_NO_GPU_INFERENCE`. If a node, mask channel or selected Qwen model is not advertised, stop and preserve the evidence. No blind node substitutions are permitted.
9. **STOP after offline preparation, read-only node inspection and send the manifest, mask screenshot, source dimensions and node report for review.** Software tests and offline preparation do not constitute live GPU or geometry acceptance.

**Stage C — separately authorised experimental GPU execution (NOT during initial preparation):**

Only after Stage A/B approval, run ComfyUI with the queue empty, record VRAM with `nvidia-smi`, and use `python -m vscs.application.caps.qwen_f5_preflight` as a read-only model check. The dedicated `qwen_mask_gpu_qualification.py` runner requires two explicit flags:

```powershell
python -m vscs.application.caps.qwen_mask_gpu_qualification --project-root "$project" --bundle "$bundle" --confirm-reviewed-mask --confirm-one-gpu-run
```

**This command will perform real GPU inference and is NOT a preflight.** It first verifies external source/mask/graph hashes, unchanged project source, local ComfyUI connectivity, empty queue, required node input schemas (`LoadImageMask`, `SetLatentNoiseMask`, `ImageCompositeMasked`), and exact advertised Qwen model choices. It writes a durable `execution_reserved.json` **before uploading the approved disposable mask into ComfyUI's input directory**, binding the returned filename and submitting **one** new derived API graph and external XCIC job. Any uncertainty, upload mismatch, ComfyUI timeout or output failure leaves the reservation intact. **Never reuse or automatically retry the same bundle**.

If successful, it writes `masked_qwen_output.png` and `qualification_result.json` only to the external bundle. The evaluator compares source and output pixel-for-pixel outside the binary mask and records whether the original RGB values were preserved exactly. It does not approve visual-semantic correctness; a separate image inspection must determine whether the dial is actually recessed. Inference time and ComfyUI prompt ID are recorded; **peak VRAM remains unknown** unless separately monitored. It never registers a CAP Candidate or consumes the Candidate 4 correction attempt.

**Acceptance criteria for F5.4.1B:** (1) all static/full tests pass, (2) node and model inventory accepted, (3) real one-shot GPU result with an intact PNG, (4) zero changed RGB pixels outside the reviewed mask, (5) operator/semantic evidence of improved recessed-dial geometry without unreviewed details, (6) original Candidate 3/4/semantic reports/correction journal independently verified untouched. Any miss means **qualification incomplete**, and the protected Attempt 2/2 remains closed. The mask graph must not be integrated into the managed production path based on simulated/pytest evidence alone.



#### F5.4.1B — First real isolated mask-aware GPU qualification evidence (2026-11-11)

**Qualification:** completed in external bundle `D:\VSCS_QWEN_F541B_ACCEPTANCE\run_002` using the visually reviewed dial ROI `(895, 345, 995, 415)` on Diagnostic Console supplementary Candidate **4** (source image 1392×752). The 0.67% ROI was inspected before consent. Read-only ComfyUI node/model preflight returned `MASKED_NODES_AND_MODELS_READY_NO_GPU_INFERENCE`.

The operator ran one explicitly confirmed isolated GPU request. The resulting external output is **not** a CAP Candidate, and the original Candidate 4's governed final Attempt **2/2** stays protected.

| Evidence | Actual |
| --- | --- |
| Qualification status | `SPATIAL_PIXEL_PRESERVATION_VERIFIED` |
| ComfyUI prompt ID | `329001b5-e2b1-4e51-96f7-b8efcb1a08b3` |
| Elapsed inference time | **344.7 seconds** |
| Source SHA-256 | `a998bdc13085fe90f57f346d277d1a0b809f147374257ecc55537b83d86f3eac` |
| Output SHA-256 | `631f9300dd7821c93f6b333302e2e1c38e2e90b7322c09296bbb6cf2a31174f9` |
| Submitted runtime graph SHA-256 | `9bae45f01cf9e305c95c1095f042d2a3bc1a641d200af16480f0a3d2badf3820` |
| Mask input filename | `vscs_f541b_2f80012eaf2b20c6914b.png` |
| Protected changed RGB pixels | **0** |
| Outside-mask pixels identical | **true** |
| Peak VRAM | Not measured (`null`) |
| CAP Candidate registered | `false` |
| Canon approved | `false` |
| Governed correction attempt consumed | `false` |
| Semantic geometry correct | `null` (not assessed by code) |

**Engineering disposition:** **Spatial preservation accepted**, but **dial geometry correction NOT accepted**. A visual review of the generated image still shows an apparently raised dial rather than an unambiguously recessed rotary control. This is not proof of successful geometry correction or general mask-aware fidelity. The exact compositing guarantees preservation outside the approved binary region for this one run; it does **not** establish that the Qwen model produces correct geometry *inside* the mask.

**Further investigation:** Inspect the output against the saved source/mask and determine why the edit continues to generate a raised dial. Consider providing more local context via a differently reviewed disposable ROI or region-conditioned edit technique, but do not alter `run_002`, overwrite its result, reuse its reservation, or spend Candidate 4 Attempt 2/2. Any new inference must use a **new external bundle** and fresh explicit operator consent. Record VRAM independently if needed, since this trial returned no peak measurement. Do not promote the experimental graph into the governed production workflow until geometry fidelity is demonstrated.



### F5.4.1C — Geometry-aware masked Qwen correction: isolated qualification

**Implementation-only stage; local Ruff, Mypy, pytest and any new real GPU inference are pending.** F5.4.1B's real isolated `run_002` proved zero changed pixels outside the reviewed mask, but the rotary dial remained visibly **raised**, failing the accepted recessed geometry. That earlier bundle, its `execution_reserved.json`, `qualification_result.json` and output must remain untouched.

**New experimental capability:** `src/vscs/application/caps/qwen_geometry_aware_qualification.py` creates a **new external bundle only**, using the existing F5.4.1B graph/mask preparation. It adds `geometry_intent.json` with a deterministic, SHA-256-sealed positive and negative prompt derived from the already accepted Diagnostic Console design: an inset rotary control to the right of three buttons. The positive prompt specifies a **visible recessed well, lower vertical wall, flush rim and dial top at or below the sloping shelf**, explicitly rejecting a raised pedestal or protruding dial. It protects the screen, button count, side ribs, shelf silhouette, camera and separate workstation. The output is always unapproved.

The experiment also creates `geometry_context_preview.png`, a cropped source-image close-up for **operator review only**. It is **not supplied as a second image reference to ComfyUI**; source conditioning remains the full source image. This distinction is important: F5.4.1C improves edit instructions and spatial review evidence but does not claim that adding an actual crop-conditioned Qwen reference has been qualified.

**Execution integration:** the existing isolated one-shot `qwen_mask_gpu_qualification.py` detects a `geometry_profile_sha256` in the external bundle, verifies the profile against the exact reviewed field contract, checks its SHA and context-preview SHA, and substitutes the sealed F5.4.1C positive and negative prompts into the **isolated** queue. A profile mismatch blocks the run before any mask upload or GPU submission. The existing F5.4.1B disposable workflow without a geometry profile remains compatible. The managed production graph and governed Candidate 4 correction service are unchanged.

**Independent post-run audit:** the optional `--audit` command validates the original source/mask/context hashes, compares each RGB pixel, records `changed_pixels_inside_mask`, `inside_change_percentage`, and `outside_mask_pixels_identical`; it explicitly reports `recessed_dial_verified: null`. **Any in-mask pixel change is not proof that the dial is recessed.** Human review of shadows, cavity, flush rim, dial top height and shelf continuity remains mandatory. Do not fabricate a semantic acceptance score.

#### Stage A — GitHub pull and static/full regression (no GPU)

```powershell
cd D:\VSCS\video_series_studio
git pull --ff-only origin phase-20.18.2.3.6.3-local-r2v-provider-evaluation
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_qwen_geometry_aware_qualification.py tests/test_cap_qwen_mask_aware_qualification.py tests/test_cap_qwen_mask_gpu_qualification.py tests/test_cap_managed_qwen_correction_job.py tests/test_cap_visual_candidate_regeneration.py
python -m pytest -q
git diff --check
git status --short
```

The most recently **operator-verified** full regression before F5.4.1C was **2,754 passed, 1 skipped**, with Ruff and Mypy clean. New F5.4.1C tests are subject to local verification. Preserve the existing two untracked local files.

#### Stage B — prepare only, using a NEW external run_003

Use the original verified Candidate 4 source. The previous visually reviewed mask rectangle was `895 345 995 415` on the 1392×752 image. It encloses the rotary dial and excludes the three round pushbuttons. Reuse it here to isolate the **prompt/geometry strategy** variable rather than changing geometry and mask simultaneously. **Only prepare if the candidate and accepted geometry have not changed.**

```powershell
$project = "D:\VSCS\B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI"
$source = "D:\VSCS\B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI\Canonical Assets\STORY-PRO-B00D168E43\Images\Visual Candidates\STORY-PRO-B00D168E43_visual_5b25eb7470bc4e09bdbed6558d145831.png"
$bundle = "D:\VSCS_QWEN_F541B_ACCEPTANCE\run_003"
if (Test-Path -LiteralPath $bundle) { throw "run_003 must never be reused or overwritten." }
python -m vscs.application.caps.qwen_geometry_aware_qualification --prepare --project-root "$project" --source "$source" --bundle "$bundle" --roi 895 345 995 415
Get-Content -LiteralPath "$bundle\geometry_intent.json"
Get-Content -LiteralPath "$bundle\qualification_manifest.json"
Start-Process "$bundle\roi_preview.png"
Start-Process "$bundle\geometry_context_preview.png"
```

Expected result: `F541C_GEOMETRY_PREPARED_NO_GPU`. Five standard mask evidence files plus **`geometry_intent.json`** and **`geometry_context_preview.png`** appear in the exclusive external bundle, with hashes. No `execution_reserved.json` or `masked_qwen_output.png` exists. Inspect that the red ROI and close-up include the **dial and local recess mounting area**; do not edit any prepared evidence. If the bundle is wrong, abandon it and use a fresh name.

Run a read-only node/model preflight (requires local ComfyUI running):

```powershell
python -m vscs.application.caps.qwen_mask_gpu_qualification --inspect-nodes-only --project-root "$project" --bundle "$bundle"
```

Expected status: `MASKED_NODES_AND_MODELS_READY_NO_GPU_INFERENCE`. It uploads nothing, reserves nothing and performs no GPU inference. **STOP for operator review and report Stage A/B outcomes; do not yet pass `--confirm-one-gpu-run`.**

#### Stage C — separately consented new GPU test (only after Stage A/B review)

The existing isolated one-shot Qwen runner is reused with `--project-root`, `--bundle`, `--confirm-reviewed-mask`, and `--confirm-one-gpu-run`; unlike Stage B, **this initiates real GPU work**. It must execute only once per new bundle after confirming idle queue and available GPU memory. It binds the SHA-validated geometry intent automatically, saves an exclusive reservation before possibly ambiguous submission, and never registers a CAP Candidate or consumes the governed correction attempt.

After a successful run, `qualification_result.json` contains spatial preservation and a `geometry_audit` with exact changed-pixel count **inside** the mask; a separate manual read-only audit is also supported:

```powershell
python -m vscs.application.caps.qwen_geometry_aware_qualification --audit --bundle "$bundle" --output "$bundle\masked_qwen_output.png"
```

Review the output and original side by side: dial top below the sloping shelf plane, visible inset cavity/flush lip and no protruding pedestal. Inspect the seam at the masked border and three buttons, screen, workstation and ribs. A correct *pixel* audit alone does not meet geometry acceptance.

**Release condition:** Only after separate isolated GPU execution, verified zero changed pixels outside the ROI and visual/semantic success on recessed dial may an engineering proposal for the governed final Attempt 2/2 be considered. F5.4.1C does **not** release it. Do not rerun `run_002`, mutate its evidence or touch Candidate 4's saved review.


#### F5.4.1C — First real geometry-aware masked GPU output (2026-11-12)

The operator submitted one isolated F5.4.1C GPU inference using external `D:\VSCS_QWEN_F541B_ACCEPTANCE\run_003`, the unmodified Candidate 4 source, the **same** 100×70 ROI `(895,345,995,415)` as F5.4.1B, and the sealed geometry-aware intent. The output was inspected visually and separately audited without CAP mutation.

| Evidence | Actual |
| --- | --- |
| Audit status | `PIXEL_PRESERVED_GEOMETRY_REVIEW_REQUIRED` |
| Source SHA-256 | `a998bdc13085fe90f57f346d277d1a0b809f147374257ecc55537b83d86f3eac` |
| Mask SHA-256 | `2f80012eaf2b20c6914b6d53a92b3d884683db91f94ff2a037f79d6ddc11ac13` |
| Composite output SHA-256 | `484c293b41f5e099135c40918df18f9b5bda68fc7a7642a84e0a676697e683ac` |
| Protected pixels outside mask | **1,039,784** |
| Protected pixels changed | **0** |
| Editable pixels | **7,000** |
| Changed pixels inside mask | **6,581 (94.0143%)** |
| Recessed dial automatically verified | `null` |
| Semantic geometry automatically verified | `null` |
| Canon approved | `false` |
| Governed correction attempt consumed | `false` |

**Visual finding:** Compared with the preceding masked result, the original raised knob has been replaced with a dark circular **recess/opening** in the shelf. The three buttons, blue screen, ribbed console and adjacent workstation appear preserved. **However, the rotary dial itself is no longer visibly present inside the well.** The accepted design is a *recessed rotary dial*, not an empty circular aperture. Therefore spatial preservation and cavity formation are evidenced, but full geometry correction **fails**.

**Disposition:** F5.4.1C demonstrated a more substantial and localized geometric change with exact outside-mask preservation. It did **not** satisfy all reviewed design constraints. Preserve the `run_003` reservation, output, graph, source/mask and audit without re-execution or overwrite. The next isolated research question is whether an inset control can be formed **inside the now-present cavity** while keeping its top below the adjacent sloping shelf plane. Do not label the current result as a valid CAP Candidate, modify the existing Candidate 4 record, or unlock its governed final Attempt 2/2. Any subsequent trial requires a **new external disposable bundle**, verified source lineage/ROI and separate GPU consent.



### F5.4.1D — Reusable staged visual geometry correction policy (implementation foundation)

**Product objective:** Do not turn each future image defect into an open-ended model-prompt experiment. Translate the Diagnostic Console evidence into a **general correction engine** with explicit defect types, reusable stage planning, reference/mask provenance, immutable outcomes and per-lineage GPU budget. This phase's first implementation is a **read-only/offline planning policy**; it does not yet automate mask derivation, image generation, semantic verification or CAP integration, and none should be implied as accepted.

**What previous experiments proved:**

- F5.4 governed source-conditioned editing was insufficient: technical, semantic and design consistency scores declined; raised dial persisted.
- F5.4.1B externally isolated masked generation exactly preserved outside-mask pixels (zero modified); dial still raised.
- F5.4.1C externally isolated masked generation also exactly preserved outside-mask pixels while creating a recessed **cavity**; the rotary knob itself disappeared. A black cavity is not a recessed rotary control. **Do not replay a cavity-creation instruction**.

**New reusable implementation:** `src/vscs/application/caps/geometry_correction_policy.py`, exercised by `tests/test_cap_geometry_correction_policy.py`. The defect taxonomy explicitly identifies:
`protruding_instead_of_recessed`, `missing_component`, `incorrect_component_count`, `merged_objects`, `wrong_relative_position`, `incorrect_proportions`, `material_mismatch`, and `unreviewed_detail`.

Each defect has a bounded, deterministic stage order using `establish_geometry`, `reconstruct_component` and `verify_design`. **The observed F5.4.1C output is now a `missing_component` defect**, because the recess exists but the dial is absent. Its next proposed first stage is `reconstruct_component`, *not* another `establish_geometry` pass. This framework can later be used for a missing aircraft antenna, merged vehicle wheels, incorrect control-panel button count or absent interface detail, but no such live capability is claimed yet.

`GeometryRepairPlan` records design requirement, actual discrepancy, source and mask SHA-256s, experiment lineage, bounded stages, explicit review and spatial-preservation decisions, and a **maximum of one new disposable GPU trial** for this investigation. A plan alone always reports `can_request_gpu=False`; it is **not GPU consent**. After an experiment, no stage can advance unless the source/mask hashes match and a human reviewer confirms the stage outcome with zero changed pixels outside the approved mask. Failed review consumes the disposable budget without silently retrying. `write_repair_plan_once` writes exclusive immutable JSON evidence; `inspect_repair_plan` checks the SHA and stage/governance contract. None of this can register a CAP Candidate, approve Canon or spend governed Candidate 4 Attempt 2/2.

**F5.4.1D acceptance gate:** first run all local static checks and full regression; then qualify this general planner with an offline evidence trail from the completed F5.4.1C output, without changing the original source, mask, or `run_003` records. A separate future implementation must bind the vetted run_003 image as a **new experimental source**, construct and review a smaller mask only within the cavity and prepare a source-conditioned inset-dial reconstruction graph. The single proposed fresh disposable GPU trial must preserve the existing well and surrounding console and produce a smaller dial **within** that well, with its top below the surrounding shelf. Record the outcome as a reusable geometry failure/repair case regardless of success; *zero changed outside-mask pixels alone is insufficient*.

**Stop / time-budget rule:** after at most one new disposable reconstruction inference, stop further experiments on this single dial and prioritise using the captured taxonomy, provenance guards and semantic rejection logic elsewhere in VSCS. A failed trial is evidence for model limitations and routing, not permission to spend unlimited inference attempts. Never automatically unlock Candidate 4 final Attempt 2/2.

**Local validation after GitHub pull:**

```powershell
cd D:\VSCS\video_series_studio
git pull --ff-only origin phase-20.18.2.3.6.3-local-r2v-provider-evaluation
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_geometry_correction_policy.py tests/test_cap_qwen_geometry_aware_qualification.py tests/test_cap_qwen_mask_aware_qualification.py tests/test_cap_qwen_mask_gpu_qualification.py
python -m pytest -q
git diff --check
git status --short
```

**Current status:** reusable policy and tests committed. Local acceptance, actual source-bound derived reconstruction, automated model adaptation, interface work, provider inference and generalized production enablement **remain pending**. Preserve `run_001`, `run_002`, `run_003`, both existing local untracked files and Candidate 4 governance.


#### F5.4.1D — Single source-linked inset-dial reconstruction experiment (implementation, validation pending)

The offline `geometry_correction_policy.py` taxonomy and stage guards passed local validation: **2,777 passed, 1 skipped** in full regression, Ruff lint/format clean, mypy **702** files. As directed by the operator, **no more open-ended dial investigation** is allowed. The current state is `missing_component`: the `run_003` Qwen output has the recessed well but no rotary dial. The final isolated trial should *reconstruct the component inside that existing well*, rather than re-cut the cavity.

New `src/vscs/application/caps/qwen_inset_dial_reconstruction.py` prepares a **new external** `run_004` source from the exact `run_003\masked_qwen_output.png`. It **never** copies the source into Canonical Assets. It checks the previous `run_003` manifest, `execution_reserved.json`, completed qualification result, output/source/mask and graph SHA-256s, zero outside-mask changes, no CAP registration and no governed attempt consumption. It rejects external files that are not a completed `run_003`. It then creates a **new binary mask wholly within the previously reviewed 100×70 cavity ROI** and not larger than half its area.

The new external bundle contains original F5.4.1B-compatible evidence (`source.png`, `mask.png`, `roi_preview.png`, `experimental_masked_api.json`, `qualification_manifest.json`) plus immutable `inset_dial_intent.json` and `geometry_repair_plan.json`. The new prompt describes **one low-profile, matte-graphite rotary control inside the already formed cavity**, with the dial top beneath shelf height and the cavity's rim and inner wall left intact. It specifically excludes empty holes, raised knobs, pedestals and duplicating the other three buttons. Only this sealed geometry intent may be bound into the isolated Qwen queue. Existing F5.4.1B/C runs and production flows remain supported without bypassing their existing provenance checks.

The isolated GPU qualification runner `qwen_mask_gpu_qualification.py` has a **narrow, hash-bound exception** to its normal “source must be in active project” rule, solely for this verified `run_003` external result. The `run_004` source and new geometry intent must match the recorded hashes, parent result and immutable repair plan; otherwise both read-only preflight and/or GPU qualification fail closed. The runner still requires explicit **reviewed-mask consent** and **one-GPU-run consent**, records a durable reservation and refuses reexecution. It still does **not** register a CAP Candidate, approve Canon or consume Candidate 4's final Attempt 2/2. The new plan is offline-only and does not itself authorize GPU work.

**Operator sequence (stage A: static and full regression, NO GPU):**

```powershell
cd D:\VSCS\video_series_studio
git pull --ff-only origin phase-20.18.2.3.6.3-local-r2v-provider-evaluation
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_qwen_inset_dial_reconstruction.py tests/test_cap_geometry_correction_policy.py tests/test_cap_qwen_geometry_aware_qualification.py tests/test_cap_qwen_mask_aware_qualification.py tests/test_cap_qwen_mask_gpu_qualification.py
python -m pytest -q
git diff --check
git status --short
```

**Stage B: prepare source-linked external bundle (NO GPU). Only after stage A passes.**

```powershell
$project = "D:\VSCS\B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI"
$previous = "D:\VSCS_QWEN_F541B_ACCEPTANCE\run_003"
$bundle = "D:\VSCS_QWEN_F541B_ACCEPTANCE\run_004"
if (Test-Path -LiteralPath $bundle) { throw "Never overwrite run_004" }
python -m vscs.application.caps.qwen_inset_dial_reconstruction --project-root "$project" --previous-bundle "$previous" --bundle "$bundle" --roi 915 365 974 398
Get-Content -LiteralPath "$bundle\qualification_manifest.json"
Get-Content -LiteralPath "$bundle\inset_dial_intent.json"
Get-Content -LiteralPath "$bundle\geometry_repair_plan.json"
Start-Process "$bundle\roi_preview.png"
```

The example ROI is **provisional**: `(915,365)-(974,398)` is a 59×33 rectangle within the previously approved ROI, estimated to cover the cavity interior. **Do not automatically approve it.** Inspect the full-sized `run_004\roi_preview.png` and revise only by preparing a *different new external bundle* (never editing an existing one). If source/ROI is doubtful or `run_004` is partially created, stop and report. The strict `run_004` filename is a one-shot budget control: this stage intentionally does not offer multiple alternative GPU runs.

**Stage C: read-only ComfyUI compatibility and mask evidence check.**

```powershell
python -m vscs.application.caps.qwen_mask_gpu_qualification --inspect-nodes-only --project-root "$project" --bundle "$bundle"
```

Expected: `MASKED_NODES_AND_MODELS_READY_NO_GPU_INFERENCE` with no reservation, mask upload or GPU run. **Stop here for a reviewed ROI and proof of new source lineage.**

**Stage D: one separately authorised disposable GPU execution (NOT authorized merely by this guide).** Requires idle local ComfyUI, adequate VRAM, validated stages A–C, preserved bundle and explicit operator confirmation. The existing `qwen_mask_gpu_qualification` runner uses `--confirm-reviewed-mask --confirm-one-gpu-run` once. It must never be repeated on `run_004`. On completion, inspect source vs output and its zero outside-mask changed pixels, plus whether an actual smaller dial sits inside the existing recess with no above-surface protrusion. **Stop dial-specific GPU trials after this single attempt even if the control remains incorrect.** Failure becomes a reusable model/correction-limit datum for VSCS.

**Generalization boundary:** the validated defect taxonomy and review/attempt guards can inform future automated Candidate correction, but are not yet wired into the full production Candidate pipeline. The next development priority after this trial is a generic failure-to-strategy router, automatic proposed masks with explicit review, measurable protected-region fidelity, and semantic review specific to accepted design requirements—not more rotary-dial prompting.



#### F5.4.1D — Final isolated source-linked inset dial GPU result (2026-11-12)

**Operator-reported evidence from external `D:\VSCS_QWEN_F541B_ACCEPTANCE\run_004`:** one masked Qwen GPU submission from the sealed F5.4.1C `run_003` cavity image, with new experimental mask `(915,365,974,398)` and immutable `inset_dial_intent.json`. The saved GPU result was posted and visually inspected.

| Field | Actual |
| --- | --- |
| Qualification status | `SPATIAL_PIXEL_PRESERVATION_VERIFIED` |
| ComfyUI prompt ID | `a37e8035-b2e5-4e74-9858-2384a7bb8b88` |
| Elapsed inference | **353.14 seconds** |
| Source SHA-256 (run_003 cavity output) | `484c293b41f5e099135c40918df18f9b5bda68fc7a7642a84e0a676697e683ac` |
| Output SHA-256 | `1fabe61d5d7c2a010021332dad02b6134833614961a64239b46eebb351e631d4` |
| Runtime graph SHA-256 | `3b5e5da61ae655ce8fdd86f18c5061f13b0592046d1601d44c473382132cba27` |
| Mask input | `vscs_f541b_1be5543e7cccac4a8a9d.png` |
| Pixels changed outside mask | **0** |
| Outside-mask pixels identical | `true` |
| Inset dial accepted by machine | `null` |
| Semantic geometry verified | `null` |
| Peak VRAM | Not measured (`null`) |
| CAP Candidate registered | `false` |
| Canon approved | `false` |
| Governed correction attempt consumed | `false` |

**Visual review:** a small circular control is now visibly reconstructed inside the location of the cavity and the three other buttons, display, housing and separate workstation appear preserved. However, close inspection shows a raised-looking grooved sidewall/rim and does **not** establish unambiguously that the control top is beneath the sloping shelf plane with a visible recess wall. This is a **partial component-reconstruction improvement**, **not full geometry acceptance**. The output result correctly leaves `inset_dial_human_geometry_accepted: null`; do not misrepresent the machine's null outcome as approved.

**Engineering disposition / stop rule:** F5.4.1D successfully exercises immutable external parent-image lineage, a reduced reviewed mask, source-conditioned GPU reconstruction and exact outside-mask pixel preservation. It does **not** conclusively meet all accepted geometry constraints. Per operator agreement, **end dial-specific GPU experimentation now** regardless of geometry outcome. Do not rerun or overwrite `run_004` (or earlier runs), do not create `run_005` for this dial, do not approve or register the experimental image, and do not consume or unlock Candidate 4 governed Attempt 2/2.

**What is reusable:** canonical defect categories (`missing_component`, `merged_objects`, `wrong_relative_position`, etc.), defect-to-correction-stage policy, non-destructive source lineage, mask review and preservation, one-shot reservations, limited GPU budgets, and semantic quality gates that check mandatory features individually. **These are verified as discrete experiments and policy code, not yet as a fully integrated automatic production workflow.** Generalization of these components to the VSCS Candidate production lifecycle is the next development objective. Repeating geometry-specific prompting on this dial is not.


### F5.4.2 — Generalized Visual Correction Integration: Stage A, Candidate review-first triage

**Operator disposition (2026-11-12):** The completed isolated F5.4.1D `run_004` output was **visually approved by the operator** as an acceptable representation for the *experimental demonstration*. This approval is recorded as a **human visual finding only**; it is not a retroactive model-semantic PASS, a CAP image registration, Canon approval, MASTER designation, or permission to consume Candidate 4 governed Attempt **2/2**. The source run_001 through run_004 bundles and their provenance remain immutable, and the dial-specific GPU trial series is closed.

**Purpose:** Transfer the reusable lessons to all newly produced VSCS visual Candidates. A single overall semantic score or technical success is not sufficient: every accepted reviewed Draft field must remain an explicit verification obligation, distinct from deferred fields and advisory observations. In F5.4.2 **Stage A**, the Candidate review workflow now exposes this requirement structure and an operator-controlled routing step without an API call, GPU generation or CAP mutation.

**New application service:** `src/vscs/application/caps/general_visual_correction_triage.py`. Given an already evaluated `CandidateQualityResult`, it builds:
- `MandatoryVisualCheck` for **each** accepted `snapshot.accepted_fields`, all initially `REQUIRES_HUMAN_VERIFICATION` irrespective of semantic score, evaluator disposition or absence of a reported violation;
- a separate list of evaluator-identified semantic violations, marked advisory, with no automatic promotion into reviewed requirements;
- an optional **operator-selected** reviewed field, observed failure (12–2000 characters), and a typed defect from the F5.4.1D `GeometryDefect` taxonomy, yielding ordered repair stages from the validated defect policy;
- explicit false values for GPU submission, CAP registration, Canon approval and governed attempt permission. No masks, source edits, model calls, approvals or attempt reservations occur.

**Candidate UI entry:** In the existing **Visual Candidate Quality Review — Advisory** dialog after an actual semantic evaluation, select **F5.4.2 Review General Visual Correction (No Generation)…**. A new read-only/interactive dialog displays the accepted-field verification list and advisory violations, then allows the operator to select one approved field, defect class and textual observed discrepancy. Clicking **Classify and Inspect (No Generation)** produces a **review-first plan**, not a generated Candidate or a saved authoritative correction. The control is disabled if no semantic evaluation is available or no reviewed field exists. If the entered evidence is incomplete, validation warns and refuses the classification.

**Stage A boundary:** This is the first integration slice into the real Candidate review lifecycle. It does **not** yet auto-detect and prove each individual requirement from pixels, infer an accurate object ROI, merge multiple simultaneous defects, persist a governed repair journal, or integrate corrected image output into a controlled Candidate registration. The existing F5.4 final-attempt safeguard remains unchanged. These tasks belong to separately reviewed F5.4.2 Stage B/C work; they must not be claimed complete merely because a human can inspect a typed plan.

**Operator smoke test (after GitHub pull and clean regression):**
1. Open a disposable project with an eligible supplementary Image Candidate and an existing completed semantic evaluation. Use **Review Visual Candidate…** with explicit consent only if no saved result can be opened; no new paid request is needed to inspect an already open saved review.
2. In **Visual Candidate Quality Review — Advisory**, click **F5.4.2 Review General Visual Correction (No Generation)…**.
3. Confirm all accepted Draft fields are listed `REQUIRES_HUMAN_VERIFICATION`. Deferred/unreviewed fields must not appear as mandatory approved design.
4. Select the relevant reviewed field, choose a defect classification (e.g., `missing_component`), enter a specific observed failure, and click **Classify and Inspect (No Generation)**.
5. Verify the resulting stages (e.g., `reconstruct_component → verify_design`) and the message saying no API, generation or approvals are performed. Close the dialog.
6. Verify the Candidate image, report, attempts and CAP state are unchanged. Do not open, reactivate or override Candidate 4's governed final Attempt 2/2.

**Validation:**

```powershell
cd D:\VSCS\video_series_studio
git pull --ff-only origin phase-20.18.2.3.6.3-local-r2v-provider-evaluation
python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src
python -m pytest -q tests/test_cap_general_visual_correction_triage.py tests/test_cap_visual_candidate_quality.py tests/test_cap_geometry_correction_policy.py tests/test_cap_visual_candidate_regeneration.py
python -m pytest -q
git diff --check
git status --short
```

**Status:** New Stage A service, read-only Candidate UI and focused regression cases are committed; Windows static/regression and UI acceptance **pending**. Last operator-verified baseline before F5.4.2 was **2,785 passed, 1 skipped**, Ruff/mypy clean. Keep existing untracked `docs/VSCS_Architecture_Workflow_Audit_2026-10-24.md` and `qwen_f5_preflight_result.json` untouched. Progress to Stage B should focus on structured per-field semantic evidence with explicit unknown/failed statuses and reviewed ROI proposal, before any automated correction queue.


#### F5.4.2 Stage A — operator UI acceptance evidence (2026-11-12)

The operator opened **F5.4.2 — General Visual Correction Review (Advisory)** from the Diagnostic Console's existing Candidate review. The submitted screenshot shows Candidate **4**, four reviewed Draft fields (`components`, `geometry`, `materials`, `scale`) individually marked `REQUIRES_HUMAN_VERIFICATION`, and preserved advisory semantic findings (raised dial, unclear workstation separation, unreviewed details). The operator chose reviewed field `components`, defect `missing_component`, and observation “The visual candidate does not contain the required recessed rotary control.” Selecting **Classify and Inspect (No Generation)** yielded `reconstruct_component -> verify_design` and explicitly displayed no API call, Candidate registration, Canon approval or attempt reservation.

**Disposition:** F5.4.2 **Stage A software and visible UI workflow accepted**: latest verified baseline **2,800 passed, 1 skipped**, Ruff and Mypy clean. UI screenshot establishes successful field display, classification and stage selection; it is not an independent filesystem audit of non-mutation. The review still refers to Candidate 4's saved report, **not** the later visually approved external `run_004` illustration. No retrospective semantic-pass claim, CAP promotion or Candidate 4 Attempt 2/2 release. Stage B should add structured per-requirement visual evidence and review-only spatial proposals, with no generation by default.


## F5.4.2 Stage B, C1 and C2 — controlled visual correction operator guide (2026-11-14)

**Status and authority:** Stage B was accepted on 2026-11-13 following the operator's Candidate 4 non-mutation confirmation. Stage C1 was accepted on 2026-11-13 after the operator inspected the sealed non-executable handoff and confirmed that Candidate 4, the saved report, CAP authority and attempt count were unchanged. **Stage C2 is implementation-complete but awaiting an actual UI mask-preview and non-mutation acceptance test.** The latest Windows regression reported 92 focused tests and 2,829 full-suite tests passing, with one Windows symlink skip. Ruff lint and Mypy (707 source files) passed; final formatting fixes need a post-commit recheck.

### Mandatory development documentation and controlled UI test protocol

For **every new feature or material workflow change**, update this main User Manual **and** `docs/user_manual/README.md` in the same development branch, before requesting operator acceptance. Document the feature's purpose, menu path, prerequisites, exact button labels, inputs, expected UI response, persistent changes, limitations, permissions, stop conditions and verification status. Code-implemented does not mean UI-accepted.

Every UI acceptance response must start **at VSCS launch**, not halfway through a dialog. Supply a reproducible numbered journey containing: current Git branch/commit; working-tree safety; exact startup command; project selection and identity; sidebar/menu navigation; source Candidate and reviewed CAP preflight; permitted/no-cost or explicit-consent API choices; exact controls and representative non-authoritative inputs; expected results after **each** click; screenshots or file hashes to capture; stop/retry criteria; non-mutation audit; exit/cleanup and final operator acceptance. Distinguish UI observations from independently tested side effects. Stop if an expected control is absent, the wrong project/Candidate is active, or a confirmation is misleading.

### C2 preconditions and start-to-finish acceptance — controlled, no generation

**Test identity:** `F5.4.2-C2-UI-01`. Use the existing VSCS project that contains the already reviewed Diagnostic Console CAP (`STORY-PRO-B00D168E43`) and the eligible existing saved Candidate review. The *source Candidate reference ID, image path and SHA-256 must be read from the active application*; never assume the source is Candidate 4 because of earlier screenshots. Candidate 4's final governed Attempt **2/2** stays protected. The closed dial-specific GPU experiments must not be restarted.

1. **Prepare the local software.** Close VSCS before updating. In PowerShell execute:

   ```powershell
   cd D:\VSCS\video_series_studio
   git status --short
   git fetch origin
   git switch phase-f5.4.2-stage-c2-human-reviewed-mask-evidence
   git pull --ff-only origin phase-f5.4.2-stage-c2-human-reviewed-mask-evidence
   git rev-parse --short HEAD
   python -m ruff check .
   python -m ruff format --check --no-cache .
   python -m mypy src
   ```

   Stop for any failed static check or unexpected tracked modifications. Preserve the existing untracked architecture audit and Qwen preflight files. Use the Python virtual environment installed for this repository.

2. **Start VSCS from the repository root.** With `(.venv)` active, run `python -m vscs.main` only if it launches the GUI in your environment; the project's declared installed command is **`vscs`**, from `pyproject.toml`. Preferred command for the installed editable environment:

   ```powershell
   vscs
   ```

   Confirm the main VSCS window appears. If the command is unavailable, **stop and report the error**; do not invent a second executable or change environments during this controlled test.

3. **Verify project before any action.** On VSCS's main window inspect **Dashboard → Active Project** and confirm the expected existing project's path and title. If another project is open, use the application's project-opening control to select the correct existing project and recheck the Dashboard. Do **not** create a new project or modify production Story/CAP records to make this test work. Record the project name and active directory.

4. **Navigate to the Candidate.** Open **Canonical Profiles** in the left navigation, select the Diagnostic Console CAP (`STORY-PRO-B00D168E43`), choose **Edit Selected**, then open the **Canonical Reference Gallery**. Select the eligible **Supplementary Image Candidate** with the previously saved semantic quality review. Record the displayed Candidate ID, role, status and source image path. Do not click Approve, Set as Primary, Generate or any corrective-generation control.

5. **Open an eligible Quality Review dialog without new billing.** The tested F5.4.2 entry is inside **Visual Candidate Quality Review — Advisory**. If it is **already open** from a prior completed report, use that dialog. The existing **Review Visual Candidate…** control starts a *new* evaluation with offline/paid options; it is **not a guaranteed saved-report viewer**. Do not approve a new semantic API request merely to reach C2. If no eligible report dialog is open and there is no verified no-cost way to reopen the saved report, **STOP at this checkpoint**, record the visible navigation/buttons and request a dedicated saved-report reopening control. Do not use **Correct From Saved Review…** to launch correction or consume an attempt.

6. **Enter Stage B.** From **Visual Candidate Quality Review — Advisory**, choose **F5.4.2 Review General Visual Correction (No Generation)…**. Confirm the dialog title, all accepted Draft CAP fields, advisory semantic findings and zero generation authority. If the field list differs from the saved CAP review, stop.

7. **Review each accepted field independently.** For every field choose its name at **Reviewed Draft CAP field**, inspect the source image, and enter the correct **Stage B** status and a specific observation. For one genuinely failed target use `FAILED`, a corresponding defect type and a normalized proposed ROI `x,y,width,height`; press **Inspect Stage B Evidence / ROI (No Generation)**. Only mark other fields `VERIFIED BY OPERATOR` when genuinely satisfied. The progress label should increase to `N of N fields reviewed`. Switch back to a previously reviewed field: its own status, observation, defect and ROI should reappear. If field values are crossed, stop and capture a screenshot. If more than one field fails or any remains unknown, the single-target C1 handoff must block; **never fabricate a pass**.

8. **Inspect C1 handoff.** Re-select the failed target; compare the ROI with the real image, tick **I inspected the ROI against the source image** only when true, then press **Inspect Stage C Governed Handoff (No Generation)**. Confirm the proposal SHA-256, target field, source SHA-256, defect, bounds, correction stages and explicit no-generation statement. This is an in-memory handoff, not saved mask evidence.

9. **Preview C2 editable region.** Press **Preview Stage C2 Editable Region (No Generation)**. A separate dialog titled **C2 Source-bound editable area preview (red overlay)** should show the source image with a red rectangle over only the proposed editable area. The rectangle must cover the actual defect and avoid unnecessary background/canonical detail. **Do not reuse `0.1,0.2,0.3,0.4` simply because it was an example**. If incorrect, close the preview, return to Stage B, enter corrected coordinates, re-inspect Stage B and regenerate the non-executable C1 proposal. Do not confirm or save a wrong region.

10. **Explicitly inspect the mask.** Close the preview. Tick **I reviewed the mask preview against the source image; the white area is editable** only after examining it. Press **Inspect C2 Mask Evidence (No Generation)**. Expect the source-image dimensions, integer pixel bounds, count of proposed editable pixels, mask PNG SHA-256 and explicit statement that this is **not** provider mask capability or protected-pixel proof. Preserve a screenshot and transcribe the displayed mask SHA-256. White means editable and black protected in the stored 8-bit grayscale mask.

11. **Test controlled saving only with an acceptable preview.** Press **Save C2 Mask Evidence (No Generation)**. Expect exactly one new PNG under `Canonical Assets/<asset_id>/.metadata/spatial_masks`, named `c2-...`. The save is an intentional new **evidence artifact**, not modification of Candidate images, quality report, CAP data, Canon/MASTER or attempt counters. Check the output path, file existence, image dimensions and SHA-256 against the displayed values. Repeating **Save** for the same proposal/mask must refuse overwrite. If the preview is not acceptable, do **not** save.

12. **Non-mutation audit.** Compare the original source image SHA-256, saved semantic report, Candidate gallery identity/status, governed attempts and CAP/Canon status before and after the review. Candidate 4's final Attempt 2/2 must remain unchanged. Inspect that there is no ComfyUI submission, API call, image regeneration or Candidate registration. The new mask PNG is the **only permitted intentional write**, plus creating its empty `spatial_masks` directory if absent.

13. **Exit and record evidence.** Close the advisory dialogs and VSCS normally; do not approve or register a Candidate. Record: project/Candidate ID, source SHA-256, chosen field/defect, accepted ROI, C1 proposal hash, mask dimensions/bounds/count/hash, new evidence path, duplicate-save rejection, any warnings, screenshots, and non-mutation confirmation. C2 remains **pending acceptance** until the operator explicitly approves these results.

**Stop immediately** on absent controls, unexpected new billing/generation prompts, stale source hashes, an ROI covering the wrong physical area, a second failed mandatory field, mask dimensions differing from the source, changed CAP authority, modified source Candidate, or a consumed attempt. Do not bypass safeguards using direct file/database edits.

### Current F5.4.2 stage status

| Stage | Status | What is accepted |
|---|---|---|
| A | Operator accepted, 2026-11-12 | Typed, non-executable defect triage |
| B | Operator accepted, 2026-11-13 | Source-bound field evidence and advisory ROI |
| C1 | Operator accepted, 2026-11-13 | Sealed non-executable correction handoff |
| C2 | Code implemented; UI acceptance pending | Proposed mask preview, explicit review, exclusive evidence PNG |
| C3/C4 | Not accepted | Provider mask binding, corrected-Candidate generation |

See also [C2 engineering acceptance contract](../F5_4_2_STAGE_C2_HUMAN_REVIEWED_MASK_EVIDENCE.md). This section is an operator procedure and must be revised if actual UI behavior differs from its tested controls.


### F5.4.2 — Reopen Saved Candidate Review without repeating paid AI analysis (new workflow)

**Feature status: CODE IMPLEMENTED / WINDOWS AND OPERATOR UI ACCEPTANCE PENDING.** This is a separate read-only action, not the existing **Review Visual Candidate…** (which starts a fresh evaluation) and not **Correct From Saved Review…** (which opens the governed regeneration workflow).

**Purpose:** VSCS already saves each technical + consented semantic review as a `*.candidate_quality.json` record under `Canonical Assets/<asset_id>/.metadata/evaluation/`. The new **Open Saved Candidate Review…** control reopens the latest eligible saved semantic report and reconstructs the same **Visual Candidate Quality Review — Advisory** dialog and its **F5.4.2 Review General Visual Correction (No Generation)…** entry. Stage B/C1/C2 can then run **without requesting another OpenAI vision call**, repeating offline scoring, reserving correction attempts or generating an image.

**Provenance gates:** reopening independently reads the current supplementary Candidate via `CandidateQualityReviewService.snapshot()` and requires the saved image SHA-256, source reference ID, role/status, CAP specification and review fingerprints, accepted/deferred fields, continuity and dependency context, image path, quality decision, correction-comparison lineage and technical/semantic report structure to agree. A missing, stale, malformed or technical-only newest review is **blocked**, rather than silently using an older report or automatically incurring a fresh charge. A saved semantic JSON record is not independently cryptographically authenticated against a trusted external signature; this feature checks structural and current-source consistency, not proof against deliberate modification of an otherwise internally consistent report.

**Important distinction:** The **AI semantic analysis is saved and reusable**. Stage B's per-field operator verification states and Stage C1's sealed proposals are still session-local and must be reviewed afresh when reopening the dialog. Future persisted operator finding journals require a separate governed design.

#### Controlled UI test F5.4.2-SAVED-01 — start at VSCS launch

1. **Close VSCS**, confirm the test project's baseline image/report SHA values and current Candidate/attempt state, and use PowerShell to retrieve the feature branch:
   ```powershell
   cd D:\VSCS\video_series_studio
   git status --short
   git fetch origin
   git switch phase-f5.4.2-c2-saved-review-reopen
   git pull --ff-only origin phase-f5.4.2-c2-saved-review-reopen
   git rev-parse --short HEAD
   python -m ruff check .
   python -m ruff format --check --no-cache .
   python -m mypy src
   python -m pytest -q tests/test_cap_visual_candidate_quality.py tests/test_cap_spatial_visual_evidence.py tests/test_cap_governed_visual_correction_handoff.py tests/test_cap_human_reviewed_mask_evidence.py
   python -m pytest -q
   git diff --check
   git status --short
   ```
   Stop if the code or environment fails validation; preserve unrelated untracked files.
2. **Launch VSCS** from the activated `(.venv)` by executing `vscs` in the same PowerShell console. Confirm the desktop window appears; if the command is not installed, stop and report the launch error rather than changing environments mid-test.
3. **Confirm the active project** on **Dashboard → Active Project**. Open the existing appropriate project through the app's project selection controls if necessary and verify its actual absolute project path before continuing. Do not create or modify a CAP to manufacture test eligibility.
4. From the main navigation choose **Canonical Profiles**. Select the already reviewed Diagnostic Console asset (`STORY-PRO-B00D168E43`, if this is still the active test CAP), and click **Edit Selected** to open its CAP editor. Locate the **Canonical Reference Gallery**, select the saved-review supplementary Image Candidate and record its ID, role and file name. Do not assume Candidate 3 or 4 until the live application identifies it.
5. Click **Open Saved Candidate Review…** — **NOT** **Review Visual Candidate…**, **Correct From Saved Review…** or **Record Human Correction…**. **Expected:** The existing **Visual Candidate Quality Review — Advisory** dialog opens without any Yes/No billable-evaluation prompt. It displays the original AI provider/model, semantic score, features, violations, accepted CAP design fields and source SHA-256. Capture a screenshot.
6. In that report select **F5.4.2 Review General Visual Correction (No Generation)…**. **Expected:** Stage B displays all mandatory reviewed Draft CAP fields, and advisory AI findings; controls remain non-executable. Follow the [Stage B/C1/C2 detailed operator procedure](#f542-stage-b-c1-and-c2--controlled-visual-correction-operator-guide-2026-11-14) for review and mask work, recording any warnings. A repeated AI evaluation is **not required**.
7. **Negative test:** if the newest saved review is missing, technical-only or stale, VSCS must show a **Saved Candidate Review Unavailable** warning. It must not offer to charge, generate, approve or silently use an older report. Do not modify any real saved report or source image for this test; use isolated test fixtures for tampering scenarios.
8. **Non-mutation acceptance:** close the report and VSCS normally, then confirm the Candidate source SHA, the saved evaluation bytes, CAP and Canon authority, generation attempt counters and existing file list are unchanged. No OpenAI call, ComfyUI call or new quality-report file should have been created by reopening. Capture any visible issues and give explicit acceptance only after confirming these boundaries.

**Stop conditions:** incorrect project/Candidate, absent button, unexpected new billing prompt, stale-metadata warning, report source hash mismatch, changed CAP status, modified source bytes, new attempt reservation or any generation request. No operator should use paid `Yes` merely to restore C2 context.


### F5.4.2 C2 — Interactive source-image ROI selection (implementation candidate)

**Status: CODE IMPLEMENTED; WINDOWS AND OPERATOR UI ACCEPTANCE PENDING.**

**Purpose:** Replace hand-typed `x,y,width,height` guesses with a direct, visible
rectangle selection on the original Candidate PNG. The Stage B ROI field is now
**read-only**. Press **Select ROI on Source Image (No Generation)** to open a
dedicated full-resolution (100% pixel-space) scrollable view of the saved source
Candidate. Drag from one corner of the desired editable region to the opposite
corner, in either direction. The current pixel bounds and automatically
calculated normalized coordinates appear under the image. Press
**Apply Selected ROI (No Generation)** only after visual inspection, or Cancel
to discard. The selection is a *proposal only*, not a mask or execution consent.

**Safety and precision:**
- The selector verifies the full Candidate PNG bytes against the saved report's
  SHA-256 before displaying the image, and checks the same source bytes again
  immediately before applying the rectangle. A stale or unreadable source
  blocks without applying an ROI.
- Pixels are selected directly on the **original source dimensions**, not
  mapped from the gallery thumbnail or scaled preview. The view scrolls rather
  than resizing the image. Dragging backwards and clamping at image boundaries
  is supported; selections smaller than 2×2 pixels cannot be applied.
- The Stage B ROI field is read-only; normalized values derive from the accepted
  pixel rectangle. Each reviewed CAP field keeps its own prior Stage B evidence.
  Switching fields discards any unapplied selection and invalidates prior C1/C2
  session approvals; it never silently moves one field's ROI into another.
- Clicking **Apply Selected ROI** fills the Stage B ROI display but does **not**
  record a new Stage B review. You must still click
  **Inspect Stage B Evidence / ROI (No Generation)**. That action preserves all
  previously reviewed non-target fields. It invalidates older C1 proposals
  and C2 mask evidence.
- C2 uses integer source pixel edges: the normalization/rasterization path
  snaps tiny floating-point differences near whole-pixel boundaries to prevent
  one-pixel expansion when reconstructing an editable mask.
- There are **no provider calls, inference, new Candidate images, mask file
  writes, CAP changes or attempt reservations** in the selector.

#### Controlled operator acceptance test — F5.4.2-C2-ROI-01

**Preconditions:** Close VSCS before fetching the branch. Existing approved
Stage B/C1 source records are preserved, but **in-memory** field assessments
from the previous running dialog will not persist across a restart.
The real Candidate 4 protected final Attempt 2/2 remains out of scope.

1. Open Windows PowerShell and activate the existing VSCS virtual environment:
   ```powershell
   cd D:\VSCS\video_series_studio
   .\.venv\Scripts\Activate.ps1
   git status --short
   git fetch origin
   git switch phase-f5.4.2-c2-interactive-roi-selection
   git pull --ff-only origin phase-f5.4.2-c2-interactive-roi-selection
   git rev-parse --short HEAD
   python -m ruff check .
   python -m ruff format --check --no-cache .
   python -m mypy src
   python -m pytest -q tests/test_cap_interactive_source_roi.py tests/test_cap_human_reviewed_mask_evidence.py tests/test_cap_spatial_visual_evidence.py tests/test_cap_governed_visual_correction_handoff.py tests/test_cap_visual_candidate_quality.py
   python -m pytest -q
   git diff --check
   git status --short
   ```
   **Stop** on unexpected tracked edits or failed validation; preserve the
   existing unrelated untracked architecture-audit and Qwen-preflight artifacts.

2. From the same activated PowerShell, run **`vscs`** to launch the desktop UI.
   Expected: the main VSCS window appears. Stop if the executable or GUI fails.
3. Navigate to **Dashboard → Active Project** and confirm the original
   disposable test project and actual project path. Do not create a new project
   or invent accepted Draft fields.
4. In the left sidebar select **Canonical Profiles**; select Diagnostic Console
   (asset `STORY-PRO-B00D168E43`) and press **Edit Selected**. In the
   **Canonical Reference Gallery**, select the existing supplementary Candidate
   with a saved semantic review (record ID, status and image filename).
5. Press **Open Saved Candidate Review…**. Expected: the existing
   **Visual Candidate Quality Review — Advisory** appears with the saved AI
   findings, without a billable Yes/No prompt or provider request. **Do not**
   use **Review Visual Candidate… → Yes**.
6. Press **F5.4.2 Review General Visual Correction (No Generation)…**.
   Select the actual failed field, e.g. `components`. Set Stage B status
   `FAILED`, choose the appropriate defect
   `protruding instead of recessed`, and enter specific source-grounded
   evidence. No example ROI should be used.
7. Confirm the normalized ROI entry is **read-only**. Click
   **Select ROI on Source Image (No Generation)**. Expected: a separate
   scrollable source-image window, labelled with the full original dimensions
   (the previously observed PNG is **1392 × 752**, but verify actual dimensions).
8. Scroll to the right-hand rotary dial in the source image; drag a **tight**
   rectangle around the dial and necessary mounting surface. Confirm a red
   region overlay appears and the readout displays source pixel bounds and
   normalized `x,y,width,height`. **Do not encompass the entire console or
   adjacent three buttons unnecessarily.**
9. **Negative test:** press **Cancel** first. Expected: the selector closes and
   Stage B's ROI display is **unchanged**; no Stage B assessment changes.
   Open the selector again, redraw the actual target and press
   **Apply Selected ROI (No Generation)**. Expected: the ROI display shows
   computed normalized values and the assessment remains unchanged until
   the next step.
10. Press **Inspect Stage B Evidence / ROI (No Generation)**. Expected:
    `components: FAILED`, matching observation/defect and new coordinates
    in the advisory Stage B panel. Verify other field states were not modified.
    A selector result is **not a verified mask** and does not complete C1 or C2.
11. To demonstrate field isolation, select `geometry`, verify the previous
    status/observation if reviewed in this session, then return to
    `components`. The component-specific ROI should restore. If the value
    appears on the wrong field, **stop and send a screenshot**.
12. **Stop before clicking Stage C1 and C2 approvals, mask generation, or mask
    save** for this ROI-tool acceptance test. Record source image SHA-256,
    source pixel dimensions, displayed selection bounds and normalized
    coordinates, screenshot of the red selection, and Stage B advisory result.
13. Close dialogs normally and confirm no Candidate file, saved semantic
    report, CAP authority, Canon/MASTER state, attempt counter or new mask
    artifact was modified. **No OpenAI or ComfyUI request** must occur.

**Troubleshooting revision (2026-11-14):** If **Select ROI on Source Image**
appears to do nothing, do not attempt to bypass the selector by changing source
files or hand-editing coordinates. The click handler now reports unexpected
Python/Qt exceptions via an **ROI Selection Failed** warning and logs the
traceback. Close VSCS, pull the latest commit, validate Ruff/Mypy, relaunch
VSCS using `vscs` from the activated PowerShell, reopen the existing saved
semantic review without a provider charge, and repeat the click. Capture the
warning's **exception class and full message** plus any PowerShell traceback.
If the dialog instead opens, verify the actual source image and selection.
Do **not** progress to C1/C2 while the ROI selector fails. This fix does not
claim resolution of an as-yet-unreproduced PySide6 runtime cause.

**PySide6 loader failure and correction (2026-11-14):** The first ROI
operator test did **not** open the selector. The diagnostic update exposed
`ValueError: PySide6.QtGui.QPixmap.loadFromData called with wrong argument
values`, with a huge printed binary PNG argument. The selector has now
been changed to construct a `QPixmap` from the already-hash-verified
source PNG path, then recheck the file's SHA-256 before presenting its pixels;
the source hash is also rechecked when clicking Apply. This avoids the
problematic `loadFromData(raw, b"PNG")` binding. Qt callback diagnostics
no longer print arbitrary exception text, because it may contain image bytes.
Focused regression now includes a guard against use of the in-memory
`loadFromData` overload and rejects invalid PNG content even when its
digest matches. **Code fix committed; Windows static validation and
actual ROI UI success still pending.**

**Controlled retest after code pull:** Close VSCS, pull
`phase-f5.4.2-c2-interactive-roi-selection`, run
`python -m ruff check .`,
`python -m ruff format --check --no-cache .`,
`python -m mypy src`,
`python -m pytest -q tests/test_cap_interactive_source_roi.py`,
and then `python -m pytest -q`. Launch `vscs` from the active virtual
environment; verify Dashboard active project, Canonical Profiles asset,
supplementary Candidate ID, and reopen via **Open Saved Candidate Review…**
without a new billable request. Enter F5.4.2, select `components` with
`FAILED`, then click **Select ROI on Source Image (No Generation)**.
Expect the full-resolution scrollable PNG ROI selector. Capture the dialog
screenshot. If it still fails, capture the **short** error message and
stop; do not continue to C1/C2 or save masks.

**Required evidence:** source-image selector screenshot with exact pixel
bounds and red rectangle; Stage B screenshot after selecting the ROI; results
of Ruff/Mypy/focused and full regression; explicit source/CAP/attempt
non-mutation confirmation.

**Disposition:** Interactive ROI selection remains unaccepted until the
above operator test is completed. After acceptance, resume controlled
Stage C1 and Stage C2 mask inspection with a genuinely reviewed ROI. C2
mask saving and all later C3/C4 generation permissions remain separate gates.


### Formal F5.4.2 Stage C2 and interactive ROI acceptance — 2026-11-15

**Accepted scope:** source-hash-bound, full-resolution rectangle selection;
Stage B field-specific evidence; sealed Stage C1 advisory handoff; Stage C2
red-overlay mask preview; explicit operator review; 8-bit grayscale mask
construction; exclusive evidence storage; and duplicate-save refusal.

**Evidence from the controlled UI test:** the operator reopened the
existing saved Candidate 4 AI assessment without rerunning a paid review.
The accepted Draft CAP fields were reviewed independently. The `components`
field was `FAILED` for a rotary dial `protruding_instead_of_recessed`;
other fields were marked verified by the operator, subject to the actual
visual inspection and ongoing semantic caveats. The interactive ROI
selector opened on the original 1392 x 752 source PNG; its selection
was passed to Stage B, C1 and C2. The C1 sealed plan and C2 red-overlay
preview were observed in the GUI. The reviewer explicitly checked the
C2 mask preview before inspecting and saving evidence.

Two **distinct**, individually traceable masks were saved:
- First rectangle `(900,342)` to `(993,402)`; 5,580 pixels; saved PNG
  SHA-256 `19564b7fe1531d9e803f3ac34d3c239cdb80b24c909da22c6bba9ddcc2af986f`.
- Second rectangle `(898,345)` to `(993,400)`; 5,225 pixels; saved PNG
  SHA-256 `1aa336f61f107ffe58d8331ea89caa6b60ee48ef11c15ea1bbe7d7dfa4dedd15`.

Both saved hashes were compared with PowerShell `Get-FileHash` and matched
their C2 display values. The second save was followed by a duplicate
attempt; VSCS displayed `Stage C2 Save Blocked: Mask evidence already exists;
never overwrite` and refused to overwrite the file. This tests exact
artifact overwrite prevention, **not** cross-ROI deduplication.

On **2026-11-15**, the operator explicitly confirmed that Candidate 4,
its saved AI evaluation, the CAP requirements and authority, Canon/MASTER,
governed attempt counters and production images/registration were not
modified by either C2 review. The two deliberately saved mask evidence
files are the allowed new artifacts. This confirmation is operator-supplied,
not a separately executed filesystem audit.

**Functional regression:** the reported Windows ROI-focused tests passed
(12 tests); full suite `2848 passed, 1 skipped` (symlinks unavailable);
Ruff lint and Mypy on 709 source files passed. A final Ruff
formatting-only fix was committed afterward; no separate Windows
post-formatting validation was supplied.

**Accepted does not mean executable:** C2 masks are not verified as
provider-compatible, and exact outside-mask preservation after actual
inpainting has not been established. Do not run ComfyUI or a paid
provider, consume Candidate 4's protected Attempt 2/2, register
corrected Candidates, or promote CAP/Canon/MASTER under C2 authority.

**Resume-workflow gap to address before C3:** AI semantic reports persist,
but Stage B operator decisions, ROI and C1 proposal remain session-local.
Closing VSCS caused a repeated manual review and a slightly different
second mask. Implement source-hash and CAP-fingerprint-bound human
review-session persistence, governed resumption and explicit mask-version
selection before integrating a live provider. Never select or overwrite
an older mask implicitly. Both existing C2 mask versions must be preserved.

**Formal engineering acceptance evidence:**
[F5.4.2 Stage C2 accepted record](../F5_4_2_STAGE_C2_HUMAN_REVIEWED_MASK_EVIDENCE.md#formal-operator-acceptance-record--2026-11-15).



### F5.4.2 Stage C2.1 — Save and resume human correction reviews

**Status: OPERATOR ACCEPTED — 2026-11-16.**

Previous stages established that the AI semantic report and C2 mask PNG are
saved, but Stage B operator assessments and the C1 correction proposal were
lost when VSCS closed. C2.1 adds controlled, **explicit** saving and
resumption of the full operator review without rerunning a paid semantic
analysis, rediscovering the defect or redrawing the verified ROI.

**New controls in F5.4.2 General Visual Correction Review (Advisory):**

- **Refresh Saved Human Reviews (No Generation)** — list immutable
  review-session JSON versions for the current Candidate.
- **Save Human Review Session (No Generation)** — after clicking
  **Inspect Stage B Evidence / ROI** for the fields, create one new
  `c21-<Candidate ID>-<unique ID>.json` under the Candidate asset's
  `.metadata/human_visual_reviews`. This is intentional persistence,
  not a save of the AI semantic report or change in CAP authority.
  To record the C1 proposal SHA as provenance, inspect the Stage C1
  handoff **before clicking Save**. Each Save creates a new version.
- **Resume Selected Human Review (No Generation)** — choose a saved
  session explicitly. Recheck the current Candidate SHA-256, CAP review
  fingerprints, saved requirements, record digest and Stage B validation
  for every field. Restore reviewed statuses, observations, defects,
  ROI and review progress. Never auto-resume without an operator choice.
- **Find Masks for Current C1 Proposal (No Generation)** — after
  re-inspecting C1, list existing C2 PNG masks. A `CURRENT` mask is
  byte-identical to the current source-bound proposed ROI. A
  `HISTORICAL` mask belongs to an earlier evidence version, and
  its source/ROI compatibility with the current proposal is *not*
  established. No mask is selected or adopted automatically.
- **Inspect Selected Existing Mask (No Generation)** — display its
  filename, digest and match status, without any GPU job, provider
  API, registration, approval, or attempt reservation.

**Safety:** Saved JSON is immutable, source-bound and digested. The
content SHA detects accidental alteration, but is *not* a signature from
an independent trusted signer. The present report's source PNG is
rehashed before save/resume and the CAP review fingerprints are
required to match. The review is replayed through the established
Stage B contract. A restored C1 digest is **evidence only**: the
operator must reinspect the ROI and explicitly issue a fresh C1
handoff. C2 preview/confirmation remains a separate required action.
The Close button, window X and Escape key refuse to close without
a confirmation when inspected Stage B/C1 evidence or current uninspected
form edits are not saved. **Save Human Review Session** refuses to
persist an uninspected edit: press **Inspect Stage B Evidence / ROI**
first. To reliably resume, save and confirm the immutable session
receipt before closing.

**Limitations:** Saving is manual, not automatic. Changing a field
without pressing **Inspect Stage B Evidence / ROI** does not record
the edited value. A crash or forced termination before saving may
discard unsaved entries; normal Close, window X and Escape now display
the unsaved-review confirmation.
C2.1 does **not** automatically turn an old C2 mask into a provider
input; C3/C4 permissions remain closed. Preserve both C2 masks
saved during the 2026-11-15 acceptance test.

#### Controlled restart/resume acceptance — F5.4.2-C2.1-UI-01

1. **Close VSCS first.** In Windows PowerShell, activate the existing
   VSCS `.venv` and switch to the feature branch using the exact
   validation commands in the
   [C2.1 engineering test plan](../F5_4_2_STAGE_C2_1_PERSISTENT_HUMAN_REVIEW.md#windows-validation-commands).
   Run Ruff, Ruff format, Mypy, focused pytest, full pytest, and
   repository status checks. Stop if they fail or show unexpected
   tracked changes. Preserve unrelated untracked audit/preflight files.
2. **Launch VSCS** from `D:\VSCS\video_series_studio` using
   `vscs` in the activated PowerShell window.
   On **Dashboard → Active Project**, confirm the existing
   `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` project and directory.
3. Navigate to **Canonical Profiles**, select the Diagnostic Console
   CAP `STORY-PRO-B00D168E43`, and press **Edit Selected**.
   In the Canonical Reference Gallery select the existing
   supplementary **Candidate 4**. Confirm the source image identity
   before acting.
4. Press **Open Saved Candidate Review…**, not **Review Visual
   Candidate… → Yes**. Verify the original saved technical/AI
   analysis displays with no new paid provider consent.
5. Press **F5.4.2 Review General Visual Correction (No Generation)…**.
   Inspect the C2.1 control group. Review each accepted field against
   the source, enter appropriate evidence and click
   **Inspect Stage B Evidence / ROI** to commit each field. Use
   **Select ROI on Source Image** to check any correction region;
   never assume the previous coordinates are still correct.
6. Once the fields are recorded, select the failed target. Reinspect
   its ROI, check the C1 source-ROI acknowledgement and click
   **Inspect Stage C Governed Handoff (No Generation)**. Confirm
   the expected seal and no-generation restrictions.
7. Click **Save Human Review Session (No Generation)**. Record the
   JSON filename and full path in the assessment panel. Confirm a
   session receipt, not a Candidate-generation message. There must
   be no mask save, CAP authority change or attempt increment.
8. **Close all dialogs, then exit VSCS normally. Relaunch** with
   `vscs`, confirm active project, and repeat steps 3–5 only to
   open the saved AI report and F5.4.2 dialog. Do not repeat the
   manual Stage B assessments.
9. Press **Refresh Saved Human Reviews**, select the exact
   `c21-4-....json` saved in step 7, and click
   **Resume Selected Human Review (No Generation)**.
   Expected: statuses, notes, defect, ROI and progress restore,
   with the previously recorded C1 digest displayed. All C1/C2
   review acknowledgement checkboxes must be **unchecked**.
10. Switch between two fields and back. Confirm each independently
    restores its own recorded values. Reinspect the source ROI,
    check the C1 acknowledgement and click the governed C1
    inspection again. Confirm its newly computed digest agrees
    with the saved C1 provenance. Do **not** generate an image.
11. Press **Find Masks for Current C1 Proposal (No Generation)**.
    The existing two saved C2 masks should be displayed with clear
    `CURRENT`/`HISTORICAL` distinction where appropriate.
    No mask should be implicitly selected. Explicitly choose one
    and click **Inspect Selected Existing Mask**; confirm hash
    and match status without writing or running ComfyUI.
12. **Non-mutation acceptance:** compare the original source-image
    SHA, saved AI evaluation, CAP/Canon/MASTER, Candidate gallery and
    governed attempt count. They must remain unchanged. The only
    new artifact is the deliberately saved C2.1 JSON record.
    Preserve previous C2 mask PNG files. Screenshot the saved
    receipt, restored field evidence and mask-version list.
13. Close VSCS and explicitly confirm acceptance only if the
    controlled restart, resume and non-mutation checks pass.

**Negative tests:** Stale Candidate SHA, changed CAP review
fingerprint, truncated/tampered saved JSON, unsupported evidence
status, forged production-authority switch, missing ROI and invalid
mask should block. Use isolated regression fixtures only; never edit
the real Candidate 4 image or accepted semantic report to perform
negative testing.

The separate [C2.1 acceptance record](../F5_4_2_STAGE_C2_1_PERSISTENT_HUMAN_REVIEW.md#formal-operator-acceptance-record--2026-11-16)
documents the verified Windows regressions, restart/resume screenshots,
matching C1 SHA-256 and operator-confirmed non-mutation. C2.1 is
formally accepted for evidence persistence and inspection only.
Provider execution, Candidate registration and CAP/Canon/MASTER
promotion remain blocked until independent C3/C4 acceptance.


#### C2.1 accepted UI result — 2026-11-16

**Windows code-quality and regression:** Ruff lint passed, Ruff
formatting passed (1,692 files already formatted), Mypy passed
(710 source files), focused regression 73 passed, full regression
2,857 passed and 1 skipped (Windows symlink limitation). No tracked
changes were left locally; two unrelated untracked files remained
untouched.

**Human evidence:** The Diagnostic Console Candidate 4 saved AI review
was reopened with no new paid assessment. Four accepted fields were
independently assessed and recorded. The failed `components` field
identified the rotary dial protruding instead of recessed and bound
its normalized source ROI to
`0.64798851,0.45478723,0.06178161,0.07446809`.
The inspected sealed C1 proposal digest was
`76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`.

The operator saved the immutable review file
`c21-4-d1aafcc27b2d4e098d835702542261c8.json`,
closed VSCS normally, restarted VSCS, reopened the **saved**
Candidate quality review and explicitly resumed the same C2.1
session. The screenshot confirmed `4 of 4 fields reviewed`,
original observations/statuses and exact source ROI restored.
Both C1/C2 acknowledgements were unchecked after resumption.

After fresh operator ROI confirmation, C1 inspection regenerated
the **same** digest, as explicitly confirmed by the operator.
The existing C2 mask chooser listed two `HISTORICAL` versions,
without selecting either for execution. The operator explicitly
inspected the historical mask SHA-256
`1aa336f61f107ffe58d8331ea89caa6b60ee48ef11c15ea1bbe7d7dfa4dedd15`,
with 5,225 proposed editable pixels and an advisory-only
non-compatible status.

The operator explicitly confirmed Candidate 4 image and metadata,
saved AI review, accepted CAP authority, Canon/MASTER, gallery
registration and governed attempt counter were unchanged.
The saved human-review JSON was the only intended new artifact.
This is operator confirmation, not an independent filesystem audit.

**Disposition:** C2.1 accepted and closed for the implemented
review-session persistence workflow. Neither a saved C1 digest
nor a historical mask grants generation rights. C3 mask-provider
capability validation and C4 controlled corrected-Candidate
production are independent gated phases. Candidate 4 governed
final Attempt 2/2 remains protected.


### F5.4.2 Stage C3 — Local provider-mask compatibility and controlled dry-run

**Status: OPERATOR ACCEPTED 2026-11-16 — DIAGNOSTIC ONLY. NO GPU / IMAGE GENERATION / PAID API.**

Stage C3 builds on the accepted C2.1 persisted Stage B/C1 sessions
and preserved C2 mask files. It introduces two separate controls within
**F5.4.2 — General Visual Correction Review (Advisory)**:

- **Inspect C3 Offline Provider Mask Dry-Run (No Generation)**:
  reads the current C1 proposal, selected C2 mask and unchanged
  managed Qwen graph. It checks source SHA-256 and mask provenance,
  then inspects the separate experimental F5.4.1B
  `LoadImageMask -> SetLatentNoiseMask -> ImageCompositeMasked`
  graph topology **in memory**. No ComfyUI contact or filesystem
  write is performed.
- **Probe Local ComfyUI C3 Node Schemas (GET Only)**:
  requires a Yes/No operator confirmation, then optionally
  calls loopback `GET /object_info` and `GET /system_stats`
  on `http://127.0.0.1:8188`. This checks only whether the
  three required mask node classes and declared inputs exist,
  and reads reported total GPU VRAM. It never calls
  `POST /prompt` or starts GPU inference.

**Important compatibility finding:** The current managed XCIC
Qwen derived-reference workflow is **not** a governed C2
mask-capable provider. Its correction-job builder rejects a
non-null mask path. The F5.4.1B derived graph demonstrates only
the intended wiring, not working real-world mask semantics.
Neither this phase nor the optional GET-only node report can
establish exact protected-pixel preservation, runtime node
behavior, Qwen model GPU fit, or approval readiness.
**No C3 report authorizes execution.**

**Existing Diagnostic Console masks:** The C2 masks with SHA-256
prefixes `19564b7f` (5,580 pixels) and `1aa336f6`
(5,225 pixels) are historically saved evidence. Relative to
the accepted C2.1 ROI `0.64798851,0.45478723,0.06178161,0.07446809`,
both are `HISTORICAL`, **not eligible as current C1 masks**.
Inspecting either must show a compatibility blocker. Do not
create or save a replacement merely for this diagnostic test.

#### F5.4.2-C3-UI-01 — exact operator test steps

1. Close VSCS and activate the existing `.venv` in PowerShell
   from `D:\VSCS\video_series_studio`. Fetch and switch to
   `phase-f5.4.2-c3-provider-mask-dry-run`, pull, then run
   Ruff, Ruff formatting, Mypy, focused/full pytest and git
   integrity checks in the
   [C3 engineering acceptance plan](../F5_4_2_STAGE_C3_MASK_PROVIDER_DRY_RUN.md#windows-verification-commands).
2. Start VSCS with `vscs`. On **Dashboard → Active Project**
   confirm `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`.
3. Navigate to **Canonical Profiles → Diagnostic Console →
   Edit Selected → Canonical Reference Gallery**. Select
   **Candidate 4** and click **Open Saved Candidate Review…**
   (do not use **Review Visual Candidate… → Yes**, which may
   perform another paid AI review).
4. Click **F5.4.2 Review General Visual Correction (No
   Generation)…**. Choose saved C2.1 session
   `c21-4-d1aafcc27b2d4e098d835702542261c8.json`,
   then click **Resume Selected Human Review (No Generation)**.
   Confirm all four fields are restored and C1/C2 operator
   acknowledgements are unchecked.
5. Select `components`, visually verify its source-image ROI,
   check the C1 ROI acknowledgment and press
   **Inspect Stage C Governed Handoff (No Generation)**.
   Ensure its digest is
   `76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`.
6. Click **Find Masks for Current C1 Proposal (No Generation)**;
   both previously saved C2 masks should be `HISTORICAL`.
   Explicitly select one. Click **Inspect C3 Offline Provider
   Mask Dry-Run (No Generation)** and screenshot the
   diagnostic. Expected: no HTTP requests, no writes,
   selected mask not current, managed Qwen contract blocked,
   derived mask topology inspected when available,
   all execution permissions false.
7. Click **Probe Local ComfyUI C3 Node Schemas (GET Only)**.
   Confirm the notice explains local GET-only requests.
   Test **No** first (cancels); optionally test **Yes**
   with ComfyUI running to inspect node names, input
   contracts and GPU inventory. A successful GET does
   **not** imply provider mask support or GPU readiness.
8. Verify no Candidate 4 image/metadata change, no alteration
   to saved AI review, CAP/Canon/MASTER, C2 mask files,
   C2.1 saved JSON, gallery registration, attempt counters
   or ComfyUI queue. **Do not** create a new C2 mask,
   stage an image, launch generation or perform C4 actions.
9. Capture screenshots, command outputs and explicit
   non-mutation confirmation. This controlled workflow was
   operator-accepted as diagnostic-only on 2026-11-16.
   Revalidate separately if production implementation changes.

See [C3 engineering contract](../F5_4_2_STAGE_C3_MASK_PROVIDER_DRY_RUN.md).
C4 controlled production, mask use in GPU inference,
protected-pixel proof and Candidate/Canon promotion are
separate unimplemented, unauthorized steps.


#### F5.4.2 C3 formal operator acceptance — 2026-11-16

**Accepted scope:** in-memory offline Qwen mask graph analysis,
source/C1/mask SHA-256 and historical-mask classification,
and optional local ComfyUI `GET /object_info` plus
`GET /system_stats` capability probing with explicit consent.
This is a read-only diagnostic gate, not verified masked generation.

**Windows validation:** Ruff lint passed, Ruff format check
passed (`1,695 files already formatted`), Mypy passed for
711 source files, 43 focused tests passed and 2,862 full
tests passed with one Windows directory-symlink skip.
`git diff --check` was clean. The two pre-existing
untracked architecture-audit/preflight files remained untouched.

**UI test:** The Diagnostic Console Candidate 4 saved review
and C2.1 human session were successfully reopened.
The reviewed C1 proposal SHA-256 was
`76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`,
with normalized ROI
`0.64798851,0.45478723,0.06178161,0.07446809`.
The selected existing C2 mask beginning `1aa336f6`
remained marked `HISTORICAL`, not bound to this C1.

The offline C3 diagnostic produced both graph SHA-256
fingerprints and showed topology inspected with
`Loopback GET probe used: False`, without generating
or writing any output. The opt-in GET-only local
ComfyUI check subsequently returned `Loopback GET probe
used: True`, detecting `LoadImageMask`,
`SetLatentNoiseMask` and `ImageCompositeMasked`,
plus the RTX 5060 Ti GPU with approximately 15.9 GiB
**total**, not currently available, VRAM.

The operator **explicitly confirmed** that Candidate 4,
its saved AI report, both C2 mask PNGs, the C2.1 JSON,
CAP requirements and authority, Canon/MASTER, gallery
registration and governed attempt counter all remained
unchanged. No generation job or correction output was
created. These are operator-supplied confirmation and
screenshots; they are not a separate filesystem audit.

**Disallowed conclusions:** The node inventory does not
prove mask binding, proper mask polarity, actual
inpainting, hardware inference fit, or exact preservation
outside the edit ROI. The managed Qwen workflow still
rejects a governed mask input; C4 execution, candidate
registration, protected Attempt 2/2 and CAP/Canon promotion
remain locked.

See the [full C3 engineering acceptance record](../F5_4_2_STAGE_C3_MASK_PROVIDER_DRY_RUN.md#formal-operator-acceptance-record--2026-11-16).


### F5.4.2 Stage C4A — Mask-capable provider preparation and protected-pixel audit

**Status: OPERATOR ACCEPTED — 2026-11-17, OFFLINE PREPARATION ONLY.
NO GENERATED IMAGE OR GOVERNED ATTEMPT ALLOWED.**

Stage C4A is an engineering preparation gate, **not** a live C4
masked-edit provider. It uses the existing accepted C1 proposal and
C2/C2.1 mask provenance, explicitly preserves the Stage C3
finding that managed XCIC Qwen cannot yet consume a governed C2
mask, and inspects the separate experimental F5.4.1B mask graph
*without running it*.

**New F5.4.2 dialog controls:**

- **Inspect C4A Mask Provider Contract (No Generation)**:
  verify the unchanged source PNG SHA-256, accepted CAP fields,
  sealed C1 SHA-256, explicitly chosen existing C2 mask, and
  trusted managed/derived graph evidence. Display a SHA-sealed,
  non-executable report; a HISTORICAL mask remains a blocker.
  Never stage source/mask files or use ComfyUI.
- **Acknowledge C4A Preparation Review (Not Execution Consent)**:
  uses the **Review phrase** text field in the **Stage C4A matrix**
  immediately beside the button, rather than a separate modal input.
  Enter exactly `REVIEW ONLY`. The adjacent **C4A review status**
  label shows whether the acknowledgement was blocked or accepted;
  the assessment panel displays the in-memory receipt on success.
  The button revalidates the underlying preparation; it creates
  **no provider job, saved consent, attempt reservation or
  corrected Candidate**. The phrase is **not** execution consent
  or paid API approval.

**Pixel audit design:** `audit_external_masked_result` is an
offline inspection tool for an *already existing* disposable
PNG outside the active VSCS project. It accepts only an
exact current-C1-bound C2 mask and equal-sized RGB source/output
images and binary L mask. It counts changed RGB pixels in the
black protected region, where even one change fails the
protected-pixel comparison. A zero count is an exact-pixel
equality check, **not** proof that a model generated a correct
edit, semantic field requirements were satisfied, or any
governed attempt can be booked. The feature does not
write files or run GPU inference.

**Known Diagnostic Console baseline:** The stored human review
`c21-4-d1aafcc27b2d4e098d835702542261c8.json` has
`components` FAILED with the operator-reviewed ROI
`0.64798851,0.45478723,0.06178161,0.07446809`
and original sealed C1 digest
`76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`.
Both original C2 masks are **HISTORICAL** for this ROI.
C4A may inspect either mask but must not call it current
or silently save a replacement. The user must not consume
Candidate 4's protected final Attempt 2/2.

#### C4A-UI-01 — complete controlled operator procedure

1. Exit VSCS. In `D:\VSCS\video_series_studio` with the
   existing `(.venv)` active, fetch and switch to
   `phase-f5.4.2-c4a-mask-provider-contract-preparation`.
   Pull and run the static, focused and full regressions
   given in the
   [C4A engineering contract](../F5_4_2_STAGE_C4A_MASK_PROVIDER_CONTRACT.md#windows-regression-commands).
   Stop for any Ruff, Mypy, pytest or unexpected tracked
   Git changes. Preserve the two unrelated untracked
   audit/preflight files.
2. Start VSCS using `vscs` from the activated environment.
   Under **Dashboard → Active Project**, confirm the existing
   `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI` project.
3. Open **Canonical Profiles**, select Diagnostic Console
   `STORY-PRO-B00D168E43`, choose **Edit Selected**,
   open **Canonical Reference Gallery**, and select
   **Candidate 4**.
4. Click **Open Saved Candidate Review…**, **not** the
   paid re-evaluation button. From the saved report
   click **F5.4.2 Review General Visual Correction
   (No Generation)…**.
5. Select the saved C2.1 human-review JSON above, click
   **Resume Selected Human Review (No Generation)**,
   and confirm all four fields, the existing defect/ROI
   and unchecked C1/C2 confirmations.
6. With the `components` field selected, visually
   reinspect the source-image ROI, check the C1
   ROI acknowledgement and click **Inspect Stage C
   Governed Handoff (No Generation)**. Compare the
   displayed C1 digest with the original.
7. Click **Find Masks for Current C1 Proposal**;
   both C2 PNGs must show HISTORICAL status.
   Explicitly select one of these historical masks.
   Click **Inspect C4A Mask Provider Contract
   (No Generation)**. Verify that provider execution,
   mask compatibility and Candidate registration
   remain unauthorized, with a historical-mask blocker.
8. In **Stage C4A**, enter `GENERATE` into the
   **Review phrase** field next to **Acknowledge C4A
   Preparation Review (Not Execution Consent)**.
   Click the button and confirm the inline status
   says **BLOCKED**, with a warning, and no receipt.
   Replace the text with exactly `REVIEW ONLY`,
   click the button again, and confirm the inline
   status reads **REVIEW ACKNOWLEDGED — NO GENERATION**
   and the assessment panel shows an in-memory
   receipt. There must be no ComfyUI, GPU, paid
   provider, output or attempt.
9. Use **isolated Python tests**, not Candidate 4,
   to verify an external synthetic PNG comparison:
   one changed editable pixel leaves the protected
   region intact; a single changed protected pixel
   is correctly detected. Do not write a test image
   into the accepted CAP project.
10. Verify Candidate 4 image/metadata, saved AI
    evaluation, original C2 PNG SHA-256s, C2.1 JSON,
    CAP/Canon/MASTER authority, Candidate gallery
    and governed attempt counter remained unchanged.
    Capture the report and operator confirmation
    before formally accepting **C4A preparation only**.

The full [C4A engineering specification](../F5_4_2_STAGE_C4A_MASK_PROVIDER_CONTRACT.md)
lists the **separate future requirements** for real
mask-capable provider runtime, GPU/VRAM tests,
one-use production consent, safe attempt reservation,
protected-pixel verification after live output and
operator-reviewed Candidate registration. **C4 generation
is still prohibited until those gates are independently
accepted.**


### F5.4.2 — Compact review matrix layout (UI refinement)

**Status: OPERATOR ACCEPTED — 2026-11-17, PRESENTATION ONLY.**

The advisory General Visual Correction Review screen uses labeled
matrix groups rather than a single long column of buttons. Field
selection and defect classification appear with their corresponding
inspection action; Stage B status and ROI selection share a local
matrix; C1/C2 acknowledgement and action controls remain together.
Saved C2.1 session and existing-mask dropdowns sit in their
respective groups with Refresh, Save/Resume, Find/Inspect actions.
C3's offline/GET-only diagnostics and C4A's contract/review-only
actions each have their own adjacent rows below the shared
mask-version selection.

**No workflow permissions or saved evidence changed.** This is
a PySide6 layout refactor, not a mask provider integration or
new consent pathway. Existing button `objectName` values, signals,
state validation and source/CAP boundary checks remain the same.

#### Controlled operator acceptance — F5.4.2-MATRIX-UI-01

1. Exit VSCS. From an activated `(.venv)` in
   `D:\VSCS\video_series_studio`, fetch and switch
   to `phase-f5.4.2-c4a-review-matrix-layout`, pull
   and run Ruff lint, Ruff formatting check, Mypy,
   focused matrix/C4A/C3/C2.1 tests and full pytest.
   Exact commands are in the
   [matrix engineering acceptance plan](../F5_4_2_REVIEW_MATRIX_UI_REFINEMENT.md#windows-validation).
   Preserve unrelated untracked audit/preflight files.
2. Launch `vscs`. Confirm **Dashboard → Active Project**
   is `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`.
3. Navigate to **Canonical Profiles → Diagnostic Console →
   Edit Selected → Canonical Reference Gallery** and select
   **Candidate 4**.
4. Open **Open Saved Candidate Review…**, not the action
   that runs a new paid AI evaluation. Click
   **F5.4.2 Review General Visual Correction (No
   Generation)…**.
5. Confirm the Finding/Classification, Stage B,
   Stage C1, Stage C2, C2.1 Sessions, C2.1 Masks,
   Stage C3 and Stage C4A matrix groups are
   visible in workflow order and can be reached
   by scrolling. Verify dropdowns are directly
   beside their applicable buttons and no
   controls are clipped.
6. In the **C2.1 Sessions** group, select the existing
   `c21-4-d1aafcc27b2d4e098d835702542261c8.json`.
   Click **Resume Selected Human Review** in the
   same group. Confirm all four reviewed fields
   and previously selected components ROI
   `0.64798851,0.45478723,0.06178161,0.07446809`
   are restored, with C1/C2 confirmations reset.
7. After visually reinspecting the original image,
   confirm the C1 handoff still yields
   `76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`.
8. In **C2.1 Masks**, click Find, verify both
   saved masks show HISTORICAL, select one
   deliberately and click **Inspect Selected
   Existing Mask**. No generation or mask write.
9. Verify the C3 and C4A group actions remain
   accessible. Resize the dialog to ensure
   the stage matrices remain usable, and
   screenshot the upper/lower sections.
10. Confirm no Candidate 4 image/metadata,
    saved AI evaluation, C2 PNGs, C2.1 JSON,
    CAP/Canon/MASTER, gallery or attempt counter
    changed, and no output or job was created.
    The operator must explicitly accept this
    presentation refactor after validation.

See [F5.4.2 matrix UI engineering acceptance](../F5_4_2_REVIEW_MATRIX_UI_REFINEMENT.md).
C4A remains preparation-only and actual masked
correction remains unauthorized.


#### F5.4.2 C4A — Inline review acknowledgement usability correction (2026-11-17)

During C4A operator acceptance on the stage-matrix layout,
the operator clicked **Acknowledge C4A Preparation Review**
but observed no visible result. The previously implemented
static `QInputDialog.getText` interaction was replaced
with an always-visible **Review phrase** `QLineEdit`,
directly next to the C4A acknowledgement button,
and a named `stageC4AReviewStatus` status label.

The acknowledgement handler now shows an explicit failure
when preparation is absent, stale or the phrase is not
exactly `REVIEW ONLY`, and an explicit in-memory success
receipt for a correctly acknowledged review. This is
UI-only feedback: the underlying C4A model contract
still refuses execution, attempt reservation and Candidate
registration. Re-run the C4A acceptance checkpoint after
updating the branch; no image generation is required.

#### C4A and matrix layout — operator acceptance result (2026-11-17)

**C4A preparation and the new stage-matrix layout are formally
operator accepted within their limited, non-executable scope.**
On Windows, the operator reported Ruff lint **passed**,
Ruff formatting **1,700 files formatted**, Mypy **712
source files clean**, focused matrix/C4A regression
**9 passed**, full suite **2,871 passed, 1 skipped**
(Windows symlink limitation) and `git diff --check` clean.
The two existing untracked audit/preflight files were
left untouched.

The screenshots demonstrated stage groups from Finding
and Stage B through C1, C2, C2.1 Sessions/Masks, C3 and
C4A, with dropdowns adjacent to their relevant actions.
The operator restored the immutable C2.1 review
`c21-4-d1aafcc27b2d4e098d835702542261c8.json`
to **4 of 4 fields**, including the
`components` discrepancy and normalized ROI
`0.64798851,0.45478723,0.06178161,0.07446809`.
Neither C1 nor C2 acknowledgement remained checked
after loading the session.

After fresh source ROI inspection, the C1 SHA-256
remained
`76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`.
The C4A offline report correctly classified
the selected `1aa336f6...` C2 mask as **HISTORICAL**
and not bound to current C1; managed Qwen
mask compatibility, live inference, protected-pixel
preservation and GPU readiness remained unverified
or blocked.

An original C4A modal acknowledgement produced no
visible response for the operator. The revised
in-matrix **Review phrase** and status label
correctly rejected an invalid entry with
`Type REVIEW ONLY to acknowledge C4A non-execution`.
Entering exactly `REVIEW ONLY` subsequently
displayed **REVIEW ACKNOWLEDGED — NO GENERATION**,
with an explicit notice that no provider job,
registration or attempt reservation occurred.

The operator explicitly confirmed that Candidate 4
image/metadata, saved AI report, both C2 mask PNGs,
saved C2.1 JSON, accepted CAP requirements/authority,
Canon/MASTER, gallery registration and governed
attempt count remained unchanged throughout acceptance,
and **no ComfyUI generation job, correction image,
paid AI evaluation or attempt reservation occurred**.
This is an operator attestation, not an independent
filesystem audit.

**Acceptance scope:** C4A offline contract preparation,
non-executing review acknowledgement, and the
matrix-layout usability change only. The mask
provider has not been qualified for live execution.
No protected Attempt 2/2 was consumed or unlocked.
Real C4 masked correction, GPU inference and
automatic Candidate/Canon promotion remain forbidden.

For full evidence see
[C4A formal acceptance](../F5_4_2_STAGE_C4A_MASK_PROVIDER_CONTRACT.md#formal-c4a-operator-acceptance--2026-11-17)
and
[Matrix UI formal acceptance](../F5_4_2_REVIEW_MATRIX_UI_REFINEMENT.md#formal-layout-acceptance--2026-11-17).


### Planned: H3-MF1 Multi-Frame Reference Video Qualification (NO NEW UI)

**Backlog entry recorded 2026-11-17; NOT IMPLEMENTED OR ACCEPTED.**

The user-supplied `video_minimax_h3_multiframe_reference_VSCS(1).json`
contains 41 ComfyUI editor-format nodes and 53 links,
with a MiniMax H3 reference input and three additional
frame guides at 1.5, 3.0 and 5.0 seconds.
It is not a production-safe VSCS API graph in its
current form: the prompt references unbound numbered
`<Picture 2>`–`<Picture 4>` identities, Picture 1
lacks explicit frame-zero guidance, the final guide is
near the end of a 124-frame clip, and seed handling is
nondeterministic. Actual 15–20-second reliability,
16 GiB GPU memory demand and guide-fidelity output
are not yet qualified.

**Deferred H3-MF1** work, to resume only after C4B and the complete image-correction acceptance, is offline import/schema,
semantic-reference vs timed-guide validation, source
and CAP/Shot-boundary provenance, safe frame-grid
calculations, deterministic API graph compilation,
negative tests, and comparison with existing H3
production authority. **No button or feature is
available to operators yet. Do not import and run
the attached graph as a governed production Shot.**
No ComfyUI `POST /prompt`, GPU inference, paid AI
calls, GeneratedMedia registration or modifications
to approved project state are authorized by this entry.

Following separate approvals, **H3-MF2** would run an
isolated fixed-seed GPU A/B trial, **MF3** would
qualify continuity/QC, and **MF4** would integrate
an accepted provider mode into ProductionTask,
GeneratedMedia and human approval workflows.
For the complete correction list, acceptance gates
and source hash see
[H3-MF workflow assessment](../PHASE_20_H3_MF_MULTIFRAME_REFERENCE_WORKFLOW_ASSESSMENT.md)
and [issue #52](https://github.com/npayne10/video_series_studio/issues/52).


### F5.4.2 Stage C4B.1 — Isolated Qwen mask-provider qualification (offline)

**Status: OPERATOR ACCEPTED — 2026-11-17, NON-EXECUTING OFFLINE/GET-ONLY SCOPE.**
This is the next development step after the accepted C4A preparation.
It is **not** permission to run a masked Qwen edit, spend a
correction attempt, or register an image.

The F5.4.2 General Visual Correction Review dialog contains a new
**Stage C4B — isolated Qwen provider (offline only)** matrix with:

- **Inspect C4B Isolated Mask Graph (No Generation)**:
  validates a *CURRENT* saved C2 mask against the currently
  sealed C1 proposal, inspects the reviewed Qwen model route,
  and constructs a SHA-sealed **standalone API graph in memory**.
  The graph uses `LoadImage`, `LoadImageMask`,
  `SetLatentNoiseMask`, and a final
  `ImageCompositeMasked` operation. To address the
  existing Qwen source-scaling problem, its **latent mask**
  follows the processed source dimensions, while the
  decoded image is resized to the original source dimensions
  and composited against the original source using the
  **original** mask. These nodes have **not yet been proven
  to perform correctly on the local ComfyUI runtime**.
  A missing/HISTORICAL mask yields a visible **BLOCKED**
  result. No input staging, POST or output occurs.
- **Probe C4B Local Mask Nodes (GET Only)**:
  with an explicit Yes/No confirmation (No default), uses
  local ComfyUI `GET /object_info` and
  `GET /system_stats` only. Reports the presence
  of nine required core/mask node classes, their input
  schemas, and the GPU total/free memory where reported.
  Available node names alone **never grant execution**.

The new backend `inspect_c4b_node_schemas()` checks the
compiled full graph's expected input names against a
supplied live schema. The current stage retains fixed
20-step, non-LoRA Qwen inference settings as an
unexecuted **design proposal**, not a production setting.

**Critical output isolation:** The compiled graph contains
the standard `SaveImage` node. Its filename prefix is
not an output-directory safeguard. Before any future
GPU test, a separately authorized, disposable-only
ComfyUI process must be launched with dedicated
input/temp/output directories and a separate port.
**Never submit this graph to your normal ComfyUI server.**

#### C4B-UI-01 — complete operator acceptance steps

1. Close VSCS. From the activated `(.venv)` at
   `D:\VSCS\video_series_studio`, fetch and switch
   to branch
   `phase-f5.4.2-c4b-isolated-mask-provider-qualification`.
   Pull, then run Ruff lint, Ruff formatting check,
   Mypy, focused C4B/C4A/C3/C2.1/visual matrix
   regression, full pytest, diff and status checks.
   The exact commands appear in
   [C4B engineering acceptance](../F5_4_2_STAGE_C4B_ISOLATED_MASK_PROVIDER_QUALIFICATION.md#windows-validation).
   The existing unrelated audit/preflight untracked files
   must remain untouched.
2. Start VSCS with `vscs`. Verify
   **Dashboard → Active Project** is
   `B5_22_DISPOSABLE_CAP_ACCEPTANCE_UI`.
3. Open **Canonical Profiles → Diagnostic Console →
   Edit Selected → Canonical Reference Gallery**.
   Select **Candidate 4**.
   Click **Open Saved Candidate Review…**,
   not the paid **Review Visual Candidate… → Yes** action.
4. Click **F5.4.2 Review General Visual Correction
   (No Generation)…**. Under **C2.1 Persistent Human
   Review Sessions**, select
   `c21-4-d1aafcc27b2d4e098d835702542261c8.json`
   and click **Resume Selected Human Review**.
   Confirm four of four reviewed fields, the
   `components` FAIL, and ROI
   `0.64798851,0.45478723,0.06178161,0.07446809`.
   C1/C2 acknowledgement boxes must be unchecked.
5. With `components` selected, visually reinspect
   the original source/ROI, tick the C1
   operator acknowledgement and click
   **Inspect Stage C Governed Handoff**.
   Confirm SHA-256
   `76bd6349cdb3b4b399495d5d4c2144f845d155388cb7049a64d8f50f0a966cdc`.
6. Under **C2.1 Existing Mask Versions**, click
   **Find Masks for Current C1 Proposal**.
   Both existing masks must display HISTORICAL.
   Deliberately select the mask beginning
   `1aa336f6`.
7. Under **C4B**, click **Inspect C4B Isolated Mask
   Graph (No Generation)**. Expected: a visible
   **BLOCKED** report/warning about the historical
   C2 mask. **Do not create a new Candidate 4 mask**
   merely to make the test pass.
8. Click **Probe C4B Local Mask Nodes (GET Only)**.
   Choose **No** first and confirm no change.
   Repeat, choose **Yes** only if local ComfyUI is
   running at `http://127.0.0.1:8188`.
   Expected: a read-only list of mask/image node
   classes, declared input names and GPU inventory,
   with provider/generation still blocked.
9. Only the disposable synthetic test fixture in
   `tests/test_cap_c4b_isolated_mask_provider.py`
   may exercise successful current-C1/C2 binding
   at this stage. No actual GPU graph should be queued.
10. Confirm Candidate 4 source/metadata, saved AI review,
    both original C2 masks, C2.1 review JSON,
    CAP/Canon/MASTER status, gallery and governed
    correction attempt count unchanged. Confirm no
    input staging, ComfyUI `POST`, GPU inference,
    correction image, new paid evaluation or attempt
    reservation. Capture screenshots and Windows
    command results for operator acceptance.

See [C4B engineering and runtime-gate contract](../F5_4_2_STAGE_C4B_ISOLATED_MASK_PROVIDER_QUALIFICATION.md).
**C4B.1 accepted for offline graph inspection and local
GET-only node inventory (2026-11-17).** The operator
confirmed No cancels the node probe with no report,
while Yes returned nine installed required node classes,
no missing declared inputs, and RTX 5060 Ti inventory
(15.9 GiB total, 14.7 GiB free). Windows checks passed
(Ruff lint/format, Mypy 713 source files, 51 focused tests,
2,890 full tests with one Windows symlink skip).
Candidate 4 and the original C2/C2.1 evidence,
CAP/Canon/MASTER, gallery and governed attempt counter
were operator-confirmed unchanged, with no ComfyUI job,
correction result, paid evaluation or attempt reservation.
This is a human attestation, not an independent disk audit.

**C4B.2 remains unauthorized for inference** and requires
separate explicit GPU consent and actual disposable
protected-pixel proof. Candidate 4's protected final
governed Attempt 2/2 remains untouched.


### F5.4.2 C4B.2A — Disposable Mask Runtime Preparation (NO GENERATION)

**Status: IMPLEMENTATION CANDIDATE; WINDOWS AND OPERATOR ACCEPTANCE PENDING.**

**What changed:** C4B.2A provides a standalone Python backend
that accepts a disposable project's current reviewed C1/C2
source image and mask and prepares a separate,
tamper-detectable Qwen input/graph/test-evidence workspace.
It also previews (does NOT execute) a ComfyUI launch command
using a separate local port and explicit disposable
input/output/temp/user directory roots; validates externally
provided node/model choice/GPU schemas; and compares the
RGB pixels of *existing* disposable results against the
original source and mask.

There is **no new Candidate 4 UI control** for C4B.2A.
Existing C4B.1 buttons remain advisory/read-only:
**Inspect C4B Isolated Mask Graph (No Generation)** and
**Probe C4B Local Mask Nodes (GET Only)**.

**Use only a separate disposable project.** The Python
preflight refuses the protected Diagnostic Console
\`STORY-PRO-B00D168E43\` asset, requires a separately
provided protected project root and a disjoint disposable
project with exact marker
\`.c4b2_disposable_project\` containing the line
\`C4B2_DISPOSABLE_PROJECT\`. It copies only already
reviewed current C1/C2 evidence. The original Candidate
4 masks remain HISTORICAL and are never qualified inputs.

**Dedicated runtime is not yet started or qualified.**
The prepared command uses local port **8298** and
separate roots, rejecting the normal port 8188.
It is a preview only: no user should paste and run
that command, stage real Candidate 4 images, submit
the saved API graph, or assume the model will fit
the 16 GiB GPU. A filename prefix is not an output
sandbox; only a distinct, verifiably isolated
ComfyUI process can make that guarantee.

#### C4B.2A operator acceptance — from starting VSCS

1. **Close VSCS first**, activate \`(.venv)\` and
   update your local branch
   \`phase-f5.4.2-c4b2-isolated-disposable-runtime-preflight\`.
   From \`D:\VSCS\video_series_studio\` run Ruff
   lint/format checks, Mypy, the focused C4B.2A +
   C4B.1 regression, full pytest, \`git diff --check\`
   and \`git status --short\`. Exact commands:
   [engineering acceptance](../F5_4_2_STAGE_C4B2_DISPOSABLE_RUNTIME_PREFLIGHT.md#4-windows-engineering-validation).
2. Run **\`vscs\`** from the activated virtual environment.
   On the Dashboard, confirm the active project is the
   previously accepted project; do not run any
   Candidate generation, AI review or mask save.
3. For protected-state baseline inspection open
   **Canonical Profiles → Diagnostic Console →
   Edit Selected → Canonical Reference Gallery →
   Candidate 4**. Use **Open Saved Candidate Review**,
   not the paid **Review Visual Candidate** action.
4. The existing **F5.4.2 Review General Visual Correction
   (No Generation)** dialog should still list
   four accepted-field reviews, the existing C1
   source ROI, two historic C2 mask PNGs and
   C4B.1 offline and GET-only buttons. There is no
   C4B.2 GPU/execute button.
5. Close VSCS and use the Python pytest commands
   to exercise all C4B.2A synthetic disposable
   staging/graph-seal, path-collision, symlink,
   launch-preview, node schema and fake-output
   pixel-difference cases. Test outputs belong
   to temporary pytest directories, not the
   real ComfyUI input/output or production project.
6. Confirm Candidate 4 source/metadata, saved AI
   report, both original C2 masks, saved C2.1
   session, CAP/Canon/MASTER, gallery and governed
   attempt counter unchanged. Confirm there was
   **no ComfyUI process launch, POST /prompt,
   GPU inference, model loading, correction image,
   paid review or attempt reservation**.
7. Supply the Windows results and the protected-state
   confirmation for C4B.2A offline acceptance.

An external edited image's zero changed protected RGB
pixels is **not** validation that Qwen truly performed
a masked correction: the audit also has to establish
model provenance, correct mask polarity, meaningful
inside-mask correction and operator quality acceptance
under a later C4B.2B gate.

**C4B.2A was formally accepted 2026-11-17 in offline-only scope.**
C4B.2B now has an implementation-candidate one-use runner, but
**Windows regression and operator protected-state review passed; disposable source/mask setup, complete preflight and fresh execution-specific operator confirmation remain pending**.
No GPU inference or C4 production registration is authorized
by the implementation commit.

## F5.4.2 C4B.2B — supervised disposable Qwen GPU qualification (implementation candidate)

**Status: WINDOWS ENGINEERING + OPERATOR NON-MUTATION ACCEPTED 2026-11-17; REAL GPU QUALIFICATION PENDING.**
Ruff lint/format passed (1,710 files), Mypy passed (715 source files),
focused regression **66 passed, 1 skipped**, full regression
**2,914 passed, 2 skipped**. The two skips require unavailable Windows
symlink privileges. The new `c4b2b_supervised_gpu.py` backend is
separate from the VSCS production UI and cannot register Candidates
or modify CAP authority. It includes a real one-shot process and
`POST /prompt` route, so **do not execute it** until the protected-state
UI check, separate current-mask preparation and live preflight are accepted.

### C4B.2B Windows engineering test — exact steps

1. Close VSCS (or leave it idle) and open PowerShell with the
   `(.venv)` active. **Do not start ComfyUI or click any
   generation control for Candidate 4.**
2. Run:

```powershell
cd D:\VSCS\video_series_studio
git status --short
git fetch origin
git switch phase-f5.4.2-c4b2b-supervised-disposable-gpu-qualification
git pull --ff-only origin phase-f5.4.2-c4b2b-supervised-disposable-gpu-qualification

python -m ruff check .
python -m ruff format --check --no-cache .
python -m mypy src

python -m pytest -q tests/test_cap_c4b2b_supervised_gpu.py tests/test_cap_c4b2_disposable_runtime.py tests/test_cap_c4b_isolated_mask_provider.py tests/test_cap_c4_mask_provider_contract.py tests/test_cap_c3_mask_provider_dry_run.py tests/test_cap_persistent_human_review.py tests/test_cap_visual_review_matrix_layout.py
python -m pytest -q

git diff --check
git status --short
```

3. Confirm `docs/VSCS_Architecture_Workflow_Audit_2026-10-24.md`
   and `qwen_f5_preflight_result.json` remain only the
   previously untracked files. Do not delete or add them.
4. Launch `vscs`; on Dashboard check the established acceptance
   project. Open **Canonical Profiles → Diagnostic Console →
   Edit Selected → Canonical Reference Gallery → Candidate 4**.
5. Use **Open Saved Candidate Review**, then
   **F5.4.2 Review General Visual Correction (No Generation)**.
   Confirm the saved C2.1 session, original reviewed ROI and both
   **HISTORICAL** masks. Do **not** select paid Review Visual
   Candidate, create a new mask, or execute any ComfyUI graph.
6. Check Candidate 4, its evaluations and masks, CAP/Canon/MASTER,
   gallery, and final governed attempt count **2/2** remain
   unchanged; confirm no new ComfyUI GPU job or paid review.
7. Close all dialogs with **Close/Cancel** and exit VSCS.
   Provide Windows command output and operator non-mutation
   confirmation before any next gate.

### C4B.2B accepted host/model discovery — 2026-11-17

Neill explicitly confirmed the protected-state non-mutation
check after successful Windows regression (**2,914 passed,
2 skipped**). The separate read-only host check found embedded
Python and ComfyUI `main.py`, an unoccupied dedicated port
8298 at observation time, and RTX 5060 Ti with **16,311 MiB
total / 13,877 MiB free VRAM**. This does not authorize inference.

The reviewed v2.1 workflow chooses precisely these three
installed model files under
`D:\\ComfyUI\\ComfyUI_windows_portable\\ComfyUI\\models`:

1. `diffusion_models\\qwen\\qwen_image_edit_2511_fp8mixed.safetensors`
   (19.12 GiB) — UNET, node `170:161`.
2. `text_encoders\\qwen\\qwen_2.5_vl_7b_fp8_scaled.safetensors`
   (8.74 GiB) — CLIP, node `170:162`.
3. `vae\\qwen\\qwen_image_vae.safetensors` (0.24 GiB) —
   VAE, node `170:146`.

An alternate same-named encoder is located under
`text_encoders\\hunyuan`: do not use it. No
`extra_model_paths*.yaml` was found in the ComfyUI root.
The fixed C4B.2B baseline does not use the 2512 image
model, Lightning LoRAs or MiniMax H3 text encoder.
Model cryptographic hashes, installed node dropdown options,
GPU memory offload, true peak VRAM, and actual masked generation
are **not yet accepted**.

**Next safe UI checkpoint — create only an empty disposable project:**

1. Keep Candidate 4, its C2.1 session and both historical masks
   untouched. Close the protected Candidate review and VSCS.
2. Start VSCS with `vscs` from the repo's activated `(.venv)`.
3. Select **File → New Project**. Enter a distinct name such as
   `C4B2B_DISPOSABLE_GPU_01` and a **new, unused directory**
   such as `D:\\VSCS\\C4B2B_DISPOSABLE_GPU_01` (never beneath
   a protected project, model path, or external GPU bundle).
4. Confirm **Dashboard → Active Project** displays precisely
   the new project name and its directory. Save a screenshot
   showing this checkpoint.
5. **Stop there.** Do not copy Candidate 4, import production
   assets, create a CAP, run Story Analysis, use any paid AI
   review, generate an image or edit a project database.
   Current source-bound C1/C2 evidence and the manually
   reviewed disposable marker still need a separate,
   explicit preparation workflow. The existing
   `prepare_c4b2_disposable_bundle` is an API, not
   an operator-facing UI button. No `--inspect` can be
   meaningfully run until its new external bundle exists.

### C4B.2B real-world qualification Story setup — operator-selected 2026-11-17

The previous **empty disposable project** checkpoint was
completed: VSCS Dashboard showed
`C4B2B_DISPOSABLE_GPU_01` at
`D:\\VSCS\\C4B2B_DISPOSABLE_GPU_01`. Windows PowerShell
verified the new root's non-link guard, wrote and read back
the exact `.c4b2_disposable_project` marker (`True`,
24 bytes), and listed the normal VSCS project directories.
This checkpoint does **not** establish a source Candidate
or current C1/C2 evidence.

Neill selected **Approach B — a real, new VSCS Story and
human-reviewed CAP/Candidate**, rather than the synthetic
calibration fixture. The original draft source
[Blue Signal — Diagnostic Console Inspection](
../fixtures/C4B2B_Real_World_Story_Source.txt)
is now committed to GitHub.

**Exact first-step instructions, source-copy hash verification,
Story → Story Definition → New Story, metadata, and the
mandatory STOP before a potentially paid Analyse Story**
are documented in [C4B.2B real-world setup](
../F5_4_2_STAGE_C4B2B_REAL_WORLD_STORY_SETUP.md).
The operator must review/save the draft Story and submit
its ID/status and screenshot before beginning the next
provider-backed gate. Do not invent CAP attributes,
semantic failures, corrected Candidates or source-bound
masks to accelerate the qualification.

### Separate live hardware gate — not yet permitted

Do not use `--execute`, `--confirm-one-gpu-run`, or manually
POST the C4B.2A graph. A live test must have a **new disposable VSCS
project**, a verified current C1/C2 source/mask pair and external
bundle, exact operator-selected installed model paths, a read-only
`--inspect` fingerprint, dedicated port 8298 process ownership,
and a separately reviewed one-use consent phrase. Nothing from
Diagnostic Console Candidate 4 may be used as the source or mask.

See [complete C4B.2B engineering and safety procedure](
../F5_4_2_STAGE_C4B2B_SUPERVISED_GPU_QUALIFICATION.md).

### Issue #61 Stage B.1 — Reject and replace a derived production reference

Use **Canonical Profiles → select CAP → reference Gallery**. For a generated
production-view Candidate, select its thumbnail and click **Reject Candidate
(QC)**. Enter a specific visual failure reason and confirm. The reference is
now **Rejected** in the governed library, while the original image, MASTER,
operator and timestamped QC event are retained. A Candidate's rejection is not
the same operation as returning an already approved view to Candidate status.

To correct it, open **Generate Production References**, choose only the failed
view and the local ComfyUI Qwen provider, and enter a documented seed. The
provider uses explicit cardinal-view instructions; outputs are still subject
to visual inspection, not guaranteed correct. A new unique image filename is
used and its reference notes identify the previous reference and image hash.
The dialog runs in the background with an indeterminate progress indicator,
elapsed time, provider status and ComfyUI prompt ID where available. Buttons
remain disabled during the job to prevent duplicate submissions; wait before
closing. A failure does not grant approval. Inspect the replacement before
clicking **Approve** on that particular Candidate.

The Qwen v2.1 Width/Height fields record *requested* dimensions only. Actual
output geometry comes from the source MASTER through `FluxKontextImageScale`;
inspect the produced image dimensions independently. For the Diagnostic Console
Stage B test, preserve the original `front.png` with SHA-256
`038A00EB3C502F8C352A2C9B6504D1A7F7A1AE91F0A3E8E76B44BC5D1198D915`.
See the [Issue #61 Stage B handoff](../engineering/Issue_61_Stage_B_Console_Reference_Handoff.md)
for the exact operator test sequence, snapshots and stop conditions.


### AP2-TASK-01 — ProductionTask current authority and supersession

When governed UPD authority changes (including an approved opening ReferencePlan),
a persisted READY task can become obsolete. The Production Tasks table distinguishes
its durable lifecycle state from **Authority Freshness**. An active obsolete or
unavailable UPD blocks readiness and scheduling; H3 readiness is enabled only for
a Current READY selection. Compile Production Tasks from the current approved UPD;
select the obsolete row and choose **Supersede Obsolete Task**, confirming the current
replacement. Refresh Task Readiness, select the current replacement, and verify H3
readiness without generation. The old record is retained as Historical/SUPERSEDED;
create/review a new schedule revision before compiling any replacement queue. Identical
UPD recompilation does not create duplicate tasks. Do not manually edit project JSON
or run video generation without its own explicit authorization.


### AP2-RES-01 — Governed H3 spatial resolution

H3 no-generation readiness distinguishes the expected native generation canvas
from the governed output. The current historical baseline is 608x352 (0.20 MP,
16:9 selector, multiple 32); 1280x720 output is an aspect-preserving fit to
1244x720 with 18px black side padding each. No stretch-to-fill or crop is used.
It does not generate a video, verify native runtime size or qualify GPU memory.
An authorized actual render must pass native and final ffprobe dimensions,
square/default-square pixel aspect, no rotation and existing frame-count
constraints. A different selector configuration or incompatible aspect ratio
blocks rather than silently changing resolution. Approved reference/guide bytes,
temporal presence and task identities are unchanged. The resolution plan is
part of H3 execution fingerprint; older execution authorization is not reused.
See [AP2-RES-01](../AP2_RES_01_Governed_Resolution_Qualification.md).


### AP2-HW — Centralised hardware and H3 inventory qualification

In Settings, use **Refresh Hardware** to observe the local NVIDIA device
and configured ComfyUI endpoint GPU, free/total VRAM, endpoint RAM, runtime
version and UTC observation time. Shot Planner displays that same central
observation without changing planning. For H3, select the Current READY
ProductionTask and **Verify H3 Readiness (No Generation)**. The first line
reports static authority, expected resolution and governed/native frame counts.
The second independently checks current hardware at the H3 session endpoint:
CUDA GPU, positive observed free VRAM and RAM, runtime version, exact loader
model choices, required nodes, idle queue, free disk and FFmpeg/ffprobe
availability. Resolve BLOCKED findings without changing approved Shot
authority. A PASS is only inventory availability, not memory sufficiency,
actual native resolution or permission to execute; do not generate until
separately authorized. The existing compilation stages isolated input copies;
the GET-only hardware probe does not write files or submit jobs.
See [AP2-HW](../AP2_HW_Centralised_Hardware_Qualification.md).

### AP2-EXEC-01 — Controlled single-span H3 execution

After current task authority and hardware checks, select the Current READY
video task under **Production Execution → Review Controlled H3 Execution…**.
Review exact fingerprint bindings, endpoint, model, frame counts and resolution.
For no-generation qualification click **Cancel (No Generation)**; review alone
never submits a job. Only after separate explicit operator authorization enter
the fresh one-use phrase and click **Authorize and Run ONE H3 GPU Qualification**.
Keep VSCS and ComfyUI open, do not run other jobs, and do not retry if the result
is failed or ambiguous. Successful technical execution registers a managed
GENERATED video pending separate visual QC, approval, selection and reconciliation.
See [AP2-EXEC-01 procedure and evidence](../AP2_EXEC_01_Controlled_Governed_H3_Video_Execution_Qualification.md).

### AP2-PROG-01 — Live ComfyUI feedback

Open **Tools → Settings → Production Renderer**, check **Automatically show
live feedback** beside **ComfyUI feedback window**, and Save. The optional
window opens automatically when a configured endpoint reports a newly observed
job. Open it manually through **Tools → ComfyUI Live Feedback**. It shows
actual server terminal buffer (if supported), running/pending prompt IDs,
observed elapsed time, provider history, and current endpoint GPU/RAM.
The optional internal log buffer refreshes approximately once per second;
the genuine ComfyUI console remains a fallback. Server-wide logs may include
other jobs and local paths; no logs are persisted by this monitor.

Close the window to hide it until a newly observed job; uncheck the Settings
option and Save to stop all feedback requests. The controlled H3 execution
dialog always provides elapsed time and an indeterminate activity indicator
with actual execution phases, regardless of this setting. No artificial
overall progress, queue/job control, render or media approval is implied.
See [AP2-PROG-01](../AP2_PROG_01_Centralised_Provider_Execution_Progress_Monitoring.md).


### AP2-MOTION-01 — Governed H3 motion conditioning review

Select the current READY video ProductionTask in **Production Execution → Review H3
Motion (No Generation)**. For a supported full-shot single-span reviewed
`push_in`, inspect exact ComfyUI node 138 conditioning, opening guide and SHA-256,
ordered reference slots, plan/prompt/model/workflow fingerprints and frame/size
workload. Check that explicit camera framing/movement, complete coverage,
physical pose, identity constraints and closing state reflect current governed
authority. The opening guide governs composition; asset references do not
become alternate viewpoints. Use **Close (No Generation)**. This stages the
normal local preflight inputs but does not submit a job, approve media, change
shot authority or unlock any prior launch claim. Other motion/temporal topologies
retain their existing policy and are not AP2-MOTION-01 qualified. A text review
is not proof of visual compliance; a corrective live qualification is separate.
See [AP2-MOTION-01](../AP2_MOTION_01_Governed_Camera_Motion_and_Temporal_Consistency_Qualification.md).


### AP2-MOTION-02 — Corrective H3 execution and temporal visual QC

For a current READY single-span H3 task with a completed first AP2 technical
qualification, use **Review H3 Temporal Visual QC...** in Production Tasks.
Open the exact managed video, inspect full playback and all required criteria,
identify the reviewer and document observations. Record a FAIL only if visually
noncompliant; the original candidate is rejected, never deleted. Next use
**Review Corrective H3 Execution...** to inspect the changed motion conditioning
and unchanged workload/reference/model authority. Cancel for no-generation
qualification. Only a separate owner authorization permits entering the fresh
one-use corrective GPU phrase. Existing first-run claims cannot be reused.

After technical completion, reopen temporal QC to review the distinct generated
candidate. PASS is required before normal Generated Media approval; FAIL
rejects it without retry. Neither review automatically approves, selects or
completes media/tasks. See
[AP2-MOTION-02](../AP2_MOTION_02_Governed_Corrective_H3_Execution_and_Temporal_Visual_QC.md).

### AP2-MOTION-03 — Governed H3 trajectory review (no generation)

After both earlier H3 candidates have explicit failed temporal QC, select the current READY scheduled video task in Production Execution and choose **Review H3 Trajectory (No Generation)**. Inspect the four CPU composition proxies, unchanged reference inputs and exact guide conditioning graph. Enter the human reviewer, observations, and explicit decision; attest inspection of the stationary single-prop composition and record. This creates review-only evidence, never a GPU submission, media approval or task completion. Preserve prior claims and media. See [qualification procedure](../AP2_MOTION_03_Governed_Camera_Trajectory_and_Viewpoint_Control.md).

### AP2-MOTION-04 — Governed multi-anchor H3 execution and temporal visual qualification

After AP2-MOTION-03 accepted composition review and both earlier video rejections, select the current READY scheduled video task in Production Execution → Recovery & Exceptions. Click **Review Multi-Anchor H3 Execution…**; inspect the new plan/job and actual workflow/reference/model fingerprints, accepted review and frame guides 0/12/180/359 (the original opening is unchanged), hardware inventory and 360/362-frame workload. **Cancel (No Generation)** for Windows qualification. Only separate explicit operator consent permits re-opening the dialog, entering the fresh one-use phrase and clicking **Authorize and Run ONE Multi-Anchor H3 GPU Qualification**. Existing live progress/feedback remains available. Additional guide memory fit and physical camera motion are not proven by readiness. One exclusive distinct attempt; never retry failed/ambiguous submissions, never overwrite rejected predecessors. On technical success, open **Review Multi-Anchor Temporal QC…**, watch the exact managed full clip, inspect all anchors and between-anchor intervals, record the seven explicit criteria, reviewer, notes and full-clip attestation. FAIL rejects without retry. PASS is required for separate normal Generated Media approval; no automatic selection or task completion. See [AP2-MOTION-04 procedure](../AP2_MOTION_04_Governed_Multi_Anchor_H3_Execution_and_Temporal_Visual_Qualification.md).

### AP2-UI-01 — Production Task Workflow Layout

In **Production Tasks**, select the required persisted task row in the shared
table. The action tabs above it change only which controls are displayed; the
selection, status, governed context and task data stay shared.

### AP3-AUTO-18 — Unified Production Execution and Workflow Consolidation

This procedure supersedes earlier H3 navigation instructions.

1. In Production Packages, review the current package and approve it. Under Production Tasks → Task workflow, compile tasks, refresh readiness and set priority. Approve the schedule and compile the approved queue. Select the current READY video task and choose **Open in Production Execution**. If the task is absent, check Scheduling. Never substitute another row.
2. **Execution Preparation** shows the scheduled task, profile and provider. Select production and MiniMax H3 for Arrival. **Prepare Execution Package** prepares execution inputs for workflows requiring a compiled package. A single-span H3 review uses current governed authority directly.
3. **Readiness & Preview** offers single-span H3 readiness and exact motion review without generation. Check the opening guide, reference order, prompt, frames and hardware. For governed multi-span work validate provider readiness after the required keyframes. Align H3 endpoint and output folder with the configured ComfyUI renderer. The input folder defaults to the sibling input directory unless VSCS_H3_COMFYUI_INPUT_DIR is configured.
4. **Generate & Monitor** offers controlled execution for single-span H3 and automated orchestration for multiple spans. Review the exact task and evidence before separate one-use authorisation. Stop on a stale schedule, changed plan or existing claim. Never delete claims to retry.
5. **Quality & Continuity** holds temporal QC, boundary and span review. **Recovery & Exceptions** holds corrective and trajectory reviews, multi-anchor attempts, retry controls and historical recovery. For legacy passed provider evidence, use **Open Provider Recovery…** from Task maintenance on the matching planning task and confirm the task ID in Execution. Supersede obsolete tasks in Planning.
6. Approve and select Generated Media separately. Reconcile task completion under Task workflow. In **Episode Assembly**, select the governed episode and choose **Episode / Video Shots Complete…** to qualify the shot set, timeline and final output.

Arrival remains on hold pending local no-generation qualification. Verify the exact scheduled task, the approved opening and both required assets throughout frames 0–359 at 24 fps. Stop before GPU authorisation.

### AP2-MEDIA-01 — Governed Generated Media authority binding and task completion

After successful multi-anchor temporal QC, use **Generated Media** > **Submit for Review**, **Approve**, then **Select** for the exact qualified candidate. Keep rejected predecessors. New H3 records retain the verified task authority fingerprint; historical evidence-only imports without original compiled authority remain unbound. For a previously approved and selected AP2-MOTION-04 candidate whose binding is absent, return to the current READY/RUNNING Production Task and click **Reconcile Task Completion** once. VSCS verifies the original launch claim, task authorization, provider receipt/technical outcome, accepted trajectory, passed full-clip temporal QC and exact managed/original video checksums before recording the missing binding and proof hashes. The ordinary completion gate then re-assesses the selected media. A real mismatch, missing/changed evidence or non-multi-anchor record is not repaired. Do not edit JSON, recompile or rerender; do not use the legacy accepted-provider reconciliation for this case. If blocked, preserve evidence and report the message. Verify the current task is COMPLETED, selected media remains APPROVED and unchanged except added provenance, and historical task/candidates remain intact. **Refresh Task Readiness** to release eligible dependent tasks. See [AP2-MEDIA-01 procedure](../AP2_MEDIA_01_Governed_Generated_Media_Authority_Binding_and_Completion_Reconciliation.md).

### AP2-EP-01 — Governed Episode completion, assembly and final output qualification

Use **Episode Assembly > Episode / Video Shots Complete…** for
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

   **Canonical-resolution exception (AP3-01, 2026-12-22):** AI Entity Review shows two existing matches with IDs clipped and four New. Widen XPD Match; approve only exact CAP-SHP-001 / CAP-PLN-002; leave unmatched rows Proposed in this dialog (Approve New creates a Draft Asset, and no manual-remap control exists here). Close review and preserve current cached analysis; select Story, **Story → Canonical Library → Resolve Story Entities**, then **Review XPD Matches…**. For unmatched real identities use **Choose Existing Asset…** with the correct category: Zagkron formations → CAP-SHP-006 if appropriate, Kallambar System → Environment CAP-ENV-011, Orbit above Xorix → Environment CAP-ENV-004; confirm original detected Location category retained in provenance. Guild organization is context for this exterior teaser: **Mark Scene Continuity**, not a new Asset (actual review recommendation). Verify current proposal matches and scope, preserve earlier Story Intelligence decisions; do not expect its pending count to change from this separate review or rerun resolution over reviewed proposals on a pre-AP3-01A-04B build. Validate Story separately and verify approved Story, subsequent exact Shot bindings and empty dialogue requirements. No provider reanalysis or new canonical Asset needed for this remapping; actual local readback pending.

   **Windows canonical-resolution checkpoint (2026-12-22):** Five exact existing matches displayed (CAP-SHP-001, CAP-PLN-002, CAP-SHP-006, CAP-ENV-004, CAP-ENV-011); accept Guild’s observed recommendation **Mark Scene Continuity** rather than the earlier Prompt Element proposal. Already resolved Xorix/Mauritania are protected from reassignment, as intended. Final row dispositions are correct, but header retains original 2 resolved / 4 no match (summary created once). On the pre-AP3-01A-04B build, close and reopen **Review XPD Matches…** without rerunning Resolve Story Entities; expect five resolved and one no match (Guild deliberately Scene Continuity), not six canonical assets. Verify exact rows persisted. Then open the same Story via **Story → Automation → Story Analysis**, use cached current analysis and click **Validate Story**; do not accept a stale/reanalysis prompt or invent a speaker to clear the quoted-title diagnostic. Reopened review now confirms 5 resolved / 1 no match and all six saved dispositions. Cached Story Validation shows valid graph, one unresolved speaker (quoted chapter title), zero low-confidence graph nodes and one timeline event (not the actual Shot count). This diagnostic does not block creative Story approval; confirm Analysed, complete metadata and Ready to approve Yes, then explicitly approve the intended silent Story. Check proposals for three ordered 15-second Shots and empty dialogue requirements / Performance spoken content before their acceptance or compilation.

   **Knowledge Graph viewer (AP3 runtime observation):** The rightmost panel is a colour-coded node/edge graph; the screenshot shows an unreadably tiny graph (40 nodes/11 edges). Widen it by dragging the splitter to its left, click Fit, then use Zoom + and drag to pan. Workaround not live-verified; layout/legibility improvement is a candidate CU-08/12 cleanup, not a prerequisite for this teaser or a change to graph authority.

   **Metadata completion and Story approval (2026-12-22):** Windows STORY-001 initially Analysed with Metadata 67%, Missing synopsis and themes, Ready to approve No. Click Edit, complete only Synopsis and Themes (comma-separated), retain existing title/description/source/content and other metadata, then save. The current editor resets Story status to Imported/Draft. If source identity/content is unchanged, use Story → Automation → Story Analysis to open the current cached analysis, close it to restore Analysed; do not click Reanalyse Story. If stale or missing cache, stop before a provider call and investigate. Verify Metadata 100%, Missing None, Ready to approve Yes, then Approve. Windows screenshot confirms Approved/100%/Missing None; Ready to approve No is normal once already Approved. No governed plan yet. Owner requests future W8.1-META automated, reviewed preparation of missing Synopsis and Themes from existing cached narrative metadata without paid reruns; not implemented. Next, select Approved STORY-001 and, with operator authorization for any configured planning provider call, click **Story → Automation → Planning Proposals…** once; inspect one Episode and one orbital Scene (45 seconds) in Review Proposals before accepting/compiling.

4. Review/accept/compile real Episode/Scene/Shot proposals and confirm actual persisted IDs, ordering and 15-second durations in the governed planners. Inventory the approved Asset/CAP/MASTER/relevant references for the Mauritania, Xorix and required Zagkron vessel identities. Image filenames are not approval or identity evidence. Correct material gaps only; complete actual Asset Resolver, specialist plans, Planning Review, production package and per-Shot task/provider readiness through the existing runbook. Do not dispatch any job from this planning checkpoint.
5. Record the project's actual source/plan/readiness and outstanding requirements; seek the owner's AP3-01 acceptance. Subsequently authorize required executions separately; review, approve, select and reconcile each exact Shot.
6. Reuse Episode Assembly Workspace and AP2 Episode Qualification for compatible full-length silent sources. Verify all three selected clips and both actual boundaries, publish immutable timeline, separately authorize CPU assembly and explicitly QC the exact output. Verify persisted PASS after reopen. M2/AP3 rough-cut completion requires live multi-Shot evidence; no claim based solely on automated multi-Shot tests. Trimming/transitions, sound/music/titles and mastered export remain future scope. AP4 includes W4/W5 actual governed voice/dialogue and visible speaker lip-sync qualification; the silent orbital teaser cannot pass spoken performance. A separate short dialogue scene is recommended if needed.

Do not add unnecessary new assets, duplicate the timeline, or rerun qualifying jobs merely to create evidence. Follow the [Master Delivery Backlog](../roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md) for active status.


### Find an outstanding Story asset and check Shot use

See [the two compilation steps for the Xorix teaser](#xorix-two-compilations) for the full sequence.

Close the fixed **Resolve Story Entities** summary with **OK**. For the same Story and revision, open **Story → Proposal Review**. Under **Canonical Entity & Asset Resolution**, select each relevant entity and read its matched ID, canonical status and diagnostics. The proposal status alone cannot identify the outstanding asset.

Check the accepted Episode and Scenes in **Story → Episode Planner → Scene Planner…** before requesting more proposals. If missing, inspect **Compile Accepted…** in Proposal Review and verify the result. Check the Shot Planner for persisted Shots. After reviewing and compiling Shot proposals, use **Story → Canonical Library → Bind Shot Assets…** and verify required references in Production Preparation. Document why unused assets can wait. Resolve any issue that affects a required Shot or continuity before use.

### Correct a saved MASTER candidate review (AP3-01A-05D)

1. Open **Canonical Profiles → Prepare Visual Identity… → OpenAI MASTER Candidate Workflow…** for the same asset, scope and settings. Enter your name and select the saved attempt. Check the preview and the fields blocking approval.
2. Choose **Revise Human Review…**. Compare the image with the prefilled decisions and evidence. Change only the mistaken entries and explain why in **Correction reason**. Closing without saving leaves the review unchanged.
3. Choose **Save Review Correction**. A named reviewer, complete evidence, a reason and a change are required. The original and earlier revisions remain on file. This step uses no provider calls or generation attempts.
4. Check the new revision. Any Reject or Defer still blocks approval. Once all fields pass, separately choose **Approve & Lock MASTER** and confirm the exact image. Verify the reference ID after reopening the gallery.

If another window changed the review, inspect the latest revision before proceeding. If inputs changed or approval already started, investigate the source or approval record. Keep the archived files intact.

### Automated Visual Prompt Compilation (AP3-01A-05C)

VSCS compiles reviewed visual fields into one photographic view for local and OpenAI MASTER candidates. For recognised lighting headings it selects the first explicitly canonical or default block, otherwise daylight, otherwise the first labelled block. Inspect free-form descriptions for competing instructions. If no usable visual description remains, review the source fields before generating.

1. In **Canonical Profiles → Prepare Visual Identity…** choose the intended scope and **Prepare OpenAI MASTER Prompt (Offline)…**. The image prompt shows the exact text for that request. The local audit below it retains source text, unselected variants and IDs. Related image bytes are separate provider inputs.
2. For Xorix Orbit, check for one full planetary disc in daylight and one continuous scene. Check the related locked planet separately. Stop if the image prompt includes alternate views, raw metadata or a different visual identity. Leave the saved specification intact.
3. A changed prompt creates a different request fingerprint. Earlier attempts remain on disk and count toward the asset limit. They may be absent from the current request list. Use **Generate One MASTER Candidate** only after verifying the new prompt and authorising the cost. Keep the prior candidate for comparison.
4. Accept only a single uninterrupted image. Reject information panels, lettering, diagrams or multiple views. Compare coastlines, proportions and lighting with the parent before approval.

### Independent Canonical Asset Preparation (AP3-01A-05B)

Open **Canonical Profiles**, select the saved reviewed Draft and click **Prepare Visual Identity…**. Choose the OpenAI MASTER preparation scope above the two OpenAI buttons.

| Scope | Use it for | Required context |
|---|---|---|
| Independent asset — reviewed CAP only | Library preparation before planning, including Xorix Orbit | Reviewed design and any required locked parent images |
| Independent asset — include approved Story for review | Comparing the design against narrative evidence | Same inputs plus an Approved or Locked Story. The prose appears in the local review record and stays out of the image prompt. |
| Production Shot — approved Story and governed planning | A Shot-specific check or a Story-bound design audit | Approved or Locked Story, current planning, Shot binding and review evidence |

For **CAP-ENV-004**, leave the first option selected and click **Prepare OpenAI MASTER Prompt (Offline)…**. Verify **READY FOR REVIEW**, the Xorix Orbit ID and the related CAP-PLN-002 image ID, version and SHA-256. Stop if the association is wrong or missing. Leave the Episode Planner empty for this test. No Story selection, CAP reimport or repeated confirmation of Shot context is needed.

To inspect or generate a candidate, reopen **OpenAI MASTER Candidate Workflow…** under the same scope and Story choice. Each generation requires separate consent. Review and lock the candidate independently. A changed input requires fresh preparation. Production Shot checks remain mandatory for production use.

### Xorix Orbit in Production Shot scope (AP3-01A-05A)

An Approved or Locked Story can supply context from its linked source file alone. Leave Description blank if the source already contains the prose. A configured file must be readable and contain text. If both are absent, verify the selected Story and its source before changing any metadata. Retry offline preparation through **Canonical Profiles → Prepare Visual Identity…**. No CAP reimport is needed.

If Shot discovery stops at episode_plans.json, check the active project and open **Story → Episode Planner** for the selected Story. If planning has not started, review the intended episode, scenes and shots before saving through the planners. Confirm Ready states and the environment binding in **Shot Planner → Asset Resolver…**. If a saved plan was expected but is missing, inaccessible or invalid, preserve the project and investigate the reported path or record before saving. Do not create placeholder JSON or reimport the CAP.

1. Save the reviewed environment Draft. Keep the Associated Planet heading and CAP-PLN-002 in geography. No retyping is needed if already present. Leave the Xorix MASTER with the planet.
2. With an approved Story and a governed Shot using the environment, choose **Prepare OpenAI MASTER Prompt (Offline)…**. Check the related planet ID, reference, version, SHA-256 and reviewed fields. This inspection is read-only. A Story entity match alone cannot establish Shot context.
3. If the only blocker asks for context review, open **OpenAI MASTER Candidate Workflow…** and inspect the report. Close it and confirm with your name only if the current Story, Shot and planet agree. Cancel leaves the review unchanged. A saved review applies only to this preparation.
4. Stop before generation for an offline test. Generation requires separate consent. The planet supplies the image input. Review any resulting environment candidate independently before approval. If the image changes, refresh and review again. If no valid planet appears, inspect the geography and parent approval first.

### Legacy CAP specification import (AP3-01A-04A)

**Review the offline proposal once.** Check the facts, capabilities and constraints against the reviewed specification. The current preview may repeat whole fields in Visual Identity and Production Notes. Repeated headings alone do not require retyping approved data. Correct misleading content before saving. The two proposed text fields fill empty profile fields only. **Accept Reviewed Entries** merges into the editor. **Save** persists the profile. Automatic removal of repeated material is planned under AP3-01A-06.

**Check the source before saving.** Import CAP Document reads an existing file. Automated XPD-to-Markdown generation (AP3-01A-06) is planned. If a required field is blank, compare the filename and SHA256 with the intended source and inspect the section headings. For example, the planet importer recognises Geography, Atmosphere and Illumination. A historical Atmospheric Composition heading can leave Atmosphere blank. Preserve the original and review a separately named copy with recognised headings, or use Edit with supporting evidence. Leave unsupported claims deferred. A saved review updates the Draft only. Inspect the saved fields before using **Prepare from Reviewed CAP (Offline)**.

**Implementation handoff (2026-12-23; qualification pending):** AP3-01A-04A adds offline `.md`/`.txt` preview to the existing **Canonical Profiles → Import CAP Document…** action (DOCX retained). The original CAP ID/category and source version/hash/ordered section evidence are retained; select the same existing Draft CAP, review the current identity and MASTER, optionally enter explicitly reviewed permitted variants, then Save to open the existing field-decision dialog. Enter a named reviewer; defaults are Defer. Accept unchanged source claims only after actual review; Edit corrected details with rationale, including ISG Mauritania / International Space Guild rather than historical GSS, and confirm registry/markings against the current MASTER. Reject/Defer anything unsupported. Confirm saving the reviewed Draft only. The source is re-read before commit; a changed/non-Draft target or existing specification blocks import. The existing metadata compare-and-swap preserves other CAP fields, approved reference lineage and source files. Draft review is not CAP approval; no image/provider request, new Asset, reference registration or automatic dependency authority. Repeated import is refused without overwriting. For source notes, capabilities and typed production knowledge use **Prepare from Reviewed CAP (Offline)…**, inspect proposals and independently review before accepting. Requested references/relationships remain evidence, not registrations; source variants need explicit mapping. Source v2.0 does not change CAP v1.0. Do not mark this migration qualified until exact-head GitHub CI and Windows regression plus live operator readback pass.


### AP3-01A-04A-C1 — Reviewed CAP capability proposal correction

**AP3-01A-04A-C1 — Category-Aware Functional Capability Extraction (approved 2026-12-23; implementation submitted, qualification pending):** CAP-SHP-001 live import on Windows passed source identification, reviewer decisions and Draft readback, with pre/post MASTER SHA-256 identical (`8D9CD2D9BDE0229A29911E78AA655512C4083FB5EB7443A0C714BC828033D90D`), current `CAP-SHP-001` retained and registry corrected to ISG Mauritania. Windows baseline 353b0225: Ruff pass, 1,889 formatted, mypy 781 files, 10 new + 7 DOCX tests passed, 3,527 passed / 2 platform symlink skips / 2 warnings. Offline proposal displayed 9 facts, 3 capabilities, 10 constraints, 0 semantic tags; source code identifies the third capability as the generic `physical_control_interface` triggered by 'reaction control thrusters'. Do not accept the old proposal. The corrective extractor proposes explicit reviewed `mission_role` and `defensive_systems` only for ships/vehicles; automatically inferred display/control affordances are limited to props/technology and eligible reviewed physical design fields, with whole-word hardware terms and conservative negated/uncertain clause suppression. No generic `control` substring; no new operational behavior, no change to already saved CAP review, source files, MASTER, references, facts/constraints, existing approved knowledge or provider settings. It's a conservative deterministic heuristic, not general semantic interpretation; missing affordances remain reviewable/manual rather than inferred from unrelated text. The new automated fixture uses a legacy ship with accepted reaction-control thrusters, mission and defensive fields, checks exact two proposed capabilities and unchanged CAP/MASTER/source, and retains normal prop/technology display/button cases. After exact-head CI and Windows regression, cancel the old proposal, restart the updated application, reopen CAP-SHP-001 (do not reimport or regenerate), and click Prepare from Reviewed CAP (Offline). Expect 9 facts, 2 capabilities (`mission_role`, `defensive_systems`), 10 constraints, zero semantic tags based on the observed live input; review all entries before accepting and saving. Verify corrected identity, MASTER hash and locked lineage again; AP3-01A-04A closure awaits live corrected proposal review and explicit operator acceptance.

## AP3-01A-04A-C2 — MASTER-Aware Evaluation and Contextual Readiness (owner approved 2026-12-23; implementation submitted, qualification pending)

**Live evidence:** C1 exact-head CI cc18e03f (3,539 passed; two warnings) passed. Operator confirmed corrected proposal (9 facts, 2 capabilities identified as mission_role and defensive_systems, 10 constraints, 0 semantic tags), accepted/saved and confirmed 9 approved facts, 2 approved capabilities and 10 approved constraints. C1 Windows regression command output and renewed MASTER hash are not yet supplied. Current CAP-SHP-001 MASTER reports: CIEE 56/100 REVIEW, SIEE 78/100 REVIEW, PRE 67/100 REVIEW, canon consistency 58/100, HIGH risk, Canon Locked, no blockers. The 1942×809 space profile has mean luminance 23.9/255 and 40.6% near-black/white full-frame samples; SIEE reported three visible exhausts, no other approved Primary comparison, registry lettering discrepancy and hull detail concerns. Four engines are not disproven by one side view. The locked visual authority remains unchanged; missing prefix or design conflicts require human reconciliation only if production-relevant.

**C2 implementation:** Existing CIEE/SIEE/PRE actions read current governed library MASTER family/locked lifecycle plus matching approved locked Primary DB reference; validate stored approved hash when available. No title/path heuristic, Candidate relaxation, new provider, canon approval, or image mutation. CIEE 1.1 asks for explicit intentional dark background confirmation only for a governed locked MASTER. Retain raw full-frame numerical scores and every blocking metric; distinguish nonblocking exposure/contrast/clipping/detail warnings from proven defects as contextual observations; no subject segmentation, score inflation or automatic pass. A MASTER needing correction remains REVIEW. SIEE 1.1 sends the selected authoritative image once, not as a Candidate or self-comparison; prompt distinguishes confirmed visible contradictions from unverified features and preserves genuine blockers. Structured uncertainty and provider advice remain evidence, not automatic governance changes; provider interpretation is probabilistic. PRE 1.1 requires current MASTER-aware CIEE/SIEE reports bound to the exact asset, reference ID, image SHA-256 and report version. Reject stale/legacy reports for the MASTER-aware mode rather than silently relabel historical evaluations. Raw scores and blockers remain visible; separate contextual findings, unverified features, provider advice and human action recommendations. Do not conflate Canon Locked with production/shot readiness. Previous MASTER technical/semantic reports are timestamped before refreshing latest; PRE retains latest and history as before. No MASTER replacement, unlock, asset/CAP status change, generation or automatic provider request.

**Operator handoff:** Once exact-head GitHub and Windows regression pass, reopen CAP-SHP-001 and select locked MASTER. Click Evaluate Selected Image…; confirm intentional dark background only if accurate (No uses normal assessment; Cancel does nothing). Inspect unchanged raw scores, contextual observations and any genuine blocking metrics. Existing SIEE is historical; to obtain new MASTER-aware semantic evidence, separately elect to run Semantic Evaluate Selected… (one configured OpenAI vision evaluation may cost; no new image generation). Confirm comparison is not applicable, check visible violations and unverified features, then Production Readiness…; do not chase an arbitrary passing score. Verify preserved existing MASTER SHA-256 8D9CD2D9BDE0229A29911E78AA655512C4083FB5EB7443A0C714BC828033D90D, locked lifecycle, approved CAP knowledge and unchanged image. If operator does not authorize a new semantic request, leave historical PRE/SIEE evidence and use existing canonical resolver + separate shot preparation; PRE does not govern canonical approval. Verify actual shot suitability independently, generate only genuinely needed views with separate consent. No changes to actual project files or API expenditure by implementation. Functional live evaluation and regression/closure evidence pending; continue AP3 commercial teaser once canonical resolution and shot gates permit.

### AP3-01A live navigation and resolution checkpoint — 2026-12-23

The current hierarchical sidebar label is **Story → Canonical Library → Resolve Story Entities**, not Story → Automation → Resolve Assets. The action delegates to the existing `resolveCanonicalAssets` button/handler `_resolve_assets` in `automation_story_workspace.py`, as verified in `story_hierarchical_navigation.py`. It operates on the selected Story and current cached analysis; do not rerun Story Analysis or Planning Proposals merely to refresh entity resolution. Review through **Story → Proposal Review** (the dialog title is Automation Proposal Review & Acceptance), expand **Canonical Entity & Asset Resolution**, and select the exact entity row.

Live operator screenshots: C2 MASTER-aware CIEE 56/100 (same measurements, dark background confirmed, contextual observations kept separately), SIEE 94/100 (no visible violations reported; unobserved details explicitly unverified), PRE 82/100 REVIEW, canon consistency 92/100, LOW risk, Canon Locked, no blocking reasons. No image replacement is indicated. GitHub C2 CI run 51344055783 at a85e193b0c6d1c6c4b5a7b239d9c2a07dc010b94: Ruff pass, 1,891 formatted, strict mypy 795 source files, 3,553 tests passed, two warnings. Windows full C2 regression output and final MASTER hash still awaiting operator evidence; live review function observed, no formal closure inferred.

The refreshed STORY-001 result reports **six entity proposals, two existing XPD matches, one fully canonical-ready, four new/ambiguous requiring review**, and explicitly no canonical authority created. The opened proposal is **Location — Kallambar System**, status proposed, with `canonical_status: new_asset_required`, `human_resolution_required: true`, no matched asset ID. This does not establish which existing entity is canonical-ready. Select **Ship — ISG Mauritania** and inspect the exact matched CAP-SHP-001 and canonical status/diagnostics before taking any acceptance action. Since the prior saved XPD review displayed five existing IDs plus Guild as Scene Continuity, the refreshed two-match result warrants investigation of the scope/matching handoff; do not accept or create duplicate new assets from these proposals. Do not assume that the selected Kallambar proposal is a production asset requirement. Preserve accepted human scope decisions and unrelated accepted planning, and resolve only proven, shot-relevant gaps.



## AP3-01A-04B — Reviewed XPD Match and Scope Reconciliation (owner approved 2026-12-24; technical and live qualification passed 2026-12-25; formal acceptance pending)

1. Select the intended Story and use **Story → Canonical Library → Review XPD Matches…**. Inspect current identity and Scope Decision columns. Reconfirm only decisions lost by a pre-fix refresh; use **Choose Existing Asset…** for exact XPD identity and explicit category correction, or **Mark Scene Continuity** / **Mark Prompt Element** for local context.
2. Close the review, then select **Story → Canonical Library → Resolve Story Entities** using current cached analysis. No paid analysis, image generation, new Asset or production approval occurs. A newly selected identity is pending refresh until the current Asset/CAP/reference lookup completes.
3. The completion report separates existing XPD identity decisions, fully canonical-ready, existing identities requiring authority review, reviewed local scope, unresolved, deferred, and rejected proposals. A reviewed local decision is not a new Asset requirement. Deferred still requires a decision. Missing or incompatible identities retain the reviewed ID and blocking diagnostics; explicitly choose another existing asset only if correction is necessary.
4. Reopen **Review XPD Matches…** and verify unchanged IDs and categories/scope. For STORY-001 expect CAP-SHP-001, CAP-PLN-002, CAP-SHP-006, CAP-ENV-011 and CAP-ENV-004 plus Guild Scene Continuity if reconfirmed as necessary. Inspect **Story → Proposal Review** for Mauritania resolved and others' actual authority; unchanged accepted proposals retain acceptance, changed authority requires renewed human proposal review. Do not infer canonical readiness from match count or approve/compile the entire set to clear missing authority.
5. Verify MASTER file SHA-256 remains unchanged (CAP-SHP-001 previous SHA-256 8D9CD2D9BDE0229A29911E78AA655512C4083FB5EB7443A0C714BC828033D90D). Continue actual shot-relevant CAP/Master reconciliation only; no unnecessary duplicate assets or provider calls. Windows verification passed on 2026-12-25.

**Qualification checkpoint — 2026-12-25 (all technical/operator gates passed; formal owner task acceptance pending).** GitHub CI [run 51564308492](https://github.com/npayne10/video_series_studio/actions/runs/51564308492) qualified implementation commit `43c80917387cb05de36e0de8119eaeaeb0fffed0`: Ruff pass, 1,893 formatted, mypy 796 source files, 3,563 passed, two existing warnings, 75.10% coverage. Windows operator reported Ruff pass, 1,893 formatted, mypy 783 source files, 10/10 focused tests and 3,561 passed, two expected symlink skips, two existing Pydantic warnings; exact local HEAD was not separately supplied. After one-time reconfirmation of the four overwritten decisions, live STORY-001 refresh and reopened XPD Review prove five existing identity decisions (CAP-SHP-001 Mauritania, CAP-PLN-002 Xorix, CAP-SHP-006 Zagkron, CAP-ENV-004 Xorix Orbit, CAP-ENV-011 Kallambar), both Location-to-Environment corrections, Guild as reviewed Scene Continuity, one fully canonical-ready, four existing identities requiring authority review, zero new/ambiguous, deferred or rejected proposals, and no new canonical authority created. Operator SHA-256 readback of the existing `assets/ships/CAP-SHP-001/MASTER/CAP-SHP-001.png` exactly matches the pre-reconciliation baseline `8D9CD2D9BDE0229A29911E78AA655512C4083FB5EB7443A0C714BC828033D90D`. No additional identity-resolution development or repeat review is indicated. Next: after owner acceptance, reconcile remaining shot-relevant authority starting with CAP-PLN-002 Xorix using existing MASTER reuse and reviewed CAP import where available; do not infer approval for other assets or compile the unqualified proposal set.

### AP3-AUTO-18A — Episode Assembly UI Consolidation

In **Episode Assembly → Authoritative Episode Coverage**, select a governed episode. **Resolve Episode Shot Set** displays coverage and outstanding evidence. The single **Episode / Video Shots Complete…** button opens the qualification review for the selected episode. It is disabled until an episode is selected in the current project. Refreshing the episode list clears the selection.

Inspecting a persisted timeline revision is read-only. Opening review does not declare completion, publish a timeline or start assembly. The existing checks for completed tasks and approved, selected media still apply.

### AP3-AUTO-19 — Intelligent Scheduling and Resource Automation

In **Production Packages → Scheduling**, review the current READY task count and resource matches. Opening the tab refreshes the displayed schedule and monitoring. **Refresh hardware** updates the shared inventory in the background. A local GPU supplies a suggested ID such as GPU-RTX5060TI-01. If detection is unavailable, select Manual resource and edit the suggested local ID as needed. **New resource** proposes an unused session ID. Select a registered row to edit it.

Check the capability menu and state before choosing **Register / Update Resource**. The suggested video, image or reference capabilities reflect current task demand. Hardware detection cannot establish availability, installed models or provider readiness. Use the optional worker section only for a worker-based runtime. Choose a registered resource and narrow its inherited capabilities if needed. **New worker** proposes an unused ID. Neither form registers anything automatically.

**Create Schedule Revision** refreshes task readiness before scheduling. Review assignments, priorities and deferrals. Confirm or correct the reviewer suggestion from the session or task approver. Edit the factual notes as necessary. Each revision gets a fresh draft. Add a reason when rejecting. Approval, queue compilation and lease recovery are separate operator actions.

After **Approve Schedule** and **Compile Approved Queue**, select a current queue row and choose **Open in Production Execution**. Validate the exact task, profile, references and hardware before any separately authorised run.

## AP3-AUTO-21 — Governed Motion and Provider Prompt Fidelity

Under **Production Execution → Readiness & Preview**, verify H3 readiness and select **Review H3 Motion (No Generation)**. For a single full-shot track with all assets active, look for `H3-010-governed-tracking` and inspect the exact text sent to node 138. Check the frame-zero guide, ordered pictures, editorial duration, screen direction, composition, camera path, timing and closing state. The guide controls initial placement. References preserve identity even when the source faces the other way.

A named ship approaching a named planet with a specified destination side uses the opening layout rules. Other subjects receive no inferred bow direction. Missing composition or movement notes, explicit conflicting directions or shot durations, and excessive prompt length require a review of the source instructions. Rebuild any stale approvals after changing those instructions. Whole repeated sentences are removed. Review paraphrases manually. Multi-span and introduction prompts retain their scoped policy. A successful check confirms the compiled instructions only. Live submission and visual review remain separate decisions.

**Tracking correction.** The production asset record can supply its identity through the governed “is required” statement. A single ship and planet approach with an explicit destination ahead must resolve a heading before H3 execution. Check both sides in the motion review even when H3-010 is listed. The compiler also collapses equivalent continuous-shot and selected negative constraints.

### AP3-AUTO-22 — Intelligent Temporal QC and Governed Camera Continuity

In Production Execution → Quality & Continuity, use **Review H3 Temporal Visual QC…** for the first or corrective candidate. Use the multi-anchor review for its own attempt. The multi-span package indicator is separate from single-span H3 qualification. Confirm the media ID and checksum. A first-candidate failure record rejects the clip. Do not invent a failure to unlock a correction.

1. Watch the entire exact managed video. The background FFmpeg scan compares adjacent frames at 24 fps, using 256×144 previews. A possible cut can also be a flash. Changes in bright area or occupied margins are framing clues for dark backgrounds. Check subject identity, camera direction, occlusion, lighting, scale and framing yourself. These measurements cannot certify motion or identify objects.
2. Pick an event or move the slider with the arrow keys. Compare the previous and current delivery frames with the corresponding native frame. If unavailable, the third image is the delivery opening. A shared jump establishes that the switch was present before normalization. Inspect both frames even for a delivery-only flag as encoding and scale can affect detection.
3. **Append findings to notes** once if useful. Add observations and choose each criterion. Select the suggested task approver only if they are the actual reviewer, or type a different name. Attest only after full review. **Record Explicit Temporal QC Decision** persists the human decision. Closing without recording leaves review pending. There is no automatic retry, approval, selection, boundary publication or completion.
4. For a prior decision, inspect a retained technical.json offline using the runbook. Never edit the evidence. Before any separately authorized correction, inspect **Review H3 Motion (No Generation)**. H3-010 sends one [Shot 1] block and displays the separate exclusion list outside BasicGuider's positive input. Check the reviewed motion, exact text, references and unchanged guide. The normal launch and evidence checks still apply.

### AP3-AUTO-24C — Governed review correction and validation diagnostics

If execution reports a rejected composition, open **Recovery & Exceptions → Preview Adaptive Tracking (No Generation)** for adaptive tracking or **Review H3 Trajectory (No Generation)** for the earlier proposal. Verify the saved reviewer, decision and timestamp. **Review history** lists decisions newest first. Close the window to leave the decision unchanged.

To reconsider the same proposal, click **Reconsider decision**. Check the prefilled name and notes, review the guides again, choose a fresh decision, select or type a correction reason and confirm inspection. Click **Record Revised Composition Review (No Generation)**. A rejection remains blocking. An acceptance permits separate execution review only. Use **Review Adaptive H3 Execution** to inspect the live proposal before deciding on GPU authorisation.

The original review.json remains unchanged. Later decisions are separate, hash-linked files under revisions. A stale dialog requires reopening. If validation identifies missing or changed evidence, preserve the files and investigate the reported field or guide. Never edit review files to change a decision. A launch claim prevents further revision for that attempt. Inspect its execution evidence before proceeding.

### AP3-AUTO-24B — Continuous cinematic motion and closing behaviour

For an uninterrupted wide orbital approach, hold framing while continuing travel. Explicit stop or position-hold cues require review of the motion instructions. The planner maintains the previously calculated safe endpoint. With 44 native pixels of travel, frames 0, 96, 192, 288 and 359 advance by 0, 13, 26, 37 and 44 pixels respectively.

Open **Recovery & Exceptions → Preview Adaptive Tracking (No Generation)**. Scrub **Play trajectory** from 12 seconds through the last frame. Compare the last two guides. The diagram uses fractional positions and the PNG guides use whole pixels. Confirm identity, clearances and a continuous approach. A changed path requires a fresh composition review. Existing launch claims still prevent repeat execution.

After separate execution authorization, use **Review Adaptive Temporal QC**. The screening estimates closing travel and flags possible stalls or reversals over three seconds. Inspect playback even when the estimate is within tolerance. Actual camera motion and physical travel require human review.

### AP3-AUTO-24 — Cinematic motion and adaptive trajectory automation

Adaptive guide labels show the minimum estimated silhouette clearance. The earlier multi-anchor labels show the horizontal gap between bounding boxes. If a previous version failed with `KeyError: 'gap_px'`, reopen the preview after updating VSCS. No new generation or repeated QC decision is required.

1. In Production Execution → Quality & Continuity, use **Review Multi-Anchor Temporal QC** for the third candidate. Watch the managed clip. Only a recorded motion failure makes the adaptive path eligible. Preserve all earlier evidence.
2. Under Recovery & Exceptions choose **Preview Adaptive Tracking (No Generation)**. Inspect all five PNGs and the **Play trajectory** tab. Play or scrub the 15-second diagram. It shows timing and approximate shapes. The PNGs establish the actual proposed conditioning. Check stars, engine glow, faint seams, limb, margins and identity. Record an explicit composition decision.
3. The planner treats distant Xorix as fixed. It estimates rightward motion relative to a parallel camera from hull width and the full 15 seconds, capped at 9% of the native width. It screens every pixel step for six pixels of silhouette clearance and blocks travel below the greater of 24 pixels and 6.5% of hull width (rounded). Horizontal bounding boxes may overlap. Inspect the actual silhouettes. If blocked, review framing before changing any authority.
4. **Review Adaptive H3 Execution** verifies prior evidence and the new review. Cancel for inspection only. A separate one-use phrase permits one attempt with its own claim. Never retry an unresolved launch.
5. **Review Adaptive Temporal QC** compares estimated horizontal hull movement with the reviewed path. Check the 8-second region, all intervals and continued movement from frame 288 through 359. Low-resolution matching can miss vertical drift, changes of scale and occlusion. Confirm convincing travel during playback. Record the decision separately from media approval, selection and boundary publication.

### AP3-AUTO-23 — Review wide orbital tracking

In Production Execution select the original H3 production task. Both prior videos must have explicit failed temporal decisions linked to the unchanged task. In Quality & Continuity complete the corrective review if outstanding. Never reject a passing clip to unlock recovery.

Open Recovery & Exceptions → Review H3 Trajectory (No Generation). For a governed rightward wide parallel track, the Tracking guides tab shows frames 0, 96, 192, 288 and 359. Scroll to the last frame. The original frame-zero input stays unchanged. The other four stills propose a small rightward shift of a rigid strip around the hull through 12 seconds and a hold through the final editorial frame. The planet stays fixed. The display shows estimated native-pixel offsets and gaps. Dark backgrounds, separate silhouettes and planet then ship references are required. A blocked estimate requires inspecting the opening and reference roles. Never substitute a generated frame for the approved opening.

Inspect engine glow, stars, seams, markings, full limb, margins, heading and the closing hold against both references. Reject inaccurate guides. Enter the reviewer and observations and explicitly record the composition decision. An accepted proposal authorizes composition only. Review Multi-Anchor H3 Execution is a separate single-use GPU gate. Inspect the four additional guides and memory warning before any authorization. After generation use Review Multi-Anchor Temporal QC and watch every interval for cropping, freezing or cuts. Media approval and selection remain separate.

### AP3-AUTO-26 — Review automatic ship reveals

In Production Packages, compile the reviewed Action Performance and Assets for the shot. Open Timed Asset Presence. With no saved timing, VSCS checks the reviewed timing notes for explicit second ranges and a ship becoming visible. It matches the named asset or a formation linked to a unique ship design in the narrative. Where a predecessor exists, check the published closing frame and confirm that the new opening preserves its visual continuity.

For example, “4–10 seconds: The distant formations become visible.” at 24 fps starts visibility at frame 96. Frame 239 ends the gradual reveal. Frame 240 begins the established view. The ships stay visible through the shot. The end of the reveal alone creates no extra span.

1. Inspect the PROPOSAL summary, frame rate, duration, references and all intervals. Refresh Timing Proposal rebuilds the unsaved draft. Saved timing takes precedence.
2. If the evidence is ambiguous or conflicts with the opening, review the source. For deliberate manual timing choose Reset from Governed Assets and review all rows again. Full-shot defaults alone do not establish a reveal.
3. Complete Review Reference Suitability. Saving requires a passing plan. Choose Save Timed Presence Authority and confirm only if the proposal still matches the intended shot. Changes to the package, timing or boundary may require a fresh review.
4. Keep the generated gradual reveal note with the reviewed interval. The provider compiler uses it for local timing. Review the introduction guide for first visibility, vessel count and spacing. Confirm actual motion and continuity in the rendered shot separately.

Saving changes production authority and can invalidate downstream work. Previewing a proposal does not submit a job.

### AP3-AUTO-27 — Review recurring references and formations

In Timed Asset Presence, choose **Review Reference Suitability**. The opening review dialog checks earlier shots in this episode for compatible MASTER evidence. Read the source shot shown beside each proposal. Verify the predecessor closing frame against the desired opening. Discovery reads existing evidence without publishing or replacing any frames.

- A matching explicit review and passed plan can supply framing, coverage and visibility. The matching rules include the source path and checksum, canonical asset, subject, image dimensions, provider, profile, target size and aspect tolerance. Preparation classifications alone cannot grant provider approval.
- Check each proposed reference against the current composition. Use **Explicitly approved as provider-ready** only after inspection. New designs need a visual review. Any previous current-shot review takes precedence. Inspect changed files afresh.
- A sole carried opening vessel alongside a later reveal can be proposed as primary identity. A delayed formation uses group identity and one canonical design. Review the number of distinct vessels, their separation and scale in the introduction guide and footage. A group reference does not set an exact count.
- If the evidence changes, reopen the review. To change target and start over, choose **Discard proposals and review manually**. Confirming discards unsaved row edits. An explicit save or approval remains necessary.
- After approval, check the canonical reference IDs and timing again. For a reviewed gradual formation, the opening uses the opening state in place of the whole-shot objective. Later conditioning calls for distinct ships with the shared design. Inspect all prompts and guides before authorising production.

### AP3-AUTO-28 — Review a continuous opening or an intentional cut

In Production Packages → Continuity, create a draft or click **Refresh Inherited State** on an older draft. Keep **Assess from governed state** selected for the initial assessment. The draft shows the source shot, published frame, source media revision, opening assets and later introductions where available. Inspect the resolved screen direction and compare the original opening with the effective opening. Hover over truncated values to read them.

- **Continuous · inherit verified closing frame** resolves ambiguous wording when the underlying evidence supports the join. The previous closing state becomes the effective opening. The exact published image anchors frame zero. Composition changes such as a closer tracking view must respect that initial pose and scale.
- **Intentional cut · new composition** starts a separate composition. Choose it only when the creative plan calls for a cut. No prior image is inherited. Review the opening description and camera before proceeding.
- Switching choices updates the draft and retains review notes. **Mark Ready & Compile** records your approval. Notes alone do not change the mode. An approved draft requires **Return to Draft** before revision.
- For a blocked continuous join, check the source publication, missing or unexpected frame-zero assets, explicit exits, screen direction and lighting. Correct the relevant source and refresh. A later reveal does not require its subject at frame zero. If the source publication or media changes after approval, review continuity again and rebuild dependent work.

Assessment uses deterministic language and structured data checks. It cannot inspect rendered motion or guarantee a seamless visual join. For older workflows without published evidence, existing planning directives can still be drafted. Continuous execution requires a valid published closing frame.

### AP3-AUTO-29 — Operator names and approval history

In Production Planning → Universal Description choose **Set Operator…**. Confirm the suggested name or enter your own. VSCS suggests the saved operator, otherwise the current approved production reviewer when available, then the project author. The preference applies to this project location and local user account. Set it again when switching operators or clear the name to forget it. It helps fill new UPD and Production Review decisions. It does not authenticate a user or grant approval. A conflicting signature requires you to switch or clear the operator first.

To fix your own spelling on a current READY Universal Production Description, choose **Correct My Name…**. Check the shot, timestamp and both names. Choose Yes only if you personally made that approval. Choose No to leave the approval unchanged. Use the normal review process for a different decision or person. Hover over the correction button to see the original name and correction history.

The original signed-off description stays unchanged. New task compilation uses the corrected name. Existing tasks and the separate Production Review retain their recorded names. Keep the production/upd_identity_corrections directory with project backups. Publication requires a filesystem supporting hard links, such as NTFS. If the approval is stale or the history cannot be read, resolve the indicated problem before compiling. Never edit approval files by hand.

### AP3-AUTO-30 — Review a delayed ship formation in MiniMax H3

For a scheduled production task with two spans and one saved ship formation reveal, prepare the execution package and validate readiness. A pending introduction keeps full generation blocked. Check the inherited opening and transition in **Quality & Continuity**. Select **Prepare / Review H3 Formation…**. Review the exact first-span input, active references, hardware and length. Cancel to stop before generation. The one-use phrase authorises a real GPU submission for the first span only. Wait for completion.

Select **Prepare / Review H3 Formation…** again. VSCS extracts the last retained frame and proposes a staggered group using the reviewed ship design. It favours open space ahead and uses the master’s existing lighting. A transparent or dark-space broadside is required. Check the proposed image against the actual frame. Adjust count, size, position, spacing or visibility. Use **Inspect formation at full scale** to check edges, background contamination and orientation. Reject an unsuitable composite. Reopening the review preserves the verified first span and resets unsaved adjustments. Rejecting does not rerender. Check the reviewer and choose **Approve Introduction Keyframe** only when satisfied.

Validate provider readiness again. Review the continuation and use Generate & Monitor for the separate automated span authorisation. The full approved plan is checked and the verified first span is reused during assembly. The reveal end is a motion instruction within the second span. Verify the actual result in visual QC before accepting. No media approval or selection is automatic.

Keep raw ComfyUI output and project evidence together. If normalization was interrupted, reopen preparation with the original task and matching completed provider evidence. Missing or conflicting evidence blocks automatic recovery. For an unresolved launch, inspect provider history before any recovery. Never delete claims or substitute an earlier shot’s closing image for the internal join.

### AP3-AUTO-30 — Reviewing a shared ship role

In Production Execution → Quality & Continuity → Prepare / Review H3 Formation, the opening prompt may identify the Mauritania as Vehicle/Ship. When both ships use that role, verify the asset IDs and actual reference images. For Encounter, expect Xorix and the Mauritania at opening. Stop if the Zagkron design, name or formation appears in the first span. Keep existing approvals and investigate any remaining leak warning before authorising execution.

### AP3-AUTO-30A — Intelligent Span-Local Cinematic Prompt Compilation

In Production Execution → Quality & Continuity, select **Prepare / Review H3 Formation…**. Inspect **EXACT COMFYUI TEXT INPUT (node 138)** before entering any authorisation phrase. The opening should describe current action and continuous travel. The later guide supplies the reveal and its local duration. VSCS uses the resolved screen direction when the camera preserves the previous direction. A ship-relative camera instructed to track with the vessel should match its speed and maintain apparent scale. Cancel on early reveal instructions, conflicting direction or incorrect references. Refresh stale execution inputs through normal preparation and inspect again. Previous authorisations cannot be reused.

### AP3-AUTO-30C — Governed Multi-Span Spatial Trajectory and Cinematic Continuity

For a reviewed two-span orbital formation at 1280 × 720, 24 fps and 360 frames with ship-relative tracking and resolved horizontal travel, open **Production Execution → Quality & Continuity → Prepare / Review H3 Formation…**. A completed opening is screened against the inherited guide. Unclear separation, excessive drift or a cropped planet blocks introduction approval. Close to preserve the current opening or confirm the operator, choose **Reject opening / prepare retry**, and review the reason. Confirming records the rejection and preserves the original. Reopen preparation to inspect the new job and local tracking guide frames. Only the separate one-use authorisation submits work. Never delete claims, including for incomplete runs. Check the actual join and vessel motion visually. Adjust the proposed group ahead of the bow and clear of the planet before approving. A separate continuation authorisation remains required.

### AP3-AUTO-30C.1 — Robust Spatial Validation and Differential Cinematic Motion

Reopen **Review H3 formation introduction** to check a verified opening again. This uses the existing clip. A narrow engine fragment can be recognised when the original pixels connect it to the hull. Inspect the engines, the complete planet and the space ahead of the bow. Use **Close / keep opening** if unsure. Existing orbital-join-v1 launches keep their original guides for both spans. Only fresh attempts use orbital-join-v2, which advances the carrier relative to the distant background where space permits. A passing spatial check still requires visual review for motion, overlap and continuity. Reject an opening only after deciding it needs replacement. Generation requires separate authorisation.
