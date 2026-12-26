"""Issue #67-E: explicit first MASTER approval from a reviewed API candidate."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from vscs.application.caps.openai_master_candidates import (
    MasterCandidateService,
    MasterImageRequest,
    _digest,
    _json,
    _release_attempt_lock,
    _safe_path,
)
from vscs.application.caps.openai_master_review import CandidateReview, MasterCandidateReviewService
from vscs.application.caps.reference_library import ReferenceLibraryService, ReferenceLibraryStore
from vscs.domain.assets import AssetUpdate
from vscs.domain.caps import (
    CanonicalReferenceCreate,
    CanonicalReferenceLifecycle,
    CanonicalReferenceOrigin,
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    CanonicalReferenceType,
)
from vscs.domain.caps.reference_library import ReferenceLibraryEntry


class MasterApprovalService:
    """Register only a human-reviewed API image; never replace existing authority."""

    def __init__(self, candidates: MasterCandidateService) -> None:
        self.candidates = candidates
        self.reviews = MasterCandidateReviewService(candidates)

    def approve_and_lock(
        self,
        request: MasterImageRequest,
        attempt_id: str,
        approver: str,
        *,
        expected_review: CandidateReview | None = None,
    ) -> ReferenceLibraryEntry:
        approver = approver.strip()
        if not approver:
            raise ValueError("Explicit MASTER approver required")
        root = self.candidates._root()
        directory = self.candidates._directory(request)
        lock = directory / ".active-attempt"
        lock.mkdir()
        try:
            return self._approve(request, attempt_id, approver, root, expected_review)
        finally:
            _release_attempt_lock(lock)

    def ensure_available(self, request: MasterImageRequest) -> None:
        """Block new generation when registration is not available for this asset."""
        root = self.candidates._root()
        self.candidates._directory(request)
        asset_id = request.preparation.asset_id
        references = self.candidates.preparation.references
        snapshot = ReferenceLibraryStore(root).load()
        if any(
            entry.asset_id == asset_id
            and entry.lifecycle is not CanonicalReferenceLifecycle.ARCHIVED
            for entry in snapshot.entries
        ) or any(
            ref.role is CanonicalReferenceRole.PRIMARY
            and ref.status is not CanonicalReferenceStatus.ARCHIVED
            for ref in references.list_for_cap(asset_id)
        ):
            raise ValueError("Existing authority requires the governed replacement workflow")
        if any(entry.asset_id == asset_id for entry in snapshot.entries):
            raise ValueError("Historical MASTER requires governed version replacement")

    def _approve(
        self,
        request: MasterImageRequest,
        attempt_id: str,
        approver: str,
        root: Path,
        expected_review: CandidateReview | None,
    ) -> ReferenceLibraryEntry:
        review = self.reviews.reopen(request, attempt_id)
        if expected_review is not None and review != expected_review:
            raise ValueError("Review changed. Inspect the latest review before approval.")
        if not review.all_accepted:
            raise ValueError("All accepted CAP fields must pass human image review")
        raw = self.candidates.inspect_candidate(request, attempt_id)
        if _digest(raw) != review.image_sha256:
            raise ValueError("Reviewed image changed")
        asset_id = request.preparation.asset_id
        references = self.candidates.preparation.references
        assets = references.caps.assets
        asset = assets.get(asset_id)
        cap = references.caps.get(asset_id)
        library = ReferenceLibraryService(references)
        store = ReferenceLibraryStore(root)
        self.ensure_available(request)
        directory = self.candidates._directory(request)
        attempt = _safe_path(root, (directory / attempt_id).relative_to(root))
        journal = _safe_path(root, (attempt / "approval_intent.json").relative_to(root))
        master = _safe_path(
            root,
            Path("Canonical Assets") / asset_id / "Images" / "MASTER" / f"{attempt_id}.png",
        )
        note = (
            f"OpenAI API MASTER; human review by {review.reviewer}; approver {approver}; "
            f"attempt {attempt_id}; SHA256 {review.image_sha256}; "
            f"request {request.fingerprint}; review {attempt.relative_to(root)}/{review.filename}"
        )
        with journal.open("xb") as stream:
            stream.write(_json({"note": note, "master_path": str(master.relative_to(root))}))
        record_id: int | None = None
        asset_updated = False
        try:
            master.parent.mkdir(parents=True, exist_ok=True)
            with master.open("xb") as stream:
                stream.write(raw)
            if _digest(master.read_bytes()) != review.image_sha256:
                raise ValueError("MASTER copy verification failed")
            record = references.create(
                asset_id,
                CanonicalReferenceCreate(
                    cap_id=cap.id,
                    reference_type=CanonicalReferenceType.IMAGE,
                    role=CanonicalReferenceRole.PRIMARY,
                    title=f"{asset.name} — OpenAI API MASTER",
                    file_path=master.relative_to(root),
                    description="Human-approved OpenAI API MASTER; not ChatGPT web-authored",
                    notes=note,
                    version="1.0",
                ),
            )
            record_id = record.id
            library.register_master(
                asset_id,
                record_id,
                actor=approver,
                note=note,
                origin=CanonicalReferenceOrigin.OPENAI_API_MASTER,
                source_sha256=review.image_sha256,
            )
            library.approve(record_id, approver, note=note)
            assets.update(asset_id, AssetUpdate(file_path=master.relative_to(root)))
            asset_updated = True
            if _digest(master.read_bytes()) != review.image_sha256:
                raise ValueError("MASTER changed during approval")
            return library.lock(record_id, actor=approver, note=note)
        except Exception:
            # Retain intent and original image for recovery. Remove only the newly
            # registered overlay/record, never other references or source bytes.
            if record_id is not None:
                with suppress(Exception):
                    current = store.load()
                    store.save(
                        current.model_copy(
                            update={
                                "entries": tuple(
                                    entry
                                    for entry in current.entries
                                    if entry.reference_record_id != record_id
                                )
                            }
                        )
                    )
                with suppress(Exception):
                    references.unlock(record_id)
                    references.delete(record_id)
            if asset_updated:
                with suppress(Exception):
                    assets.update(asset_id, AssetUpdate(file_path=asset.file_path))
            raise
