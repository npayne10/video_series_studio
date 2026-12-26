"""Application services for structured CAP knowledge proposal, review, and persistence."""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, ConfigDict

from vscs.application.caps.design_completion import DetailDecision
from vscs.application.caps.legacy_document_import import LEGACY_IMPORT_KEY, LEGACY_ORIGIN
from vscs.application.caps.review_snapshot import load_review_snapshot
from vscs.application.caps.service import CAPService
from vscs.domain.assets import AssetCategory
from vscs.domain.caps import (
    CanonicalConstraintKind,
    CAPUpdate,
    KnowledgeAuthority,
    PersistedCanonicalConstraint,
    PersistedCanonicalFact,
    PersistedFunctionalCapability,
    StructuredCAPKnowledge,
)
from vscs.domain.caps.generation import CAPGenerationRequest
from vscs.infrastructure.ai.provider import AIProviderError, CAPGenerationProvider


class StructuredKnowledgeProposal(BaseModel):
    """Human-reviewable proposal; never canonical until explicitly applied."""

    model_config = ConfigDict(frozen=True)

    asset_id: str
    knowledge: StructuredCAPKnowledge
    source_summary: str = ""
    unresolved_questions: tuple[str, ...] = ()
    contradictions: tuple[str, ...] = ()
    visual_identity: str = ""
    production_notes: str = ""
    deferred_fields: tuple[str, ...] = ()


class StructuredKnowledgeError(RuntimeError):
    """Raised when structured CAP knowledge cannot be proposed or persisted."""


# A capability is attributed to the reviewed asset itself, not to every object
# mentioned in its design. A ship's reaction control thrusters or an interior's
# control room do not establish a physical operator interface.
_INTERFACE_CATEGORIES = frozenset({AssetCategory.PROP, AssetCategory.TECHNOLOGY})
_INTERFACE_FIELDS = frozenset({"geometry", "components", "controls", "display"})
_DISPLAY = re.compile(r"\b(?:displays?|screens?|touchscreens?)\b", re.IGNORECASE)
_PHYSICAL_CONTROLS = re.compile(
    r"\b(?:buttons?|dials?|switch(?:es)?|knobs?|levers?|physical controls?)\b",
    re.IGNORECASE,
)
_UNCERTAIN_OR_NEGATED = re.compile(
    r"\b(?:no|not|without|lacks?|lacking|absent|unverified|unspecified|unknown|"
    r"optional|possible|may|might|could|concealed|hidden|invisible|unseen|"
    r"hypothetical|simulated)\b",
    re.IGNORECASE,
)


def _has_reviewed_affordance(attributes: dict[str, str], pattern: re.Pattern[str]) -> bool:
    """Conservative physical-noun check within eligible reviewed design fields."""
    return any(
        pattern.search(clause) and not _UNCERTAIN_OR_NEGATED.search(clause)
        for key, value in attributes.items()
        if key in _INTERFACE_FIELDS
        for clause in re.split(r"[.!?;\n]+", value)
    )


def _reviewed_capabilities(
    category: AssetCategory, attributes: dict[str, str], source: str
) -> tuple[PersistedFunctionalCapability, ...]:
    """Propose explicit category-level functions or supported physical affordances.

    Never promote keyword references to other assets or infer operational behavior.
    All outputs remain proposals until separately reviewed by the operator.
    """
    capabilities: list[PersistedFunctionalCapability] = []
    if category in {AssetCategory.SHIP, AssetCategory.VEHICLE}:
        for key in ("mission_role", "defensive_systems"):
            if key in attributes:
                capabilities.append(
                    PersistedFunctionalCapability(
                        capability=key,
                        description=attributes[key],
                        source=source,
                        authority=KnowledgeAuthority.PROPOSED,
                    )
                )
    elif category in _INTERFACE_CATEGORIES:
        if _has_reviewed_affordance(attributes, _DISPLAY):
            capabilities.append(
                PersistedFunctionalCapability(
                    capability="visible_display_surface",
                    description="Contains the reviewed visible display surface; display behavior is unspecified.",
                    source=source,
                    authority=KnowledgeAuthority.PROPOSED,
                )
            )
        if _has_reviewed_affordance(attributes, _PHYSICAL_CONTROLS):
            capabilities.append(
                PersistedFunctionalCapability(
                    capability="physical_control_interface",
                    description="Contains the reviewed physical controls; their operational behavior is unspecified.",
                    source=source,
                    authority=KnowledgeAuthority.PROPOSED,
                )
            )
    return tuple(capabilities)


