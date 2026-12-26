"""Independent asset and production Shot MASTER preparation."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from vscs.application.assets.service import AssetError
from vscs.application.caps.design_completion import DESIGN_REVIEW_KEY
from vscs.application.caps.generator import CAPGeneratorService
from vscs.application.caps.legacy_document_import import LEGACY_IMPORT_KEY, LEGACY_ORIGIN
from vscs.application.caps.reference_service import CanonicalReferenceService
from vscs.application.caps.service import CAPError
from vscs.application.caps.shot_reference_requirements import read_approved_coverage
from vscs.application.caps.story_batch import StoryCAPBatchService
from vscs.application.caps.story_batch_review import StoryCAPBatchReviewService
from vscs.application.caps.story_specification import StoryCAPSpecificationService
from vscs.application.caps.structured_specification import (
    CAPStructuredSpecification,
    CAPStructuredSpecificationService,
    DependencyRelation,
)
from vscs.application.caps.visual_candidate_generation import VisualCandidateGenerationService
from vscs.application.story.lifecycle import StoryLifecycleService
from vscs.domain.assets.models import AssetCategory, AssetStatus
from vscs.domain.caps import CanonicalReferenceView, CAPStatus
from vscs.infrastructure.ai.provider import TemplateCAPGenerationProvider

POLICY = "67-A-v1"


@dataclass(frozen=True, slots=True)
class RelatedMaster:
    asset_id: str
    reference_id: str
    version: str
    sha256: str


@dataclass(frozen=True, slots=True)
class MasterPreparation:
    story_id: str
    asset_id: str
    story_fingerprint: str
    context_fingerprint: str
    specification_fingerprint: str
    review_fingerprint: str
    accepted_fields: tuple[tuple[str, str], ...]
    deferred_fields: tuple[str, ...]
    related: tuple[RelatedMaster, ...]
    field_evidence: str
    prompt: str
    negative_prompt: str
    blockers: tuple[str, ...]

    @property
    def fingerprint(self) -> str:
        payload = json.dumps([POLICY, asdict(self)], sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @property
    def ready(self) -> bool:
        return not self.blockers


@dataclass(frozen=True, slots=True)
class IndependentMasterPreparation(MasterPreparation):
    """Separate persisted scope without changing existing Shot request fingerprints."""

    scope: str = "independent_asset"


def _check_import(spec: CAPStructuredSpecification, metadata: dict[str, str]) -> bool:
    legacy = json.loads(metadata.get(LEGACY_IMPORT_KEY, "{}"))
    return (
        isinstance(legacy, dict)
        and legacy.get("specification_fingerprint") == spec.fingerprint()
        and bool(spec.source_document_sha256)
        and legacy.get("source_sha256") == spec.source_document_sha256
        and legacy.get("image_authorized") is False
        and legacy.get("canon_approved") is False
    )


def review_context_blockers(
    audit_text: str, story_fingerprint: str, context_fingerprint: str
) -> tuple[str, ...]:
    """Do not promote a historical reviewed CAP to current source authority."""
    try:
        audit = json.loads(audit_text)
        if not isinstance(audit, dict):
            raise ValueError("Expected review object")
        if (
            not story_fingerprint
            or not context_fingerprint
            or audit.get("story_fingerprint") != story_fingerprint
            or audit.get("context_fingerprint") != context_fingerprint
        ):
            return ("Reviewed Story/CAP context is missing or stale; review CAP again",)
        if not isinstance(audit.get("fields"), list) or not audit["fields"]:
            raise ValueError("Missing reviewed fields")
    except (TypeError, ValueError):
        return ("Missing or invalid field-level review provenance",)
    return ()


PLANET_REVIEW = "vscs.environment_planet_context.v1"
REVIEW_REQUIRED = "Review the imported environment against the current Story and Shot context"
_PLANET = re.compile(r"CAP-PLN-\d{3,}", re.I)


def associated_planet(geography: str, dependencies: tuple[str, ...]) -> str | None:
    """Only a reviewed association or explicit planet reference can supply pixels."""
    targets = {item.upper() for item in dependencies if _PLANET.fullmatch(item)}
    lines = [line.strip() for line in geography.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        match = re.fullmatch(r"Associated Planet(?:\s*:\s*(.*))?", line, re.I)
        if not match:
            continue
        value = match[1] or (lines[index + 1] if index + 1 < len(lines) else "")
        identity = re.fullmatch(r"(CAP-PLN-\d{3,})(?:\s+[-\u2013\u2014]\s+.+)?", value, re.I)
        if not identity or len(_PLANET.findall(value)) != 1:
            raise ValueError("Review Associated Planet in geography: expected one planet ID")
        targets.add(identity[1].upper())
    if len(targets) > 1:
        raise ValueError("Conflicting associated planets: review the environment geography")
    return next(iter(targets), None)


def planet_master(root: Path, references: CanonicalReferenceService, target: str) -> RelatedMaster:
    planet = references.caps.assets.get(target)
    profile = references.caps.get(target)
    if (
        planet.asset_id != target
        or profile.asset_id != target
        or planet.category is not AssetCategory.PLANET
        or planet.status is not AssetStatus.APPROVED
        or profile.status is CAPStatus.ARCHIVED
    ):
        raise ValueError(f"{target}: approved Planet asset and active CAP required")
    coverage, _ = read_approved_coverage(root, references, (target,))
    masters = [
        entry
        for entry in coverage
        if entry.view is CanonicalReferenceView.MASTER and entry.asset_id == target
    ]
    if len(masters) != 1:
        raise ValueError(f"{target}: one verified approved locked MASTER required")
    master = masters[0]
    return RelatedMaster(target, master.reference_id, master.version, master.sha256)


class OpenAIMasterPreparationService:
    """Prepare offline. Only explicit context confirmation writes Draft metadata."""

    def __init__(self, references: CanonicalReferenceService) -> None:
        self.references = references
        caps = references.caps
        self.projects = caps.assets.projects
        self.stories = StoryLifecycleService(self.projects)
        self.specifications = CAPStructuredSpecificationService(caps)
        generator = CAPGeneratorService(caps.assets, caps, TemplateCAPGenerationProvider())
        self.context = StoryCAPBatchReviewService(
            StoryCAPBatchService(
                self.stories, StoryCAPSpecificationService(generator, self.specifications)
            )
        )
        self.visual = VisualCandidateGenerationService(references)

    def confirm_environment_context(
        self, plan: MasterPreparation, reviewer: str
    ) -> MasterPreparation:
        """Save a separate operator decision without changing the legacy design audit."""
        if plan.blockers != (REVIEW_REQUIRED,) or not reviewer.strip():
            raise ValueError("An eligible environment and named reviewer are required")
        caps = self.references.caps
        metadata = caps.get(plan.asset_id).production_metadata
        if self.prepare(plan.story_id, plan.asset_id) != plan:
            raise ValueError("Environment or Story changed during review. Prepare again.")
        decision = json.dumps(
            {
                "reviewer": reviewer.strip(),
                "reviewed_at": datetime.now(UTC).isoformat(),
                "plan": plan.fingerprint,
                "story_id": plan.story_id,
                "asset_id": plan.asset_id,
                "story": plan.story_fingerprint,
                "context": plan.context_fingerprint,
                "parent": asdict(plan.related[0]),
            },
            sort_keys=True,
        )
        caps.repository.compare_and_swap_draft_metadata(
            plan.asset_id, expected=metadata, replacement={**metadata, PLANET_REVIEW: decision}
        )
        return self.prepare(plan.story_id, plan.asset_id)

    def prepare(self, story_id: str, asset_id: str) -> MasterPreparation:
        """Production requests always require current governed Shot evidence."""
        return self._prepare(story_id, asset_id, independent=False)

    def prepare_independent(self, asset_id: str, *, story_id: str = "") -> MasterPreparation:
        """Use only reviewed asset design as image authority, optionally grounding review in prose."""
        return self._prepare(story_id, asset_id, independent=True)

    def _prepare(self, story_id: str, asset_id: str, *, independent: bool) -> MasterPreparation:
        root = self.projects.project_directory
        if root is None:
            raise ValueError("Open a project before MASTER preparation")
        root = root.resolve(strict=True)
        cap = self.references.caps.get(asset_id)
        asset = self.references.caps.assets.get(asset_id)
        visual = self.visual.prepare(asset_id)
        spec = self.specifications.get(asset_id)
        audit = cap.production_metadata.get(DESIGN_REVIEW_KEY, "")
        evidence = audit
        blockers = list(visual.blockers)
        if independent:
            if (
                asset.asset_id != asset_id
                or cap.asset_id != asset_id
                or asset.status is AssetStatus.ARCHIVED
            ):
                raise ValueError("An active registered asset with its own CAP is required")
            if not visual.accepted_fields or spec is None:
                blockers.append("Save a reviewed Draft with accepted design fields first")
            if not visual.blockers and spec is not None:
                review = json.loads(audit)
                if review.get("story_fingerprint") or review.get("context_fingerprint"):
                    blockers.append(
                        "This design review is Story-bound. Use Production Shot preparation."
                    )
                imported = spec.origin == LEGACY_ORIGIN
                if imported != (LEGACY_IMPORT_KEY in cap.production_metadata) or (
                    imported and not _check_import(spec, cap.production_metadata)
                ):
                    blockers.append("Legacy import evidence is missing or stale. Review the CAP.")
            story_hash = ""
            prose = ""
            if story_id:
                batch = self.context.batch
                story_hash = batch.current_story_fingerprint(story_id)
                prose = batch.approved_story_context(story_id)
                if batch.current_story_fingerprint(story_id) != story_hash:
                    raise ValueError("Story changed during asset preparation")
            identity = [
                asset_id,
                asset.name,
                asset.category.value,
                asset.status.value,
                asset.description,
                cap.title,
                cap.version,
                cap.visual_identity,
                cap.production_notes,
            ]
            context_hash = hashlib.sha256(
                json.dumps(["independent_asset_v1", identity, story_id, story_hash]).encode()
            ).hexdigest()
            if prose:
                evidence = (
                    "Approved Story for review only:\n" + prose + "\n\nDesign audit:\n" + audit
                )
            context_blockers: tuple[str, ...] = ()
        else:
            context = self.context.prepare_context(story_id, asset_id)
            story_hash = context.story_fingerprint
            context_hash = context.fingerprint
            context_blockers = review_context_blockers(audit, story_hash, context_hash)
            blockers.extend(context_blockers)
        related: list[RelatedMaster] = []
        if asset.category is AssetCategory.ENVIRONMENT and "geography" in visual.deferred_fields:
            blockers.append("Environment geography deferred. Review before MASTER generation.")
        if spec is not None:
            self.context.validate_reviewed_dependencies(spec)
            if asset.category is AssetCategory.ENVIRONMENT:
                try:
                    target_id = associated_planet(
                        dict(visual.accepted_fields).get("geography", ""),
                        tuple(
                            item.target_asset_id
                            for item in spec.dependency_constraints
                            if item.relation is DependencyRelation.REFERENCES
                        ),
                    )
                    if target_id:
                        related.append(planet_master(root, self.references, target_id))
                except (AssetError, CAPError, ValueError, OSError) as exc:
                    blockers.append(f"Planet inheritance blocked: {exc}")
            if asset.category is AssetCategory.LOCATION:
                for relation in spec.dependency_constraints:
                    if relation.relation not in {
                        DependencyRelation.CONTAINS,
                        DependencyRelation.ADJACENT_TO,
                    }:
                        continue
                    target = self.references.caps.assets.get(relation.target_asset_id)
                    if target.category not in {AssetCategory.PROP, AssetCategory.TECHNOLOGY}:
                        continue
                    coverage, _warnings = read_approved_coverage(
                        root, self.references, (target.asset_id,)
                    )
                    masters = tuple(
                        ref for ref in coverage if ref.view is CanonicalReferenceView.MASTER
                    )
                    if len(masters) != 1:
                        blockers.append(f"{target.asset_id}: related locked MASTER unavailable")
                        continue
                    master = masters[0]
                    related.append(
                        RelatedMaster(
                            target.asset_id, master.reference_id, master.version, master.sha256
                        )
                    )
        related.sort(key=lambda item: item.asset_id)
        prompt = visual.master_candidate_prompt
        if asset.category is AssetCategory.LOCATION:
            prompt = (
                f"Unapproved MASTER candidate for {asset.name} (location). "
                "Show the complete environment and reviewed spatial relationships. "
                "Photorealistic reference, stable geometry and materials. "
                "Use only these reviewed Draft fields: "
                + "; ".join(f"{key}: {value}" for key, value in visual.accepted_fields)
                + ". Deferred or rejected fields are not physical authority: "
                + ", ".join(visual.deferred_fields)
                + ". Related assets retain their separate canonical identities. "
                "Do not invent unreviewed dimensions, temporary Shot actions or extra equipment."
            )
        if related and asset.category is AssetCategory.ENVIRONMENT:
            prompt = (
                f"Create a clean environment reference for {asset.name}. "
                "Use the supplied planet image as visual authority. Preserve coastlines, "
                "continental shapes, oceans, colour, atmospheric limb and natural proportions. "
                "Use the canonical daylight state when multiple lighting variants are listed. "
                "Exclude ships, fleets, artificial satellites, stations, debris, text and overlays. "
                "Do not reveal hidden technology or include temporary shot actions. "
                + "\n".join(f"{key}: {value}" for key, value in visual.accepted_fields)
            )
        if related:
            prompt += "\nRelated approved MASTER image requirements:\n" + "\n".join(
                f"{item.asset_id}: {item.reference_id}; preserve this related asset."
                for item in related
            )
        negative = visual.negative_prompt
        if asset.category is AssetCategory.LOCATION:
            negative = negative.replace("cinematic scene, ", "")
        plan_type = IndependentMasterPreparation if independent else MasterPreparation
        plan = plan_type(
            story_id,
            asset_id,
            story_hash,
            context_hash,
            visual.specification_fingerprint,
            visual.review_fingerprint,
            visual.accepted_fields,
            visual.deferred_fields,
            tuple(related),
            evidence,
            prompt,
            negative,
            tuple(dict.fromkeys(blockers)),
        )
        if independent:
            return plan
        if (
            not related
            or asset.category is not AssetCategory.ENVIRONMENT
            or spec is None
            or spec.origin != LEGACY_ORIGIN
            or not audit
            or visual.blockers
            or not context.story_fingerprint
            or not context.fingerprint
            or plan.blockers != context_blockers
            or not plan.blockers
        ):
            return plan
        # A legacy import has no Story authority. Never repair stale Story-bound audits.
        source = json.loads(audit)
        if (
            not isinstance(source, dict)
            or not source.get("fields")
            or source.get("story_fingerprint") != ""
            or source.get("context_fingerprint") != ""
            or not _check_import(spec, cap.production_metadata)
        ):
            return plan
        evidence = json.dumps(
            {"design_review": source, "current_context": asdict(context)}, sort_keys=True
        )
        pending = replace(plan, blockers=(REVIEW_REQUIRED,), field_evidence=evidence)
        receipt = json.loads(cap.production_metadata.get(PLANET_REVIEW, "{}"))
        if (
            isinstance(receipt, dict)
            and receipt.get("plan") == pending.fingerprint
            and isinstance(receipt.get("reviewer"), str)
            and receipt["reviewer"].strip()
        ):
            return replace(
                pending,
                blockers=(),
                field_evidence=json.dumps(
                    {"review": json.loads(evidence), "environment_context_review": receipt},
                    sort_keys=True,
                ),
            )
        return pending
