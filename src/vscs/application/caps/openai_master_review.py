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

    @property
    def all_accepted(self) -> bool:
        return bool(self.findings) and all(item.decision == "accept" for item in self.findings)


class MasterCandidateReviewService:
    """Review without provider calls, promotion, or modification of source images."""

    def __init__(self, candidates: MasterCandidateService) -> None:
        self.candidates = candidates

    def _validate(self, request: MasterImageRequest, review: CandidateReview) -> None:
        plan = request.preparation
        if not plan.ready or self.candidates.prepare(plan.story_id, plan.asset_id) != request:
            raise ValueError("Prepared source changed; prepare again")
        raw = self.candidates.inspect_candidate(request, review.attempt_id)
        if review.request_fingerprint != request.fingerprint or review.image_sha256 != _digest(raw):
            raise ValueError("Review does not match candidate")
        required = {key for key, _ in plan.accepted_fields}
        actual = {item.field_id for item in review.findings}
        if not required or actual != required or len(actual) != len(review.findings):
            raise ValueError("Review must cover every accepted CAP field exactly once")
        if not review.reviewer.strip() or any(
            item.decision not in {"accept", "reject", "defer"} or not item.evidence.strip()
            for item in review.findings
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
        with self._path(request, attempt_id).open("xb") as stream:
            stream.write(_json(asdict(review)))
        return review

    def reopen(self, request: MasterImageRequest, attempt_id: str) -> CandidateReview:
        payload = json.loads(self._path(request, attempt_id).read_text(encoding="utf-8"))
        review = CandidateReview(
            payload["attempt_id"],
            payload["request_fingerprint"],
            payload["image_sha256"],
            payload["reviewer"],
            tuple(FieldFinding(**item) for item in payload["findings"]),
            payload["reviewed_at"],
        )
        if review.attempt_id != attempt_id:
            raise ValueError("Review attempt identity mismatch")
        self._validate(request, review)
        return review
