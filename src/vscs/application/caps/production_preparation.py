"""Integrated advisory production preparation; no Canon or execution mutation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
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
    ReferenceRequirement,
    ShotReferenceReport,
    ViewRequest,
    plan_shot_references,
    reference_report_for_coverage,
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


type ReviewKey = tuple[str, str, CanonicalReferenceView | None, str]


def _review_key(item: CinematicReview | ReferenceRequirement) -> ReviewKey:
    return item.asset_id, item.shot_id, item.view, item.orientation


def _fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


class ScopedVisualReview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scope_fingerprint: str
    master: ApprovedCoverage
    review: CinematicReview


class VisualReviewHistory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    story_id: str
    episode_id: str
    entries: tuple[ScopedVisualReview, ...] = ()


@dataclass(frozen=True, slots=True)
class PreparationAssessment:
    snapshot: ProductionCriticalitySnapshot
    planning: PlanningReviews
    classifications: tuple[AssetCriticalityAssessment, ...]
    references: ShotReferenceReport
    visual_reviews: CinematicReviewFile
    cinematic: CinematicReport
    priorities: CorrectionPriorityReport
    visual_history: VisualReviewHistory | None = None
    visual_review_notices: tuple[tuple[ReviewKey, str], ...] = ()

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

    def _history_path(self, snapshot: ProductionCriticalitySnapshot) -> Path:
        identity = _fingerprint([snapshot.story_id, snapshot.episode_id])
        return self._path(f"scoped-visual-{identity}.json")

    def _load_history(self, snapshot: ProductionCriticalitySnapshot) -> VisualReviewHistory:
        path = self._history_path(snapshot)
        if not path.exists():
            return VisualReviewHistory(story_id=snapshot.story_id, episode_id=snapshot.episode_id)
        history = VisualReviewHistory.model_validate_json(path.read_text(encoding="utf-8-sig"))
        if (history.story_id, history.episode_id) != (snapshot.story_id, snapshot.episode_id):
            raise ValueError("Saved visual history belongs to a different episode")
        return history

    def _legacy_visual(self, references: ShotReferenceReport) -> CinematicReviewFile:
        path = self._visual_path(references)
        if not path.exists():
            return CinematicReviewFile(
                reference_report_fingerprint=references.fingerprint, reviews=()
            )
        result = CinematicReviewFile.model_validate_json(path.read_text(encoding="utf-8-sig"))
        assess_cinematic(references, result)
        return result

    @staticmethod
    def _scope_fingerprint(
        snapshot: ProductionCriticalitySnapshot,
        planning: PlanningReviews,
        requirement: ReferenceRequirement,
    ) -> str:
        pair = (requirement.asset_id, requirement.shot_id)
        # Bind the complete authoritative shot and relevant asset evidence,
        # not the inventory of unrelated approved alternatives.
        evidence = [
            asdict(item)
            for assessment in snapshot.assessments
            if assessment.asset_id == requirement.asset_id
            for shot in assessment.shots
            for item in shot.evidence
            if item.shot_id == requirement.shot_id
        ]
        fields = asdict(requirement)
        fields.pop("reference_ids")
        return _fingerprint(
            [
                "AP1-scoped-visual-v1",
                snapshot.story_id,
                snapshot.episode_id,
                dict(snapshot.shot_scope_fingerprints).get(
                    requirement.shot_id, snapshot.fingerprint
                ),
                fields,
                evidence,
                [
                    asdict(item)
                    for item in planning.decisions
                    if (item.asset_id, item.shot_id) == pair
                ],
                [
                    asdict(item)
                    for item in planning.view_requests
                    if (item.asset_id, item.shot_id, item.view, item.orientation)
                    == _review_key(requirement)
                    or (
                        requirement.view is CanonicalReferenceView.MASTER
                        and (item.asset_id, item.shot_id) == pair
                        and item.view is None
                    )
                ],
            ]
        )

    @staticmethod
    def _master(references: ShotReferenceReport, asset_id: str) -> ApprovedCoverage | None:
        masters = tuple(
            item
            for item in references.coverage
            if item.asset_id == asset_id and item.view is CanonicalReferenceView.MASTER
        )
        return masters[0] if len(masters) == 1 else None

    def _scoped_entry(
        self,
        snapshot: ProductionCriticalitySnapshot,
        planning: PlanningReviews,
        references: ShotReferenceReport,
        review: CinematicReview,
    ) -> ScopedVisualReview:
        # Validate the actual review against current reference authority and requirements.
        assess_cinematic(
            references,
            CinematicReviewFile(
                reference_report_fingerprint=references.fingerprint, reviews=(review,)
            ),
        )
        requirement = next(
            item for item in references.requirements if _review_key(item) == _review_key(review)
        )
        master = self._master(references, review.asset_id)
        if master is None:
            raise ValueError("Visual review requires current verified MASTER authority")
        return ScopedVisualReview(
            scope_fingerprint=self._scope_fingerprint(snapshot, planning, requirement),
            master=master,
            review=review,
        )

    def _load_visual(
        self,
        snapshot: ProductionCriticalitySnapshot,
        planning: PlanningReviews,
        classifications: tuple[AssetCriticalityAssessment, ...],
        references: ShotReferenceReport,
        history: VisualReviewHistory,
    ) -> tuple[CinematicReviewFile, tuple[tuple[ReviewKey, str], ...]]:
        requirements = {_review_key(item): item for item in references.requirements}
        latest = {_review_key(entry.review): entry for entry in history.entries}
        valid: dict[ReviewKey, CinematicReview] = {}
        notices: list[tuple[ReviewKey, str]] = []
        for key, entry in latest.items():
            requirement = requirements.get(key)
            if requirement is None:
                continue
            if self._master(references, entry.review.asset_id) != entry.master:
                reason = "MASTER authority, identity, version or image hash changed."
            elif (
                self._scope_fingerprint(snapshot, planning, requirement) != entry.scope_fingerprint
            ):
                reason = "Shot, classification or viewpoint evidence changed."
            else:
                try:
                    self._scoped_entry(snapshot, planning, references, entry.review)
                except ValueError:
                    reason = "Reviewed reference approval, identity, version or image hash changed."
                else:
                    valid[key] = entry.review
                    continue
            notices.append((key, f"Saved visual review is stale: {reason}"))
        # Exact current legacy evidence is still authoritative within that report.
        current = self._legacy_visual(references)
        for review in current.reviews:
            key = _review_key(review)
            if key not in latest:
                valid[key] = review
        # Legacy MASTER-only recovery: reconstruct the exact original report using
        # current MASTER coverage and identical planning. Never accept an unknown hash,
        # reconstruct missing/changed files, or assume a different report's validity.
        masters = tuple(
            item for item in references.coverage if item.view is CanonicalReferenceView.MASTER
        )
        if masters != references.coverage and not references.warnings:
            earlier = reference_report_for_coverage(
                snapshot, classifications, planning.decisions, planning.view_requests, masters, ()
            )
            try:
                historical = self._legacy_visual(earlier).reviews
            except (OSError, ValueError):
                historical = ()
            for review in historical:
                key = _review_key(review)
                if (
                    review.view is CanonicalReferenceView.MASTER
                    and key not in latest
                    and key not in valid
                    and key in requirements
                ):
                    # A competing historical observation must never be silently superseded.
                    if self._has_conflicting_legacy_review(review):
                        notices.append((key, "Historical visual reviews conflict; review again."))
                        continue
                    self._scoped_entry(snapshot, planning, references, review)
                    valid[key] = review
                    notices.append(
                        (key, "Previous MASTER review retained: exact evidence verified.")
                    )
        return (
            CinematicReviewFile(
                reference_report_fingerprint=references.fingerprint, reviews=tuple(valid.values())
            ),
            tuple(notices),
        )

    def _has_conflicting_legacy_review(self, review: CinematicReview) -> bool:
        directory = self._path("legacy-check").parent
        for path in directory.glob("visual-*.json"):
            try:
                file = CinematicReviewFile.model_validate_json(
                    self._path(path.name).read_text(encoding="utf-8-sig")
                )
                if path.name != f"visual-{self._digest(file.reference_report_fingerprint)}.json":
                    return True
            except (OSError, ValueError):
                return True
            if any(
                _review_key(item) == _review_key(review) and item != review for item in file.reviews
            ):
                return True
        return False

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
        history = self._load_history(snapshot)
        visual, notices = self._load_visual(
            snapshot, planning, classifications, references, history
        )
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
            snapshot,
            planning,
            classifications,
            references,
            visual,
            cinematic,
            priorities,
            history,
            notices,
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
        history = self._load_history(previous.snapshot)
        existing = {_review_key(entry.review) for entry in history.entries}
        key = _review_key(review)
        # Persist proven legacy evidence at the next explicit review save, not on refresh.
        migrated = tuple(
            self._scoped_entry(previous.snapshot, previous.planning, previous.references, item)
            for item in previous.visual_reviews.reviews
            if _review_key(item) not in existing and _review_key(item) != key
        )
        submitted = self._scoped_entry(
            previous.snapshot, previous.planning, previous.references, review
        )
        updated = history.model_copy(update={"entries": (*history.entries, *migrated, submitted)})
        self.assert_current(previous)
        self._save(self._history_path(previous.snapshot), updated)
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
