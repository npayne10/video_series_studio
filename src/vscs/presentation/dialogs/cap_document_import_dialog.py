"""Operator-reviewed CAP document import into an existing Draft profile."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vscs.application.caps.document_import import (
    CAPDocumentImportError,
    CAPDocumentImportService,
    CAPDocumentProposal,
    preview_cap_document,
)
from vscs.application.caps.legacy_document_import import LegacyCAPProposal
from vscs.application.caps.service import CAPError, CAPService
from vscs.application.caps.story_field_grounding import CAPFieldOrigin, CAPFieldProvenance
from vscs.application.caps.structured_specification import CAPStructuredSpecificationService
from vscs.domain.caps import CanonicalAssetProfile
from vscs.presentation.dialogs.cap_detail_review_dialog import CAPDetailReviewDialog


def parse_mapping_lines(text: str) -> dict[str, str]:
    """Accept explicit key=value statements, refusing duplicates and empty entries."""
    mapping: dict[str, str] = {}
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if "=" not in line:
            raise ValueError(f"Mapping line {line_number} must be key=value")
        key, value = (part.strip() for part in line.split("=", 1))
        if not key or not value or key in mapping:
            raise ValueError(f"Mapping line {line_number} has an empty or duplicate key/value")
        mapping[key] = value
    if not mapping:
        raise ValueError("Provide at least one reviewed canonical attribute")
    return mapping


class CAPDocumentImportDialog(QDialog):
    """Preview source evidence and explicitly save a reviewed Draft only."""

    def __init__(self, caps: CAPService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.caps = caps
        self.importer = CAPDocumentImportService(CAPStructuredSpecificationService(caps))
        self.proposals: tuple[CAPDocumentProposal, ...] = ()
        self.source_path: Path | None = None
        self.legacy_target_snapshot: CanonicalAssetProfile | None = None
        self.legacy_asset_name = ""
        self.setWindowTitle("Import CAP Document — Review Draft")
        self.setMinimumSize(820, 670)

        self.source_label = QLabel("No CAP document selected")
        self.browse = QPushButton("Choose CAP Document…")
        self.browse.clicked.connect(self._choose)
        self.proposal_selector = QComboBox()
        self.proposal_selector.currentIndexChanged.connect(self._show_proposal)
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.target = QComboBox()
        self.attributes = QTextEdit()
        self.attributes.setPlaceholderText(
            "Explicit locked attributes, one per line, e.g. layout=Fixed console position"
        )
        self.attributes.setMaximumHeight(115)
        self.variants = QTextEdit()
        self.variants.setPlaceholderText(
            "Optional permitted variants, one per line: camera=wide|close or time=day|night"
        )
        self.variants.setMaximumHeight(95)
        self.status = QLabel(
            "Preview only. Import needs an existing Draft CAP and explicit approval."
        )
        self.status.setWordWrap(True)
        form = QFormLayout()
        form.addRow("Source", self.source_label)
        form.addRow("", self.browse)
        form.addRow("Detected CAP", self.proposal_selector)
        form.addRow("Extracted source evidence", self.preview)
        form.addRow("Target existing Draft CAP", self.target)
        form.addRow("Reviewed immutable attributes", self.attributes)
        form.addRow("Permitted variants", self.variants)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.status)
        layout.addWidget(buttons)
        self._refresh_targets()

    def _refresh_targets(self) -> None:
        self.target.clear()
        for cap in self.caps.list():
            if cap.status.value == "draft":
                self.target.addItem(f"{cap.asset_id} — {cap.title}", cap.asset_id)

    def _choose(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select CAP Document",
            "",
            "CAP Documents (*.docx *.md *.txt);;Word Documents (*.docx);;Legacy Text (*.md *.txt)",
        )
        if not filename:
            return
        try:
            self.proposals = preview_cap_document(Path(filename))
        except (OSError, ValueError) as exc:
            self.proposals = ()
            self.source_path = None
            self.proposal_selector.clear()
            self.source_label.setText("No valid CAP document selected")
            QMessageBox.warning(self, "CAP Document Import", str(exc))
            return
        self.source_path = Path(filename)
        self.source_label.setText(
            f"{Path(filename).name} — SHA256 {self.proposals[0].source_sha256}"
        )
        self.proposal_selector.clear()
        for proposal in self.proposals:
            self.proposal_selector.addItem(
                f"{proposal.source_id} — {proposal.name} ({proposal.category.value})", proposal
            )
        self._show_proposal()

    def _show_proposal(self) -> None:
        self.legacy_target_snapshot = None
        self.legacy_asset_name = ""
        proposal = self.proposal_selector.currentData()
        if not isinstance(proposal, CAPDocumentProposal):
            self.preview.clear()
            return
        descriptions = [f"Document identity: {proposal.source_id} — {proposal.name}"]
        descriptions.append(f"Category: {proposal.category.value}")
        descriptions.append("Source labels such as LOCKED are not VSCS approvals.")
        for heading, value in proposal.sections.items():
            descriptions.append(f"\n{heading.replace('_', ' ').title()}:\n{value}")
        if proposal.warnings:
            descriptions.append("\nWarnings: " + "; ".join(proposal.warnings))
        self.preview.setPlainText("\n".join(descriptions))
        index = self.target.findData(proposal.source_id)
        self.target.setCurrentIndex(index if index >= 0 else -1)
        self.attributes.clear()
        self.variants.clear()
        legacy = isinstance(proposal, LegacyCAPProposal)
        self.attributes.setEnabled(not legacy)
        self.status.setText(
            "Save opens explicit field review; legacy source is not canon. "
            "Optional variants must be explicitly reviewed and entered."
            if legacy
            else "Review and type canonical attributes. No automatic identity remapping or approval."
        )
        if isinstance(proposal, LegacyCAPProposal) and index >= 0:
            cap = self.caps.get(proposal.source_id)
            asset = self.caps.assets.get(proposal.source_id)
            self.legacy_target_snapshot = cap
            self.legacy_asset_name = asset.name
            self.preview.append(
                f"\nCurrent registered Asset: {asset.name} ({asset.category.value})"
                f"\nCurrent CAP: {cap.title} v{cap.version} ({cap.status.value})"
                f"\nLegacy source: {proposal.name} v{proposal.source_version}"
                "\nCompare registry and markings against current identity and locked MASTER. "
                "Source version does not replace current version."
            )

    def _save(self) -> None:
        proposal = self.proposal_selector.currentData()
        asset_id = self.target.currentData()
        if not isinstance(proposal, CAPDocumentProposal) or not isinstance(asset_id, str):
            QMessageBox.warning(self, "CAP Document Import", "Choose a CAP and matching Draft.")
            return
        try:
            raw_variants = (
                parse_mapping_lines(self.variants.toPlainText())
                if self.variants.toPlainText().strip()
                else {}
            )
            variants = {
                key: tuple(part.strip() for part in value.split("|"))
                for key, value in raw_variants.items()
            }
            if isinstance(proposal, LegacyCAPProposal):
                if self._review_legacy(proposal, asset_id, variants):
                    self.accept()
                return
            attributes = parse_mapping_lines(self.attributes.toPlainText())
            specification = proposal.to_draft_specification(
                target_asset_id=asset_id,
                attributes=attributes,
                allowed_variants=variants,
            )
            confirmed = QMessageBox.question(
                self,
                "Confirm Draft Import",
                f"Save a non-approved specification for {asset_id}?\n\n"
                f"Category: {proposal.category.value}\nSource SHA256: {proposal.source_sha256}\n\n"
                "No asset, CAP or canonical reference will be approved.",
            )
            if confirmed != QMessageBox.StandardButton.Yes:
                return
            self.importer.apply_reviewed(
                proposal,
                target_asset_id=asset_id,
                attributes=specification.canonical_attributes,
                allowed_variants=specification.allowed_variants,
            )
        except (CAPError, ValueError) as exc:
            QMessageBox.warning(self, "CAP Import Refused", str(exc))
            return
        self.accept()

    def _review_legacy(
        self, proposal: LegacyCAPProposal, asset_id: str, variants: dict[str, tuple[str, ...]]
    ) -> bool:
        if self.source_path is None or asset_id != proposal.source_id:
            raise CAPDocumentImportError("Select the matching existing Draft CAP")
        cap = self.caps.get(asset_id)
        asset = self.caps.assets.get(asset_id)
        if cap != self.legacy_target_snapshot or asset.name != self.legacy_asset_name:
            raise CAPDocumentImportError("Target changed since preview; choose source again")
        if cap.status.value != "draft" or asset.category != proposal.category:
            raise CAPDocumentImportError("Target must be a matching existing Draft CAP/category")
        if self.importer.specifications.get(asset_id) is not None:
            raise CAPDocumentImportError(
                "Existing structured CAP requires separate revision review"
            )
        reviewer, confirmed = QInputDialog.getText(
            self, "Legacy CAP Review", "Human reviewer name:"
        )
        if not confirmed or not reviewer.strip():
            return False
        spec = proposal.review_specification()
        provenance = tuple(
            CAPFieldProvenance(
                field=key,
                value=spec.canonical_attributes[key],
                origin=CAPFieldOrigin.MODEL_PROPOSAL,
                source_record_id=proposal.source_filename,
                source_field="; ".join(
                    f"{section.heading} (lines {section.start_line}-{section.end_line})"
                    for section in sections
                ),
                source_fingerprint=proposal.source_sha256,
                excerpt=spec.canonical_attributes[key],
                note="Historical document evidence; not current authority.",
            )
            for key, sections in proposal.field_sources().items()
        )
        dialog = CAPDetailReviewDialog(
            spec,
            reviewer=reviewer.strip(),
            field_provenance=provenance,
            legacy_document=True,
            parent=self,
        )
        if not dialog.exec():
            return False
        if (
            QMessageBox.question(
                self,
                "Confirm Legacy Draft Reconciliation",
                f"Save reviewed Draft for {asset_id} v{cap.version} from source v{proposal.source_version}?\n"
                "Existing Asset, MASTER and reference authority will remain unchanged. "
                "No CAP approval, image generation or provider request.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return False
        if self.caps.assets.get(asset_id).name != self.legacy_asset_name:
            raise CAPDocumentImportError("Registered asset identity changed during review")
        self.importer.apply_legacy_reviewed(
            proposal,
            source_path=self.source_path,
            expected_cap=cap,
            review=dialog.reviewed(),
            variants=variants,
        )
        return True
