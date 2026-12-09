"""Integrated B.5.26 CAP image Candidate review: CIEE + consented SIEE."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, override

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from vscs.application.caps.c3_mask_provider_dry_run import inspect_c3_mask_dry_run
from vscs.application.caps.c4_mask_provider_contract import (
    C4ProviderPreparation,
    acknowledge_c4_review,
    prepare_c4_provider_contract,
)
from vscs.application.caps.c4b_isolated_mask_provider import (
    inspect_c4b_local_node_inventory,
    prepare_c4b_isolated_blueprint,
)
from vscs.application.caps.candidate_requalification import (
    CandidateRequalificationError,
    CandidateRequalificationService,
)
from vscs.application.caps.general_visual_correction_triage import (
    candidate_visual_triage,
    semantic_field_suggestions,
)
from vscs.application.caps.geometry_correction_policy import (
    GeometryCorrectionError,
    GeometryDefect,
)
from vscs.application.caps.governed_visual_correction_handoff import (
    GovernedCorrectionProposal,
    prepare_governed_correction_proposal,
)
from vscs.application.caps.human_reviewed_mask_evidence import (
    ReviewedMaskEvidence,
    inspect_reviewed_mask,
    prepare_reviewed_mask,
    preview_mask_bounds,
    save_reviewed_mask_once,
)
from vscs.application.caps.persistent_human_review import (
    list_existing_mask_versions,
    list_human_review_sessions,
    load_human_review_session,
    save_human_review_session,
)
from vscs.application.caps.reference_service import CanonicalReferenceService
from vscs.application.caps.saved_candidate_review import reopen_saved_candidate_review
from vscs.application.caps.spatial_visual_evidence import (
    NormalizedRegion,
    SpatialEvidenceReview,
    VisualEvidenceStatus,
    propose_spatial_evidence,
)
from vscs.application.caps.visual_candidate_quality import (
    CandidateQualityResult,
    CandidateQualityReviewService,
)
from vscs.application.caps.visual_candidate_regeneration import CandidateRegenerationService
from vscs.infrastructure.ai import AICredentialStore
from vscs.infrastructure.ai.openai_semantic_evaluator import OpenAISemanticImageEvaluator
from vscs.infrastructure.configuration import ConfigurationService
from vscs.presentation.dialogs.human_correction_disposition_dialog import (
    HumanCorrectionDispositionDialog,
)
from vscs.presentation.dialogs.source_image_roi_dialog import SourceImageRoiDialog
from vscs.presentation.widgets import cap_manager
from vscs.presentation.widgets.automation_progress import AutomationProgressRunner
from vscs.presentation.widgets.cap_visual_candidate_regeneration import (
    ControlledCandidateRegenerationDialog,
)


def _review_matrix_section(layout: QVBoxLayout, title: str, object_name: str) -> QGridLayout:
    """Create a named stage group so each control stays beside its action."""
    group = QGroupBox(title)
    group.setObjectName(object_name)
    grid = QGridLayout(group)
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(6)
    grid.setColumnStretch(1, 1)
    layout.addWidget(group)
    return grid


class _GuardedHumanReviewDialog(QDialog):
    """Ask before discarding unsaved review via Close, X, or Escape."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.can_close: Callable[[], bool] | None = None
        self._approved_close = False

    def _may_close(self) -> bool:
        if self._approved_close:
            return True
        if self.can_close is not None and not self.can_close():
            return False
        self._approved_close = True
        return True

    @override
    def reject(self) -> None:
        if self._may_close():
            super().reject()

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._may_close():
            event.ignore()
            return
        super().closeEvent(event)


