"""Bounded, cached cinematic proposals; never operator acceptance."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from vscs.application.caps.proportional_cinematic_acceptance import (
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

POLICY = "W2.6.6-visual-v1"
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
    payload = json.dumps(
        [POLICY, asdict(context), provider], sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_proposal(context: VisualContext, proposal: VisualProposal) -> VisualProposal:
    seen: set[Criterion] = set()
    for observation in proposal.observations:
        if observation.criterion in seen:
            raise ValueError("Duplicate visual proposal criteria")
        seen.add(observation.criterion)
        if len(observation.explanation.strip()) < 12:
            raise ValueError("Visual proposal lacks an explanation")
        quote = observation.shot_requirement
        if quote and not any(quote in value for _, value in context.shot_fields):
            raise ValueError("Visual proposal contains unsupported shot quotation")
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
        if observation.violates_explicit_requirement and not quote:
            raise ValueError("Explicit violation must cite current shot text")
    if seen != set(Criterion):
        raise ValueError("Visual proposal must cover every criterion, using unknown when necessary")
    return proposal
