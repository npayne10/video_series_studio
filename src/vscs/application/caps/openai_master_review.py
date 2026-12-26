"""Issue #67-D: append-only human review of isolated MASTER candidates."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from vscs.application.caps.openai_master_candidates import (
    MasterCandidateService,
    MasterImageRequest,
    _digest,
    _json,
    _release_attempt_lock,
    _safe_path,
)


@dataclass(frozen=True, slots=True)
class FieldFinding:
    field_id: str
    decision: Literal["accept", "reject", "defer"]
    evidence: str


@dataclass(frozen=True, slots=True)
class CandidateReview:
    attempt_id: str
    request_fingerprint: str
    image_sha256: str
    reviewer: str
    findings: tuple[FieldFinding, ...]
    reviewed_at: str
    revision: int = 0
    correction_reason: str = ""
    previous_sha256: str = ""

    @property
    def filename(self) -> str:
        return f"human_review.{self.revision:06d}.json" if self.revision else "human_review.json"

    @property
    def all_accepted(self) -> bool:
        return bool(self.findings) and all(item.decision == "accept" for item in self.findings)


class MasterCandidateReviewService:
    """Review without provider calls, promotion, or modification of source images."""

    def __init__(self, candidates: MasterCandidateService) -> None:
        self.candidates = candidates

    def _validate(self, request: MasterImageRequest, review: CandidateReview) -> None:
        plan = request.preparation
        if not plan.ready or self.candidates.refresh(plan) != request:
            raise ValueError("Prepared source changed; prepare again")
        raw = self.candidates.inspect_candidate(request, review.attempt_id)
        if review.request_fingerprint != request.fingerprint or review.image_sha256 != _digest(raw):
            raise ValueError("Review does not match candidate")
        self._validate_fields(request, review)

    @staticmethod
    def _validate_fields(request: MasterImageRequest, review: CandidateReview) -> None:
        required = {key for key, _ in request.preparation.accepted_fields}
        actual = {item.field_id for item in review.findings}
        if not required or actual != required or len(actual) != len(review.findings):
            raise ValueError("Review must cover every accepted CAP field exactly once")
        if not isinstance(review.reviewed_at, str) or not review.reviewed_at.strip():
            raise ValueError("Missing review timestamp")
        if (
            not isinstance(review.reviewer, str)
            or not review.reviewer.strip()
            or any(
                item.decision not in {"accept", "reject", "defer"}
                or not isinstance(item.evidence, str)
                or not item.evidence.strip()
                for item in review.findings
            )
        ):
            raise ValueError("Named reviewer and evidence for every decision are required")

    def _path(self, request: MasterImageRequest, attempt_id: str) -> Path:
        if UUID(attempt_id).hex != attempt_id:
            raise ValueError("Invalid attempt ID")
        root = self.candidates._root()
        directory = self.candidates._directory(request)
        return _safe_path(root, (directory / attempt_id / "human_review.json").relative_to(root))

    def record(
        self,
        request: MasterImageRequest,
        attempt_id: str,
        reviewer: str,
        findings: tuple[FieldFinding, ...],
    ) -> CandidateReview:
        raw = self.candidates.inspect_candidate(request, attempt_id)
        review = CandidateReview(
            attempt_id,
            request.fingerprint,
            _digest(raw),
            reviewer.strip(),
            findings,
            datetime.now(UTC).isoformat(),
        )
        self._validate(request, review)
        path = self._path(request, attempt_id)
        if any(path.parent.glob("human_review.*.json")):
            raise ValueError("Existing corrections require the original review")
        with path.open("xb") as stream:
            stream.write(_json(asdict(review)))
        return review

    def _history(self, request: MasterImageRequest, attempt_id: str) -> tuple[CandidateReview, str]:
        original = self._path(request, attempt_id)
        corrections = sorted(original.parent.glob("human_review.*.json"))
        if corrections and not original.is_file():
            raise ValueError("Original human review missing")
        prior = ""
        latest: CandidateReview | None = None
        root = self.candidates._root()
        for index, path in enumerate([original, *corrections]):
            raw = _safe_path(root, path.relative_to(root)).read_bytes()
            try:
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError("Expected a review object")
                if index:
                    checksum = data.pop("review_sha256")
                    if checksum != _digest(_json(data)):
                        raise ValueError("Review correction checksum mismatch")
                data["findings"] = tuple(FieldFinding(**item) for item in data["findings"])
                review = CandidateReview(**data)
                if (
                    review.attempt_id != attempt_id
                    or type(review.revision) is not int
                    or review.revision != index
                    or review.filename != path.name
                    or review.previous_sha256 != prior
                    or not isinstance(review.correction_reason, str)
                    or (index and not review.correction_reason.strip())
                ):
                    raise ValueError("Invalid review history or attempt identity")
                self._validate_fields(request, review)
                if latest and (
                    latest.request_fingerprint != review.request_fingerprint
                    or latest.image_sha256 != review.image_sha256
                ):
                    raise ValueError("Review correction changed candidate identity")
            except (KeyError, TypeError) as exc:
                raise ValueError(f"Invalid human review record: {path.name}") from exc
            latest = review
            prior = _digest(raw)
        if latest is None:
            raise ValueError("Missing human review")
        self._validate(request, latest)
        return latest, prior

    def reopen(self, request: MasterImageRequest, attempt_id: str) -> CandidateReview:
        """Return the current decision after checking every link and the live candidate."""
        return self._history(request, attempt_id)[0]

    def revise(
        self,
        request: MasterImageRequest,
        expected: CandidateReview,
        reviewer: str,
        findings: tuple[FieldFinding, ...],
        reason: str,
    ) -> CandidateReview:
        """Append a correction to the displayed review under the approval/generation lock."""
        if not reason.strip():
            raise ValueError("Enter a correction reason")
        attempt = self._path(request, expected.attempt_id).parent
        lock = attempt.parent / ".active-attempt"
        lock.mkdir()
        try:
            if (attempt / "approval_intent.json").exists():
                raise ValueError("MASTER approval has started. Review the approval record first.")
            current, prior = self._history(request, expected.attempt_id)
            if current != expected:
                raise ValueError("Review changed. Reopen the candidate before correcting it.")
            revised = CandidateReview(
                current.attempt_id,
                current.request_fingerprint,
                current.image_sha256,
                reviewer.strip(),
                findings,
                datetime.now(UTC).isoformat(),
                current.revision + 1,
                reason.strip(),
                prior,
            )
            self._validate_fields(request, revised)
            if set(findings) == set(current.findings):
                raise ValueError("Change a decision or its evidence before saving a correction")
            root = self.candidates._root()
            path = _safe_path(root, (attempt / revised.filename).relative_to(root))
            payload = asdict(revised)
            payload["review_sha256"] = _digest(_json(payload))
            with path.open("xb") as stream:
                stream.write(_json(payload))
            return revised
        finally:
            _release_attempt_lock(lock)
