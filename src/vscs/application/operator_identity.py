"""Display-name corrections never modify signed-off production inputs."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


@dataclass(frozen=True)
class IdentityHistory:
    shot_id: str
    fingerprint: str
    approved_at: str
    original: str
    corrections: tuple[tuple[str, str, str], ...] = ()

    @property
    def name(self) -> str:
        return self.corrections[-1][0] if self.corrections else self.original


def _entry(root: Path, history: IdentityHistory) -> Path:
    key = hashlib.sha256(json.dumps(asdict(history), sort_keys=True).encode()).hexdigest()
    return root / "production" / "upd_identity_corrections" / (key + ".json")


def identity_history(root: Path, approval: Any) -> IdentityHistory:
    history = IdentityHistory(
        approval.shot_id,
        approval.reviewed_authority_fingerprint,
        approval.approved_at,
        approval.approved_by,
    )
    while True:
        path = _entry(root, history)
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return history
        record = json.loads(raw)
        if (
            not isinstance(record, dict)
            or record.get("before") != json.loads(json.dumps(asdict(history)))
            or any(
                not isinstance(record.get(k), str) or not record[k].strip()
                for k in ("corrected_by", "corrected_at", "reason")
            )
            or record.get("corrected_name") != record["corrected_by"]
            or record["corrected_name"] == history.name
        ):
            raise ValueError("Invalid UPD name correction. Check the approval history.")
        history = IdentityHistory(
            history.shot_id,
            history.fingerprint,
            history.approved_at,
            history.original,
            (
                *history.corrections,
                (record["corrected_name"], record["corrected_at"], record["reason"]),
            ),
        )


def correct_own_name(
    compiler: Any, expected: IdentityHistory, operator: str, reason: str, *, confirmed: bool
) -> None:
    """Record a same-person spelling correction after rechecking the live package."""
    name = operator.strip()
    if not confirmed or not name or name == expected.name or not reason.strip():
        raise ValueError("Confirm the same reviewer, a changed name and a reason.")
    draft = compiler.draft(expected.shot_id)
    if draft is None or draft.status.value != "ready" or not compiler.is_current(draft):
        raise ValueError("A current READY UPD is required.")
    current = compiler.approval_history(expected.shot_id)
    package = compiler.packages.current_package(expected.shot_id)
    if (
        current != expected
        or package is None
        or package.shot_id != expected.shot_id
        or package.validation.get("universal_description_complete") is not True
        or package.validation.get("cross_authority_consistent") is not True
        or package.universal_description.get("approval")
        != {
            "approved_by": expected.original,
            "approved_at": expected.approved_at,
            "reviewed_authority_fingerprint": expected.fingerprint,
        }
    ):
        raise ValueError("Approval or package changed. Refresh before correcting the name.")
    path = _entry(compiler.projects.project_directory, expected)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "before": asdict(expected),
        "corrected_name": name,
        "corrected_by": name,
        "corrected_at": datetime.now(UTC).isoformat(),
        "reason": reason.strip(),
    }
    # Publish only complete records. Concurrent corrections share one destination.
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temporary = Path(temp.name)
    try:
        temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        os.link(temporary, path)
    except FileExistsError as exc:
        raise ValueError(
            "Correction already recorded. Refresh and review the current name."
        ) from exc
    finally:
        temporary.unlink(missing_ok=True)
