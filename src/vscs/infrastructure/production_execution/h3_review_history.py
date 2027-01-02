"""Append-only H3 composition decisions, shared by review and live validation."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from vscs.application.production_execution import ProductionExecutionError

if TYPE_CHECKING:
    from .h3_trajectory_review import H3TrajectoryProposal

ACCEPT = "composition_proposal_accepted"
REJECT = "composition_proposal_rejected"


@dataclass(frozen=True, slots=True)
class Decision:
    path: Path
    digest: str
    number: int
    record: dict[str, Any]

    @property
    def summary(self) -> str:
        state = "Accepted" if self.record["decision"] == ACCEPT else "Rejected"
        return f"{state} · revision {self.number} · {self.record['reviewer']} · {self.record['reviewed_at']}"


def review_root(project: Path, proposal: H3TrajectoryProposal) -> Path:
    root = (
        project
        / ".vscs"
        / "production_execution"
        / "ap2_h3_trajectory_review"
        / proposal.fingerprint
    )
    if not root.resolve().is_relative_to(project.resolve()) or root.is_symlink():
        raise ProductionExecutionError("Trajectory review escapes the current project")
    return root


def preview_action(proposal: H3TrajectoryProposal) -> str:
    return (
        "Preview Adaptive Tracking (No Generation)"
        if json.loads(proposal.authority_json)["policy"].startswith("h3-orbital-adaptive-")
        else "Review H3 Trajectory (No Generation)"
    )


@contextmanager
def decision_lock(claim: Path) -> Iterator[None]:
    """Serialise corrections with the last approval check and exclusive launch claim."""
    lock = claim.with_suffix(".review-lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ProductionExecutionError(
            f"Review or launch in progress. Inspect the active session before reopening. Lock {lock}"
        ) from exc
    try:
        if claim.exists() or claim.is_symlink():
            raise ProductionExecutionError(
                "Existing launch claim locks the composition decision. Inspect execution evidence. Do not retry."
            )
        yield
    finally:
        lock.rmdir()


def _read_json(path: Path) -> tuple[dict[str, Any], str]:
    if path.is_symlink() or not path.is_file():
        raise ProductionExecutionError(
            f"Missing or unsafe {path.name}. Preserve evidence and inspect the review folder."
        )
    try:
        raw = path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, OSError) as exc:
        raise ProductionExecutionError(
            f"Unreadable {path.name}. Inspect the original review evidence."
        ) from exc
    if not isinstance(data, dict):
        raise ProductionExecutionError(f"Invalid JSON object in {path.name}")
    return data, hashlib.sha256(raw).hexdigest()


def _same(a: object, b: object) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def review_history(project: Path, proposal: H3TrajectoryProposal) -> list[Decision]:
    root = review_root(project, proposal)
    if not root.exists():
        return []
    authority = json.loads(proposal.authority_json)
    workflow, _ = _read_json(root / "workflow.review-only.json")
    if not _same(workflow, json.loads(proposal.workflow_json)):
        raise ProductionExecutionError(
            "workflow.review-only.json differs from the current workflow. Inspect conditioning and preserve the original evidence."
        )
    for anchor in proposal.anchors:
        source = root / anchor.filename
        if (
            not source.resolve().is_relative_to(root.resolve())
            or source.is_symlink()
            or not source.is_file()
            or source.read_bytes() != anchor.png
            or hashlib.sha256(anchor.png).hexdigest() != anchor.sha256
        ):
            raise ProductionExecutionError(
                f"Approved guide frame {anchor.frame} changed or is missing. Inspect the original PNG."
            )
    folder = root / "revisions"
    if folder.is_symlink() or folder.resolve().parent != root.resolve():
        raise ProductionExecutionError("Unsafe review revision folder")
    paths = [root / "review.json"]
    if folder.exists():
        paths.extend(sorted(folder.iterdir()))
    # Separate receipts prevent a missing latest rejection from silently
    # restoring an older acceptance. Partial writes must block execution.
    receipts = sorted(root.glob("revision-*.sha256"))
    if len(receipts) != len(paths) - 1:
        raise ProductionExecutionError(
            "Review revision or receipt missing. Preserve the history and inspect incomplete writes."
        )
    history: list[Decision] = []
    for number, path in enumerate(paths, 1):
        data, digest = _read_json(path)
        expected = {
            **authority,
            "proposal_fingerprint": proposal.fingerprint,
            "reviewed_all_anchors": True,
            "gpu_execution_authorized": False,
            "approved_media": False,
            "visual_qualification": "not_performed",
        }
        required = ["reviewer", "notes", "reviewed_at"]
        if number > 1:
            if path.name != f"{number:06d}-{digest}.json":
                raise ProductionExecutionError(
                    f"Review revision {number} missing, out of order or changed. Preserve the revision history."
                )
            receipt = receipts[number - 2]
            if (
                receipt.name != f"revision-{number:06d}.sha256"
                or receipt.is_symlink()
                or receipt.read_bytes() != digest.encode("ascii")
            ):
                raise ProductionExecutionError(
                    f"Review revision {number} receipt mismatch. Inspect the saved history."
                )
            expected.update(revision=number, previous_review_sha256=history[-1].digest)
            required.append("correction_reason")
        for key, value in expected.items():
            if key not in data or not _same(data[key], value):
                raise ProductionExecutionError(
                    f"Review revision {number} has mismatched field '{key}'. Compare the saved review with current authority."
                )
        for key in required:
            if not isinstance(data.get(key), str) or not data[key].strip():
                raise ProductionExecutionError(
                    f"Review revision {number} lacks '{key}'. Inspect the saved record."
                )
        if data.get("decision") not in (ACCEPT, REJECT):
            raise ProductionExecutionError(
                f"Invalid decision in review revision {number}. Inspect the saved record."
            )
        history.append(Decision(path, digest, number, data))
    return history


def append_revision(previous: Decision, evidence: dict[str, Any], root: Path, reason: str) -> Path:
    if not reason.strip():
        raise ProductionExecutionError("Choose or enter a correction reason.")
    number = previous.number + 1
    evidence.update(
        revision=number, previous_review_sha256=previous.digest, correction_reason=reason.strip()
    )
    raw = (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode()
    folder = root / "revisions"
    folder.mkdir(exist_ok=True)
    digest = hashlib.sha256(raw).hexdigest()
    with (root / f"revision-{number:06d}.sha256").open("xb") as receipt:
        receipt.write(digest.encode("ascii"))
    path = folder / f"{number:06d}-{digest}.json"
    with path.open("xb") as stream:
        stream.write(raw)
    return path
