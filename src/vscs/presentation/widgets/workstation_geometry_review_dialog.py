"""Human-controlled C.4 workstation GLB intake and geometry attestation."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.application.caps.derived_reference_generation import DerivedReferenceGenerationService
from vscs.application.caps.verified_geometry_contract import GeometryAuthorityError
from vscs.application.caps.workstation_geometry_acquisition import (
    WORKSTATION_COMPONENTS,
    WorkstationGeometryAcquisitionService,
)
from vscs.domain.caps import CanonicalReferenceView


class WorkstationGeometryReviewDialog(QDialog):
    """Two explicit stages: acquire bytes, then independently review geometry."""

    def __init__(
        self, service: DerivedReferenceGenerationService, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        project, _entries, _master, _record, self.master_path = service._resolve_locked_master(
            "CAP-PRP-001"
        )
        self.acquisition = WorkstationGeometryAcquisitionService(project)
        self.manifest: Path | None = None
        self.setWindowTitle("CAP-PRP-001 — Geometry Acquisition and Review")
        self.setMinimumSize(750, 720)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "A photograph cannot verify unseen model geometry. Import an independently sourced "
            "GLB, inspect it in a separate 3D viewer, then explicitly attest each component "
            "and cardinal face. Import is NOT approval. No rendering occurs here."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        intake = QGroupBox("1. Acquire proposed 3D geometry (not approved)")
        intake_form = QFormLayout(intake)
        self.source = QLineEdit()
        self.source.setObjectName("workstationGeometrySource")
        browse = QPushButton("Browse GLB...")
        browse.clicked.connect(self._browse)
        source_row = QHBoxLayout()
        source_row.addWidget(self.source)
        source_row.addWidget(browse)
        intake_form.addRow("Source model", source_row)
        self.provenance = QLineEdit()
        self.provenance.setPlaceholderText(
            "Original CAD / measurement / independently reviewed source"
        )
        intake_form.addRow("Source provenance", self.provenance)
        self.acquire_button = QPushButton("Acquire GLB (Unapproved)")
        self.acquire_button.setObjectName("acquireWorkstationGlb")
        self.acquire_button.clicked.connect(self._acquire)
        intake_form.addRow(self.acquire_button)
        self.acquisition_status = QLabel("No model acquired")
        self.acquisition_status.setWordWrap(True)
        intake_form.addRow(self.acquisition_status)
        layout.addWidget(intake)

        review = QGroupBox("2. Independent geometry review and human decision")
        form = QFormLayout(review)
        self.reviewer = QLineEdit()
        self.reviewer.setObjectName("workstationGeometryReviewer")
        form.addRow("Reviewer", self.reviewer)
        self.rationale = QTextEdit()
        self.rationale.setPlaceholderText(
            "Describe the 3D inspection, each reviewed surface, provenance, "
            "and any deferred or unmeasured dimensions (at least 40 characters)."
        )
        self.rationale.setMaximumHeight(90)
        form.addRow("Review rationale", self.rationale)
        self.dimensions = QComboBox()
        self.dimensions.addItem("Proposed dimensions only — not verified", "proposed_unverified")
        self.dimensions.addItem("Independently measured dimensions", "measured")
        self.dimensions.setObjectName("workstationGeometryDimensionsStatus")
        form.addRow("Dimensions", self.dimensions)
        self.components: dict[str, QCheckBox] = {}
        for component in WORKSTATION_COMPONENTS:
            checkbox = QCheckBox(component.replace("_", " ").title())
            checkbox.setObjectName(f"verifyGeometry_{component}")
            self.components[component] = checkbox
            form.addRow("Reviewed component", checkbox)
        self.views: dict[CanonicalReferenceView, QCheckBox] = {}
        row = QHBoxLayout()
        for view in (
            CanonicalReferenceView.FRONT,
            CanonicalReferenceView.REAR,
            CanonicalReferenceView.LEFT,
            CanonicalReferenceView.RIGHT,
        ):
            checkbox = QCheckBox(view.value.title())
            self.views[view] = checkbox
            row.addWidget(checkbox)
        form.addRow("Independently reviewed faces", row)
        self.external_inspection = QCheckBox(
            "I inspected this actual GLB in an independent 3D viewer; "
            "I understand a MASTER photo does not prove hidden surfaces."
        )
        form.addRow(self.external_inspection)
        self.approve_button = QPushButton("Record Human Geometry Approval")
        self.approve_button.setObjectName("approveWorkstationGeometry")
        self.approve_button.setEnabled(False)
        self.approve_button.clicked.connect(self._approve)
        form.addRow(self.approve_button)
        layout.addWidget(review)

        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def _browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Choose GLB Model", "", "GLB (*.glb)")
        if path:
            self.source.setText(path)

    def _acquire(self) -> None:
        try:
            manifest = self.acquisition.acquire(
                Path(self.source.text().strip()), source_description=self.provenance.text()
            )
        except (OSError, ValueError, GeometryAuthorityError) as exc:
            QMessageBox.warning(self, "Geometry Acquisition", str(exc))
            return
        self.manifest = manifest
        self.acquisition_status.setText(f"Acquired (NOT APPROVED): {manifest}")
        self.approve_button.setEnabled(True)

    def _approve(self) -> None:
        if self.manifest is None:
            return
        try:
            approval = self.acquisition.approve(
                self.manifest,
                master_path=self.master_path,
                reviewer=self.reviewer.text(),
                rationale=self.rationale.toPlainText(),
                confirmed_components={
                    component for component, box in self.components.items() if box.isChecked()
                },
                reviewed_views={view for view, box in self.views.items() if box.isChecked()},
                dimensions_status=str(self.dimensions.currentData()),
                inspected_external_3d_view=self.external_inspection.isChecked(),
            )
        except (OSError, ValueError, GeometryAuthorityError) as exc:
            QMessageBox.warning(self, "Geometry Review", str(exc))
            return
        self.approve_button.setEnabled(False)
        os.environ["VSCS_VERIFIED_GEOMETRY_MANIFEST"] = str(self.manifest)
        QMessageBox.information(
            self,
            "Geometry Review Recorded",
            f"Human geometry approval stored at:\n{approval}\n\n"
            "The approved manifest is selected for this VSCS session. This does not "
            "approve generated production views. Choose the Blender generator to render "
            "an explicitly reviewed face as a Candidate.",
        )
