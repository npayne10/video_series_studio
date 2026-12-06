"""Cache-first, bounded semantic proposals for unresolved production evidence."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Protocol

from pydantic import BaseModel, ConfigDict, ValidationError

from vscs.application.caps.asset_criticality import (
    AssetCriticality,
    AssetShotEvidence,
    AssetUsage,
    assess_asset_criticality,
)
from vscs.application.caps.production_criticality import ProductionCriticalitySnapshot
from vscs.application.caps.provider_diagnostics import provider_failure

POLICY = "W2.6.1D-v1"
BATCH_SIZE = 12
MAX_INPUT_CHARS = 48000


@dataclass(frozen=True, slots=True)
class SemanticCandidate:
    asset_id: str
    shot_id: str
    name: str
    aliases: tuple[str, ...]
    fields: tuple[tuple[str, str], ...]
    other_assets: tuple[str, ...]


class SemanticProposal(BaseModel):
    """A model suggestion, never an approval or readiness decision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_id: str
    shot_id: str
    alias: str
    field: str
    excerpt: str
    usage: AssetUsage
    detailed_fidelity_required: bool
    story_critical_visual_identity: bool
    rationale: str


class SemanticResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    proposals: tuple[SemanticProposal, ...]


class SemanticProvider(Protocol):
    @property
    def identity(self) -> str: ...

    def propose(self, candidates: tuple[SemanticCandidate, ...]) -> SemanticResponse: ...


@dataclass(frozen=True, slots=True)
class ReviewProposal:
    asset_id: str
    shot_id: str
    classification: AssetCriticality
    proposal: SemanticProposal
    request_fingerprint: str


@dataclass(frozen=True, slots=True)
class HybridReport:
    snapshot_fingerprint: str
    proposals: tuple[ReviewProposal, ...]
    unresolved_pairs: tuple[tuple[str, str], ...]
    warnings: tuple[str, ...]
    requests: int
    cache_hits: int


def _aliases(name: str) -> set[str]:
    words = name.casefold().split()
    return {" ".join(words[index:]) for index in range(len(words)) if len(words[index]) >= 3}


def _candidates(snapshot: ProductionCriticalitySnapshot) -> tuple[SemanticCandidate, ...]:
    context = {item[0]: item for item in snapshot.binding_context}
    fields_by_shot = dict(snapshot.shot_context)
    names_by_shot: dict[str, dict[str, str]] = {}
    for assessment in snapshot.assessments:
        for shot in assessment.shots:
            for evidence in shot.evidence:
                binding = context.get(evidence.source.removeprefix("governed-binding:"))
                if evidence.source.startswith("governed-binding:") and binding:
                    names_by_shot.setdefault(evidence.shot_id, {})[binding[1]] = binding[2]
    results: list[SemanticCandidate] = []
    for assessment in snapshot.assessments:
        for shot in assessment.shots:
            original = shot.evidence[0]
            pair = (assessment.asset_id, original.shot_id)
            if (
                not shot.review_required
                or shot.conflicts
                or pair not in snapshot.reviewable_pairs
                or any(item.visible is False for item in shot.evidence)
            ):
                continue
            bindings = [
                context[item.source.removeprefix("governed-binding:")]
                for item in shot.evidence
                if item.source.startswith("governed-binding:")
                and item.source.removeprefix("governed-binding:") in context
            ]
            if len(bindings) != 1:
                continue
            _, asset_id, name, scope, current, exempt = bindings[0]
            if asset_id != assessment.asset_id or scope != "visible_asset" or not current or exempt:
                continue
            names = names_by_shot.get(original.shot_id, {})
            aliases = _aliases(name)
            others = tuple(value for key, value in sorted(names.items()) if key != asset_id)
            for other in others:
                aliases.difference_update(_aliases(other))
            fields = fields_by_shot.get(original.shot_id, ())
            if aliases and fields:
                results.append(
                    SemanticCandidate(
                        asset_id, original.shot_id, name, tuple(sorted(aliases)), fields, others
                    )
                )
    return tuple(sorted(results, key=lambda item: (item.shot_id, item.asset_id)))


def _fingerprint(snapshot: ProductionCriticalitySnapshot, provider: str, payload: str) -> str:
    value = json.dumps([POLICY, snapshot.fingerprint, provider, payload], ensure_ascii=False)
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _cached(path: Path) -> SemanticResponse | None:
    if not path.is_file():
        return None
    try:
        return SemanticResponse.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError):
        return None


