"""Authoritative Shot Asset Resolver UI for Phase 19.3.4."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vscs.application.asset_resolution import AssetResolutionRequest, AssetResolutionStatus
from vscs.application.caps.production_preparation import ProductionPreparationService
from vscs.application.story import (
    AssetBindingStatus,
    GovernedAssetResolutionError,
    GovernedAssetResolutionService,
    ShotAssetBinding,
    ShotAssetInferenceSource,
    ShotAssetRequirementProposal,
    ShotAssetVisualScope,
    ShotPlan,
)
from vscs.domain.assets import AssetCategory

from .production_preparation import ProductionPreparationDialog

EXCLUDED_CATEGORIES = {
    AssetCategory.CAMERA,
    AssetCategory.LIGHTING,
    AssetCategory.REFERENCE,
}


@dataclass(frozen=True, slots=True)
class AssetBindingEditorValues:
    """Normalized values returned by the governed asset-binding editor."""

    sequence_number: int
    role: str
    requirement: str
    expected_category: AssetCategory
    asset_id: str
    notes: str
    cinematic_references: bool = False


class AssetBindingEditorDialog(QDialog):
    """Edit only information owned by Phase 19.3.4 asset resolution."""

    def __init__(
        self,
        service: GovernedAssetResolutionService,
        shot: ShotPlan,
        binding: ShotAssetBinding | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.shot = shot
        self.setObjectName("assetBindingEditorDialog")
        self.setWindowTitle("Edit Asset Binding" if binding else "New Asset Requirement")
        self.setMinimumSize(640, 430)

        self.sequence_spin = QSpinBox(self)
        self.sequence_spin.setRange(1, 9999)
        self.sequence_spin.setValue(binding.sequence_number if binding else 1)
        self.sequence_spin.setEnabled(binding is None)
        self.role_edit = QLineEdit(binding.role if binding else "", self)
        self.requirement_edit = QPlainTextEdit(binding.requirement if binding else "", self)
        self.category_combo = QComboBox(self)
        for category in AssetCategory:
            if category not in EXCLUDED_CATEGORIES:
                self.category_combo.addItem(category.value.title(), category)
        if binding is not None:
            index = self.category_combo.findData(binding.expected_category)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)
        self.asset_combo = QComboBox(self)
        self.asset_combo.setObjectName("governedAssetSelection")
        self.notes_edit = QPlainTextEdit(binding.notes if binding else "", self)
        self.cinematic_checkbox = QCheckBox(
            "Use human-accepted cinematic views for video (not canonical approval)", self
        )
        self.cinematic_checkbox.setObjectName("cinematicAssetReferenceMode")
        self.cinematic_checkbox.setChecked(binding.cinematic_references if binding else False)
        self.readiness_label = QLabel(self)
        self.readiness_label.setObjectName("assetBindingReadiness")
        self.readiness_label.setWordWrap(True)

        guidance = QLabel(
            "Bind this Shot requirement to an existing project asset. Camera and lighting profiles are "
            "owned by later specialist planners. Production approval requires an approved Asset, CAP and "
            "approved references. Cinematic mode only substitutes independently accepted "
            "video views; Asset and CAP approvals remain mandatory.",
            self,
        )
        guidance.setWordWrap(True)

        form = QFormLayout()
        form.addRow("Sequence", self.sequence_spin)
        form.addRow("Production role *", self.role_edit)
        form.addRow("Requirement *", self.requirement_edit)
        form.addRow("Asset category *", self.category_combo)
        form.addRow("Project asset", self.asset_combo)
        form.addRow("Reference authority", self.cinematic_checkbox)
        form.addRow("Notes", self.notes_edit)
        form.addRow("Current resolution", self.readiness_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            self,
        )

        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addWidget(guidance)
        root.addLayout(form)
        root.addStretch(1)
        root.addWidget(buttons)

        self.category_combo.currentIndexChanged.connect(lambda _index: self._reload_assets())
        self.asset_combo.currentIndexChanged.connect(self._refresh_readiness)
        self.cinematic_checkbox.toggled.connect(self._refresh_readiness)
        self._reload_assets(binding.asset_id if binding else "")

    def _selected_category(self) -> AssetCategory | None:
        """Return the current category regardless of Qt user-data coercion."""
        raw = self.category_combo.currentData()
        if raw is None:
            return None
        try:
            return AssetCategory(str(raw))
        except ValueError:
            return None

    def _reload_assets(self, selected_asset_id: str = "") -> None:
        category = self._selected_category()
        if category is None:
            return
        current_asset = selected_asset_id or str(self.asset_combo.currentData() or "")
        self.asset_combo.blockSignals(True)
        self.asset_combo.clear()
        self.asset_combo.addItem("— Unbound —", "")
        try:
            choices = self.service.available_assets(category)
        except GovernedAssetResolutionError:
            choices = ()
        for asset_id, name in choices:
            self.asset_combo.addItem(f"{asset_id} — {name}", asset_id)
        index = self.asset_combo.findData(current_asset)
        self.asset_combo.setCurrentIndex(index if index >= 0 else 0)
        self.asset_combo.blockSignals(False)
        self._refresh_readiness()

    def _refresh_readiness(self) -> None:
        asset_id = str(self.asset_combo.currentData() or "")
        category = self._selected_category()
        if not asset_id or category is None:
            self.readiness_label.setText("Unbound — requirement may be saved as Draft.")
            return
        result = self.service.resolver.resolve(
            AssetResolutionRequest(
                asset_id,
                expected_category=category,
                require_approved_asset=True,
                require_cap=True,
                require_approved_cap=True,
                require_approved_references=True,
                cinematic_references=self.cinematic_checkbox.isChecked(),
            )
        )
        if result.status is AssetResolutionStatus.RESOLVED:
            reference_count = len(result.references)
            cap_version = result.cap.version if result.cap is not None else "—"
            self.readiness_label.setText(
                f"Resolved — approved CAP {cap_version}; {reference_count} "
                f"{'cinematic-use' if self.cinematic_checkbox.isChecked() else 'canonical'} reference(s)."
            )
            return
        diagnostics = "; ".join(item.message for item in result.diagnostics) or result.status.value
        self.readiness_label.setText(f"{result.status.value.title()} — {diagnostics}")

    def _accept_if_valid(self) -> None:
        if not self.role_edit.text().strip():
            QMessageBox.warning(self, "Asset Resolver", "Production role is required.")
            return
        if not self.requirement_edit.toPlainText().strip():
            QMessageBox.warning(self, "Asset Resolver", "Asset requirement is required.")
            return
        self.accept()

    def values(self) -> AssetBindingEditorValues:
        """Return normalized editor values."""
        category = self._selected_category()
        if category is None:
            raise GovernedAssetResolutionError("A valid asset category is required")
        return AssetBindingEditorValues(
            sequence_number=self.sequence_spin.value(),
            role=self.role_edit.text().strip(),
            requirement=self.requirement_edit.toPlainText().strip(),
            expected_category=category,
            asset_id=str(self.asset_combo.currentData() or "").strip().upper(),
            notes=self.notes_edit.toPlainText().strip(),
            cinematic_references=self.cinematic_checkbox.isChecked(),
        )


class AssetVisualScopeReviewDialog(QDialog):
    """Explicitly review a binding's visible-asset versus nonvisual Shot role."""

    def __init__(
        self,
        service: GovernedAssetResolutionService,
        binding: ShotAssetBinding,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("assetVisualScopeReviewDialog")
        self.setWindowTitle(f"Review Shot Asset Visibility — {binding.binding_id}")
        self.setMinimumSize(700, 430)
        proposal = service.scope_suggestion_for_binding(binding)

        environment = proposal.expected_category in {
            AssetCategory.ENVIRONMENT,
            AssetCategory.LOCATION,
        }
        guidance = QLabel(
            "Review what the current governed Shot actually depicts. A camera viewpoint "
            "belongs to Camera Planning, not a visible wheeled robot. An enclosing vessel "
            "may provide setting context without an exterior image. This decision preserves "
            "the original binding and does not approve a CAP, MASTER or production asset.",
            self,
        )
        if environment:
            guidance.setText(
                "Check whether the Shot depicts the wider setting. A travel route may provide context while the destination stays visible. Keep visible requirements for any depicted system features."
            )
        guidance.setWordWrap(True)
        self.suggestion_label = QLabel(
            f"Offline suggestion: {proposal.suggested_scope.value} — not yet reviewed",
            self,
        )
        self.suggestion_label.setObjectName("assetVisualScopeSuggestion")
        self.scope_combo = QComboBox(self)
        self.scope_combo.setObjectName("assetVisualScopeChoice")
        self.scope_combo.addItem(
            "Visible physical asset — full CAP/reference required",
            ShotAssetVisualScope.VISIBLE_ASSET,
        )
        self.scope_combo.addItem(
            "Offscreen camera viewpoint — Camera Planning", ShotAssetVisualScope.CAMERA_VIEWPOINT
        )
        self.scope_combo.addItem(
            "Setting context — no separate system image"
            if environment
            else "Enclosing setting context — no exterior reference",
            ShotAssetVisualScope.SETTING_CONTEXT,
        )
        selected = binding.visual_scope if binding.scope_reviewed_by else proposal.suggested_scope
        self.scope_combo.setCurrentIndex(self.scope_combo.findData(selected))

        self.evidence_edit = QPlainTextEdit(self)
        self.evidence_edit.setObjectName("assetVisualScopeShotEvidence")
        self.evidence_edit.setReadOnly(True)
        self.evidence_edit.setPlainText(
            proposal.scope_evidence
            or proposal.scope_diagnostic
            or "No current governed Shot evidence establishes a nonvisual exception. "
            "Keep this as a visible asset unless the Shot contract is reviewed."
        )
        self.history_edit = QPlainTextEdit(self)
        self.history_edit.setObjectName("assetVisualScopeAuditHistory")
        self.history_edit.setReadOnly(True)
        self.history_edit.setMaximumHeight(100)
        history = getattr(binding, "scope_review_history", ())
        self.history_edit.setPlainText(
            "\n".join(
                f"{item.reviewed_at_utc} | {item.reviewed_by} | {item.scope.value} | "
                f"Shot {item.shot_contract_hash[:12]} | {item.reason}"
                for item in history
            )
            or "No previous human visibility reviews."
        )
        self.reason_edit = QPlainTextEdit(self)
        self.reason_edit.setObjectName("assetVisualScopeReason")
        self.reason_edit.setPlainText(
            binding.scope_review_reason
            or {
                ShotAssetVisualScope.CAMERA_VIEWPOINT: (
                    "The governed Shot describes the moving viewpoint, not an on-screen camera device."
                ),
                ShotAssetVisualScope.SETTING_CONTEXT: (
                    "The named system describes the travel route. The Shot requires no separate depiction of the wider system."
                    if environment
                    else "The vessel establishes the interior setting, not a required exterior view."
                ),
                ShotAssetVisualScope.VISIBLE_ASSET: "",
            }[selected]
        )
        self.confirm_box = QCheckBox(
            "I reviewed the current Shot evidence and confirm this classification as Operator.",
            self,
        )
        self.confirm_box.setObjectName("confirmAssetVisualScopeReview")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        save = buttons.button(QDialogButtonBox.StandardButton.Save)
        save.setEnabled(False)
        self.confirm_box.toggled.connect(save.setEnabled)

        def reset_confirmation() -> None:
            self.confirm_box.setChecked(False)
            self.reason_edit.clear()

        self.scope_combo.currentIndexChanged.connect(reset_confirmation)
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)

        form = QFormLayout()
        form.addRow("Review classification", self.scope_combo)
        form.addRow("Current governed Shot evidence", self.evidence_edit)
        form.addRow("Saved human review history", self.history_edit)
        form.addRow("Operator reason *", self.reason_edit)
        root = QVBoxLayout(self)
        root.addWidget(guidance)
        root.addWidget(self.suggestion_label)
        if environment and proposal.suggested_scope is ShotAssetVisualScope.SETTING_CONTEXT:
            related = service.related_orbits(binding)
            if related:
                comparison = QLabel(
                    "Related orbital references for comparison only. No automatic binding.\n"
                    + "\n".join(related),
                    self,
                )
                comparison.setObjectName("relatedOrbitReferences")
                comparison.setTextFormat(Qt.TextFormat.PlainText)
                comparison.setWordWrap(True)
                root.addWidget(comparison)
        root.addLayout(form)
        root.addWidget(self.confirm_box)
        root.addWidget(buttons)

    def _accept_if_valid(self) -> None:
        if not self.confirm_box.isChecked() or not self.reason_edit.toPlainText().strip():
            QMessageBox.warning(
                self, "Asset Scope Review", "Confirm and explain the reviewed scope."
            )
            return
        self.accept()

    def values(self) -> tuple[ShotAssetVisualScope, str]:
        scope = ShotAssetVisualScope(str(self.scope_combo.currentData()))
        return scope, self.reason_edit.toPlainText().strip()