class CAPStructuredKnowledgeService:
    """Modernize legacy CAP prose into reviewed structured production knowledge."""

    def __init__(self, caps: CAPService, provider: CAPGenerationProvider) -> None:
        self.caps = caps
        self.provider = provider

    def propose_from_reviewed_cap(self, asset_id: str) -> StructuredKnowledgeProposal:
        """Reconcile persisted, human-reviewed facts without calling an AI provider.

        Verify the saved field-level review, including historical records whose
        master prompt was rebuilt after the review result hash was recorded.
        Deferred, rejected or altered attributes never become proposed canon.
        """
        cap = self.caps.get(asset_id)
        asset = self.caps.assets.get(asset_id)
        specification, review, diagnostic = load_review_snapshot(cap.production_metadata)
        if specification is None or review is None:
            raise StructuredKnowledgeError(
                f"A current saved human-reviewed CAP specification is required: {diagnostic} "
                "No provider request was submitted."
            )
        reviewed_attributes = {
            field.field: field.final_value
            for field in review.fields
            if field.decision in {DetailDecision.ACCEPT, DetailDecision.EDIT}
        }
        if (
            specification.asset_id != cap.asset_id
            or specification.category != asset.category
            or specification.canonical_attributes != reviewed_attributes
        ):
            raise StructuredKnowledgeError(
                "Saved CAP identity or reviewed canonical attributes have changed; "
                "repeat the CAP design review. No provider request was submitted."
            )
        approved_attributes = reviewed_attributes
        legacy = specification.origin == LEGACY_ORIGIN
        legacy_auxiliary: dict[str, str] = {}
        if legacy:
            # The contextual source evidence is separate from the canonical-
            # attribute audit, and may only be used while its spec is current.
            try:
                record = json.loads(cap.production_metadata[LEGACY_IMPORT_KEY])
                if (
                    record["specification_fingerprint"] != specification.fingerprint()
                    or record["source_sha256"] != specification.source_document_sha256
                    or record["canon_approved"] is not False
                    or record["image_authorized"] is not False
                ):
                    raise ValueError("Legacy review fingerprint or authority changed")
                legacy_auxiliary = {
                    row["field"]: row["final_value"]
                    for row in record["review_fields"]
                    if row["decision"] in {"accept", "edit"} and row["field"].startswith("source_")
                }
            except (KeyError, TypeError, ValueError) as exc:
                raise StructuredKnowledgeError(
                    "Legacy source review needs reconciliation before preparing knowledge."
                ) from exc
        if not approved_attributes:
            raise StructuredKnowledgeError(
                "No accepted or edited canonical attributes are current; review the CAP "
                "specification first. No provider request was submitted."
            )
        source = f"reviewed-cap-specification:{specification.fingerprint()}"
        facts = tuple(
            PersistedCanonicalFact(
                key=key,
                value=value,
                source=source,
                authority=KnowledgeAuthority.PROPOSED,
            )
            for key, value in sorted(approved_attributes.items())
        )
        constraints = tuple(
            PersistedCanonicalConstraint(
                kind=CanonicalConstraintKind.REQUIRED,
                rule=f"Preserve reviewed {key}: {value}",
                rationale=f"Accepted CAP design field: {key}",
                source=source,
                authority=KnowledgeAuthority.PROPOSED,
            )
            for key, value in sorted(approved_attributes.items())
        )
        deferred = tuple(
            sorted(
                field.field
                for field in review.fields
                if field.decision in {DetailDecision.DEFER, DetailDecision.REJECT}
            )
        )
        constraints += tuple(
            PersistedCanonicalConstraint(
                kind=CanonicalConstraintKind.REQUIRED,
                rule=rule,
                rationale="Persisted CAP continuity rule; subject to human review",
                source=source,
                authority=KnowledgeAuthority.PROPOSED,
            )
            for rule in (() if deferred else specification.continuity_rules)
            if rule.strip()
        )

        capabilities = _reviewed_capabilities(asset.category, approved_attributes, source)
        existing = self.knowledge(asset_id)
        identity = "\n".join(
            f"{key.replace('_', ' ').title()}: {value}"
            for key, value in sorted(approved_attributes.items())
            if value.strip()
        )
        notes = "\n".join(
            (
                "Maintain the reviewed asset identity, materials, components and appearance "
                "consistently across production shots.",
                *(
                    f"Preserve reviewed {key.replace('_', ' ')}: {value}"
                    for key, value in sorted(approved_attributes.items())
                    if value.strip()
                ),
                *(
                    f"Continuity: {rule}"
                    for rule in (() if deferred else specification.continuity_rules)
                    if rule.strip()
                ),
            )
        )
        if legacy_auxiliary.get("source_production_notes"):
            notes += (
                "\n\nReviewed legacy production notes:\n"
                + legacy_auxiliary["source_production_notes"]
            )
        if legacy_auxiliary.get("source_design_intent"):
            identity += (
                "\n\nReviewed legacy design intent:\n" + legacy_auxiliary["source_design_intent"]
            )
        questions = tuple(
            (
                ["No explicit functional capability is supported by the reviewed fields."]
                if not capabilities
                else []
            )
            + (
                ["Continuity prose withheld because deferred/rejected design fields need review."]
                if deferred and specification.continuity_rules
                else []
            )
        )
        return StructuredKnowledgeProposal(
            asset_id=asset_id,
            knowledge=StructuredCAPKnowledge(
                facts=facts,
                functional_identity=capabilities,
                constraints=constraints,
                semantic_tags=existing.semantic_tags,
                production_classifications=existing.production_classifications
                or (asset.category.value,),
                behaviour_references=existing.behaviour_references,
                production_metadata=existing.production_metadata,
            ),
            source_summary=source,
            unresolved_questions=questions,
            visual_identity=identity,
            production_notes=notes,
            deferred_fields=deferred,
        )

    def propose(self, asset_id: str) -> StructuredKnowledgeProposal:
        """Use the configured CAP intelligence provider to propose structured knowledge.

        The proposal is intentionally non-mutating. AI-derived items remain PROPOSED
        until an operator explicitly calls ``apply`` after review.
        """
        cap = self.caps.get(asset_id)
        asset = self.caps.assets.get(asset_id)
        context = "\n\n".join(
            part
            for part in (
                cap.canonical_description.strip(),
                cap.visual_identity.strip(),
                cap.production_notes.strip(),
            )
            if part
        )
        request = CAPGenerationRequest(
            asset_id=asset.asset_id,
            asset_name=asset.name,
            asset_category=asset.category.value,
            asset_description=asset.description,
            story_context=context or cap.canonical_description,
        )
        try:
            draft = self.provider.generate_cap(request)
        except AIProviderError as exc:
            raise StructuredKnowledgeError(str(exc)) from exc

        facts = tuple(
            PersistedCanonicalFact(
                key=f"fact_{index:03d}",
                value=fact.fact,
                source=fact.evidence,
                authority=KnowledgeAuthority.PROPOSED,
                confidence=fact.confidence,
            )
            for index, fact in enumerate(draft.canonical_facts, start=1)
        )
        capabilities = tuple(
            PersistedFunctionalCapability(
                capability=capability,
                description="AI-proposed functional capability",
                source=draft.source_summary,
                authority=KnowledgeAuthority.PROPOSED,
                confidence=draft.confidence.functional_capabilities,
            )
            for capability in draft.functional_capabilities
        )
        constraints = tuple(
            PersistedCanonicalConstraint(
                kind=CanonicalConstraintKind.REQUIRED,
                rule=rule,
                rationale="AI-proposed continuity rule",
                source=draft.source_summary,
                authority=KnowledgeAuthority.PROPOSED,
                confidence=draft.confidence.continuity_rules,
            )
            for rule in draft.continuity_rules
        ) + tuple(
            PersistedCanonicalConstraint(
                kind=CanonicalConstraintKind.FORBIDDEN,
                rule=rule,
                rationale="AI-proposed prohibited variation",
                source=draft.source_summary,
                authority=KnowledgeAuthority.PROPOSED,
                confidence=draft.confidence.prohibited_variations,
            )
            for rule in draft.prohibited_variations
        )
        knowledge = StructuredCAPKnowledge(
            facts=facts,
            functional_identity=capabilities,
            constraints=constraints,
            semantic_tags=tuple(dict.fromkeys((*asset.tags, *draft.semantic_tags))),
            production_classifications=(
                tuple(draft.production_classifications) or (asset.category.value,)
            ),
            behaviour_references=draft.behaviour_references,
            production_metadata={
                "migration_source": "phase-19.1-ai-proposal",
                "provider": type(self.provider).__name__,
                **draft.production_metadata,
            },
        )
        return StructuredKnowledgeProposal(
            asset_id=asset.asset_id,
            knowledge=knowledge,
            source_summary=draft.source_summary,
            unresolved_questions=draft.unresolved_questions,
            contradictions=draft.contradictions,
        )

    def apply(
        self,
        asset_id: str,
        knowledge: StructuredCAPKnowledge,
        *,
        approve_proposed: bool = True,
    ) -> StructuredCAPKnowledge:
        """Persist explicitly reviewed structured knowledge for one CAP."""
        if not approve_proposed:
            raise StructuredKnowledgeError(
                "Structured knowledge must be explicitly approved before persistence"
            )
        approved = StructuredCAPKnowledge(
            schema_version=knowledge.schema_version,
            facts=tuple(
                item.model_copy(update={"authority": KnowledgeAuthority.APPROVED})
                for item in knowledge.facts
            ),
            functional_identity=tuple(
                item.model_copy(update={"authority": KnowledgeAuthority.APPROVED})
                for item in knowledge.functional_identity
            ),
            constraints=tuple(
                item.model_copy(update={"authority": KnowledgeAuthority.APPROVED})
                for item in knowledge.constraints
            ),
            semantic_tags=knowledge.semantic_tags,
            production_classifications=knowledge.production_classifications,
            behaviour_references=knowledge.behaviour_references,
            production_metadata=knowledge.production_metadata,
        )
        self.caps.update(
            asset_id,
            CAPUpdate(
                structured_schema_version=approved.schema_version,
                facts=approved.facts,
                functional_identity=approved.functional_identity,
                constraints=approved.constraints,
                semantic_tags=approved.semantic_tags,
                production_classifications=approved.production_classifications,
                behaviour_references=approved.behaviour_references,
                production_metadata=approved.production_metadata,
            ),
        )
        return approved

    def knowledge(self, asset_id: str) -> StructuredCAPKnowledge:
        """Return the currently persisted structured CAP knowledge."""
        cap = self.caps.get(asset_id)
        return StructuredCAPKnowledge(
            schema_version=cap.structured_schema_version,
            facts=cap.facts,
            functional_identity=cap.functional_identity,
            constraints=cap.constraints,
            semantic_tags=cap.semantic_tags,
            production_classifications=cap.production_classifications,
            behaviour_references=cap.behaviour_references,
            production_metadata=cap.production_metadata,
        )

    def needs_migration(self, asset_id: str) -> bool:
        """Return whether a CAP still lacks all structured production knowledge."""
        knowledge = self.knowledge(asset_id)
        return not any(
            (
                knowledge.facts,
                knowledge.functional_identity,
                knowledge.constraints,
                knowledge.semantic_tags,
                knowledge.production_classifications,
                knowledge.behaviour_references,
                knowledge.production_metadata,
            )
        )