def _store(path: Path, response: SemanticResponse) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        temporary.write(response.model_dump_json())
        temporary_path = Path(temporary.name)
    try:
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _validate(
    proposal: SemanticProposal,
    candidate: SemanticCandidate,
) -> bool:
    alias = proposal.alias.strip().casefold()
    if (
        alias not in candidate.aliases
        or not proposal.rationale.strip()
        or not proposal.excerpt.strip()
        or proposal.usage not in {AssetUsage.PRIMARY, AssetUsage.SECONDARY, AssetUsage.INCIDENTAL}
    ):
        return False
    if not any(
        field == proposal.field and proposal.excerpt in value for field, value in candidate.fields
    ):
        return False
    if not re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", proposal.excerpt, re.IGNORECASE):
        return False
    # A short alias embedded in a different asset's full name is ambiguous.
    for other in candidate.other_assets:
        if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", other, re.IGNORECASE) and re.search(
            r"(?<!\w)" + re.escape(other) + r"(?!\w)", proposal.excerpt, re.IGNORECASE
        ):
            return False
    return True


def _preview(
    snapshot: ProductionCriticalitySnapshot,
    proposal: SemanticProposal,
    key: str,
) -> ReviewProposal | None:
    assessment = next(item for item in snapshot.assessments if item.asset_id == proposal.asset_id)
    shot = next(item for item in assessment.shots if item.evidence[0].shot_id == proposal.shot_id)
    original = shot.evidence[0]
    suggested = AssetShotEvidence(
        asset_id=proposal.asset_id,
        story_id=original.story_id,
        scene_id=original.scene_id,
        shot_id=proposal.shot_id,
        source=f"semantic-proposal:{proposal.field}: {proposal.excerpt}",
        source_fingerprint=key,
        usage=proposal.usage,
        visible=True,
        detailed_fidelity_required=proposal.detailed_fidelity_required or None,
        story_critical_visual_identity=proposal.story_critical_visual_identity or None,
    )
    result = assess_asset_criticality(
        asset_id=proposal.asset_id,
        scope_id=assessment.scope_id,
        evidence=(*shot.evidence, suggested),
        expected_shot_ids=(proposal.shot_id,),
    )
    classification = result.highest_evidenced_class
    if classification is None:
        return None
    return ReviewProposal(proposal.asset_id, proposal.shot_id, classification, proposal, key)


def propose_unresolved(
    snapshot: ProductionCriticalitySnapshot,
    provider: SemanticProvider,
    cache_dir: Path,
    *,
    max_requests: int = 1,
) -> HybridReport:
    """Only bounded unresolved current pairs are sent; results always need review."""
    if max_requests < 0 or not provider.identity.strip():
        raise ValueError("Valid provider identity and nonnegative request budget required")
    candidates = _candidates(snapshot)
    proposals: list[ReviewProposal] = []
    warnings: list[str] = []
    requests = 0
    hits = 0
    for start in range(0, len(candidates), BATCH_SIZE):
        batch = candidates[start : start + BATCH_SIZE]
        payload = json.dumps([asdict(item) for item in batch], ensure_ascii=False, sort_keys=True)
        if len(payload) > MAX_INPUT_CHARS:
            warnings.append("Semantic batch exceeds input limit; review manually")
            continue
        key = _fingerprint(snapshot, provider.identity, payload)
        path = cache_dir / f"{key}.json"
        response = _cached(path)
        cached = response is not None
        if response is None:
            if requests >= max_requests:
                warnings.append("Semantic request budget reached; review remaining pairs")
                continue
            requests += 1
            try:
                response = provider.propose(batch)
            except Exception as exc:
                warnings.append(
                    f"Semantic provider failed: {provider_failure(exc)}; review manually"
                )
                continue
        else:
            hits += 1
        by_pair = {(item.asset_id, item.shot_id): item for item in batch}
        counts = Counter((item.asset_id, item.shot_id) for item in response.proposals)
        valid = True
        for proposal in response.proposals:
            pair = (proposal.asset_id, proposal.shot_id)
            candidate = by_pair.get(pair)
            if candidate is None or counts[pair] != 1 or not _validate(proposal, candidate):
                warnings.append(f"{pair}: rejected semantic identity or evidence")
                valid = False
                continue
            preview = _preview(snapshot, proposal, key)
            if preview is None:
                warnings.append(f"{pair}: semantic proposal conflicts with existing evidence")
                valid = False
                continue
            proposals.append(preview)
        if valid and not cached:
            try:
                _store(path, response)
            except OSError:
                warnings.append("Unable to write semantic cache")
    return HybridReport(
        snapshot.fingerprint,
        tuple(proposals),
        snapshot.unresolved_pairs,
        tuple(warnings),
        requests,
        hits,
    )