class CandidateQualityReportDialog(QDialog):
    """Non-authoritative, read-only report for a single evaluated Candidate."""

    def __init__(
        self,
        report: CandidateQualityResult,
        relative_report_path: str,
        parent: QWidget | None = None,
        references: CanonicalReferenceService | None = None,
    ) -> None:
        super().__init__(parent)
        self.references = references
        self.setWindowTitle("Visual Candidate Quality Review — Advisory")
        self.setObjectName("visualCandidateQualityReport")
        self.resize(900, 660)
        layout = QVBoxLayout(self)
        status = QLabel(
            f"Decision: {report.decision} — "
            f"Technical: {report.technical.overall_score}/100 — "
            f"Semantic: {report.semantic.overall_score if report.semantic else 'not run'}"
        )
        status.setObjectName("visualCandidateQualityDecision")
        status.setWordWrap(True)
        layout.addWidget(status)
        details = QPlainTextEdit()
        details.setObjectName("visualCandidateQualityDetails")
        details.setReadOnly(True)
        sections = [
            "NON-AUTHORITATIVE: No image, MASTER, Canon or Production Approval.",
            f"Asset: {report.snapshot.asset_id}",
            f"Candidate reference: {report.snapshot.reference_id}",
            f"Image SHA256: {report.snapshot.image_sha256}",
            "Accepted Draft design:",
            *[f"  {name}: {value}" for name, value in report.snapshot.accepted_fields],
            "Deferred / not-established design: "
            + (", ".join(report.snapshot.deferred_fields) or "(none)"),
            "Continuity relationships (advisory, not implied geometry):",
            *[f"  {item}" for item in report.snapshot.continuity],
            "TECHNICAL CHECKS",
            *[
                f"  {item.name}: {item.score}/100 — {item.summary}"
                for item in report.technical.metrics
            ],
        ]
        if report.semantic is None:
            sections.append(
                "SEMANTIC IMAGE ANALYSIS NOT RUN. "
                "Offline technical tests cannot establish whether a console, door, "
                "blue display or other physical feature is actually present."
            )
        else:
            sections.extend(
                (
                    f"SEMANTIC FINDINGS ({report.semantic.provider}, "
                    f"{report.semantic.model}) — advisory",
                    *[
                        f"  {item.name}: {item.score}/100 "
                        f"{'[BLOCKING]' if item.blocking else ''} — "
                        f"{item.summary}"
                        for item in report.semantic.metrics
                    ],
                    "Visible features:",
                    *[f"  {item}" for item in report.semantic.detected_features],
                    "Violations:",
                    *[f"  {item}" for item in report.semantic.violations],
                )
            )
        if report.snapshot.correction_attempt is not None:
            previous = report.snapshot
            sections.extend(
                (
                    "B.5.26D CORRECTIVE GENERATION COMPARISON",
                    f"Correction attempt: {previous.correction_attempt}",
                    f"Source Candidate: {previous.parent_reference_id}",
                    (
                        "Technical: "
                        f"{previous.previous_technical_score} -> "
                        f"{report.technical.overall_score}"
                    ),
                    (
                        "Semantic: "
                        f"{previous.previous_semantic_score} -> "
                        f"{report.semantic.overall_score if report.semantic else 'NOT RUN'}"
                    ),
                    (
                        "Design consistency: "
                        f"{previous.previous_design_consistency_score} -> "
                        + (
                            str(report.current_design_consistency_score)
                            if report.semantic is not None
                            else "NOT RUN"
                        )
                    ),
                    "Improvement in technical score does not establish visual "
                    "continuity. A new consented semantic evaluation is required.",
                )
            )
        sections.extend(
            (
                "SUGGESTED CORRECTIONS / HUMAN CHECKS",
                *[f"  {item}" for item in report.recommendations],
                f"Report stored in: {relative_report_path}",
                "Use the existing gallery's Archive action for an unsuitable Candidate. "
                "If a failed semantic report recommends regeneration, use "
                "Prepare Corrected Local Candidate to review a grounded correction. "
                "An evaluator PASS never triggers Approve or Set as Primary.",
            )
        )
        details.setPlainText("\n".join(sections))
        layout.addWidget(details, 1)
        self.correction_button = QPushButton("Prepare Corrected Local Candidate…")
        self.correction_button.setObjectName("prepareControlledCandidateRegeneration")
        self.correction_button.setEnabled(
            references is not None
            and report.semantic is not None
            and report.semantic.decision.value == "regenerate"
            and report.decision == "REGENERATE_RECOMMENDED"
        )
        self.correction_button.clicked.connect(
            lambda: self._prepare_correction(report, relative_report_path)
        )
        layout.addWidget(self.correction_button)
        self.human_disposition_button = QPushButton(
            "Record Human Correction Finding (No Generation)"
        )
        self.human_disposition_button.setObjectName("recordHumanCandidateCorrection")
        self.human_disposition_button.setEnabled(
            references is not None
            and report.semantic is not None
            and report.decision == "HUMAN_REVIEW_REQUIRED"
            and bool(report.snapshot.accepted_fields)
        )
        self.human_disposition_button.clicked.connect(
            lambda: self._record_human_disposition(report, relative_report_path)
        )
        layout.addWidget(self.human_disposition_button)
        self.general_triage_button = QPushButton(
            "F5.4.2 Review General Visual Correction (No Generation)…"
        )
        self.general_triage_button.setObjectName("generalVisualCorrectionTriage")
        self.general_triage_button.setEnabled(
            report.semantic is not None and bool(report.snapshot.accepted_fields)
        )
        self.general_triage_button.clicked.connect(
            lambda: self._open_general_correction_triage(report)
        )
        layout.addWidget(self.general_triage_button)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _open_general_correction_triage(self, report: CandidateQualityResult) -> None:
        """Review a typed defect in the current saved result; do not persist or generate."""
        dialog = _GuardedHumanReviewDialog(self)
        dialog.setWindowTitle("F5.4.2 — General Visual Correction Review (Advisory)")
        dialog.setObjectName("generalVisualCorrectionTriageDialog")
        dialog.resize(1050, 800)
        outer = QVBoxLayout(dialog)
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        scroll.setObjectName("generalVisualCorrectionScrollableForm")
        outer.addWidget(scroll)
        content = QWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setSpacing(9)
        scroll.setWidget(content)

        finding_grid = _review_matrix_section(
            layout, "Finding and classification (advisory)", "reviewFindingMatrix"
        )

        try:
            baseline = candidate_visual_triage(report)
        except GeometryCorrectionError as exc:
            QMessageBox.warning(self, "General Correction Triage Blocked", str(exc))
            return

        fields = QComboBox(dialog)
        fields.setObjectName("generalTriageReviewedField")
        for check in baseline.mandatory_checks:
            fields.addItem(check.field, check.field)
        finding_grid.addWidget(QLabel("CAP field"), 0, 0)
        finding_grid.addWidget(fields, 0, 1)

        defect = QComboBox(dialog)
        defect.setObjectName("generalTriageDefectType")
        for kind in GeometryDefect:
            defect.addItem(kind.value.replace("_", " "), kind.value)
        finding_grid.addWidget(QLabel("Defect type"), 1, 0)
        finding_grid.addWidget(defect, 1, 1)

        reason = QPlainTextEdit(dialog)
        reason.setObjectName("generalTriageObservedFailure")
        reason.setPlaceholderText(
            "Describe what is visibly wrong with the chosen reviewed field. "
            "Do not invent or change accepted CAP requirements."
        )
        reason.setMaximumBlockCount(40)
        reason.setFixedHeight(90)
        finding_grid.addWidget(QLabel("Observed discrepancy"), 2, 0)
        finding_grid.addWidget(reason, 2, 1)

        suggestions = semantic_field_suggestions(report)
        semantic_hint = QPlainTextEdit(dialog)
        semantic_hint.setObjectName("stageBSourceSemanticSuggestions")
        semantic_hint.setReadOnly(True)
        semantic_hint.setFixedHeight(80)
        finding_grid.addWidget(QLabel("Saved semantic hints (not verified)"), 3, 0)
        finding_grid.addWidget(semantic_hint, 3, 1)
        use_hint = QPushButton("Copy Saved Finding for Human Review (No AI)", dialog)
        use_hint.setObjectName("stageBUseSavedSemanticFinding")
        finding_grid.addWidget(use_hint, 3, 2)

        def show_semantic_hint() -> None:
            values = suggestions.get(str(fields.currentData()), ())
            semantic_hint.setPlainText(
                "Saved semantic report only — no field status inferred.\n"
                + ("\n".join(values) if values else "No field-matched semantic violations.")
            )
            use_hint.setEnabled(bool(values))
            if values and not reason.toPlainText().strip():
                reason.setPlaceholderText(values[0])

        use_hint.clicked.connect(
            lambda: reason.setPlainText(suggestions[str(fields.currentData())][0])
        )
        fields.currentIndexChanged.connect(lambda _index: show_semantic_hint())
        show_semantic_hint()

        details = QPlainTextEdit(dialog)
        details.setObjectName("generalTriageAssessment")
        details.setReadOnly(True)
        details.setMinimumHeight(205)
        details.setPlainText(baseline.describe())
        layout.addWidget(details, 1)

        classify = QPushButton("Classify and Inspect (No Generation)", dialog)
        classify.setObjectName("generalTriageClassify")
        finding_grid.addWidget(classify, 4, 1)

        def inspect() -> None:
            try:
                assessment = candidate_visual_triage(
                    report,
                    selected_field=str(fields.currentData()),
                    selected_defect=GeometryDefect(str(defect.currentData())),
                    observed_failure=reason.toPlainText(),
                )
            except (GeometryCorrectionError, ValueError) as exc:
                QMessageBox.warning(dialog, "Correction Assessment Blocked", str(exc))
                return
            details.setPlainText(assessment.describe())

        classify.clicked.connect(inspect)

        stage_b_grid = _review_matrix_section(
            layout, "Stage B - operator field evidence and ROI", "reviewStageBMatrix"
        )
        evidence_status = QComboBox(dialog)
        evidence_status.setObjectName("spatialEvidenceStatus")
        for state in VisualEvidenceStatus:
            evidence_status.addItem(state.value.replace("_", " "), state.value)
        stage_b_grid.addWidget(QLabel("Field status"), 0, 0)
        stage_b_grid.addWidget(evidence_status, 0, 1)
        roi = QLineEdit(dialog)
        roi.setObjectName("spatialEvidenceROI")
        roi.setReadOnly(True)
        roi.setPlaceholderText("No ROI selected — use the source-image rectangle selector")
        stage_b_grid.addWidget(QLabel("Selected ROI"), 1, 0)
        stage_b_grid.addWidget(roi, 1, 1)
        select_roi = QPushButton("Select ROI on Source Image (No Generation)", dialog)
        select_roi.setObjectName("stageC2SelectSourceROI")
        stage_b_grid.addWidget(select_roi, 1, 2)
        reuse_roi = QPushButton("Reuse Existing FAILED ROI (Confirm)", dialog)
        reuse_roi.setObjectName("stageBReuseReviewedFailedROI")
        stage_b_grid.addWidget(reuse_roi, 1, 3)
        propose = QPushButton("Inspect Stage B Evidence / ROI (No Generation)", dialog)
        propose.setObjectName("spatialEvidenceInspect")
        stage_b_grid.addWidget(propose, 2, 1, 1, 2)

        c1_grid = _review_matrix_section(
            layout, "Stage C1 - reviewed correction handoff (no generation)", "reviewC1Matrix"
        )
        shared_constraint = QLineEdit(dialog)
        shared_constraint.setObjectName("stageC1SharedAtomicConstraint")
        shared_constraint.setPlaceholderText(
            "For correlated FAILED fields: describe one shared atomic visual defect"
        )
        c1_grid.addWidget(QLabel("Shared constraint (multi-field only)"), 1, 0)
        c1_grid.addWidget(shared_constraint, 1, 1, 1, 2)
        source_quotes = QPlainTextEdit(dialog)
        source_quotes.setObjectName("stageC1CorrelatedSourceQuotes")
        source_quotes.setPlaceholderText(
            "For each correlated FAILED field, one line: field|verbatim excerpt from its accepted CAP requirement"
        )
        source_quotes.setFixedHeight(92)
        c1_grid.addWidget(QLabel("Field|CAP-source excerpts"), 2, 0)
        c1_grid.addWidget(source_quotes, 2, 1, 1, 2)
        accepted_source = QPlainTextEdit(dialog)
        accepted_source.setObjectName("stageC1AcceptedSourceRequirements")
        accepted_source.setReadOnly(True)
        accepted_source.setFixedHeight(105)
        accepted_source.setPlainText(
            "\n".join(f"{check.field}: {check.requirement}" for check in baseline.mandatory_checks)
        )
        c1_grid.addWidget(QLabel("Exact accepted CAP source"), 3, 0)
        c1_grid.addWidget(accepted_source, 3, 1, 1, 2)
        separate_ack = QCheckBox(
            "Other FAILED fields are still FAILED and require separately scoped corrections.",
            dialog,
        )
        separate_ack.setObjectName("stageC1SeparateFailuresAcknowledgement")
        c1_grid.addWidget(separate_ack, 4, 0, 1, 3)
        c2_grid = _review_matrix_section(
            layout, "Stage C2 - reviewed mask evidence (no generation)", "reviewC2Matrix"
        )

        current_evidence: SpatialEvidenceReview | None = None
        current_proposal: GovernedCorrectionProposal | None = None
        current_mask: ReviewedMaskEvidence | None = None
        loaded_c1_digest: str | None = None
        session_dirty = False
        mask_previewed = False
        selected_region: NormalizedRegion | None = None
        review_progress = QLabel("0 of " + str(len(baseline.mandatory_checks)) + " fields reviewed")
        review_progress.setObjectName("spatialEvidenceReviewProgress")
        stage_b_grid.addWidget(review_progress, 2, 0)

        sessions_grid = _review_matrix_section(
            layout, "C2.1 - persistent human-review sessions", "reviewSessionsMatrix"
        )
        session_choices = QComboBox(dialog)
        session_choices.setObjectName("c21SavedHumanReviewChoices")
        sessions_grid.addWidget(QLabel("Saved session"), 0, 0)
        sessions_grid.addWidget(session_choices, 0, 1)
        refresh_sessions_button = QPushButton("Refresh Saved Human Reviews (No Generation)", dialog)
        refresh_sessions_button.setObjectName("c21RefreshHumanReviews")
        sessions_grid.addWidget(refresh_sessions_button, 0, 2)
        save_session_button = QPushButton("Save Human Review Session (No Generation)", dialog)
        save_session_button.setObjectName("c21SaveHumanReview")
        sessions_grid.addWidget(save_session_button, 1, 1)
        resume_button = QPushButton("Resume Selected Human Review (No Generation)", dialog)
        resume_button.setObjectName("c21ResumeHumanReview")
        sessions_grid.addWidget(resume_button, 1, 2)
        session_status = QLabel("No saved C2.1 review loaded or written in this dialog.", dialog)
        session_status.setObjectName("c21InlineReviewStatus")
        session_status.setWordWrap(True)
        sessions_grid.addWidget(session_status, 2, 0, 1, 3)

        masks_grid = _review_matrix_section(
            layout, "C2.1 - existing mask versions (inspection only)", "reviewMasksMatrix"
        )
        mask_choices = QComboBox(dialog)
        mask_choices.setObjectName("c21SavedMaskChoices")
        masks_grid.addWidget(QLabel("Saved mask"), 0, 0)
        masks_grid.addWidget(mask_choices, 0, 1)
        refresh_masks_button = QPushButton(
            "Find Masks for Current C1 Proposal (No Generation)", dialog
        )
        refresh_masks_button.setObjectName("c21RefreshMasks")
        masks_grid.addWidget(refresh_masks_button, 0, 2)
        select_mask_button = QPushButton("Inspect Selected Existing Mask (No Generation)", dialog)
        select_mask_button.setObjectName("c21SelectExistingMask")
        masks_grid.addWidget(select_mask_button, 1, 1, 1, 2)

        c3_grid = _review_matrix_section(
            layout, "Stage C3 - mask provider diagnostics (no generation)", "reviewC3Matrix"
        )
        c3_offline = QPushButton("Inspect C3 Offline Provider Mask Dry-Run (No Generation)", dialog)
        c3_offline.setObjectName("stageC3OfflineMaskDryRun")
        c3_grid.addWidget(c3_offline, 0, 0, 1, 2)
        c3_probe = QPushButton("Probe Local ComfyUI C3 Node Schemas (GET Only)", dialog)
        c3_probe.setObjectName("stageC3ComfyGetOnlyProbe")
        c3_grid.addWidget(c3_probe, 0, 2)

        c4_grid = _review_matrix_section(
            layout, "Stage C4A - provider contract (offline only)", "reviewC4AMatrix"
        )
        c4_prepare = QPushButton("Inspect C4A Mask Provider Contract (No Generation)", dialog)
        c4_prepare.setObjectName("stageC4APrepareMaskProvider")
        c4_grid.addWidget(c4_prepare, 0, 0, 1, 2)
        c4_ack = QPushButton("Acknowledge C4A Preparation Review (Not Execution Consent)", dialog)
        c4_ack.setObjectName("stageC4AReviewAcknowledgement")
        c4_grid.addWidget(c4_ack, 1, 2)
        c4_review_entry = QLineEdit(dialog)
        c4_review_entry.setObjectName("stageC4AReviewOnlyPhrase")
        c4_review_entry.setPlaceholderText(
            "Type REVIEW ONLY to acknowledge inspection, not execution"
        )
        c4_grid.addWidget(QLabel("Review phrase"), 1, 0)
        c4_grid.addWidget(c4_review_entry, 1, 1)
        c4_review_status = QLabel(
            "Preparation inspection only. No generation consent or attempts.", dialog
        )
        c4_review_status.setObjectName("stageC4AReviewStatus")
        c4_review_status.setWordWrap(True)
        c4_grid.addWidget(c4_review_status, 2, 0, 1, 3)
        current_c4_preparation: C4ProviderPreparation | None = None

        c4b_grid = _review_matrix_section(
            layout, "Stage C4B - isolated Qwen provider (offline only)", "reviewC4BMatrix"
        )
        c4b_prepare = QPushButton("Inspect C4B Isolated Mask Graph (No Generation)", dialog)
        c4b_prepare.setObjectName("stageC4BIsolatedGraphInspect")
        c4b_grid.addWidget(c4b_prepare, 0, 1)
        c4b_probe = QPushButton("Probe C4B Local Mask Nodes (GET Only)", dialog)
        c4b_probe.setObjectName("stageC4BGetOnlyNodeProbe")
        c4b_grid.addWidget(c4b_probe, 0, 2)
        c4b_warning = QLabel(
            "Requires a CURRENT reviewed C2 mask. Historical masks are blocked. "
            "No files staged or GPU work.",
            dialog,
        )
        c4b_warning.setWordWrap(True)
        c4b_grid.addWidget(c4b_warning, 1, 0, 1, 3)

        def ensure_current_image() -> None:
            source = report.snapshot.image_path
            try:
                if (
                    source.is_symlink()
                    or not source.is_file()
                    or hashlib.sha256(source.read_bytes()).hexdigest()
                    != report.snapshot.image_sha256
                ):
                    raise GeometryCorrectionError(
                        "Candidate image SHA changed; reopen the saved report against the current source"
                    )
            except OSError as exc:
                raise GeometryCorrectionError("Cannot verify current Candidate source") from exc

        def update_review_progress(evidence: SpatialEvidenceReview) -> None:
            failed = sum(
                item.status is VisualEvidenceStatus.FAILED for item in evidence.reviewed_fields
            )
            verified = sum(
                item.status is VisualEvidenceStatus.VERIFIED_BY_OPERATOR
                for item in evidence.reviewed_fields
            )
            review_progress.setText(
                f"Reviewed {failed + verified}/{len(evidence.reviewed_fields)}: "
                f"{failed} FAILED, {verified} VERIFIED, {evidence.outstanding_fields} UNKNOWN"
            )

        def restore_selected_field() -> None:
            nonlocal selected_region, current_proposal, current_mask, mask_previewed
            roi_confirmation.setChecked(False)
            mask_confirmation.setChecked(False)
            current_proposal = None
            current_mask = None
            mask_previewed = False
            selected_region = None
            roi.clear()
            if current_evidence is None:
                evidence_status.setCurrentIndex(0)
                reason.clear()
                show_semantic_hint()
                return
            name = str(fields.currentData())
            item = next((i for i in current_evidence.reviewed_fields if i.field == name), None)
            if item is None:
                return
            evidence_status.setCurrentIndex(evidence_status.findData(item.status.value))
            reason.setPlainText(item.observation)
            show_semantic_hint()
            if item.defect is not None:
                defect.setCurrentIndex(defect.findData(item.defect.value))
            selected_region = item.proposed_region
            if selected_region is not None:
                area = selected_region
                roi.setText(f"{area.x:.8f},{area.y:.8f},{area.width:.8f},{area.height:.8f}")
            else:
                roi.clear()

        fields.currentIndexChanged.connect(lambda _index: restore_selected_field())

        def open_source_roi_selector() -> None:
            nonlocal selected_region, current_proposal, current_mask, mask_previewed
            if str(evidence_status.currentData()) != VisualEvidenceStatus.FAILED.value:
                QMessageBox.warning(
                    dialog, "ROI Selection Blocked", "Select FAILED for the reviewed field first."
                )
                return
            try:
                source_path = report.snapshot.image_path
                if not source_path.is_file():
                    raise GeometryCorrectionError("The saved Candidate image is missing")
                selector = SourceImageRoiDialog(
                    source_path=source_path,
                    expected_source_sha256=report.snapshot.image_sha256,
                    parent=dialog,
                )
                if selector.exec() != QDialog.DialogCode.Accepted:
                    return
                if selector.selected_region is None:
                    raise GeometryCorrectionError("Source-image ROI was not selected")
            except Exception as exc:
                # Never interpolate arbitrary Qt exception text: PySide may embed
                # megabytes of PNG bytes when reporting a failed image overload.
                error_type = type(exc).__name__
                logging.getLogger(__name__).error(
                    "F5.4.2 source ROI selector failed (%s)", error_type
                )
                message = (
                    str(exc)[:240]
                    if isinstance(exc, GeometryCorrectionError)
                    else "Unexpected ROI image/viewer error (details suppressed)."
                )
                QMessageBox.warning(
                    dialog,
                    "ROI Selection Failed",
                    "Could not open or apply the source ROI selector.\n"
                    f"{error_type}: {message}\n"
                    "No Stage B evidence, mask or Candidate was modified.",
                )
                return
            selected_region = selector.selected_region
            area = selected_region
            roi.setText(f"{area.x:.8f},{area.y:.8f},{area.width:.8f},{area.height:.8f}")
            current_proposal = None
            current_mask = None
            mask_previewed = False
            roi_confirmation.setChecked(False)
            mask_confirmation.setChecked(False)
            details.setPlainText(
                "New ROI selected from the original Candidate image. "
                "Press Inspect Stage B Evidence / ROI to record it. "
                "This does not create a mask or authorize generation."
            )

        select_roi.clicked.connect(open_source_roi_selector)

        def reuse_failed_roi() -> None:
            nonlocal selected_region, current_proposal, current_mask, mask_previewed
            if (
                current_evidence is None
                or evidence_status.currentData() != VisualEvidenceStatus.FAILED.value
            ):
                QMessageBox.warning(
                    dialog, "ROI Reuse Blocked", "Review an existing FAILED field first."
                )
                return
            prior = [
                item
                for item in current_evidence.reviewed_fields
                if item.field != fields.currentData()
                and item.status is VisualEvidenceStatus.FAILED
                and item.proposed_region is not None
            ]
            unique = {item.proposed_region for item in prior}
            if len(unique) != 1:
                QMessageBox.warning(
                    dialog,
                    "ROI Reuse Blocked",
                    "A single previously reviewed FAILED ROI is required; "
                    "distinct defects must keep separate scopes.",
                )
                return
            try:
                ensure_current_image()
            except GeometryCorrectionError as exc:
                QMessageBox.warning(dialog, "ROI Reuse Blocked", str(exc))
                return
            consent = QMessageBox.question(
                dialog,
                "Confirm Existing Source ROI",
                f"Use the exact existing source-image ROI from {prior[0].field} "
                f"for {fields.currentData()}? Confirm these failures describe "
                "the same physical region after inspecting the original Candidate. "
                "This does not mark a field verified, save Stage B, or generate an image.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if consent != QMessageBox.StandardButton.Yes:
                return
            selected_region = prior[0].proposed_region
            if selected_region is None:
                return
            roi.setText(
                f"{selected_region.x:.8f},{selected_region.y:.8f},"
                f"{selected_region.width:.8f},{selected_region.height:.8f}"
            )
            current_proposal = None
            current_mask = None
            mask_previewed = False
            roi_confirmation.setChecked(False)
            mask_confirmation.setChecked(False)
            details.setPlainText(
                "Exact ROI copied from an independently FAILED Stage B field after "
                "fresh SHA check and explicit human confirmation. "
                "Now inspect this field's Stage B evidence. No generation or approval."
            )

        reuse_roi.clicked.connect(reuse_failed_roi)

        def inspect_spatial_evidence() -> None:
            nonlocal current_evidence, current_proposal, current_mask, mask_previewed
            nonlocal selected_region, loaded_c1_digest, session_dirty
            try:
                ensure_current_image()
                state = VisualEvidenceStatus(str(evidence_status.currentData()))
                region = selected_region if state is VisualEvidenceStatus.FAILED else None
                evidence = propose_spatial_evidence(
                    baseline,
                    field=str(fields.currentData()),
                    status=state,
                    observation=reason.toPlainText(),
                    defect=(
                        GeometryDefect(str(defect.currentData()))
                        if state is VisualEvidenceStatus.FAILED
                        else None
                    ),
                    region=region,
                    expected_source_sha256=report.snapshot.image_sha256,
                    previous=current_evidence,
                )
            except (GeometryCorrectionError, ValueError) as exc:
                QMessageBox.warning(dialog, "Stage B Evidence Blocked", str(exc))
                return
            current_evidence = evidence
            session_dirty = True
            loaded_c1_digest = None
            if state is not VisualEvidenceStatus.FAILED:
                selected_region = None
                roi.clear()
            current_proposal = None
            current_mask = None
            mask_previewed = False
            roi_confirmation.setChecked(False)
            mask_confirmation.setChecked(False)
            update_review_progress(evidence)
            session_status.setText(
                "Stage B review changed locally; not saved. No image, CAP or attempt changed."
            )
            details.setPlainText(evidence.describe())

        propose.clicked.connect(inspect_spatial_evidence)

        roi_confirmation = QCheckBox(
            "I inspected the ROI against the source image (not a mask or execution consent).",
            dialog,
        )
        roi_confirmation.setObjectName("stageCReviewedROIConfirmation")
        c1_grid.addWidget(roi_confirmation, 0, 0, 1, 2)
        stage_c = QPushButton("Inspect Stage C Governed Handoff (No Generation)", dialog)
        stage_c.setObjectName("stageCGovernedCorrectionInspect")
        c1_grid.addWidget(stage_c, 0, 2)

        def parse_source_quotes() -> dict[str, str]:
            raw = source_quotes.toPlainText().strip()
            if not raw:
                return {}
            if len(raw) > 4000:
                raise GeometryCorrectionError("Correlated source excerpts are too long")
            mapping: dict[str, str] = {}
            for line in raw.splitlines():
                field, divider, quote = line.partition("|")
                field, quote = field.strip(), quote.strip()
                if not divider or not field or not quote or field in mapping:
                    raise GeometryCorrectionError(
                        "Use unique field|exact accepted CAP excerpt lines for correlations"
                    )
                mapping[field] = quote
            return mapping

        def invalidate_c1_scope() -> None:
            nonlocal current_proposal, current_mask, mask_previewed, session_dirty
            if current_proposal is not None:
                session_dirty = True
                current_proposal = None
                current_mask = None
                mask_previewed = False
                roi_confirmation.setChecked(False)
                mask_confirmation.setChecked(False)
                session_status.setText(
                    "C1 mapping edited; previous handoff invalidated. Reconfirm ROI and inspect C1."
                )

        shared_constraint.textChanged.connect(lambda _text: invalidate_c1_scope())
        source_quotes.textChanged.connect(invalidate_c1_scope)
        separate_ack.toggled.connect(lambda _checked: invalidate_c1_scope())

        def inspect_governed_handoff() -> None:
            nonlocal current_proposal, current_mask, mask_previewed, session_dirty
            if current_evidence is None:
                QMessageBox.warning(
                    dialog, "Stage C Handoff Blocked", "Complete Stage B field review first."
                )
                return
            try:
                ensure_current_image()
                proposal = prepare_governed_correction_proposal(
                    current_evidence,
                    target_field=str(fields.currentData()),
                    expected_source_sha256=report.snapshot.image_sha256,
                    reviewer_confirmed_roi=roi_confirmation.isChecked(),
                    correlated_field_quotes=parse_source_quotes(),
                    shared_atomic_constraint=shared_constraint.text(),
                    confirm_separate_failures=separate_ack.isChecked(),
                )
            except GeometryCorrectionError as exc:
                QMessageBox.warning(dialog, "Stage C Handoff Blocked", str(exc))
                return
            if loaded_c1_digest is not None and proposal.proposal_sha256 != loaded_c1_digest:
                QMessageBox.warning(
                    dialog,
                    "Stage C1 Resume Blocked",
                    "Restored C1 provenance digest no longer matches. "
                    "Review Stage B again before issuing a new C1 proposal.",
                )
                return
            current_proposal = proposal
            session_dirty = True
            current_mask = None
            mask_previewed = False
            session_status.setText(
                "C1 scope inspected locally; save C2.1 session to retain this mapping. "
                "No mask, GPU call or attempt was made."
            )
            details.setPlainText(proposal.describe())

        stage_c.clicked.connect(inspect_governed_handoff)

        preview_button = QPushButton("Preview Stage C2 Editable Region (No Generation)", dialog)
        preview_button.setObjectName("stageC2PreviewMask")
        c2_grid.addWidget(preview_button, 0, 0, 1, 2)

        mask_confirmation = QCheckBox(
            "I reviewed the mask preview against the source image; the white area is editable.",
            dialog,
        )
        mask_confirmation.setObjectName("stageC2MaskReviewConfirmation")
        c2_grid.addWidget(mask_confirmation, 1, 0, 1, 2)
        inspect_mask_button = QPushButton("Inspect C2 Mask Evidence (No Generation)", dialog)
        inspect_mask_button.setObjectName("stageC2InspectMaskEvidence")
        c2_grid.addWidget(inspect_mask_button, 0, 2)
        save_mask_button = QPushButton("Save C2 Mask Evidence (No Generation)", dialog)
        save_mask_button.setObjectName("stageC2SaveMaskEvidence")
        c2_grid.addWidget(save_mask_button, 1, 2)

        def preview_mask() -> None:
            nonlocal mask_previewed, current_mask
            if current_proposal is None:
                QMessageBox.warning(dialog, "Stage C2 Blocked", "Inspect Stage C1 handoff first.")
                return
            try:
                _size, bounds = preview_mask_bounds(
                    current_proposal, source_path=report.snapshot.image_path
                )
                preview = QPixmap(str(report.snapshot.image_path))
                if preview.isNull():
                    raise GeometryCorrectionError("Source preview could not be loaded")
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Stage C2 Preview Blocked", str(exc))
                return
            left, top, right, bottom = bounds
            painter = QPainter(preview)
            try:
                painter.fillRect(left, top, right - left, bottom - top, QColor(255, 0, 0, 75))
                painter.setPen(QPen(QColor(255, 40, 40), 3))
                painter.drawRect(left, top, right - left - 1, bottom - top - 1)
            finally:
                painter.end()
            window = QDialog(dialog)
            window.setWindowTitle("C2 Source-bound editable area preview (red overlay)")
            window.setObjectName("stageC2MaskPreviewDialog")
            window_layout = QVBoxLayout(window)
            label = QLabel(window)
            label.setPixmap(
                preview.scaled(
                    760,
                    520,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            window_layout.addWidget(label)
            window_layout.addWidget(
                QLabel("Red overlay = proposed editable pixels; all other pixels protected.")
            )
            mask_previewed = True
            current_mask = None
            mask_confirmation.setChecked(False)
            window.exec()

        preview_button.clicked.connect(preview_mask)

        def inspect_mask() -> None:
            nonlocal current_mask
            if current_proposal is None or not mask_previewed:
                QMessageBox.warning(
                    dialog, "Stage C2 Blocked", "Preview the source-bound mask first."
                )
                return
            try:
                evidence = prepare_reviewed_mask(
                    current_proposal,
                    source_path=report.snapshot.image_path,
                    reviewer_confirmed_mask=mask_confirmation.isChecked(),
                )
                inspect_reviewed_mask(
                    evidence,
                    proposal=current_proposal,
                    source_path=report.snapshot.image_path,
                )
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Stage C2 Evidence Blocked", str(exc))
                return
            current_mask = evidence
            details.setPlainText(evidence.describe())

        inspect_mask_button.clicked.connect(inspect_mask)

        def save_mask() -> None:
            if current_mask is None or current_proposal is None:
                QMessageBox.warning(
                    dialog, "Stage C2 Save Blocked", "Inspect reviewed mask evidence first."
                )
                return
            if not mask_confirmation.isChecked():
                QMessageBox.warning(
                    dialog, "Stage C2 Save Blocked", "Mask review confirmation is required."
                )
                return
            directory = (
                report.snapshot.project_root
                / "Canonical Assets"
                / report.snapshot.asset_id
                / ".metadata"
                / "spatial_masks"
            )
            try:
                if not directory.exists():
                    if not directory.parent.is_dir() or directory.parent.is_symlink():
                        raise GeometryCorrectionError("Canonical metadata directory unavailable")
                    directory.mkdir()
                path = save_reviewed_mask_once(
                    current_mask,
                    proposal=current_proposal,
                    source_path=report.snapshot.image_path,
                    destination_directory=directory,
                )
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Stage C2 Save Blocked", str(exc))
                return
            details.setPlainText(
                current_mask.describe()
                + f"\\nSaved exclusive non-authoritative mask evidence: {path}"
            )

        save_mask_button.clicked.connect(save_mask)

        def refresh_sessions() -> None:
            session_choices.clear()
            try:
                paths = list_human_review_sessions(report.snapshot)
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Saved Review List Blocked", str(exc))
                return
            for path in paths:
                session_choices.addItem(path.name, str(path))
            details.setPlainText(
                f"{len(paths)} saved human-review session(s) available. "
                "Choose one explicitly; nothing was restored or approved."
            )

        def has_unrecorded_editor_changes() -> bool:
            """Detect edits not yet committed with Inspect Stage B."""
            if current_evidence is None:
                return bool(reason.toPlainText().strip() or selected_region is not None)
            name = str(fields.currentData())
            item = next(
                (field for field in current_evidence.reviewed_fields if field.field == name),
                None,
            )
            if item is None:
                return False
            return (
                str(evidence_status.currentData()) != item.status.value
                or reason.toPlainText().strip() != item.observation
                or selected_region != item.proposed_region
                or (
                    item.status is VisualEvidenceStatus.FAILED
                    and (item.defect is None or str(defect.currentData()) != item.defect.value)
                )
            )

        def save_session() -> None:
            nonlocal session_dirty, loaded_c1_digest
            if current_evidence is None:
                QMessageBox.warning(
                    dialog, "Human Review Save Blocked", "Review a Stage B field first."
                )
                return
            if has_unrecorded_editor_changes():
                QMessageBox.warning(
                    dialog,
                    "Human Review Save Blocked",
                    "The selected field has unrecorded edits. "
                    "Click Inspect Stage B Evidence / ROI before saving.",
                )
                return
            try:
                path = save_human_review_session(
                    report.snapshot, current_evidence, proposal=current_proposal
                )
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Human Review Save Blocked", str(exc))
                return
            session_dirty = False
            loaded_c1_digest = (
                current_proposal.proposal_sha256 if current_proposal is not None else None
            )
            refresh_sessions()
            session_choices.setCurrentIndex(session_choices.findData(str(path)))
            session_status.setText(
                f"SAVED immutable C2.1 review: {path.name}. "
                "Field statuses and C1 scope are advisory only; no approval or execution."
            )
            details.setPlainText(
                "C2.1 HUMAN REVIEW SESSION SAVED (NO GENERATION)\n"
                f"Immutable session: {path}\n"
                "Stage B evidence retained for explicit resumption. "
                "No C1/C2 operator confirmation is persisted as authority."
            )

        def resume_session() -> None:
            nonlocal current_evidence, current_proposal, current_mask, mask_previewed
            nonlocal selected_region, loaded_c1_digest, session_dirty
            selected = session_choices.currentData()
            if not isinstance(selected, str) or not selected:
                QMessageBox.warning(dialog, "Resume Blocked", "Choose a saved session first.")
                return
            try:
                saved = load_human_review_session(report.snapshot, baseline, path=Path(selected))
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Resume Blocked", str(exc))
                return
            current_evidence = saved.review
            loaded_c1_digest = saved.proposal_sha256
            session_dirty = False
            current_proposal = None
            current_mask = None
            mask_previewed = False
            selected_region = None
            roi_confirmation.setChecked(False)
            mask_confirmation.setChecked(False)
            scope = saved.c1_scope
            shared_constraint.setText(scope.shared_atomic_constraint if scope else "")
            source_quotes.setPlainText(
                "\n".join(f"{field}|{quote}" for field, quote in scope.field_source_quotes)
                if scope
                else ""
            )
            separate_ack.setChecked(scope.confirm_separate_failures if scope else False)
            if scope is not None:
                target_index = fields.findData(scope.target_field)
                if target_index >= 0:
                    fields.setCurrentIndex(target_index)
            update_review_progress(saved.review)
            restore_selected_field()
            session_status.setText(
                f"RESTORED {saved.path.name}. Reconfirm source ROI and inspect C1; "
                "no saved consent or approval was restored."
            )
            details.setPlainText(
                saved.review.describe()
                + "\nC2.1 RESTORED SAVED REVIEW (NO GENERATION)"
                + f"\nSaved: {saved.saved_utc}"
                + f"\nPreviously recorded C1 digest: {saved.proposal_sha256 or 'none'}"
                + "\nC1 and C2 acknowledgements reset; re-inspect and confirm explicitly."
            )

        def refresh_masks() -> None:
            mask_choices.clear()
            if current_proposal is None:
                QMessageBox.warning(
                    dialog, "Mask List Blocked", "Inspect the current C1 handoff first."
                )
                return
            try:
                versions = list_existing_mask_versions(report.snapshot, proposal=current_proposal)
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Mask List Blocked", str(exc))
                return
            for item in versions:
                state = "CURRENT" if item.matches_current_proposal else "HISTORICAL"
                mask_choices.addItem(f"[{state}] {item.path.name}", str(item.path))
            details.setPlainText(
                f"{len(versions)} saved mask version(s) inspected. "
                "Only an exact current-proposal match is source-bound; "
                "historical masks are not authorized for this proposal. "
                "No version is selected for execution."
            )
            mask_choices.setCurrentIndex(-1)

        def inspect_existing_mask() -> None:
            if current_proposal is None:
                QMessageBox.warning(dialog, "Existing Mask Blocked", "Inspect C1 first.")
                return
            chosen = mask_choices.currentData()
            if not isinstance(chosen, str) or not chosen:
                QMessageBox.warning(dialog, "Existing Mask Blocked", "Select a mask version first.")
                return
            try:
                versions = list_existing_mask_versions(report.snapshot, proposal=current_proposal)
                matched = next((v for v in versions if str(v.path) == chosen), None)
                if matched is None:
                    raise GeometryCorrectionError("Selected mask is stale or invalid")
            except (GeometryCorrectionError, OSError) as exc:
                QMessageBox.warning(dialog, "Existing Mask Blocked", str(exc))
                return
            details.setPlainText(
                "C2.1 SELECTED EXISTING MASK EVIDENCE (NO GENERATION)\n"
                + matched.describe()
                + "\nThis selects evidence for inspection only. "
                "No GPU/provider compatibility, generation or approval is authorized."
            )

        def inspect_c3(*, probe: bool) -> None:
            if current_proposal is None:
                QMessageBox.warning(
                    dialog,
                    "Stage C3 Blocked",
                    "Reinspect and confirm the current Stage C1 handoff first.",
                )
                return
            selected_path = mask_choices.currentData()
            chosen = (
                Path(selected_path) if isinstance(selected_path, str) and selected_path else None
            )
            if probe:
                consent = QMessageBox.question(
                    dialog,
                    "C3 Local GET-only Probe",
                    "Query local ComfyUI at http://127.0.0.1:8188 using GET "
                    "/object_info and GET /system_stats only? No /prompt, "
                    "image staging, GPU generation, API payment or attempt reservation.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if consent != QMessageBox.StandardButton.Yes:
                    return
            try:
                result = inspect_c3_mask_dry_run(
                    report.snapshot,
                    current_proposal,
                    selected_mask_path=chosen,
                    probe_local_comfyui=probe,
                )
            except (GeometryCorrectionError, OSError, ValueError, RuntimeError) as exc:
                QMessageBox.warning(dialog, "Stage C3 Dry-Run Blocked", str(exc))
                return
            details.setPlainText(result.describe())

        c3_offline.clicked.connect(lambda: inspect_c3(probe=False))
        c3_probe.clicked.connect(lambda: inspect_c3(probe=True))

        def inspect_c4_preparation() -> None:
            nonlocal current_c4_preparation
            current_c4_preparation = None
            if current_proposal is None:
                QMessageBox.warning(
                    dialog,
                    "Stage C4A Blocked",
                    "Reinspect the current C1 proposal before preparing C4A.",
                )
                return
            selected_path = mask_choices.currentData()
            chosen = (
                Path(selected_path) if isinstance(selected_path, str) and selected_path else None
            )
            try:
                prepared = prepare_c4_provider_contract(
                    report.snapshot, current_proposal, selected_mask_path=chosen
                )
            except (GeometryCorrectionError, OSError, ValueError, RuntimeError) as exc:
                QMessageBox.warning(dialog, "Stage C4A Preparation Blocked", str(exc))
                return
            current_c4_preparation = prepared
            c4_review_entry.clear()
            c4_review_status.setText(
                "C4A preparation inspected. Type REVIEW ONLY below to acknowledge review."
            )
            details.setPlainText(prepared.describe())

        def acknowledge_c4_preparation() -> None:
            if current_c4_preparation is None or current_proposal is None:
                c4_review_status.setText("BLOCKED: inspect the C4A provider contract first.")
                QMessageBox.warning(
                    dialog, "Stage C4A Review Blocked", "Inspect C4A preparation first."
                )
                return
            selected_path = mask_choices.currentData()
            chosen = (
                Path(selected_path) if isinstance(selected_path, str) and selected_path else None
            )
            try:
                latest = prepare_c4_provider_contract(
                    report.snapshot, current_proposal, selected_mask_path=chosen
                )
                if latest != current_c4_preparation:
                    raise GeometryCorrectionError(
                        "C4A input or provider contract changed; inspect preparation again"
                    )
            except (GeometryCorrectionError, OSError, ValueError, RuntimeError) as exc:
                c4_review_status.setText("BLOCKED: C4A preparation changed. Reinspect first.")
                QMessageBox.warning(dialog, "Stage C4A Review Blocked", str(exc))
                return
            try:
                receipt = acknowledge_c4_review(latest, operator_text=c4_review_entry.text())
            except GeometryCorrectionError as exc:
                c4_review_status.setText(
                    "BLOCKED: type exactly REVIEW ONLY. "
                    "No generation consent or attempt reservation was granted."
                )
                QMessageBox.warning(dialog, "Stage C4A Review Blocked", str(exc))
                return
            c4_review_status.setText(
                "REVIEW ACKNOWLEDGED — NO GENERATION. "
                "No provider job, registration or attempt reservation."
            )
            details.setPlainText(
                latest.describe()
                + "\\nC4A REVIEW ACKNOWLEDGED (MEMORY ONLY / NO GENERATION)"
                + f"\\nPreparation SHA-256: {receipt.preparation_sha256}"
                + "\\nExecution remains blocked; no permanent consent was recorded."
            )

        c4_prepare.clicked.connect(inspect_c4_preparation)
        c4_ack.clicked.connect(acknowledge_c4_preparation)

        def inspect_c4b_blueprint() -> None:
            if current_proposal is None:
                QMessageBox.warning(
                    dialog, "Stage C4B Blocked", "Reinspect the reviewed C1 proposal first."
                )
                return
            selected_path = mask_choices.currentData()
            chosen = (
                Path(selected_path) if isinstance(selected_path, str) and selected_path else None
            )
            if chosen is None:
                QMessageBox.warning(
                    dialog, "Stage C4B Blocked", "Select an existing CURRENT C2 mask."
                )
                return
            try:
                result = prepare_c4b_isolated_blueprint(
                    report.snapshot, current_proposal, selected_mask_path=chosen
                )
            except (GeometryCorrectionError, OSError, ValueError, RuntimeError) as exc:
                details.setPlainText(
                    "STAGE C4B ISOLATED GRAPH: BLOCKED (NO GENERATION)\\n"
                    + str(exc)
                    + "\\nNo image staging, GPU inference or attempt reservation."
                )
                QMessageBox.warning(dialog, "Stage C4B Blocked", str(exc))
                return
            details.setPlainText(result.describe())

        c4b_prepare.clicked.connect(inspect_c4b_blueprint)

        def probe_c4b_local_nodes() -> None:
            confirmed = QMessageBox.question(
                dialog,
                "C4B Local GET-only Probe",
                "Query local ComfyUI using only GET /object_info and GET /system_stats? "
                "This does NOT stage files, generate images, approve a provider, "
                "reserve an attempt or register a Candidate.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if confirmed != QMessageBox.StandardButton.Yes:
                return
            try:
                inventory = inspect_c4b_local_node_inventory()
            except (OSError, ValueError, RuntimeError) as exc:
                details.setPlainText(
                    "STAGE C4B NODE INVENTORY: UNAVAILABLE (GET ONLY)\n"
                    + type(exc).__name__
                    + "\nNo ComfyUI POST, generation or attempt reservation."
                )
                return
            details.setPlainText(inventory.describe())

        c4b_probe.clicked.connect(probe_c4b_local_nodes)

        refresh_sessions_button.clicked.connect(refresh_sessions)
        save_session_button.clicked.connect(save_session)
        resume_button.clicked.connect(resume_session)
        refresh_masks_button.clicked.connect(refresh_masks)
        select_mask_button.clicked.connect(inspect_existing_mask)
        refresh_sessions()
        details.setPlainText(baseline.describe())
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)

        def can_close_review() -> bool:
            if not session_dirty and not has_unrecorded_editor_changes():
                return True
            outcome = QMessageBox.question(
                dialog,
                "Unsaved C2.1 Human Review",
                "Human review changes have not been saved as a C2.1 session. "
                "Closing will discard the current Stage B/C1 session. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            return outcome == QMessageBox.StandardButton.Yes

        dialog.can_close = can_close_review
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()

    def _record_human_disposition(
        self, report: CandidateQualityResult, relative_report_path: str
    ) -> None:
        if self.references is None:
            return
        source = report.snapshot.project_root / relative_report_path
        editor = HumanCorrectionDispositionDialog(report.snapshot, source, self)
        if editor.exec() != QDialog.DialogCode.Accepted:
            return
        self.human_disposition_button.setEnabled(False)
        QMessageBox.information(
            self,
            "Human Review Decision Saved",
            "A separate, immutable reviewer finding was recorded. "
            "The original semantic report remains unchanged. "
            "Use Correct From Saved Review to inspect the governed correction "
            "attempt; no image has been generated.",
        )

    def _prepare_correction(
        self, report: CandidateQualityResult, relative_report_path: str
    ) -> None:
        if self.references is None:
            return
        path = report.snapshot.project_root / relative_report_path
        try:
            dialog = ControlledCandidateRegenerationDialog(
                self.references,
                report.snapshot.asset_id,
                report.snapshot.reference_id,
                path,
                self,
            )
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "Corrective Candidate Blocked", str(exc))
            return
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()


def _review_selected(dialog: Any) -> None:
    gallery = getattr(dialog, "reference_gallery", None)
    selected = None if gallery is None else gallery.selected_reference()
    profile = getattr(dialog, "profile", None)
    refs = getattr(dialog, "reference_service", None)
    if selected is None or profile is None or refs is None:
        QMessageBox.information(dialog, "Candidate Quality", "Select a local Candidate first.")
        return
    service = CandidateQualityReviewService(refs)
    try:
        snapshot = service.snapshot(profile.asset_id, selected.id)
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(dialog, "Candidate Quality", str(exc))
        return
    choice = QMessageBox.question(
        dialog,
        "Candidate Quality Review",
        "Run offline technical checks only (No), or include ONE billable "
        "OpenAI vision-based semantic evaluation (Yes)?\n\n"
        "Semantic review can assess visible CAP design adherence, invented "
        "features and continuity, but is advisory and does not approve images. "
        "Exact cost is unavailable. Cancel performs no operation.",
        QMessageBox.StandardButton.Yes
        | QMessageBox.StandardButton.No
        | QMessageBox.StandardButton.Cancel,
        QMessageBox.StandardButton.Cancel,
    )
    if choice == QMessageBox.StandardButton.Cancel:
        return
    provider = None
    if choice == QMessageBox.StandardButton.Yes:
        try:
            config = ConfigurationService()
            config.load()
            key = AICredentialStore().get_openai_api_key()
            if not key:
                raise ValueError("OpenAI API key is not configured in VSCS Settings")
            provider = OpenAISemanticImageEvaluator(
                api_key=key, model=config.settings.ai.openai_model
            )
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(dialog, "Candidate Quality", str(exc))
            return
    try:
        result = AutomationProgressRunner(dialog).run(
            "Candidate Quality Review",
            snapshot.asset_id,
            lambda: service.evaluate(snapshot, semantic_provider=provider),
            may_charge=provider is not None,
        )
        report_path = service.save(result)
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.critical(dialog, "Candidate Quality", str(exc))
        return
    report_dialog = CandidateQualityReportDialog(
        result, str(report_path.relative_to(snapshot.project_root)), dialog, refs
    )
    if report_dialog.exec() == QDialog.DialogCode.Accepted:
        dialog._refresh_references()


def _requalify_selected(dialog: Any) -> None:
    gallery = getattr(dialog, "reference_gallery", None)
    selected = None if gallery is None else gallery.selected_reference()
    profile = getattr(dialog, "profile", None)
    refs = getattr(dialog, "reference_service", None)
    if selected is None or profile is None or refs is None:
        QMessageBox.information(
            dialog, "Candidate Requalification", "Select a local Candidate first."
        )
        return
    service = CandidateRequalificationService(refs)
    try:
        plan = service.prepare(profile.asset_id, selected.id)
    except (OSError, ValueError) as exc:
        QMessageBox.warning(dialog, "Candidate Requalification Blocked", str(exc))
        return
    confirm = QDialog(dialog)
    confirm.setObjectName("candidateRequalificationDialog")
    confirm.setWindowTitle("Requalify Existing Candidate (Offline) — Human QC")
    confirm.resize(780, 510)
    content = QVBoxLayout(confirm)
    explanation = QLabel(
        "Original image SHA-256: " + plan.image_sha256 + "\n"
        "Previous design fingerprint: " + plan.previous_specification_fingerprint + "\n"
        "Current design fingerprint: " + plan.current_specification_fingerprint + "\n"
        "Changed reviewed fields: " + ", ".join(plan.changed_fields) + "\n\n"
        "This reuses identical PNG bytes in a separate, auditable Candidate record. "
        "The original Candidate and its provenance remain untouched. "
        "It does NOT approve any image or CAP and does NOT generate an image. "
        "A fresh independent Candidate Quality Review remains mandatory."
    )
    explanation.setWordWrap(True)
    content.addWidget(explanation)
    content.addWidget(QLabel("Reviewer identity"))
    reviewer = QLineEdit()
    reviewer.setObjectName("candidateRequalificationReviewer")
    content.addWidget(reviewer)
    content.addWidget(QLabel("Independent acceptance rationale (15+ characters)"))
    rationale = QPlainTextEdit()
    rationale.setObjectName("candidateRequalificationRationale")
    content.addWidget(rationale)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create Requalified Candidate")

    def authorize() -> None:
        if not reviewer.text().strip() or len(rationale.toPlainText().strip()) < 15:
            QMessageBox.warning(
                confirm, "Human QC Required", "Enter reviewer and rationale (15+ characters)."
            )
            return
        if (
            QMessageBox.question(
                confirm,
                "Confirm Offline Candidate Requalification?",
                "Create a new Candidate using unchanged image bytes and current reviewed CAP "
                "provenance? Original records remain unchanged; no approval or generation occurs.",
            )
            is QMessageBox.StandardButton.Yes
        ):
            confirm.accept()

    buttons.accepted.connect(authorize)
    buttons.rejected.connect(confirm.reject)
    content.addWidget(buttons)
    if not confirm.exec():
        return
    try:
        new_id = service.accept(plan, reviewer.text(), rationale.toPlainText())
    except (CandidateRequalificationError, OSError, RuntimeError, ValueError) as exc:
        QMessageBox.critical(dialog, "Candidate Requalification Not Saved", str(exc))
        return
    dialog._refresh_references()
    QMessageBox.information(
        dialog,
        "Requalified Candidate Created",
        f"New Candidate #{new_id} was created with unchanged image bytes. "
        "Select the new requalified Candidate in the gallery and click Review Visual Candidate…. "
        "The original Candidate remains unchanged.",
    )


def _reopen_saved_candidate_review(dialog: Any) -> None:
    """Open saved semantic evidence directly without any provider request."""
    gallery = getattr(dialog, "reference_gallery", None)
    selected = None if gallery is None else gallery.selected_reference()
    profile = getattr(dialog, "profile", None)
    refs = getattr(dialog, "reference_service", None)
    if selected is None or profile is None or refs is None:
        QMessageBox.information(dialog, "Saved Candidate Review", "Select a Candidate first.")
        return
    try:
        service = CandidateQualityReviewService(refs)
        result, path = reopen_saved_candidate_review(service, profile.asset_id, selected.id)
        relative = str(path.relative_to(result.snapshot.project_root))
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(dialog, "Saved Candidate Review Unavailable", str(exc))
        return
    window = CandidateQualityReportDialog(result, relative, dialog, refs)
    if window.exec() == QDialog.DialogCode.Accepted:
        dialog._refresh_references()


def _correct_from_saved_report(dialog: Any) -> None:
    gallery = getattr(dialog, "reference_gallery", None)
    selected = None if gallery is None else gallery.selected_reference()
    profile = getattr(dialog, "profile", None)
    refs = getattr(dialog, "reference_service", None)
    if selected is None or profile is None or refs is None:
        QMessageBox.information(dialog, "Controlled Correction", "Select a local Candidate.")
        return
    try:
        service = CandidateRegenerationService(refs)
        path = service.latest_semantic_report(profile.asset_id, selected.id)
        window = ControlledCandidateRegenerationDialog(
            refs, profile.asset_id, selected.id, path, dialog
        )
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(dialog, "Controlled Correction Unavailable", str(exc))
        return
    if window.exec() == QDialog.DialogCode.Accepted:
        dialog._refresh_references()


def _record_human_from_saved_report(dialog: Any) -> None:
    """Use previously billed semantic evidence; no new AI provider call."""
    gallery = getattr(dialog, "reference_gallery", None)
    selected = None if gallery is None else gallery.selected_reference()
    profile = getattr(dialog, "profile", None)
    refs = getattr(dialog, "reference_service", None)
    if selected is None or profile is None or refs is None:
        QMessageBox.information(dialog, "Human Review", "Select a local Candidate first.")
        return
    try:
        service = CandidateRegenerationService(refs)
        saved_report = service.latest_semantic_report(profile.asset_id, selected.id)
        snapshot = service.quality.snapshot(profile.asset_id, selected.id)
        editor = HumanCorrectionDispositionDialog(snapshot, saved_report, dialog)
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(dialog, "Human Correction Unavailable", str(exc))
        return
    if editor.exec() == QDialog.DialogCode.Accepted:
        QMessageBox.information(
            dialog,
            "Human Correction Recorded",
            "Review finding saved separately from the semantic report. "
            "Now select 'Correct From Saved Review…' to inspect attempt "
            "eligibility and the proposed source-conditioned edit. "
            "No generation has occurred.",
        )


def _update_button(dialog: Any) -> None:
    button = getattr(dialog, "candidate_quality_button", None)
    saved_button = getattr(dialog, "candidate_saved_review_button", None)
    correction_button = getattr(dialog, "candidate_correction_button", None)
    human_button = getattr(dialog, "candidate_human_correction_button", None)
    gallery = getattr(dialog, "reference_gallery", None)
    selected = None if gallery is None else gallery.selected_reference()
    from vscs.domain.caps import (
        CanonicalReferenceRole,
        CanonicalReferenceStatus,
        CanonicalReferenceType,
    )

    profile = getattr(dialog, "profile", None)
    root = getattr(dialog, "project_directory", None)
    enabled = False
    if (
        selected is not None
        and profile is not None
        and root is not None
        and selected.cap_id == profile.id
        and selected.reference_type is CanonicalReferenceType.IMAGE
        and selected.role is CanonicalReferenceRole.SUPPLEMENTARY
        and selected.status is CanonicalReferenceStatus.CANDIDATE
        and not selected.locked
    ):
        # Match the service's managed B.5.26 source scope, not just Candidate status.
        # A governed derived view is also Supplementary/Candidate but has different
        # lineage and must use gallery approval and shot-specific review.
        try:
            project = Path(root).resolve()
            image = (project / selected.file_path).resolve()
            asset_root = project / "Canonical Assets" / profile.asset_id
            manifest = asset_root / ".metadata" / "visual" / f"{image.stem}.json"
            enabled = (
                image.parent == asset_root / "Images" / "Visual Candidates"
                and image.is_file()
                and manifest.is_file()
            )
        except (OSError, RuntimeError, ValueError):
            enabled = False
    if button is not None:
        button.setEnabled(enabled)
    requalify = getattr(dialog, "candidate_requalification_button", None)
    if requalify is not None:
        requalify.setEnabled(enabled)
    if saved_button is not None:
        saved_button.setEnabled(enabled)
    if correction_button is not None:
        correction_button.setEnabled(enabled)
    if human_button is not None:
        human_button.setEnabled(enabled)


def install_visual_candidate_quality_review() -> None:
    """Extend the existing editor, leaving legacy evaluation controls intact."""
    editor = cap_manager.CAPEditorDialog
    if getattr(editor, "_candidate_quality_installed", False):
        return
    original_init = editor.__init__
    original_refresh = editor._refresh_references

    def quality_init(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        self.candidate_quality_button = QPushButton("Review Visual Candidate…")
        self.candidate_quality_button.setObjectName("reviewVisualCandidateQuality")
        self.candidate_quality_button.setToolTip(
            "B.5.26 local Visual Candidates only: CIEE technical inspection plus "
            "optional paid SIEE. Governed derived views use gallery approval and Production Preparation."
        )
        self.candidate_quality_button.clicked.connect(lambda: _review_selected(self))
        self.layout().insertWidget(2, self.candidate_quality_button)
        self.candidate_requalification_button = QPushButton(
            "Requalify Existing Candidate (Offline)…"
        )
        self.candidate_requalification_button.setObjectName("requalifyExistingVisualCandidate")
        self.candidate_requalification_button.setToolTip(
            "B.5.26 local Visual Candidates only: independently attest reuse of unchanged "
            "Candidate PNG bytes under a revised CAP; "
            "requires a new quality review and never generates or approves an image"
        )
        self.candidate_requalification_button.clicked.connect(lambda: _requalify_selected(self))
        self.layout().insertWidget(3, self.candidate_requalification_button)
        self.candidate_saved_review_button = QPushButton("Open Saved Candidate Review…")
        self.candidate_saved_review_button.setObjectName("openSavedCandidateQualityReview")
        self.candidate_saved_review_button.setToolTip(
            "B.5.26 local Visual Candidates only: reopen the latest saved semantic quality "
            "report for Stage B/C1/C2; "
            "never runs a new API evaluation, correction or generation."
        )
        self.candidate_saved_review_button.clicked.connect(
            lambda: _reopen_saved_candidate_review(self)
        )
        self.layout().insertWidget(3, self.candidate_saved_review_button)
        self.candidate_correction_button = QPushButton("Correct From Saved Review…")
        self.candidate_correction_button.setObjectName("correctFromSavedCandidateReview")
        self.candidate_correction_button.setToolTip(
            "B.5.26 local Visual Candidates only: reopen the latest persisted semantic "
            "review; no new Terra request"
        )
        self.candidate_correction_button.clicked.connect(lambda: _correct_from_saved_report(self))
        self.layout().insertWidget(4, self.candidate_correction_button)
        self.candidate_human_correction_button = QPushButton(
            "Record Human Correction From Saved Review…"
        )
        self.candidate_human_correction_button.setObjectName("recordHumanCorrectionFromSavedReview")
        self.candidate_human_correction_button.setToolTip(
            "B.5.26 local Visual Candidates only: use saved semantic evidence, no repeat "
            "OpenAI charge; "
            "record a separately attributable correction finding."
        )
        self.candidate_human_correction_button.clicked.connect(
            lambda: _record_human_from_saved_report(self)
        )
        self.layout().insertWidget(5, self.candidate_human_correction_button)
        if hasattr(self, "reference_gallery"):
            self.reference_gallery.gallery.currentItemChanged.connect(
                lambda *_: _update_button(self)
            )
        _update_button(self)

    def quality_refresh(self: Any) -> None:
        original_refresh(self)
        _update_button(self)

    editor.__init__ = quality_init  # type: ignore[method-assign]
    editor._refresh_references = quality_refresh  # type: ignore[method-assign]
    editor._candidate_quality_installed = True  # type: ignore[attr-defined]
