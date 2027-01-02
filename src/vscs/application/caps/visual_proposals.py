"""Bounded, cached cinematic proposals; never operator acceptance."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from vscs.application.caps.proportional_cinematic_acceptance import (
    AssessmentScope,
    Criterion,
    Finding,
    VisualObservation,
)
from vscs.application.caps.shot_reference_requirements import (
    ApprovedCoverage,
    ReferenceAction,
    ReferenceRequirement,
)
from vscs.domain.caps import CanonicalReferenceView

POLICY = "W2.6.6C-visual-v3"
MAX_IMAGE_BYTES = 12 * 1024 * 1024


class VisualProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    observations: tuple[VisualObservation, ...]


class BoundVisualProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    fingerprint: str
    provider: str
    proposal: VisualProposal


@dataclass(frozen=True, slots=True)
class VisualProposalResult:
    proposal: BoundVisualProposal | None
    requests: int
    cache_hits: int


@dataclass(frozen=True, slots=True)
class VisualContext:
    reference_report_fingerprint: str
    requirement: ReferenceRequirement
    reference: ApprovedCoverage
    asset_name: str
    shot_fields: tuple[tuple[str, str], ...]
    technical_summary: str
    other_asset_names: tuple[str, ...] = ()


class VisualProvider(Protocol):
    @property
    def identity(self) -> str: ...

    def propose(self, context: VisualContext, image: bytes) -> VisualProposal: ...


class CacheOnlyVisualProvider:
    def __init__(self, model: str) -> None:
        if not model.strip():
            raise ValueError("Explicit visual model required")
        self.identity = f"openai:{model.strip()}"

    def propose(self, context: VisualContext, image: bytes) -> VisualProposal:
        raise RuntimeError("Cache-only visual provider must never be called")


def image_media_type(image: bytes) -> str:
    if not image or len(image) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds visual proposal size limit or is empty")
    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image.startswith(b"RIFF") and image[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("Visual proposals support PNG, JPEG and WebP images")


def proposal_fingerprint(context: VisualContext, image: bytes, provider: str) -> str:
    if not provider.strip():
        raise ValueError("Explicit visual provider required")
    image_media_type(image)
    if hashlib.sha256(image).hexdigest() != context.reference.sha256:
        raise ValueError("Visual proposal image differs from approved evidence")
    req, ref = context.requirement, context.reference
    if (
        req.asset_id != ref.asset_id
        or req.classification is None
        or req.view is None
        or req.action not in {ReferenceAction.REUSE, ReferenceAction.REVIEW}
        or (req.view is CanonicalReferenceView.MASTER and ref.view is not req.view)
        or (req.action is ReferenceAction.REUSE and ref.reference_id not in req.reference_ids)
    ):
        raise ValueError("Visual proposal is outside current approved review scope")
    payload = json.dumps([POLICY, asdict(context), provider], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# Conservative provenance filter: only independently attributable, static
# constraint clauses may support a machine-proposed explicit asset violation.
# Unattributed/pronominal clauses remain context, not hard machine authority.
_LATER_STAGE = re.compile(
    r"\b(?:beside|next to|adjacent to|between|spatial|composition|framing|"
    r"camera|shot|scene|room|background|lighting|illumination|reflection|"
    r"move[sd]?|moving|movement|advanc\w*|settle\w*|hold[sd]?|"
    r"sound|tone|audio|cut[s]?|duration|diagnostics? (?:are|is) finished)\b",
    re.IGNORECASE,
)
_SCOPE_BY_CRITERION = {
    Criterion.IDENTITY: AssessmentScope.ASSET_APPEARANCE,
    Criterion.GEOMETRY: AssessmentScope.ASSET_APPEARANCE,
    Criterion.DETAIL: AssessmentScope.ASSET_APPEARANCE,
    Criterion.VIEWPOINT: AssessmentScope.ASSET_VIEWPOINT,
    Criterion.CONTINUITY: AssessmentScope.STATIC_CONTINUITY,
    Criterion.TECHNICAL: AssessmentScope.TECHNICAL,
}
_LATER_SCOPES = {AssessmentScope.SCENE_COMPOSITION, AssessmentScope.VIDEO_TEMPORAL}


def _aliases(name: str) -> tuple[str, ...]:
    words = name.strip().casefold().split()
    return tuple(" ".join(words[i:]) for i in range(len(words)) if len(" ".join(words[i:])) >= 3)


def _mentions(text: str, aliases: tuple[str, ...]) -> bool:
    return any(
        re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text.casefold()) for alias in aliases
    )


def asset_constraints(context: VisualContext) -> tuple[str, ...]:
    other_aliases = tuple(alias for name in context.other_asset_names for alias in _aliases(name))
    own_aliases = tuple(
        alias for alias in _aliases(context.asset_name) if alias not in other_aliases
    )
    return tuple(
        clause.strip()
        for field, value in context.shot_fields
        if field == "shot_constraints"
        for clause in re.split(r"[.!?;\n]+", value)
        if clause.strip()
        and _mentions(clause, own_aliases)
        and not _mentions(clause, other_aliases)
        and not _LATER_STAGE.search(clause)
    )


def _local_quote(context: VisualContext, observation: VisualObservation) -> bool:
    quote = observation.shot_requirement
    if not quote.strip().rstrip(".!?;") or _LATER_STAGE.search(quote):
        return False
    if observation.criterion is Criterion.VIEWPOINT:
        req = context.requirement
        angle = req.orientation or (req.view.value if req.view is not None else "")
        angle = angle.removeprefix("primary_")

        def normalize(value: str) -> str:
            return re.sub(r"[-_\s]+", " ", value.casefold())

        return (
            req.view is not CanonicalReferenceView.MASTER
            and bool(req.source_excerpt and angle)
            and quote in req.source_excerpt
            and re.search(r"(?<!\w)" + re.escape(normalize(angle)) + r"(?!\w)", normalize(quote))
            is not None
        )
    return any(quote.strip().rstrip(".!?;") in clause for clause in asset_constraints(context))


def _defer(
    context: VisualContext,
    observation: VisualObservation,
    reason: str,
    *,
    optional_master_view: bool = True,
) -> VisualObservation:
    # A MASTER has no dedicated shot-relative angle requirement. For an actual
    # requested view or static continuity, uncertainty must remain unresolved.
    optional_view = (
        optional_master_view
        and observation.criterion is Criterion.VIEWPOINT
        and context.requirement.view is CanonicalReferenceView.MASTER
    )
    return observation.model_copy(
        update={
            "finding": Finding.NOT_APPLICABLE if optional_view else Finding.UNKNOWN,
            "explanation": reason,
            "shot_requirement": "",
            "affects_shot": False,
            "affects_continuity": False,
            "violates_explicit_requirement": False,
            "assessment_scope": _SCOPE_BY_CRITERION[observation.criterion],
            "image_evidence": "",
        }
    )


def validate_proposal(context: VisualContext, proposal: VisualProposal) -> VisualProposal:
    seen: set[Criterion] = set()
    checked: list[VisualObservation] = []
    for observation in proposal.observations:
        if observation.criterion in seen:
            raise ValueError("Duplicate visual proposal criteria")
        seen.add(observation.criterion)
        if len(observation.explanation.strip()) < 12:
            raise ValueError("Visual proposal lacks an explanation")
        quote = observation.shot_requirement
        impacts = (
            observation.affects_shot,
            observation.affects_continuity,
            observation.violates_explicit_requirement,
        )
        if observation.finding in {Finding.MINOR, Finding.NOT_APPLICABLE, Finding.PASS} and any(
            value is not False for value in impacts
        ):
            raise ValueError("Visual proposal has ambiguous or contradictory impact flags")
        if observation.finding is Finding.MATERIAL and not any(value is True for value in impacts):
            raise ValueError("Material proposal must identify actual impact")
        if observation.finding is Finding.UNKNOWN and any(value is True for value in impacts):
            raise ValueError("Unknown proposal cannot establish material impact")
        scope = observation.assessment_scope
        if scope is None:
            raise ValueError("Visual proposal must declare its assessment scope")
        if (quote and not any(quote in value for _, value in context.shot_fields)) or (
            observation.violates_explicit_requirement and not quote.strip()
        ):
            checked.append(
                _defer(
                    context,
                    observation,
                    "Unverified shot quotation removed; inspect this criterion against the original shot text.",
                    optional_master_view=False,
                )
            )
        elif scope in _LATER_SCOPES:
            stage = (
                "scene composition"
                if scope is AssessmentScope.SCENE_COMPOSITION
                else "generated video"
            )
            checked.append(
                _defer(
                    context,
                    observation,
                    f"Deferred to {stage}; not a defect of this reference. "
                    "Assess only the visible asset or required asset-relative view.",
                )
            )
        elif scope is AssessmentScope.UNRESOLVED:
            checked.append(
                _defer(
                    context,
                    observation,
                    "Asset applicability is unresolved; inspect the actual reference.",
                )
            )
        elif scope is not _SCOPE_BY_CRITERION[observation.criterion]:
            checked.append(
                _defer(
                    context,
                    observation,
                    "Criterion scope is inconsistent; review the applicable image evidence.",
                )
            )
        elif (
            observation.criterion is Criterion.VIEWPOINT
            and context.requirement.view is CanonicalReferenceView.MASTER
            and observation.finding is Finding.MATERIAL
        ):
            checked.append(
                _defer(
                    context,
                    observation,
                    "No dedicated shot-relative angle is required of the MASTER. Assess visible detail separately.",
                )
            )
        elif observation.finding is Finding.MATERIAL and (
            _mentions(
                observation.image_evidence,
                tuple(
                    alias
                    for name in context.other_asset_names
                    for alias in _aliases(name)
                    if alias not in _aliases(context.asset_name)
                ),
            )
            or _LATER_STAGE.search(observation.image_evidence)
        ):
            checked.append(
                _defer(
                    context,
                    observation,
                    "Proposed material evidence refers to another asset or downstream production context; inspect the visible asset itself.",
                )
            )
        elif (
            (observation.finding is Finding.MATERIAL or observation.violates_explicit_requirement)
            and quote
            and not _local_quote(context, observation)
        ):
            checked.append(
                _defer(
                    context,
                    observation,
                    "Quoted requirement is not independently attributable to this asset reference; review its applicability at the correct stage.",
                )
            )
        elif (
            observation.finding in {Finding.PASS, Finding.MINOR, Finding.MATERIAL}
            and len(observation.image_evidence.strip()) < 12
        ):
            checked.append(
                _defer(
                    context,
                    observation,
                    "Insufficient specific visible image evidence; operator inspection required.",
                )
            )
        else:
            checked.append(observation)
    if seen != set(Criterion):
        raise ValueError("Visual proposal must cover every criterion, using unknown when necessary")
    return proposal.model_copy(update={"observations": tuple(checked)})
