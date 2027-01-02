"""Issue #67: central image settings and immutable candidate-only attempt contracts."""

from __future__ import annotations

import hashlib
import io
import json
import stat
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from PIL import Image

from vscs.application.caps.openai_master_preparation import (
    IndependentMasterPreparation,
    MasterPreparation,
    OpenAIMasterPreparationService,
)
from vscs.application.caps.reference_library import ReferenceLibraryStore
from vscs.domain.caps import CanonicalReferenceFamily, CanonicalReferenceLifecycle
from vscs.infrastructure.configuration import AIProvider, ConfigurationService

POLICY = "67-BC-v1"
MAX_IMAGE_BYTES = 40 * 1024 * 1024


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json(data: object) -> bytes:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2).encode("utf-8")


def _safe_path(root: Path, relative: Path) -> Path:
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Candidate path must be project-local")
    path = root / relative
    for entry in (path, *path.parents):
        if entry == root:
            break
        if entry.is_symlink() or entry.is_junction():
            raise ValueError("Linked candidate paths are not supported")
    if not path.resolve().is_relative_to(root):
        raise ValueError("Candidate path escapes project")
    return path


def _release_attempt_lock(lock: Path) -> None:
    """Remove only our empty attempt lock; Windows may mark it read-only."""
    if lock.is_symlink() or lock.is_junction() or not lock.is_dir() or any(lock.iterdir()):
        raise ValueError("Attempt lock is not an empty ordinary directory; inspect before recovery")
    try:
        lock.rmdir()
    except PermissionError:
        attributes = getattr(lock.stat(), "st_file_attributes", 0)
        if not attributes & stat.FILE_ATTRIBUTE_READONLY:
            raise
        # On Windows chmod changes the read-only attribute, not the directory ACL.
        # Never change permissions on a parent, candidate or authoritative image.
        lock.chmod(stat.S_IREAD | stat.S_IWRITE)
        lock.rmdir()


def image_format(raw: bytes) -> str:
    """Validate a complete bounded raster, not merely a file extension."""
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Empty or oversized image")
    try:
        with Image.open(io.BytesIO(raw)) as image:
            kind = image.format
            if kind not in {"PNG", "JPEG", "WEBP"} or image.width * image.height > 16_777_216:
                raise ValueError("Unsupported image")
            image.verify()
        with Image.open(io.BytesIO(raw)) as image:
            image.load()
    except Exception:
        raise ValueError("Invalid or incomplete raster image") from None
    assert kind is not None
    return kind


@dataclass(frozen=True, slots=True)
class ImageSettings:
    model: str
    quality: str
    max_attempts: int

    @classmethod
    def resolve(cls, configuration: ConfigurationService) -> ImageSettings:
        settings = configuration.settings.ai
        model = settings.openai_image_model.strip()
        if settings.provider is not AIProvider.OPENAI or not model:
            raise ValueError("Enable OpenAI and configure its image model in VSCS Settings")
        return cls(model, settings.openai_image_quality, settings.openai_master_max_attempts)


@dataclass(frozen=True, slots=True)
class MasterImageRequest:
    project: str
    preparation: MasterPreparation
    settings: ImageSettings
    size: str

    @property
    def fingerprint(self) -> str:
        return _digest(_json([POLICY, asdict(self)]))


@dataclass(frozen=True, slots=True)
class ImageConsent:
    attempt_id: str
    request_fingerprint: str
    actor: str
    parent_attempt_id: str = ""

    @classmethod
    def confirmed(
        cls, request: MasterImageRequest, actor: str, *, parent_attempt_id: str = ""
    ) -> ImageConsent:
        """Caller must obtain fresh explicit paid consent for the inspected request."""
        if not request.preparation.ready or not actor.strip():
            raise ValueError("A ready request and named operator are required")
        return cls(uuid4().hex, request.fingerprint, actor.strip(), parent_attempt_id)


@dataclass(frozen=True, slots=True)
class ImageInput:
    filename: str
    content: bytes


