"""Integrated advisory production preparation; no Canon or execution mutation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, ConfigDict

from vscs.application.caps.asset_criticality import AssetCriticalityAssessment
from vscs.application.caps.correction_prioritisation import (
    CorrectionPriorityReport,
    CorrectionWorkItem,
    WorkAction,
    prioritize_corrections,
)
from vscs.application.caps.derived_reference_generation import (
    DerivedReferenceGenerationService,
    DerivedReferenceGenerator,
    DerivedReferenceGeneratorRegistry,
)
from vscs.application.caps.hybrid_criticality import (
    HybridReport,
    SemanticCandidate,
    SemanticProvider,
    SemanticResponse,
    propose_unresolved,
)
from vscs.application.caps.production_criticality import (
    CriticalityReview,
    ProductionCriticalityAdapter,
    ProductionCriticalitySnapshot,
)
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicReport,
    CinematicReview,
    CinematicReviewFile,
    assess_cinematic,
)
from vscs.application.caps.provider_diagnostics import provider_failure
from vscs.application.caps.reference_library import ReferenceLibraryService, ReferenceLibraryStore
from vscs.application.caps.shot_reference_requirements import (
    ApprovedCoverage,
    ShotReferenceReport,
    ViewRequest,
    plan_shot_references,
)
from vscs.application.caps.visual_proposals import (
    BoundVisualProposal,
    VisualContext,
    VisualProposalResult,
    VisualProvider,
    proposal_fingerprint,
    validate_proposal,
)
from vscs.application.story.asset_resolver import GovernedAssetResolutionService
from vscs.domain.caps import CanonicalReferenceView


class PlanningReviews(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    snapshot_fingerprint: str
    decisions: tuple[CriticalityReview, ...] = ()
    view_requests: tuple[ViewRequest, ...] = ()


@dataclass(frozen=True, slots=True)
class PreparationAssessment:
    snapshot: ProductionCriticalitySnapshot
    planning: PlanningReviews
    classifications: tuple[AssetCriticalityAssessment, ...]
    references: ShotReferenceReport
    visual_reviews: CinematicReviewFile
    cinematic: CinematicReport
    priorities: CorrectionPriorityReport

    @property
    def unresolved_pairs(self) -> tuple[tuple[str, str], ...]:
        pairs = {
            (item.asset_id, shot.evidence[0].shot_id)
            for item in self.classifications
            for shot in item.shots
            if shot.review_required
        }
        pairs.update(
            (item.asset_id, shot_id)
            for item in self.classifications
            for shot_id in item.missing_shot_ids
        )
        return tuple(sorted(pairs))


class CacheOnlyProvider:
    def __init__(self, model: str) -> None:
        self.identity = f"openai:{model.strip()}"

    def propose(self, candidates: tuple[SemanticCandidate, ...]) -> SemanticResponse:
        raise RuntimeError("Cache-only provider must never be called")


class ProductionPreparationService:
    """Use active project readers and persist only explicit advisory review inputs."""

    def __init__(self, bindings: GovernedAssetResolutionService) -> None:
        self.bindings = bindings
        self.references = bindings.resolver.references
        self.adapter = ProductionCriticalityAdapter(
            bindings.shots, bindings, bindings.shots.legacy_shots
        )
        project = bindings.projects.project_directory
        if project is None:
            raise ValueError("Open a project before assessing preparation")
        self.root = project.resolve(strict=True)

    def _check_root(self) -> None:
        project = self.bindings.projects.project_directory
        if project is None or project.resolve(strict=True) != self.root:
            raise ValueError("Active project changed; reopen production preparation")

    def _path(self, name: str) -> Path:
        self._check_root()
        directory = self.root / ".vscs" / "production_preparation"
        path = directory / name
        for entry in (directory.parent, directory, path):
            if entry.is_symlink() or entry.is_junction():
                raise ValueError("Linked preparation evidence is not supported")
        if not path.resolve().is_relative_to(self.root):
            raise ValueError("Preparation evidence escapes project")
        return path

    @staticmethod
    def _digest(value: str) -> str:
        if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
            raise ValueError("Invalid evidence fingerprint")
        return value

    def _planning_path(self, snapshot: ProductionCriticalitySnapshot) -> Path:
        return self._path(f"planning-{self._digest(snapshot.fingerprint)}.json")

    def _visual_path(self, references: ShotReferenceReport) -> Path:
        return self._path(f"visual-{self._digest(references.fingerprint)}.json")

    def _load_planning(self, snapshot: ProductionCriticalitySnapshot) -> PlanningReviews:
        path = self._planning_path(snapshot)
        if not path.exists():
            return PlanningReviews(snapshot_fingerprint=snapshot.fingerprint)
        result = PlanningReviews.model_validate_json(path.read_text(encoding="utf-8-sig"))
        if result.snapshot_fingerprint != snapshot.fingerprint:
            raise ValueError("Saved planning review revision mismatch")
        return result

    def _load_visual(self, references: ShotReferenceReport) -> CinematicReviewFile:
        path = self._visual_path(references)
        if not path.exists():
            return CinematicReviewFile(
                reference_report_fingerprint=references.fingerprint, reviews=()
            )
        return CinematicReviewFile.model_validate_json(path.read_text(encoding="utf-8-sig"))

    def _save(self, path: Path, value: BaseModel) -> None:
        self._check_root()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path != self._path(path.name):
            raise ValueError("Preparation path changed")
        with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            stream.write(value.model_dump_json(indent=2))
            temporary = Path(stream.name)
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def assess(self, story_id: str, episode_id: str) -> PreparationAssessment:
        self._check_root()
        snapshot = self.adapter.capture(story_id, episode_id)
        return self._compile(snapshot, self._load_planning(snapshot))

    def _compile(
        self, snapshot: ProductionCriticalitySnapshot, planning: PlanningReviews
    ) -> PreparationAssessment:
        self._check_root()
        if planning.snapshot_fingerprint != snapshot.fingerprint:
            raise ValueError("Planning review revision mismatch")
        classifications = self.adapter.review(snapshot, planning.decisions)
        references = plan_shot_references(
            self.adapter,
            snapshot,
            planning.decisions,
            planning.view_requests,
            self.root,
            self.references,
        )
        visual = self._load_visual(references)
        cinematic = assess_cinematic(references, visual if visual.reviews else None)
        durations = {
            shot_id: plan.target_runtime_seconds
            for shot_id, _ in snapshot.shot_context
            if (plan := self.bindings.shots.plan(shot_id)) is not None
        }
        priorities = prioritize_corrections(cinematic, references, durations)
        self.adapter.assert_fresh(snapshot)
        self._check_root()
        return PreparationAssessment(
            snapshot, planning, classifications, references, visual, cinematic, priorities
        )

    def assert_current(self, previous: PreparationAssessment) -> PreparationAssessment:
        current = self.assess(previous.snapshot.story_id, previous.snapshot.episode_id)
        if current != previous:
            raise ValueError("Production evidence or reviews changed; refresh before saving")
        return current

    def generate_shot_view(
        self,
        previous: PreparationAssessment,
        item: CorrectionWorkItem,
        generator: DerivedReferenceGenerator,
        reviewer: str,
        *,
        seed: int = 0,
    ) -> tuple[int, ...]:
        """Generate exactly one reviewed orientation, not a category-template batch."""
        self.assert_current(previous)
        if (
            item not in previous.priorities.items
            or item.classification is None
            or item.classification.value == "E"
            or item.view is not CanonicalReferenceView.PRIMARY_THREE_QUARTER
            or item.action not in {WorkAction.PREPARE, WorkAction.REVIEW, WorkAction.CORRECT}
            or not reviewer.strip()
        ):
            raise ValueError("Select a current unresolved reviewed three-quarter requirement")
        requests = tuple(
            request
            for request in previous.planning.view_requests
            if (request.asset_id, request.shot_id, request.view, request.orientation)
            == (item.asset_id, item.shot_id, item.view, item.orientation)
        )
        if len(requests) != 1:
            raise ValueError("A unique reviewed shot viewpoint is required")
        DerivedReferenceGenerationService._orientation_prompt(item.orientation)
        masters = tuple(
            ref
            for ref in previous.references.coverage
            if ref.asset_id == item.asset_id and ref.view is CanonicalReferenceView.MASTER
        )
        if len(masters) != 1:
            raise ValueError("A unique current locked MASTER is required")
        master = masters[0]
        registry = DerivedReferenceGeneratorRegistry()
        registry.register(generator)
        service = DerivedReferenceGenerationService(
            self.references, ReferenceLibraryService(self.references), registry
        )

        def check_current() -> None:
            self.assert_current(previous)

        return service.generate(
            item.asset_id,
            (item.view,),
            provider_name=generator.name,
            actor=reviewer,
            seed=seed,
            orientation=item.orientation,
            expected_master=(master.reference_id, master.sha256),
            assert_source_current=check_current,
            shot_scope=(item.shot_id, previous.references.fingerprint),
        )

    def save_planning(
        self, previous: PreparationAssessment, planning: PlanningReviews
    ) -> PreparationAssessment:
        self.assert_current(previous)
        result = self._compile(previous.snapshot, planning)
        self._save(self._planning_path(previous.snapshot), planning)
        return result

    def save_classification(
        self, previous: PreparationAssessment, review: CriticalityReview
    ) -> PreparationAssessment:
        decisions = tuple(
            item
            for item in previous.planning.decisions
            if (item.asset_id, item.shot_id) != (review.asset_id, review.shot_id)
        )
        planning = previous.planning.model_copy(update={"decisions": (*decisions, review)})
        return self.save_planning(previous, planning)

    def save_view(
        self, previous: PreparationAssessment, request: ViewRequest
    ) -> PreparationAssessment:
        requests = tuple(
            item
            for item in previous.planning.view_requests
            if (item.asset_id, item.shot_id) != (request.asset_id, request.shot_id)
            or (item.view is not None and request.view is not None and item.view != request.view)
        )
        planning = previous.planning.model_copy(update={"view_requests": (*requests, request)})
        return self.save_planning(previous, planning)

    def save_visual(
        self, previous: PreparationAssessment, review: CinematicReview
    ) -> PreparationAssessment:
        self.assert_current(previous)
        key = (review.asset_id, review.shot_id, review.view, review.orientation)
        reviews = tuple(
            item
            for item in previous.visual_reviews.reviews
            if (item.asset_id, item.shot_id, item.view, item.orientation) != key
        )
        submitted = CinematicReviewFile(
            reference_report_fingerprint=previous.references.fingerprint,
            reviews=(*reviews, review),
        )
        assess_cinematic(previous.references, submitted)
        self.assert_current(previous)
        self._save(self._visual_path(previous.references), submitted)
        return self.assess(previous.snapshot.story_id, previous.snapshot.episode_id)

    def semantic(
        self,
        previous: PreparationAssessment,
        provider: SemanticProvider,
        *,
        allow_one_request: bool = False,
    ) -> HybridReport:
        self.assert_current(previous)
        result = propose_unresolved(
            previous.snapshot,
            provider,
            self._path("semantic_cache"),
            max_requests=int(allow_one_request),
        )
        self.assert_current(previous)
        return result

    def propose_visual(
        self,
        previous: PreparationAssessment,
        reference: ApprovedCoverage,
        *,
        asset_id: str,
        shot_id: str,
        view: CanonicalReferenceView | None,
        orientation: str,
        technical_summary: str,
        provider: VisualProvider,
        allow_one_request: bool = False,
    ) -> VisualProposalResult:
        self.assert_current(previous)
        matches = tuple(
            item
            for item in previous.references.requirements
            if (item.asset_id, item.shot_id, item.view, item.orientation)
            == (asset_id, shot_id, view, orientation)
        )
        if len(matches) != 1:
            raise ValueError("Visual proposal requires a unique current shot requirement")
        name = next(
            (item[2] for item in previous.snapshot.binding_context if item[1] == asset_id),
            asset_id,
        )
        context = VisualContext(
            previous.references.fingerprint,
            matches[0],
            reference,
            name,
            dict(previous.snapshot.shot_context).get(shot_id, ()),
            technical_summary,
            tuple(
                sorted(
                    {item[2] for item in previous.snapshot.binding_context if item[1] != asset_id}
                )
            ),
        )
        image = self.image_bytes(previous, reference)
        fingerprint = proposal_fingerprint(context, image, provider.identity)
        path = self._path(f"proposal-{fingerprint}.json")
        if path.exists():
            cached = BoundVisualProposal.model_validate_json(path.read_text(encoding="utf-8"))
            if cached.fingerprint != fingerprint or cached.provider != provider.identity:
                raise ValueError("Cached visual proposal revision mismatch")
            checked = validate_proposal(context, cached.proposal)
            if checked != cached.proposal:
                raise ValueError("Cached visual proposal no longer meets scope policy")
            self.assert_current(previous)
            return VisualProposalResult(cached, 0, 1)
        if not allow_one_request:
            return VisualProposalResult(None, 0, 0)
        try:
            proposal = provider.propose(context, image)
        except Exception as exc:
            raise RuntimeError(
                f"Visual provider failed: {provider_failure(exc, vision=True)}; no automatic retry"
            ) from None
        proposal = validate_proposal(context, proposal)
        self.assert_current(previous)
        bound = BoundVisualProposal(
            fingerprint=fingerprint, provider=provider.identity, proposal=proposal
        )
        self._save(path, bound)
        return VisualProposalResult(bound, 1, 0)

    def image_bytes(self, previous: PreparationAssessment, reference: ApprovedCoverage) -> bytes:
        self._check_root()
        if reference not in previous.references.coverage:
            raise ValueError("Image is outside approved coverage")
        entries = ReferenceLibraryStore(self.root).load().entries
        matches = tuple(
            entry
            for entry in entries
            if entry.reference_id == reference.reference_id and entry.asset_id == reference.asset_id
        )
        if len(matches) != 1:
            raise ValueError("Reference identity changed")
        record = self.references.get(matches[0].reference_record_id)
        path = (self.root / record.file_path).resolve(strict=True)
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("Image is not a project-local file")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != reference.sha256:
            raise ValueError("Reference image changed; refresh")
        return raw


# Import the previous qualification review without inventing or re-entering decisions.
def parse_planning_reviews(raw: str) -> PlanningReviews:
    return PlanningReviews.model_validate_json(raw)
