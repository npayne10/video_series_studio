# AP3-01 — Commercial Teaser Scope and Production Readiness

**Owner:** Neill Payne  
**Date:** 2026-12-21; updated 2026-12-22 (Africa/Johannesburg)  
**State:** AP3-01 owner authorized 2026-12-21. Creative scope explicitly approved 2026-12-22; owner identified an older Xorix project and prefers a fresh project with reuse of the supplied XPD if suitable. XPD reviewed read-only; new project, import, Story/planning and per-Shot readiness pending local evidence. AP3-01 not yet accepted; no execution authorization.  
**Mode:** D-030 Accelerated Production Delivery Mode.  
**Source of operational status:** [Master Delivery Backlog](roadmap/VSCS_MASTER_DELIVERY_BACKLOG.md).  
**Operator route:** [Episode Production Runbook](user_manual/VSCS_Episode_Production_Runbook.md#ap3--commercial-teaser-rough-cut) and [User Manual](user_manual/VSCS_User_Manual.md#ap3--commercial-teaser-rough-cut).

## 1. Verified starting point and limits

AP2-EP-01A and AP2-EP-01 were formally accepted by Neill Payne on 2026-12-21. The accepted Windows EP-001 is the one-Shot instrument episode (360 frames/15s, 1280x720, 24 fps, silent, exact source/output hash, human final QC). Its project `D:\VSCS\VSCS_AP1_MASTER_QUALIFICATION` and its evidence remain untouched. The qualified application commit is `9b8f60c6e7052a0122468cacc85814fb2c48dbd7` ([CI PASS](https://github.com/npayne10/video_series_studio/actions/runs/50869236084); Windows 3517 passed, 2 expected symlink skips). The AP2 acceptance documentation commit `611ad9054b39289a25adeecf1e117a7bb0773a19` also passed [CI](https://github.com/npayne10/video_series_studio/actions/runs/50875573442). AP2 multi-Shot full-frame assembly has automated test evidence, not live multi-Shot production proof.

Repository assessment: existing Episode Assembly Workspace already supports selected-media staging, frame ranges, draft/successor timeline revisions, preview and boundary inspection. AP2 Episode Output Qualification supports compatible silent full-Shot CPU assembly, exact decoded-frame comparison for multi-Shot output, immutable timeline/declaration, output hash and human QC. Reuse these. No new application module, timeline service, media migration or speculative software change is required for the proposed scope. Wider trimming/transitions/handles, mastered audio, general release delivery and M2 remain open. The actual provider eligibility of each proposed Shot and its required references is not yet known.

## 2. Owner-approved commercial creative brief

- Working title: **XORIX — The Perimeter**. Audience: potential readers and science-fiction/suspense viewers; establish the franchise, visual scale and mystery without a major spoiler.
- Source: the author's `Xorix(4).docx`, identified internally as XORIX, Book One of The Xorix Trilogy, S.S. Drake, first edition 2026. Chapter 4, "Orbit Above Xorix", establishes Commander James Spence aboard the ISG Mauritania, blue-green Xorix in the Kallambar System, and Zagkron warships in layered inward-facing defensive formations. These are verified narrative facts in the consulted manuscript; editorial currency and actual visual authority require the owner's confirmation. The Silent Arrival is Cordrex and is not the source of this teaser. The proposed exterior camera staging and timing are marketing adaptation choices, not claims of literal novel shots.
- One Episode, proposed one orbital Scene, three continuous 15-second Shots, 45 seconds, 1280x720, 24 fps; 360 frames per Shot, 1080 total. Assembly order is Arrival → Encounter → Containment. No dialogue, lip-sync, character close-ups, combat spectacle, title graphics, trimmed handles, transitions or score in AP3. Hard cuts and intended silence. AP4 will add separately reviewed titles/music/sound and master/export as applicable.
- Core marketing hook (proposed, for AP4 evaluation): "What are they keeping in?" Do not bake typography into generated clips.
- Use existing approved asset authority first. New assets/references only if required by visible content and not sufficiently covered. Preserve design continuity rather than perfecting incidental details.

The ready-to-import **Story source for the owner-approved creative scope** is [XORIX_AP3_The_Perimeter.txt](production/XORIX_AP3_The_Perimeter.txt). Do not import the whole novel simply to generate unrelated proposals; select/save this bounded adaptation and verify its actual saved source/revision. The owner approved the proposed 45-second creative scope on 2026-12-22; the exact local Story readback and any later editorial correction remain to be checked.

| Ordered Shot (working label, not actual persisted ID) | Time and timeline frames (half-open) | Visible content and camera objective | Continuity gate |
|---|---|---|---|
| 1 — Arrival | 0–15s; [0,360) | Mauritania approaching distant Xorix; stable exterior reveal after emergence | Establish approved silhouette, planet, screen direction, illumination |
| 2 — Encounter | 15–30s; [360,720) | Same carrier from closer exterior angle; Zagkron vessels revealed ahead | Same carrier/planet identity, direction, light and relative scale; no battle |
| 3 — Containment | 30–45s; [720,1080) | Wider Xorix orbital composition; distant layered inward Zagkron formations | Preserve planet and fleet design, spatial logic and tone; stable end for later title |

All source clips use [0,360) full source range. Do not assign authoritative Episode/Scene/Shot IDs before actual compilation. If automation proposes different counts or timings, review/revise the proposals against the brief; do not mutate approved plans to force a pass.

## 3. Asset inventory and proportionality

| Required visible identity | Source evidence | Authority/readiness |
|---|---|---|
| ISG Mauritania | Verified manuscript narrative; actual existing approved ship asset and references not seen | Inventory exact Asset/CAP/MASTER/relevant viewpoint and approval/freshness; no substitute vessel by assumption |
| Xorix | Blue-green world in manuscript | Inventory approved planet/world design and matching reference scope |
| Zagkron fleet | Layered defensive formations in manuscript | Inventory approved required visible ship identity or identities; use distant silhouettes only where adequate and explicitly reviewed |
| Space / starlight | Incidental environment | Plan and review environment/light; no separate canonical asset unless actual Shot requirements justify it |

Existing Library image filenames include `Xorix and the Exploration Fleet.png`, `Iron Horizon Bridge Above Xorix.png`, and `Guild XORIX Shuttle in Deep Space.png`. Their filenames alone do not establish correct visual content or canonical authority. In particular, neither a differently named bridge/ship nor a shuttle is proof of the Mauritania, and an exploration fleet does not establish the Zagkron fleet. Inspect approved local asset and reference records first; use a matching image only after exact identity, provenance, visual content and governance are verified. No media selected, created, imported or approved by this document.

### XPD review and reuse decision — 2026-12-22

The owner's supplied `Xorix_Production_Database_XPD_v1.1(7).xlsx` was inspected read-only. SHA-256 `0ec48ce2c95a4bd5785100e411513b12491a49997f2b791261b095e2666b1e64`. `XAR_Master` matches the existing XPD v1.1 22-column schema; 156 populated, case-insensitively unique Asset IDs and 13 supported categories; no missing ID/name/category. 154 CAP-status Locked, one Deprecated (CAP-PLN-005), one Planned (CAP-CAM-010). All 156 PRL-0, all SVB/ARC/MSR Pending, zero variants. Image/prompt filenames appear on every row, but the workbook contains no embedded image media or actual CAP prompt documents. These are legacy registry records, not evidence of current VSCS CAP, MASTER, reference or production approval. Workbook and older project are preserved unchanged.

| XPD row | Existing identity | AP3 relevance |
|---|---|---|
| 38 | CAP-SHP-001 — Mauritania | Core persistent ship identity; Shots 1–2 and Shot 3 only if visible |
| 95 | CAP-PLN-002 — Xorix | Core planetary identity across all three Shots |
| 43 | CAP-SHP-006 — Zagkron Battleship | Candidate military vessel identity for distant fleet Shots 2–3; review suitability against approved brief; do not conflate with diplomatic cruiser |
| 102 | CAP-ENV-004 — Xorix Orbit | Relevant orbital setting; review if distinct visual reference needed |
| 109 | CAP-ENV-011 — Kallambar System | Relevant setting/continuity |
| 101 / 114 | CAP-ENV-003 — Deep Space / CAP-LGT-005 — Deep Space lighting | Use as contextual environment/lighting as applicable, not automatically separate MASTER work |
| 135 | CAP-FX-002 — Fusion Engine Exhaust | Dependency_Matrix row 7 links Mauritania propulsion; evaluate only if visibly required |

No character, additional vessel types, effects, audio or distinct environments need reference generation simply because they appear in the register. Import all identities for reuse across subsequent Xorix production; qualify only current visible Shot-driven bindings.

Verified against the current application source: **Assets → Import / Synchronise XPD → Select Workbook → Validate / Preview → Import**. Import is one-way, projects the original ID/name/category/notes and selected tags and retains each source row and hash in project-local `.vscs/xpd_import_provenance.json`. Existing importer maps Locked/Approved CAP source text to generic Asset Approved, and the other two source statuses to Draft. This is a legacy identity/status projection, not creation of approved Canonical Profile, MASTER or derived reference. It reads only XAR_Master, not the separate Dependency_Matrix sheet; do not infer a persisted dependency. Confirm actual dependency/readiness in Shot planning. A fresh empty project should preview 156 New, zero Update/Unchanged/Conflict/Invalid, subject to actual local UI evidence. If preview differs, stop and inspect before any apply. On matching preview, import once with explicit confirmation; inspect created counts and exact IDs. Do not modify the workbook, copy stale project databases, or re-import over later approved/current authority merely to refresh old statuses. The approved creative scope and owner's permission to reuse XPD support this one-time registry onboarding; no new visual approvals are inferred.

The previous AP3 scope-only documentation commit [b367504](https://github.com/npayne10/video_series_studio/commit/b367504536362b5b07f0ea8324607ad49adc5aa6) passed [CI](https://github.com/npayne10/video_series_studio/actions/runs/50877314988). The actual current project import is not yet performed or verified.

## 4. Operator onboarding and next gates

1. Owner approved XORIX — The Perimeter and prefers a fresh current-version project with legacy knowledge reuse. Create a distinct unused project via File → New Project; recommended long-lived name `VSCS_XORIX_PRODUCTION`, root `D:\VSCS\VSCS_XORIX_PRODUCTION` (rather than a teaser-only project, to retain governed assets for AP4/AP5). Confirm actual project path and empty Asset register. Preserve the older Xorix project and AP1/AP2 instrument project. Open Assets → Import / Synchronise XPD, Select Workbook (local copy of the supplied original), Validate / Preview. On expected 156 New, all other counts zero, review row identities and confirm Import → Yes. Check Created 156 and no updates/skips; inspect the core IDs and confirm no CAP/MASTER/reference evidence was created by this registry import. If unexpected counts or errors occur, stop and inspect. Report Dashboard/Active Project and import preview/completion readbacks before proceeding. Locate any actual old CAP .md and matching .png files if available; reuse only after current review, registration and required approval; otherwise use AP1 workflow selectively.
2. Story → Story Definition → New Story (or Import Story…). Use a readable local Plain Text copy of the approved-scope source, title XORIX — The Perimeter, author S.S. Drake, synopsis/genre/themes/audience/metadata from the brief. Save Draft/Imported Story and verify actual Story ID and source. A description alone does not supply a readable source file. If analysis is needed, distinguish offline/cache-first action from a provider-backed paid call; obtain separate authorization before any paid call. Once authorized, follow manual Story analysis, entity review, Validate Story and explicit Story Approval.
3. Review/accept/compile planning and Shot proposals through Story → Automation, then inspect Story → Episode Planner → Scene Planner… → Shot Planner… for actual persisted current plans and durations. Use cache-first/offline automation where possible, review only production-relevant entities. Analyse Requirements and inventory actual approved Assets/CAPs/references in Production Preparation; confirm what must be produced, and approve no unverified visual asset.
4. Per Shot follow Runbook steps 3–12: actual Asset Resolver ready, camera/lighting/environment, Planning Review, integrated production package and Approved for Production, current task, H3 or applicable explicit provider validation. Suggested initial route is AP2-qualified MiniMax H3 profile, but exact requirements (reference capacity/aspect, 360 input frames, anchors where needed, freshly observed hardware, task/package authority) must pass for each Shot. Hardware inventory is advisory, not generation authorization.
5. Record the local readbacks (project and Story identity/approval, exact persisted plan count/order/durations and IDs, approved existing references vs missing, each task/profile/readiness and real blockers). AP3-01 is complete only when the owner confirms scope and the current project/planning/asset-readiness inventory is evidenced, with actionable remaining dependencies; do not call blocked Shots provider-ready. No unnecessary new requirements for incidental assets.
6. Subsequent production: separately authorize each required job; inspect output, human-review, approve/select and reconcile each exact Shot through Generated Media and completion gates. Preserve rejects and originals. After all intended full-length sources are approved/selected, use Episode Qualification for the full 1080 frames, review all three clips and both adjacent boundaries, publish immutable timeline, authorize CPU assembly and explicitly review the exact assembled output. M2/AP3 rough cut only after live multi-Shot continuity/coverage, persisted technical and visual PASS and reopen evidence. AP4 audio/titles/mastering subsequently require separate approval; not part of AP3-01. AP4 includes W4/W5 actual governed voice and visible speaker lip-sync qualification; this silent orbital teaser cannot establish spoken performance. A separate short dialogue scene is the recommended AP4 qualification exercise, pending scope/authorization.

## 5. AP3-01 evidence checklist

- [x] Scoped AP2 acceptance and exact baseline CI rechecked.
- [x] Existing assembly capability assessed; no duplicate implementation proposed.
- [x] Relevant fiction source checked and bounded creative plan/Story source proposed.
- [x] Owner approves proposed 45-second creative scope; legacy project identified and fresh project with XPD reuse preferred (2026-12-22).
- [x] Supplied XPD inspected against the existing import path; relevant identities identified, legacy authority limitations recorded.
- [ ] New current-version project, correct XPD preview/import and actual persisted Story readback.
- [ ] Local inventory of relevant approved/candidate/missing assets, actionable reference requirements and governed planning evidence; exact readiness statuses recorded without false READY.
- [ ] Owner accepts AP3-01.

No generation, GPU dispatch, paid provider request, approval mutation, publication or new application code work occurred during this planning increment.
