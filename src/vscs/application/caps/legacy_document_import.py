"""Offline legacy CAP document preview and reviewed Draft reconciliation.

Historical source labels are evidence, not approvals. No reference or Asset
mutation, provider call, or source file write is performed here.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from vscs.application.caps.completeness import REQUIRED_FIELDS
from vscs.application.caps.design_completion import (
    DESIGN_REVIEW_KEY,
    DesignReviewPackage,
    DetailDecision,
    DetailOrigin,
    apply_review,
    build_reviewed_master_prompt,
)
from vscs.application.caps.document_import import CAPDocumentImportError, CAPDocumentProposal
from vscs.application.caps.repository import CAPRepositoryError
from vscs.application.caps.structured_specification import (
    SPECIFICATION_METADATA_KEY,
    CAPStructuredSpecification,
    CAPStructuredSpecificationService,
)
from vscs.domain.assets.models import AssetCategory
from vscs.domain.caps import CanonicalAssetProfile, CAPStatus

LEGACY_IMPORT_KEY = "vscs.legacy_cap_import.v1"
LEGACY_ORIGIN = "legacy_document_import_reviewed"
_MAX_BYTES = 1_000_000
_ID = re.compile(r"CAP-([A-Z]{3})-\d{3,}", re.IGNORECASE)
_VERSION = re.compile(r"\d+(?:\.\d+){0,3}")
_SEPARATOR = re.compile(r"[_-]{3,}")
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*$")
_CODES = {
    "CHR": AssetCategory.CHARACTER,
    "LOC": AssetCategory.LOCATION,
    "SHP": AssetCategory.SHIP,
    "VEH": AssetCategory.VEHICLE,
    "PRP": AssetCategory.PROP,
    "ENV": AssetCategory.ENVIRONMENT,
    "PLN": AssetCategory.PLANET,
    "UNI": AssetCategory.UNIFORM,
    "TEC": AssetCategory.TECHNOLOGY,
}
_AUXILIARY = {
    "source_design_intent": ("visual design intent",),
    "source_continuity": ("continuity rules",),
    "source_production_notes": ("production notes",),
    "source_variants": ("approved variants", "variants"),
    "source_relationships": (
        "asset relationships",
        "primary characters",
        "primary vehicles",
        "primary locations",
        "primary effects",
        "primary audio",
    ),
    "source_reference_requests": (
        "reference pack class",
        "detail pack",
        "operational pack",
        "scale pack",
        "orthographic pack",
    ),
}
_SHIP = {
    "dimensions": ("physical specifications", "overall length", "beam", "height", "dimensions"),
    "silhouette": ("hull architecture", "exterior design", "silhouette"),
    "hull": ("hull materials", "colour scheme", "hull"),
    "markings": ("guild identification", "markings"),
    "registry": ("registry", "canonical identity"),
    "propulsion": ("propulsion system", "main engines", "manoeuvring thrusters", "jump system"),
    "interior_relationships": ("internal architecture",),
    "mission_role": ("mission role",),
    "defensive_systems": ("defensive systems",),
}


@dataclass(frozen=True)
class LegacySection:
    heading: str
    start_line: int
    end_line: int
    text: str


@dataclass(frozen=True)
class LegacyCAPProposal(CAPDocumentProposal):
    source_version: str = ""
    source_filename: str = ""
    source_metadata: tuple[tuple[str, str], ...] = ()
    source_sections: tuple[LegacySection, ...] = ()

    def field_sources(self) -> dict[str, tuple[LegacySection, ...]]:
        # Exact headings only. Unrecognized material remains visible in the source
        # evidence, rather than being guessed into a production field.
        keys: dict[str, tuple[str, ...]] = {
            key: (key.replace("_", " "),) for key in REQUIRED_FIELDS.get(self.category, ())
        }
        if self.category in {AssetCategory.SHIP, AssetCategory.VEHICLE}:
            for key, headings in _SHIP.items():
                keys[key] = headings
        keys.update(_AUXILIARY)
        return {
            key: matches
            for key, headings in keys.items()
            if (
                matches := tuple(
                    section
                    for section in self.source_sections
                    if section.heading.casefold() in headings and section.text
                )
            )
        }

    def to_draft_specification(
        self,
        *,
        target_asset_id: str,
        attributes: dict[str, str],
        allowed_variants: dict[str, tuple[str, ...]] | None = None,
    ) -> CAPStructuredSpecification:
        raise CAPDocumentImportError("Legacy CAP requires explicit field-level reconciliation")

    def review_specification(self) -> CAPStructuredSpecification:
        attributes = {
            key: "\n\n".join(f"{section.heading}:\n{section.text}" for section in sections)
            for key, sections in self.field_sources().items()
        }
        if not attributes:
            raise CAPDocumentImportError("No recognized legacy CAP fields for review")
        return CAPStructuredSpecification(
            asset_id=self.source_id,
            category=self.category,
            design_intent="Legacy CAP source — design intent requires explicit review.",
            canonical_attributes=attributes,
            master_prompt="Not a source prompt; offline prompt preparation follows human review.",
            source_document_sha256=self.source_sha256,
            source_description=f"Legacy CAP {self.source_id} v{self.source_version}",
            origin=LEGACY_ORIGIN,
        )


def _read(path: Path) -> bytes:
    if path.suffix.casefold() not in {".md", ".txt"} or not path.is_file():
        raise CAPDocumentImportError("Choose an existing Markdown or legacy text CAP document")
    try:
        with path.open("rb") as stream:
            payload = stream.read(_MAX_BYTES + 1)
    except OSError as exc:
        raise CAPDocumentImportError("Legacy CAP file is unreadable") from exc
    if not payload or len(payload) > _MAX_BYTES:
        raise CAPDocumentImportError("Legacy CAP is empty or exceeds the 1 MB import limit")
    return payload


def _sections(lines: list[str]) -> tuple[LegacySection, ...]:
    sections: list[LegacySection] = []
    heading = ""
    start = 0
    body: list[str] = []
    new_block = True
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if _SEPARATOR.fullmatch(line):
            new_block = True
            continue
        if not line:
            continue
        markdown = _HEADING.fullmatch(line)
        if markdown or new_block:
            if heading:
                sections.append(LegacySection(heading, start, number - 1, "\n".join(body).strip()))
            heading = markdown.group(1) if markdown else line
            start = number
            body = []
            new_block = False
        else:
            body.append(raw)
    if heading:
        sections.append(LegacySection(heading, start, len(lines), "\n".join(body).strip()))
    # Legacy compound blocks have a parent heading followed by a child heading.
    # Retain every original line and recognize the parent as well.
    return tuple(sections)


def preview_legacy_cap(path: Path) -> LegacyCAPProposal:
    payload = _read(path)
    try:
        source = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CAPDocumentImportError("Legacy CAP must be UTF-8 text") from exc
    if any(ord(char) < 32 and char not in "\r\n\t" for char in source):
        raise CAPDocumentImportError("Legacy CAP contains unsupported control characters")
    sections = _sections(source.splitlines())
    metadata_blocks = [
        item for item in sections if item.heading.casefold() == "production metadata"
    ]
    if len(metadata_blocks) != 1:
        raise CAPDocumentImportError("Expected exactly one Production Metadata section")
    metadata: dict[str, str] = {}
    for raw in metadata_blocks[0].text.splitlines():
        if "\t" in raw:
            parts = raw.split("\t")
        elif raw.strip().startswith("|"):
            parts = raw.strip().strip("|").split("|")
        else:
            continue
        if len(parts) != 2:
            raise CAPDocumentImportError("Malformed Production Metadata row")
        key, value = (part.strip() for part in parts)
        key = key.casefold()
        if key == "field" and value.casefold() == "value":
            continue
        if all(re.fullmatch(r":?-{3,}:?", part) for part in (key, value)):
            continue
        if not key or not value or key in metadata:
            raise CAPDocumentImportError("Empty or duplicate Production Metadata field")
        metadata[key] = value
    source_id = metadata.get("cap id", "").upper()
    match = _ID.fullmatch(source_id)
    category = _CODES.get(match.group(1).upper()) if match else None
    if category is None or metadata.get("category", "").casefold() != category.value:
        raise CAPDocumentImportError("Unsupported or inconsistent CAP ID/category")
    name, version = metadata.get("asset name", ""), metadata.get("version", "")
    if not name or not _VERSION.fullmatch(version):
        raise CAPDocumentImportError("Legacy CAP requires an asset name and valid source version")
    header_versions = re.findall(r"^Version:\s*(\S+)\s*$", source, re.MULTILINE | re.IGNORECASE)
    if any(item != version for item in header_versions):
        raise CAPDocumentImportError("Conflicting legacy CAP source versions")
    preview = {
        f"Lines {item.start_line}-{item.end_line}: {item.heading}": item.text for item in sections
    }
    return LegacyCAPProposal(
        source_id=source_id,
        name=name,
        category=category,
        source_sha256=hashlib.sha256(payload).hexdigest(),
        sections=preview,
        warnings=(
            f"Legacy document version {version}; does not change current CAP version.",
            "Historical LOCKED/Approved labels and requested references have no VSCS authority.",
            "Compare registry, markings, dimensions and design with current Asset/MASTER; "
            "review conflicting text explicitly. Unmapped source sections are deferred.",
        ),
        source_version=version,
        source_filename=path.name,
        source_metadata=tuple(metadata.items()),
        source_sections=sections,
    )


def apply_legacy_reviewed(
    service: CAPStructuredSpecificationService,
    proposal: LegacyCAPProposal,
    *,
    source_path: Path,
    expected_cap: CanonicalAssetProfile,
    review: DesignReviewPackage,
    variants: dict[str, tuple[str, ...]] | None = None,
) -> CAPStructuredSpecification:
    """One atomic metadata update; never approve, replace or register a MASTER."""
    if preview_legacy_cap(source_path) != proposal:
        raise CAPDocumentImportError("Legacy source changed since preview; reopen review")
    cap = service.caps.get(expected_cap.asset_id)
    if cap != expected_cap or cap.status is not CAPStatus.DRAFT:
        raise CAPDocumentImportError("Draft target changed or is not Draft; reopen review")
    if cap.asset_id != proposal.source_id:
        raise CAPDocumentImportError("Legacy CAP ID does not match the target")
    asset = service.caps.assets.get(cap.asset_id)
    if asset.category != proposal.category:
        raise CAPDocumentImportError("Legacy CAP category does not match the registered asset")
    if any(
        key in cap.production_metadata
        for key in (SPECIFICATION_METADATA_KEY, DESIGN_REVIEW_KEY, LEGACY_IMPORT_KEY)
    ):
        raise CAPDocumentImportError(
            "Existing specification/import requires separate revision review"
        )
    base = proposal.review_specification()
    if not review.reviewer.strip() or review.story_fingerprint or review.context_fingerprint:
        raise CAPDocumentImportError(
            "Named legacy reviewer required; no Story authority may be asserted"
        )
    if review.asset_id != base.asset_id or review.base_fingerprint != base.fingerprint():
        raise CAPDocumentImportError("Legacy review is stale")
    sources = proposal.field_sources()
    required = set(REQUIRED_FIELDS.get(base.category, ()))
    fields = {row.field: row for row in review.fields}
    if set(fields) != required | set(base.canonical_attributes):
        raise CAPDocumentImportError("Each mapped and required field needs a review decision")
    audited = []
    for key, row in fields.items():
        original = base.canonical_attributes.get(key, "")
        if row.proposed_value != original:
            raise CAPDocumentImportError(f"Original source value changed for {key}")
        accepted = row.decision in {DetailDecision.ACCEPT, DetailDecision.EDIT}
        if row.decision is DetailDecision.ACCEPT and (not original or row.final_value != original):
            raise CAPDocumentImportError(f"{key}: use Edit for a changed or unsupported value")
        if row.decision is DetailDecision.EDIT and not row.evidence.strip():
            raise CAPDocumentImportError(f"{key}: record the reason for your correction")
        if accepted and key in {"registry", "markings"} and not row.evidence.strip():
            raise CAPDocumentImportError(
                f"{key}: confirm current identity and MASTER in review notes"
            )
        evidence = sources.get(key, ())
        audited.append(
            row.model_copy(
                update={
                    "origin": DetailOrigin.OPERATOR_EDITED
                    if row.decision is DetailDecision.EDIT
                    else DetailOrigin.DESIGN_PROPOSAL
                    if original
                    else DetailOrigin.UNRESOLVED,
                    "source_record_id": proposal.source_filename,
                    "source_field": "; ".join(
                        f"{s.heading} (lines {s.start_line}-{s.end_line})" for s in evidence
                    ),
                    "source_fingerprint": proposal.source_sha256,
                    "source_excerpt": original,
                    "rationale": row.evidence,
                    "shot_authority": "",
                    "shot_source_record_id": "",
                    "shot_source_fingerprint": "",
                    "shot_excerpt": "",
                }
            )
        )
    auxiliaries = {row.field: row.final_value for row in audited if row.field in _AUXILIARY}
    canonical_rows = tuple(row for row in audited if row.field not in _AUXILIARY)
    canonical_base = base.model_copy(
        update={
            "canonical_attributes": {
                key: value
                for key, value in base.canonical_attributes.items()
                if key not in _AUXILIARY
            },
            "design_intent": auxiliaries.get("source_design_intent")
            or "Legacy CAP draft — design intent not established.",
            "continuity_rules": (auxiliaries["source_continuity"],)
            if auxiliaries.get("source_continuity")
            else (),
            "allowed_variants": variants or {},
        }
    )
    canonical_review = review.model_copy(
        update={"base_fingerprint": canonical_base.fingerprint(), "fields": canonical_rows}
    )
    reviewed, audit = apply_review(canonical_base, canonical_review)
    reviewed = reviewed.model_copy(
        update={"master_prompt": build_reviewed_master_prompt(reviewed, canonical_review)}
    )
    metadata = dict(cap.production_metadata)
    metadata[SPECIFICATION_METADATA_KEY] = json.dumps(
        reviewed.model_dump(mode="json", exclude_none=True), sort_keys=True
    )
    # Compute the certificate from the actual persisted key ordering, rather
    # than the in-memory field insertion order used during interactive review.
    persisted = CAPStructuredSpecification.model_validate_json(metadata[SPECIFICATION_METADATA_KEY])
    metadata[DESIGN_REVIEW_KEY] = audit
    metadata[LEGACY_IMPORT_KEY] = json.dumps(
        {
            "source_filename": proposal.source_filename,
            "source_sha256": proposal.source_sha256,
            "source_version": proposal.source_version,
            "source_metadata": dict(proposal.source_metadata),
            "source_sections": [asdict(section) for section in proposal.source_sections],
            "reviewer": review.reviewer.strip(),
            "target_version": cap.version,
            "target_title": cap.title,
            "target_asset_name": asset.name,
            "review_fields": [row.model_dump(mode="json") for row in audited],
            "explicit_variants": variants or {},
            "specification_fingerprint": persisted.fingerprint(),
            "canon_approved": False,
            "image_authorized": False,
        },
        sort_keys=True,
    )
    try:
        service.caps.repository.compare_and_swap_draft_metadata(
            cap.asset_id, expected=cap.production_metadata, replacement=metadata
        )
    except CAPRepositoryError as exc:
        raise CAPDocumentImportError(str(exc)) from exc
    return reviewed
