# AP2-UI-01 — Production Task Workflow Layout

Owner request: 2026-12-21, following successful AP2-MEDIA-01 Windows UI
completion. D-030 Accelerated Production Delivery Mode. The flat action rows
mixed task preparation, scheduling priority, H3 qualification, exceptional
recovery and episode completion. This is a presentation-only improvement.

## Layout

| Action tab | Sections and controls |
| --- | --- |
| Task workflow (default) | Prepare tasks: compile, refresh readiness. Scheduling priority: selector and apply. Selected task: reconcile task completion. Episode / video: independent shot-set gate. |
| H3 qualification | Read-only preparation: H3 readiness and motion review. Initial execution and shared temporal QC. Corrective execution: use the same QC afterward. Multi-anchor preparation: read-only trajectory review. Multi-anchor execution and its separate temporal QC. |
| Recovery and exceptions | Obsolete authority: supersede task only with its current governed replacement. Legacy provider evidence: reconcile accepted provider production only for the existing qualified missing-selection gap. |

All controls retain their object names, button labels and signal bindings.
The shared context, task table, status and selection remain in place.
Tab navigation does not call a provider, compile, reconcile, approve or
persist anything. Existing eligibility checks, dialogs, explicit live
authorization and evidence prerequisites remain authoritative.

## Windows UI qualification (no generation)

1. Update to the exact CI-passed commit and run the usual Ruff, mypy and
   complete regression suite.
2. Open VSCS_AP1_MASTER_QUALIFICATION, shot EP-001-SCN-001-SHT-001,
   Production Tasks. Verify the default Task workflow tab, with existing
   completed and superseded rows, and the shared status message.
3. Select the completed task. Confirm H3 and recovery controls are disabled
   when inspecting those tabs. Switch among action tabs and verify the same
   task remains selected, status and table unchanged. Verify all labels are
   visible and no buttons overlap at the normal Windows display size.
4. Select the historical row. Confirm recovery/generation/task-completion
   controls do not become eligible.
5. Return to Task workflow. Verify Refresh Task Readiness and the separate
   Episode / Video Shots Complete dialog remain accessible. Closing the
   episode dialog without approval changes no completion authority. A
   repeated task completion reconciliation on the completed row is idempotent.
6. No need to generate, compile, supersede, approve or alter any media for
   this layout qualification. Confirm existing media provenance readback
   separately for AP2-MEDIA-01.

Automated Qt regression checks action ownership, default tab, control visibility,
shared selection/status, preserved task authority and terminal-state eligibility.
Windows visual qualification and operator acceptance are separate.

Exact-head CI passed (3499 tests). On 2026-12-21 the owner supplied screenshots
of all three action tabs and formally accepted AP2-UI-01. Complete Windows
regression logs have not been supplied. AP2-EP-01 subsequently replaces the
Episode / Video Shots Complete dialog route with the governed qualification
workflow; its separate qualification gates are unchanged by this layout acceptance.