class GovernedAssetResolverDialog(QDialog):
    """Resolve authoritative project assets beneath one current Ready Shot."""

    def __init__(
        self,
        service: GovernedAssetResolutionService,
        shot: ShotPlan,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.shot_id = shot.shot_id
        self.setObjectName("governedAssetResolverDialog")
        self.setWindowTitle(f"Asset Resolver — {shot.shot_id} — {shot.title}")
        self.setMinimumSize(920, 560)
        self.resize(1220, 760)

        root = QVBoxLayout(self)
        self.upstream_label = QLabel(self)
        self.upstream_label.setObjectName("assetResolverUpstreamStatus")
        self.upstream_label.setWordWrap(True)
        root.addWidget(self.upstream_label)
        self.summary_label = QLabel(self)
        self.summary_label.setObjectName("assetResolverSummary")
        root.addWidget(self.summary_label)

        self.inference_label = QLabel(self)
        self.inference_label.setObjectName("assetResolverInferenceSummary")
        self.inference_label.setWordWrap(True)
        root.addWidget(self.inference_label)

        guidance = QLabel(
            "Declare the production assets required by this Shot and bind each requirement to an existing "
            "approved project asset. This phase does not author new assets, camera plans or lighting plans.",
            self,
        )
        guidance.setWordWrap(True)
        root.addWidget(guidance)

        toolbar = QHBoxLayout()
        self.analyze_button = QPushButton("Analyze Requirements", self)
        self.analyze_button.setObjectName("analyzeShotAssetRequirements")
        self.new_button = QPushButton("New Requirement", self)
        self.edit_button = QPushButton("Edit", self)
        self.scope_button = QPushButton("Review Visibility…", self)
        self.scope_button.setObjectName("reviewAssetVisualScope")
        self.delete_button = QPushButton("Delete Draft", self)
        self.ready_button = QPushButton("Mark Ready", self)
        self.draft_button = QPushButton("Return to Draft", self)
        self.up_button = QPushButton("Move Up", self)
        self.down_button = QPushButton("Move Down", self)
        for button in (
            self.analyze_button,
            self.new_button,
            self.edit_button,
            self.scope_button,
            self.delete_button,
            self.ready_button,
            self.draft_button,
            self.up_button,
            self.down_button,
        ):
            toolbar.addWidget(button)
        toolbar.addStretch(1)
        root.addLayout(toolbar)
        self.preparation_button = QPushButton("Production Preparation…", self)
        self.preparation_button.setObjectName("openProductionPreparation")
        self.preparation_button.setEnabled(isinstance(service, GovernedAssetResolutionService))
        self.preparation_button.clicked.connect(self._open_preparation)
        root.addWidget(self.preparation_button)

        self.table = QTableWidget(0, 8, self)
        self.table.setObjectName("governedAssetResolverTable")
        self.table.setHorizontalHeaderLabels(
            [
                "Binding",
                "Role",
                "Category",
                "Requirement",
                "Asset",
                "Resolution",
                "Governance",
                "Notes",
            ]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.resolution_details = QLabel(self)
        self.resolution_details.setObjectName("assetResolutionDiagnostics")
        self.resolution_details.setTextFormat(Qt.TextFormat.PlainText)
        self.resolution_details.setWordWrap(True)
        root.addWidget(self.resolution_details)
        root.addWidget(self.table, 1)

        close_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close_buttons.rejected.connect(self.reject)
        root.addWidget(close_buttons)

        self.analyze_button.clicked.connect(self._analyze_requirements)
        self.new_button.clicked.connect(self._new)
        self.edit_button.clicked.connect(self._edit)
        self.scope_button.clicked.connect(self._review_scope)
        self.delete_button.clicked.connect(self._delete)
        self.ready_button.clicked.connect(self._mark_ready)
        self.draft_button.clicked.connect(self._return_to_draft)
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        self.table.itemSelectionChanged.connect(self._update_actions)
        self.table.itemDoubleClicked.connect(lambda _item: self._edit())
        self._inference_proposals: tuple[ShotAssetRequirementProposal, ...] = ()
        self.refresh()
        self._refresh_inference_summary()

    def _open_preparation(self) -> None:
        try:
            shot = self.service.shots.plan(self.shot_id)
            if shot is None:
                raise ValueError("Shot is unavailable")
            scene = self.service.shots.scenes.plan(shot.scene_id)
            if scene is None:
                raise ValueError("Scene is unavailable")
            episode = self.service.shots.scenes.episodes.plan(scene.episode_id)
            if episode is None:
                raise ValueError("Episode is unavailable")
            dialog = ProductionPreparationDialog(
                ProductionPreparationService(self.service),
                episode.story_id,
                episode.episode_id,
                self,
            )
            dialog.exec()
        except Exception as exc:
            QMessageBox.warning(self, "Production preparation", str(exc))

    def refresh(self) -> None:
        """Reload current governed bindings and dependency readiness."""
        self.resolution_details.clear()
        shot = self.service.shots.plan(self.shot_id)
        if shot is None:
            self.upstream_label.setText("Shot Plan is unavailable.")
            self.table.setRowCount(0)
            self._update_actions()
            return
        shot_ready = self.service.shots.is_production_ready(shot)
        self.upstream_label.setText(
            "Upstream Shot: Ready and current — Asset Resolution is enabled."
            if shot_ready
            else "Upstream Shot is not production-ready. Existing bindings remain visible but cannot advance."
        )
        bindings = self.service.list_bindings(shot_id=self.shot_id)
        inferred = tuple(
            binding
            for binding in bindings
            if getattr(binding, "inference_source", None) is not None
        )
        proposals: tuple[ShotAssetRequirementProposal, ...] | None = None
        if inferred:
            proposals = self.service.infer_requirements(
                self.shot_id,
                include_ai=any(
                    getattr(binding, "inference_source", None)
                    is ShotAssetInferenceSource.AI_SEMANTIC
                    and binding.status is AssetBindingStatus.READY
                    for binding in inferred
                ),
            )
        ready_count = sum(
            1
            for binding in bindings
            if self.service.is_production_ready(binding, proposals=proposals)
        )
        scope_checker = getattr(self.service, "is_scope_exempt", None)
        scoped = {
            binding.binding_id
            for binding in bindings
            if callable(scope_checker) and scope_checker(binding)
        }
        scoped_label = f" • {len(scoped)} reviewed nonvisual" if scoped else ""
        self.summary_label.setText(
            f"Asset requirements: {len(bindings)} declared • {ready_count} production-ready • "
            f"{len(bindings) - ready_count - len(scoped)} unresolved, Draft or stale"
            f"{scoped_label}"
        )
        self.table.setRowCount(len(bindings))
        diagnostics: list[str] = []
        for row, binding in enumerate(bindings):
            scope_exempt = binding.binding_id in scoped
            resolution = None if scope_exempt else self.service.resolution(binding)
            resolution_status = "Unbound"
            if scope_exempt:
                visual_scope = getattr(binding, "visual_scope", ShotAssetVisualScope.VISIBLE_ASSET)
                resolution_status = (
                    "Viewpoint-only (reviewed)"
                    if visual_scope is ShotAssetVisualScope.CAMERA_VIEWPOINT
                    else "Setting context (reviewed)"
                )
            elif resolution is not None:
                resolution_status = resolution.status.value.title()
                if (
                    resolution.status is AssetResolutionStatus.RESOLVED
                    and binding.asset_id
                    and not self.service.is_asset_current(binding)
                ):
                    resolution_status += " / Changed"
            detail = ""
            if resolution is not None and resolution.status is not AssetResolutionStatus.RESOLVED:
                detail = " ".join(item.message for item in getattr(resolution, "diagnostics", ()))
                if detail:
                    diagnostics.append(f"{binding.asset_id} — {resolution_status} — {detail}")
            governance = binding.status.value.title()
            if scope_exempt:
                governance += " / Visibility Reviewed"
            if not self.service.is_upstream_current(binding):
                governance += " / Shot Stale"
            elif (
                getattr(binding, "scope_reviewed_by", "")
                and getattr(binding, "visual_scope", ShotAssetVisualScope.VISIBLE_ASSET)
                is not ShotAssetVisualScope.VISIBLE_ASSET
                and not scope_exempt
            ):
                governance += " / Visibility Review Stale"
            elif binding.status is AssetBindingStatus.READY:
                if not self.service.is_asset_current(binding):
                    governance += " / Asset Stale"
                if not self.service.is_inference_current(binding, proposals=proposals):
                    governance += " / Inference Stale"
            values = (
                binding.binding_id,
                binding.role,
                binding.expected_category.value.title(),
                binding.requirement,
                binding.asset_id or "—",
                resolution_status,
                governance,
                binding.notes,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, binding.binding_id)
                if column == 5 and detail:
                    item.setToolTip(detail)
                self.table.setItem(row, column, item)
        self.resolution_details.setText("\n".join(diagnostics))
        self.resolution_details.setVisible(bool(diagnostics))
        self._update_actions()

    def _selected(self) -> ShotAssetBinding | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        binding_id = item.data(Qt.ItemDataRole.UserRole)
        return self.service.binding(str(binding_id)) if binding_id else None

    def _update_actions(self) -> None:
        shot = self.service.shots.plan(self.shot_id)
        shot_ready = shot is not None and self.service.shots.is_production_ready(shot)
        binding = self._selected()
        draft = binding is not None and binding.status is AssetBindingStatus.DRAFT
        ready = binding is not None and binding.status is AssetBindingStatus.READY
        self.analyze_button.setEnabled(shot_ready)
        self.new_button.setEnabled(shot_ready)
        self.edit_button.setEnabled(shot_ready and draft)
        self.scope_button.setEnabled(
            shot_ready and draft and bool(getattr(binding, "asset_id", ""))
        )
        self.delete_button.setEnabled(draft)
        self.ready_button.setEnabled(
            shot_ready
            and draft
            and getattr(binding, "visual_scope", ShotAssetVisualScope.VISIBLE_ASSET)
            is ShotAssetVisualScope.VISIBLE_ASSET
        )
        self.draft_button.setEnabled(ready)
        row = self.table.currentRow()
        self.up_button.setEnabled(binding is not None and row > 0)
        self.down_button.setEnabled(
            binding is not None
            and row >= 0
            and row < len(self.service.list_bindings(shot_id=self.shot_id)) - 1
        )

    def _refresh_inference_summary(
        self, *, current: tuple[ShotAssetRequirementProposal, ...] | None = None
    ) -> None:
        shot = self.service.shots.plan(self.shot_id)
        if shot is None or not self.service.shots.is_production_ready(shot):
            self._inference_proposals = ()
            self.inference_label.setText(
                "Automated requirement analysis is unavailable until the governed Shot is Ready."
            )
            return
        try:
            if current is not None:
                proposals = current
            elif isinstance(self.service, GovernedAssetResolutionService):
                proposals = self.service.infer_requirements(self.shot_id, include_ai=False)
            else:
                proposals = self.service.infer_requirements(self.shot_id)
        except GovernedAssetResolutionError as exc:
            self._inference_proposals = ()
            self.inference_label.setText(f"Automated requirement analysis unavailable — {exc}")
            return
        self._inference_proposals = proposals
        matched = sum(1 for proposal in proposals if proposal.matched)
        unresolved = len(proposals) - matched
        nonvisual = sum(
            1
            for proposal in proposals
            if proposal.suggested_scope is not ShotAssetVisualScope.VISIBLE_ASSET
        )
        ai_enabled = self.service.semantic_provider is not None
        prefix = "Offline preview" if current is None and ai_enabled else "Automated analysis"
        self.inference_label.setText(
            f"{prefix}: {len(proposals)} requirement proposal(s) • "
            f"{matched} canonical match(es) • {unresolved} unresolved • "
            f"AI semantic inference {'enabled' if ai_enabled else 'not configured'}. "
            "Use Analyze Requirements to review proposals before creating Draft bindings."
            + (
                f" {nonvisual} nonvisual scope suggestion(s) require separate human review."
                if nonvisual
                else ""
            )
        )

    def _analyze_requirements(self) -> None:
        shot = self.service.shots.plan(self.shot_id)
        if shot is None or not self.service.shots.is_production_ready(shot):
            return
        try:
            proposals = self.service.infer_requirements(self.shot_id)
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Automated Asset Requirement Inference", str(exc))
            return
        self._inference_proposals = proposals
        if not proposals:
            QMessageBox.information(
                self,
                "Automated Asset Requirement Inference",
                (
                    "No asset requirements could be established from deterministic Shot/Scene "
                    "authority and current canonical XPD/CAP matches. "
                    + (
                        "AI semantic inference also returned no proposals."
                        if self.service.semantic_provider is not None
                        else "No AI semantic inference provider is configured; add requirements "
                        "manually or configure an AI proposal provider."
                    )
                ),
            )
            self._refresh_inference_summary(current=proposals)
            return

        preview = "\n".join(self._proposal_line(proposal) for proposal in proposals[:12])
        if len(proposals) > 12:
            preview += f"\n... {len(proposals) - 12} additional proposal(s)"

        reconciliation_counts = getattr(
            self.service,
            "inferred_reconciliation_counts",
            None,
        )
        if callable(reconciliation_counts):
            create_count, refresh_count, retire_count = reconciliation_counts(
                self.shot_id,
                proposals,
            )
        else:
            create_count, refresh_count, retire_count = len(proposals), 0, 0

        answer = QMessageBox.question(
            self,
            "Automated Asset Requirement Inference",
            (
                f"VSCS inferred {len(proposals)} current requirement proposal(s) for "
                f"{self.shot_id}.\n\n"
                f"{preview}\n\n"
                "Applying current inference will:\n"
                f"• create {create_count} new Draft inferred binding(s)\n"
                f"• refresh {refresh_count} supported inferred binding(s) as Draft\n"
                f"• retire {retire_count} stale inferred binding(s) no longer supported "
                "by the current Shot authority\n\n"
                "Manual bindings are preserved. No binding will be marked Ready until "
                "you review and approve it."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self._refresh_inference_summary(current=proposals)
            return
        try:
            self.service.apply_inferred_requirements(self.shot_id, proposals)
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Automated Asset Requirement Inference", str(exc))
            return
        QMessageBox.information(
            self,
            "Automated Asset Requirement Inference",
            (
                f"Reconciled current inferred authority: {create_count} created, "
                f"{refresh_count} refreshed, {retire_count} retired. "
                "Review all Draft bindings before marking Ready."
            ),
        )
        self.refresh()
        self._refresh_inference_summary(current=proposals)

    @staticmethod
    def _proposal_line(proposal: ShotAssetRequirementProposal) -> str:
        asset = (
            f"{proposal.matched_asset_id} — {proposal.matched_asset_name}"
            if proposal.matched
            else "UNRESOLVED"
        )
        return (
            f"• {proposal.role} | {proposal.expected_category.value} | {asset} | "
            f"{proposal.source.value} {proposal.confidence:.0%} | "
            f"{proposal.canonical_status} | suggested: {proposal.suggested_scope.value}"
        )

    def _new(self) -> None:
        shot = self.service.shots.plan(self.shot_id)
        if shot is None or not self.service.shots.is_production_ready(shot):
            return
        dialog = AssetBindingEditorDialog(self.service, shot, parent=self)
        dialog.sequence_spin.setValue(self.service.next_sequence_number(self.shot_id))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            binding = self.service.create(
                shot_id=self.shot_id,
                sequence_number=values.sequence_number,
                role=values.role,
                requirement=values.requirement,
                expected_category=values.expected_category,
                asset_id=values.asset_id,
                notes=values.notes,
                cinematic_references=values.cinematic_references,
            )
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Resolver", str(exc))
            return
        self.refresh()
        self._select_identity(binding.binding_id)

    def _edit(self) -> None:
        binding = self._selected()
        shot = self.service.shots.plan(self.shot_id)
        if binding is None or shot is None or binding.status is not AssetBindingStatus.DRAFT:
            return
        dialog = AssetBindingEditorDialog(self.service, shot, binding, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            updated = self.service.update(
                binding.binding_id,
                role=values.role,
                requirement=values.requirement,
                expected_category=values.expected_category,
                asset_id=values.asset_id,
                notes=values.notes,
                cinematic_references=values.cinematic_references,
            )
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Resolver", str(exc))
            return
        self.refresh()
        self._select_identity(updated.binding_id)

    def _review_scope(self) -> None:
        binding = self._selected()
        if binding is None or binding.status is not AssetBindingStatus.DRAFT:
            return
        try:
            dialog = AssetVisualScopeReviewDialog(self.service, binding, self)
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Scope Review", str(exc))
            return
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        scope, reason = dialog.values()
        try:
            updated = self.service.review_visual_scope(
                binding.binding_id,
                scope=scope,
                reviewed_by="Operator",
                reason=reason,
            )
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Scope Review", str(exc))
            return
        self.refresh()
        self._select_identity(updated.binding_id)
        QMessageBox.information(
            self,
            "Asset Scope Review Saved",
            "The current Shot-specific visibility decision was saved. "
            "It does not approve any asset, CAP or reference.",
        )

    def _delete(self) -> None:
        binding = self._selected()
        if binding is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete Asset Requirement",
            f"Delete draft {binding.binding_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.delete(binding.binding_id)
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Resolver", str(exc))
            return
        self.refresh()

    def _mark_ready(self) -> None:
        binding = self._selected()
        if binding is None:
            return
        try:
            self.service.mark_ready(binding.binding_id)
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Resolver", str(exc))
            return
        self.refresh()

    def _return_to_draft(self) -> None:
        binding = self._selected()
        if binding is None:
            return
        try:
            self.service.return_to_draft(binding.binding_id)
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Resolver", str(exc))
            return
        self.refresh()

    def _move(self, offset: int) -> None:
        binding = self._selected()
        if binding is None:
            return
        bindings = list(self.service.list_bindings(shot_id=self.shot_id))
        index = next(
            (i for i, item in enumerate(bindings) if item.binding_id == binding.binding_id),
            -1,
        )
        target = index + offset
        if index < 0 or target < 0 or target >= len(bindings):
            return
        bindings[index], bindings[target] = bindings[target], bindings[index]
        try:
            self.service.reorder_shot(
                self.shot_id,
                tuple(item.binding_id for item in bindings),
            )
        except GovernedAssetResolutionError as exc:
            QMessageBox.warning(self, "Asset Resolver", str(exc))
            return
        self.refresh()
        self._select_identity(binding.binding_id)

    def _select_identity(self, binding_id: str) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None and item.text() == binding_id:
                self.table.selectRow(row)
                return
