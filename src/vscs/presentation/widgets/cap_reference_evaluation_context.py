"""Read current governed MASTER authority for the existing evaluation actions."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from typing import Any

from vscs.application.caps.reference_library import (
    ReferenceLibraryNotFoundError,
    ReferenceLibraryService,
)
from vscs.domain.caps import (
    CanonicalReference,
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceRole,
    CanonicalReferenceStatus,
    ReferenceLibraryEntry,
)


def is_locked_master(
    reference: CanonicalReference, entry: ReferenceLibraryEntry, asset_id: str
) -> bool:
    """Require matching governed lifecycle and DB authority, not title or Primary alone."""
    return (
        entry.reference_record_id == reference.id
        and entry.asset_id == asset_id.upper()
        and entry.family is CanonicalReferenceFamily.MASTER
        and entry.lifecycle is CanonicalReferenceLifecycle.LOCKED
        and reference.role is CanonicalReferenceRole.PRIMARY
        and reference.status is CanonicalReferenceStatus.APPROVED
        and reference.locked
    )


def locked_master_context(dialog: Any, reference: CanonicalReference, image_path: Path) -> bool:
    """Read fresh overlay; an inconsistent registered MASTER must not be treated as a Candidate."""
    if dialog.reference_service is None:
        return False
    try:
        entry = ReferenceLibraryService(dialog.reference_service).get(reference.id)
    except ReferenceLibraryNotFoundError:
        return False
    if entry.family is not CanonicalReferenceFamily.MASTER:
        return False
    if entry.lifecycle is not CanonicalReferenceLifecycle.LOCKED:
        return False
    if not is_locked_master(reference, entry, dialog.profile.asset_id):
        raise ValueError(
            "Registered MASTER authority is inconsistent; reconcile it before evaluation."
        )
    if entry.source_sha256 is not None and (
        sha256(image_path.read_bytes()).hexdigest() != entry.source_sha256
    ):
        raise ValueError("Locked MASTER checksum differs from approved authority.")
    return True


def preserve_previous_report(path: Path) -> None:
    """Keep pre-correction MASTER evaluation evidence when refreshing the latest report."""
    if path.is_file():
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        copyfile(path, path.with_name(f"{path.stem}.{timestamp}{path.suffix}"))
