"""Issue #67-A: offline, Story-bound MASTER prompt preparation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from vscs.application.caps.design_completion import DESIGN_REVIEW_KEY
from vscs.application.caps.generator import CAPGeneratorService
from vscs.application.caps.reference_service import CanonicalReferenceService
from vscs.application.caps.shot_reference_requirements import read_approved_coverage
from vscs.application.caps.story_batch import StoryCAPBatchService
from vscs.application.caps.story_batch_review import StoryCAPBatchReviewService
from vscs.application.caps.story_specification import StoryCAPSpecificationService
from vscs.application.caps.structured_specification import (
    CAPStructuredSpecificationService,
    DependencyRelation,
)
from vscs.application.caps.visual_candidate_generation import VisualCandidateGenerationService
from vscs.application.story.lifecycle import StoryLifecycleService
from vscs.domain.assets.models import AssetCategory
from vscs.domain.caps import CanonicalReferenceView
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


class OpenAIMasterPreparationService:
    """Reuse existing governed CAP readers; no network, writes or approvals."""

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

    def prepare(self, story_id: str, asset_id: str) -> MasterPreparation:
        root = self.projects.project_directory
        if root is None:
            raise ValueError("Open a project before MASTER preparation")
        root = root.resolve(strict=True)
        cap = self.references.caps.get(asset_id)
        asset = self.references.caps.assets.get(asset_id)
        visual = self.visual.prepare(asset_id)
        context = self.context.prepare_context(story_id, asset_id)
        spec = self.specifications.get(asset_id)
        audit = cap.production_metadata.get(DESIGN_REVIEW_KEY, "")
        blockers = [
            *visual.blockers,
            *review_context_blockers(audit, context.story_fingerprint, context.fingerprint),
        ]
        related: list[RelatedMaster] = []
        if spec is not None:
            self.context.validate_reviewed_dependencies(spec)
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
        if related:
            prompt += "\nRelated approved MASTER image requirements:\n" + "\n".join(
                f"{item.asset_id}: {item.reference_id}; preserve this related asset."
                for item in related
            )
        negative = visual.negative_prompt
        if asset.category is AssetCategory.LOCATION:
            negative = negative.replace("cinematic scene, ", "")
        return MasterPreparation(
            story_id,
            asset_id,
            context.story_fingerprint,
            context.fingerprint,
            visual.specification_fingerprint,
            visual.review_fingerprint,
            visual.accepted_fields,
            visual.deferred_fields,
            tuple(related),
            audit,
            prompt,
            negative,
            tuple(dict.fromkeys(blockers)),
        )
