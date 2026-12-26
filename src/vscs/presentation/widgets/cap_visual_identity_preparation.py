"""B.5.26 read-only CAP visual identity and MASTER candidate preparation UI."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from vscs.application.caps.visual_candidate_generation import VisualCandidateGenerationService
from vscs.application.caps.visual_identity_preparation import VisualIdentityPreparation
from vscs.presentation.widgets.cap_manager import CAPManagerWidget


class VisualIdentityPreparationDialog(QDialog):
    """Inspect reviewed design; local candidate rendering needs explicit consent."""

    def __init__(
        self,
        preparation: VisualIdentityPreparation,
        generation_service: VisualCandidateGenerationService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.preparation = preparation
        self.generation_service = generation_service
        self.setWindowTitle(f"Prepare MASTER Candidate (Offline) — {preparation.title}")
        self.setMinimumSize(850, 680)
        outer = QVBoxLayout(self)
        scroll = QScrollArea(self)
        scroll.setObjectName("visualIdentityPreparationScroll")
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        status = (
            "BLOCKED — cannot prepare image generation"
            if preparation.blockers
            else "READY FOR LOCAL VISUAL CANDIDATE — MASTER approval separate; not approved"
        )
        self.status_label = QLabel(status)
        self.status_label.setObjectName("visualIdentityPreparationStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        form = QFormLayout()
        form.addRow("Asset", QLabel(f"{preparation.asset_id} — {preparation.category.value}"))
        form.addRow(
            "Default execution preference",
            QLabel("Local / ComfyUI; only called by the explicit Generate action"),
        )
        form.addRow(
            "Source fingerprint", QLabel(preparation.specification_fingerprint or "Missing")
        )
        form.addRow(
            "Decision audit fingerprint", QLabel(preparation.review_fingerprint or "Missing")
        )
        required = ", ".join(view.value for view in preparation.required_reference_views)
        missing = ", ".join(view.value for view in preparation.missing_reference_views)
        form.addRow("Category-required views", QLabel(required or "(none)"))
        form.addRow("Missing reference views", QLabel(missing or "(none)"))
        layout.addLayout(form)

        def readonly(title: str, value: str, object_name: str) -> QPlainTextEdit:
            label = QLabel(title)
            layout.addWidget(label)
            control = QPlainTextEdit()
            control.setObjectName(object_name)
            control.setReadOnly(True)
            control.setPlainText(value)
            layout.addWidget(control, 1)
            return control

        self.blockers_view = readonly(
            "Unresolved preparation blockers",
            "\n".join(preparation.blockers) or "(none)",
            "visualIdentityPreparationBlockers",
        )
        readonly(
            "Reviewed Draft design fields",
            "\n".join(f"{key}: {value}" for key, value in preparation.accepted_fields) or "(none)",
            "visualIdentityReviewedFields",
        )
        readonly(
            "Deferred / rejected design fields (not physical authority)",
            "\n".join(preparation.deferred_fields) or "(none)",
            "visualIdentityDeferredFields",
        )
        readonly(
            "Cross-asset continuity (context only, not a substitute for physical identity)",
            "\n".join(preparation.continuity_context) or "(none)",
            "visualIdentityContinuityContext",
        )
        readonly(
            "Related canonical asset IDs (reference-only)",
            "\n".join(preparation.dependency_asset_ids) or "(none)",
            "visualIdentityRelatedAssets",
        )
        self.prompt_view = readonly(
            "Provider-neutral proposed MASTER prompt (not an approved reference)",
            preparation.master_candidate_prompt,
            "visualIdentityMasterPrompt",
        )
        self.negative_view = readonly(
            "Negative prompt", preparation.negative_prompt, "visualIdentityNegativePrompt"
        )
        self.copy_button = QPushButton("Copy Proposed MASTER Prompt")
        self.copy_button.setObjectName("copyVisualIdentityMasterPrompt")
        self.copy_button.setEnabled(preparation.ready_for_master_candidate)
        self.copy_button.clicked.connect(self._copy_prompt)
        layout.addWidget(self.copy_button)
        self.generate_button = QPushButton("Generate One Local Image Candidate (ComfyUI)")
        self.generate_button.setObjectName("generateLocalVisualCandidate")
        self.generate_button.setEnabled(
            generation_service is not None and preparation.ready_for_master_candidate
        )
        self.generate_button.clicked.connect(self._generate_local)
        layout.addWidget(self.generate_button)
        layout.addWidget(QLabel("OpenAI MASTER preparation scope"))
        self.master_scope = QComboBox()
        self.master_scope.setObjectName("openaiMasterScope")
        self.master_scope.addItem("Independent asset — reviewed CAP only", "asset")
        self.master_scope.addItem("Independent asset — include approved Story for review", "story")
        self.master_scope.addItem("Production Shot — approved Story and governed planning", "shot")
        layout.addWidget(self.master_scope)
        self.openai_prepare_button = QPushButton("Prepare OpenAI MASTER Prompt (Offline)…")
        self.openai_prepare_button.setEnabled(generation_service is not None)
        self.openai_prepare_button.clicked.connect(self._prepare_openai)
        layout.addWidget(self.openai_prepare_button)
        self.openai_workflow_button = QPushButton("OpenAI MASTER Candidate Workflow…")
        self.openai_workflow_button.setEnabled(generation_service is not None)
        self.openai_workflow_button.clicked.connect(lambda: self._prepare_openai(workflow=True))
        layout.addWidget(self.openai_workflow_button)
        note = QLabel(
            "Inspection and prompt preparation are offline, with zero provider calls. "
            "The separate Generate One Local Image Candidate action requires confirmation "
            "and calls XCIC/ComfyUI; it creates only a reviewable Candidate image, not a MASTER. "
            "No action grants approved Canon or Production Approval. "
            "Resolve blockers through a reviewed CAP design decision before continuing. "
            "Once an approved MASTER is locked, use Generate Production References "
            "for MASTER-conditioned derived views."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def _prepare_openai(self, *, workflow: bool = False) -> None:
        if self.generation_service is None:
            return
        from vscs.application.caps.openai_master_preparation import (
            REVIEW_REQUIRED,
            OpenAIMasterPreparationService,
        )
        from vscs.application.story.lifecycle import StoryStatus
        from vscs.presentation.dialogs.story_cap_batch_dialog import CAPContextInspectionDialog

        try:
            service = OpenAIMasterPreparationService(self.generation_service.references)
            scope = self.master_scope.currentData()
            story_id = ""
            if scope in {"story", "shot"}:
                stories = tuple(
                    story
                    for story in service.stories.list_stories()
                    if story.status in {StoryStatus.APPROVED, StoryStatus.LOCKED}
                )
                if not stories:
                    raise ValueError("No approved Story available for this scope")
                names = [f"{story.story_id} — {story.title}" for story in stories]
                choice, ok = QInputDialog.getItem(self, "Approved Story", "Story:", names, 0, False)
                if not ok:
                    return
                story_id = stories[names.index(choice)].story_id
            if scope == "shot":
                plan = service.prepare(story_id, self.preparation.asset_id)
            elif scope in {"asset", "story"}:
                plan = service.prepare_independent(self.preparation.asset_id, story_id=story_id)
            else:
                raise ValueError("Select a MASTER preparation scope")
            report = (
                "OFFLINE ONLY — zero provider calls, no approval\n"
                + f"{self.master_scope.currentText()} | {plan.asset_id} {story_id}\n"
                + (
                    "No Shot authority or production readiness granted.\n"
                    if scope != "shot"
                    else ""
                )
                + ("READY FOR REVIEW" if plan.ready else "BLOCKED")
                + "\n"
                + "\n".join(plan.blockers)
                + "\n\nPrompt:\n"
                + plan.prompt
                + "\n\nNegative constraints:\n"
                + plan.negative_prompt
                + "\n\nField evidence:\n"
                + plan.field_evidence
                + "\n\nRelated locked MASTERs:\n"
                + "\n".join(
                    f"{ref.asset_id} / {ref.reference_id} v{ref.version} — SHA256 {ref.sha256}"
                    for ref in plan.related
                )
                + "\n\nPreparation fingerprint: "
                + plan.fingerprint
            )
            CAPContextInspectionDialog(
                report, self, title="Prepare OpenAI MASTER Prompt (Offline)"
            ).exec()
            if workflow and scope == "shot" and plan.blockers == (REVIEW_REQUIRED,):
                reviewer, ok = QInputDialog.getText(
                    self,
                    "Review environment context",
                    f"Confirm the reviewed fields for {plan.asset_id} match {plan.story_id}, "
                    f"its current Shot context and the displayed {plan.related[0].asset_id} MASTER.\n"
                    "Enter your name and click OK to save this Draft review only. "
                    "Cancel to leave it unchanged. No image request or approval.",
                )
                if not ok:
                    return
                plan = service.confirm_environment_context(plan, reviewer)
                if not plan.ready:
                    raise ValueError("Context changed. Inspect the offline preparation again.")
            if workflow and plan.ready:
                from vscs.application.caps.openai_master_candidates import MasterCandidateService
                from vscs.presentation.widgets.openai_master_candidate_dialog import (
                    OpenAIMasterCandidateDialog,
                )

                candidates = MasterCandidateService(service)
                request = candidates.refresh(plan)
                if request.preparation != plan:
                    raise ValueError("Source changed during prompt inspection; prepare again")
                if OpenAIMasterCandidateDialog(candidates, request, self).exec():
                    self.accept()
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "OpenAI MASTER preparation", str(exc))

    def _generate_local(self) -> None:
        service = self.generation_service
        if service is None or not self.preparation.ready_for_master_candidate:
            return
        answer = QMessageBox.question(
            self,
            "Local Visual Candidate Generation",
            "Generate ONE candidate image using the configured local XCIC/ComfyUI "
            "text-to-image workflow? This uses local GPU resources but no paid "
            "OpenAI image request. Output remains Candidate only and is NOT a "
            "ChatGPT MASTER. No Canon or Production Approval will be granted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            from vscs.presentation.widgets.automation_progress import AutomationProgressRunner

            project, request = service.prepare_request(self.preparation)
            rendered = AutomationProgressRunner(self).run(
                "Local Visual Candidate",
                self.preparation.asset_id,
                lambda: service.render(self.preparation, project, request),
            )
            # Only the provider render ran in the worker. Persist references
            # on the UI thread after revalidating the CAP and review snapshot.
            reference_id = service.persist_candidate(self.preparation, project, request, rendered)
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.critical(self, "Local Visual Candidate", str(exc))
            return
        QMessageBox.information(
            self,
            "Visual Candidate Saved",
            f"Candidate reference {reference_id} created for review. "
            "It is not approved, not a MASTER and not a production reference.",
        )
        self.accept()

    def _copy_prompt(self) -> None:
        if self.preparation.ready_for_master_candidate:
            QApplication.clipboard().setText(self.prompt_view.toPlainText())


def install_visual_identity_preparation(cap_manager: CAPManagerWidget) -> QPushButton | None:
    """Integrate B.5.26 into Canonical Profiles using existing CAP reference services."""
    references = getattr(cap_manager, "references", None)
    caps = getattr(cap_manager, "caps", None)
    if references is None or caps is None:
        return None
    service = VisualCandidateGenerationService(references)
    button = QPushButton("Prepare Visual Identity…")
    button.setToolTip(
        "Inspect reviewed CAP design offline; optionally generate a local ComfyUI Candidate"
    )
    button.setObjectName("prepareVisualIdentityOffline")

    def open_dialog() -> None:
        selected = cap_manager._selected_asset_id()
        if selected is None:
            QMessageBox.information(cap_manager, "Visual Identity", "Select a CAP first.")
            return
        try:
            preparation = service.prepare(selected)
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(cap_manager, "Visual Identity Preparation", str(exc))
            return
        if VisualIdentityPreparationDialog(preparation, service, cap_manager).exec():
            cap_manager.refresh()

    button.clicked.connect(open_dialog)
    outer = cap_manager.layout()
    if outer is None or not outer.count():
        return None
    first = outer.itemAt(0)
    if first is None:
        return None
    controls = first.layout()
    if not isinstance(controls, QHBoxLayout):
        return None
    controls.insertWidget(max(0, controls.count() - 3), button)
    return button