@dataclass(frozen=True, slots=True)
class ImageOutput:
    content: bytes
    request_id: str = ""
    revised_prompt: str = ""
    usage_json: str = ""


class MasterImageProvider(Protocol):
    def generate(
        self, request: MasterImageRequest, images: tuple[ImageInput, ...]
    ) -> ImageOutput: ...


class MasterCandidateService:
    """Persist isolated candidates only; never register or approve a reference."""

    def __init__(self, preparation: OpenAIMasterPreparationService) -> None:
        self.preparation = preparation

    def _root(self) -> Path:
        root = self.preparation.projects.project_directory
        if root is None:
            raise ValueError("Open a project before candidate generation")
        return root.resolve(strict=True)

    def prepare(self, story_id: str, asset_id: str) -> MasterImageRequest:
        plan = self.preparation.prepare(story_id, asset_id)
        return self._request(plan)

    def refresh(self, plan: MasterPreparation) -> MasterImageRequest:
        """Rebuild the same scope for inspection, generation and human approval."""
        if isinstance(plan, IndependentMasterPreparation):
            return self._request(
                self.preparation.prepare_independent(plan.asset_id, story_id=plan.story_id)
            )
        return self.prepare(plan.story_id, plan.asset_id)

    def _request(self, plan: MasterPreparation) -> MasterImageRequest:
        asset_id = plan.asset_id
        settings = ImageSettings.resolve(self.preparation.projects.configuration)
        category = self.preparation.references.caps.assets.get(asset_id).category.value
        size = (
            "1536x1024"
            if category in {"location", "environment", "ship", "vehicle"}
            else "1024x1536"
            if category == "character"
            else "1024x1024"
        )
        return MasterImageRequest(str(self._root()), plan, settings, size)

    def _directory(self, request: MasterImageRequest) -> Path:
        root = self._root()
        if request.project != str(root):
            raise ValueError("Active project changed")
        asset_id = request.preparation.asset_id
        if Path(asset_id).name != asset_id or not asset_id:
            raise ValueError("Invalid asset identity")
        return _safe_path(
            root,
            Path("Canonical Assets") / asset_id / "Images" / "OpenAI MASTER Candidates",
        )

    def _inputs(self, request: MasterImageRequest) -> tuple[ImageInput, ...]:
        root = self._root()
        if len(request.preparation.related) > 8:
            raise ValueError("Too many related images; review required references")
        entries = ReferenceLibraryStore(root).load().entries
        images = []
        for related in request.preparation.related:
            matches = [
                item
                for item in entries
                if item.asset_id == related.asset_id
                and item.reference_id == related.reference_id
                and item.family is CanonicalReferenceFamily.MASTER
                and item.lifecycle is CanonicalReferenceLifecycle.LOCKED
            ]
            if len(matches) != 1:
                raise ValueError("Related MASTER authority changed")
            record = self.preparation.references.get(matches[0].reference_record_id)
            path = _safe_path(root, record.file_path)
            raw = path.read_bytes()
            if _digest(raw) != related.sha256 or record.version != related.version:
                raise ValueError("Related MASTER changed; prepare again")
            kind = image_format(raw)
            extension = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[kind]
            images.append(ImageInput(f"{related.asset_id}.{extension}", raw))
        return tuple(images)

    def generate(
        self, request: MasterImageRequest, consent: ImageConsent, provider: MasterImageProvider
    ) -> Path:
        plan = request.preparation
        if not plan.ready or self.refresh(plan) != request:
            raise ValueError("Prepared source or image Settings changed; prepare again")
        if consent.request_fingerprint != request.fingerprint or not consent.actor.strip():
            raise ValueError("Missing or stale generation consent")
        if UUID(consent.attempt_id).hex != consent.attempt_id:
            raise ValueError("Invalid attempt ID")
        images = self._inputs(request)
        directory = self._directory(request)
        directory.mkdir(parents=True, exist_ok=True)
        lock = directory / ".active-attempt"
        lock.mkdir()
        try:
            if consent.parent_attempt_id:
                from vscs.application.caps.openai_master_review import MasterCandidateReviewService

                parent = MasterCandidateReviewService(self).reopen(
                    request, consent.parent_attempt_id
                )
                if parent.all_accepted:
                    raise ValueError("Regeneration requires a rejected or deferred candidate")
            attempts = tuple(path for path in directory.iterdir() if path.is_dir() and path != lock)
            if len(attempts) >= request.settings.max_attempts:
                raise ValueError("Configured per-asset attempt limit reached")
            attempt = directory / consent.attempt_id
            attempt.mkdir()
            reservation = {
                "policy": POLICY,
                "origin": "openai_api_master_candidate",
                "status": "reserved",
                "consent": asdict(consent),
                "reserved_at": datetime.now(UTC).isoformat(),
                "request": asdict(request),
                "endpoint": "https://api.openai.com/v1/images",
                "cost": "unknown; separate API billing",
            }
            (attempt / "reservation.json").write_bytes(_json(reservation))
            try:
                output = provider.generate(request, images)
                if image_format(output.content) != "PNG":
                    raise ValueError("Provider did not return a PNG")
                path = attempt / "candidate.png"
                with path.open("xb") as stream:
                    stream.write(output.content)
                # Preserve a result even if source freshness cannot be established.
                try:
                    current = self.refresh(plan) == request
                except Exception:
                    current = False
                result = {
                    "status": "candidate" if current else "stale_candidate",
                    "origin": "openai_api_master_candidate",
                    "image_sha256": _digest(output.content),
                    "image_bytes": len(output.content),
                    "request_id": output.request_id,
                    "revised_prompt": output.revised_prompt,
                    "usage_json": output.usage_json,
                    "completed_at": datetime.now(UTC).isoformat(),
                    "not_approved": True,
                }
                with (attempt / "result.json").open("xb") as stream:
                    stream.write(_json(result))
                if not current:
                    raise ValueError("Candidate preserved but source changed; review required")
                return path
            except Exception:
                if not (attempt / "result.json").exists():
                    with (attempt / "failure.json").open("xb") as stream:
                        stream.write(
                            _json(
                                {
                                    "status": "failed_or_unreconciled",
                                    "completed_at": datetime.now(UTC).isoformat(),
                                    "not_approved": True,
                                }
                            )
                        )
                raise
        finally:
            _release_attempt_lock(lock)

    def inspect_candidate(self, request: MasterImageRequest, attempt_id: str) -> bytes:
        """Read and validate saved candidate bytes without provider calls or writes."""
        if UUID(attempt_id).hex != attempt_id:
            raise ValueError("Invalid attempt ID")
        directory = self._directory(request)
        root = self._root()
        attempt = _safe_path(root, (directory / attempt_id).relative_to(root))
        reservation_path = _safe_path(root, (attempt / "reservation.json").relative_to(root))
        result_path = _safe_path(root, (attempt / "result.json").relative_to(root))
        reservation = json.loads(reservation_path.read_text(encoding="utf-8"))
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if (
            reservation.get("origin") != "openai_api_master_candidate"
            or reservation.get("policy") != POLICY
            or _json(reservation.get("request")) != _json(asdict(request))
            or reservation.get("consent", {}).get("attempt_id") != attempt_id
            or reservation.get("consent", {}).get("request_fingerprint") != request.fingerprint
            or result.get("origin") != "openai_api_master_candidate"
            or result.get("status") != "candidate"
            or result.get("not_approved") is not True
        ):
            raise ValueError("Candidate provenance does not match request")
        raw = _safe_path(root, (attempt / "candidate.png").relative_to(root)).read_bytes()
        if (
            _digest(raw) != result.get("image_sha256")
            or len(raw) != result.get("image_bytes")
            or image_format(raw) != "PNG"
        ):
            raise ValueError("Candidate image integrity check failed")
        return raw
