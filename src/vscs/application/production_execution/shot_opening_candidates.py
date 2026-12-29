"""AP2-OPEN-02 candidate-only execution contract and isolated attempt storage.

A generated image is never an approved reference. The caller must provide
named, request-bound consent; provider adapters must not retry implicitly.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID, uuid4

from vscs.application.governed_reference_suitability_authoring import SuitabilityReviewTarget
from vscs.application.production_execution.shot_opening_preparation import (
    OpeningReferenceInput,
    ShotOpeningPreparationError,
    ShotOpeningPreparationService,
    ShotOpeningRequest,
    canonical_json,
    digest,
    verified_raster,
)


class ShotOpeningCandidateError(ValueError):
    """A candidate attempt cannot safely be created, reused or inspected."""


@dataclass(frozen=True, slots=True)
class OpeningImageConfiguration:
    """Backend execution facts, distinct from renderer-neutral shot intent."""

    provider_id: str
    model: str
    workflow_id: str
    workflow_sha256: str
    settings_json: str
    native_width: int
    native_height: int
    max_references: int

    def validate(self, request: ShotOpeningRequest) -> None:
        if not self.provider_id or not self.model or not self.workflow_id:
            raise ShotOpeningCandidateError(
                "A configured still-image provider/model/workflow is required"
            )
        if len(self.workflow_sha256) != 64 or any(
            char not in "0123456789abcdef" for char in self.workflow_sha256
        ):
            raise ShotOpeningCandidateError("A pinned still-image workflow checksum is required")
        try:
            settings = json.loads(self.settings_json)
        except ValueError as exc:
            raise ShotOpeningCandidateError("Provider settings are not valid JSON") from exc
        if not isinstance(settings, dict):
            raise ShotOpeningCandidateError("Provider settings must be a JSON object")
        if (self.native_width, self.native_height) != (request.width, request.height):
            raise ShotOpeningCandidateError(
                "Still-image provider cannot generate the exact target dimensions; "
                "no automatic crop, stretch or fallback is permitted"
            )
        if not 0 < len(request.references) <= self.max_references:
            raise ShotOpeningCandidateError(
                "Still-image provider cannot condition on all required opening references"
            )
        from vscs.application.production_execution.reference_anchored_opening import (
            PROVIDER_ID,
            WORKFLOW_ID,
            validate_configuration,
        )

        if self.provider_id == PROVIDER_ID or self.workflow_id == WORKFLOW_ID:
            validate_configuration(request, self)
        from vscs.application.production_execution import spatial_opening

        if (
            self.provider_id == spatial_opening.PROVIDER_ID
            or self.workflow_id == spatial_opening.WORKFLOW_ID
        ):
            spatial_opening.restore_layout(request, self)
        from vscs.application.production_execution import openai_opening
        from vscs.application.production_execution.opening_refinement import REFINEMENT

        if (
            self.workflow_id == REFINEMENT
            or self.provider_id == openai_opening.PROVIDER_ID
            or self.workflow_id == openai_opening.WORKFLOW_ID
        ):
            openai_opening.validate_opening_config(request, self)


@dataclass(frozen=True, slots=True)
class OpeningImageInput:
    reference: OpeningReferenceInput
    content: bytes


@dataclass(frozen=True, slots=True)
class OpeningImageOutput:
    content: bytes
    provider_request_id: str
    usage: dict[str, int] | None = None


class OpeningImageProvider(Protocol):
    """A configured reference-conditioned backend; configuration is read-only."""

    def configuration_for(self, request: ShotOpeningRequest) -> OpeningImageConfiguration: ...

    def generate(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        inputs: tuple[OpeningImageInput, ...],
        attempt_id: str,
    ) -> OpeningImageOutput: ...


def _attempt_fingerprint(
    request: ShotOpeningRequest, configuration: OpeningImageConfiguration
) -> str:
    return digest(canonical_json([request.fingerprint, asdict(configuration)]).encode("utf-8"))


@dataclass(frozen=True, slots=True)
class OpeningImageConsent:
    attempt_id: str
    request_fingerprint: str
    actor: str

    @classmethod
    def confirmed(
        cls, request: ShotOpeningRequest, configuration: OpeningImageConfiguration, actor: str
    ) -> OpeningImageConsent:
        """Call only after showing the exact request and obtaining explicit operator consent."""
        configuration.validate(request)
        if not actor.strip():
            raise ShotOpeningCandidateError("Named operator consent is required")
        return cls(uuid4().hex, _attempt_fingerprint(request, configuration), actor.strip())


@dataclass(frozen=True, slots=True)
class ShotOpeningCandidate:
    request_fingerprint: str
    attempt_fingerprint: str
    attempt_id: str
    image_path: Path
    sha256: str
    width: int
    height: int


class ShotOpeningCandidateService:
    """Persist immutable attempts independently of suitability and canonical stores."""

    def __init__(self, preparation: ShotOpeningPreparationService) -> None:
        self.preparation = preparation

    def require_current(self, request: ShotOpeningRequest) -> None:
        current = self.preparation.prepare(
            request.shot_id,
            SuitabilityReviewTarget(
                width=request.width,
                height=request.height,
                profile_id=request.profile_id,
                provider_id=request.video_provider_id,
            ),
        )
        if current.fingerprint != request.fingerprint:
            raise ShotOpeningCandidateError("Opening request is stale; prepare and review again")

    @staticmethod
    def _attempt_directory(
        request: ShotOpeningRequest, attempt_fingerprint: str, attempt_id: str
    ) -> Path:
        if not re.fullmatch(r"[A-Z0-9_-]+", request.shot_id):
            raise ShotOpeningCandidateError("Invalid Shot identity")
        if len(attempt_fingerprint) != 64 or any(
            char not in "0123456789abcdef" for char in attempt_fingerprint
        ):
            raise ShotOpeningCandidateError("Invalid opening request fingerprint")
        try:
            if UUID(attempt_id).hex != attempt_id:
                raise ValueError("Invalid attempt ID")
        except ValueError as exc:
            raise ShotOpeningCandidateError("Invalid attempt identity") from exc
        root = Path(request.project).resolve(strict=True)
        path = (
            root
            / "Shot References"
            / request.shot_id
            / "Opening Candidates"
            / attempt_fingerprint
            / attempt_id
        )
        for item in (path, *path.parents):
            if item == root:
                break
            if item.is_symlink() or item.is_junction():
                raise ShotOpeningCandidateError("Linked candidate paths are not supported")
        if not path.resolve().is_relative_to(root):
            raise ShotOpeningCandidateError("Opening candidate path escapes project")
        return path

    @staticmethod
    def _write_manifest(directory: Path, payload: dict[str, Any]) -> None:
        path = directory / "attempt.json"
        if path.is_symlink() or path.is_junction():
            raise ShotOpeningCandidateError("Linked attempt manifest is not supported")
        temporary = directory / f".manifest-{uuid4().hex}.tmp"
        with temporary.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        temporary.replace(path)

    def generate(
        self,
        request: ShotOpeningRequest,
        consent: OpeningImageConsent,
        provider: OpeningImageProvider,
    ) -> ShotOpeningCandidate:
        self.require_current(request)
        configuration = provider.configuration_for(request)
        configuration.validate(request)
        fingerprint = _attempt_fingerprint(request, configuration)
        if not consent.actor.strip() or consent.request_fingerprint != fingerprint:
            raise ShotOpeningCandidateError("Consent does not authorize this exact current request")
        inputs = tuple(
            OpeningImageInput(ref, ref.read_verified(Path(request.project)))
            for ref in request.references
        )
        directory = self._attempt_directory(request, fingerprint, consent.attempt_id)
        # Claim before invoking the provider. Reopening, retrying or racing the
        # same consent cannot enqueue a second paid/GPU attempt.
        try:
            directory.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise ShotOpeningCandidateError(
                "This attempt already exists; inspect it or obtain fresh explicit retry consent"
            ) from exc
        metadata: dict[str, Any] = {
            "schema_version": "1.0",
            "status": "attempt_started",
            "created_at": datetime.now(UTC).isoformat(),
            "request": asdict(request),
            "request_fingerprint": request.fingerprint,
            "attempt_fingerprint": fingerprint,
            "consent": asdict(consent),
            "provider": asdict(configuration),
        }
        self._write_manifest(directory, metadata)
        try:
            # Recheck mutable upstream authority immediately before submission.
            self.require_current(request)
            result = provider.generate(request, configuration, inputs, consent.attempt_id)
            kind, width, height = verified_raster(result.content)
            suffix = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}[kind]
            image_path = directory / f"candidate{suffix}"
            with image_path.open("xb") as stream:
                stream.write(result.content)
            metadata["image"] = {
                "filename": image_path.name,
                "sha256": digest(result.content),
                "width": width,
                "height": height,
                "provider_request_id": result.provider_request_id,
            }
            if result.usage:
                metadata["usage"] = result.usage
            if (width, height) != (request.width, request.height):
                raise ShotOpeningCandidateError(
                    f"Opening candidate geometry is {width}x{height}, not "
                    f"{request.width}x{request.height}; original output retained"
                )
            self.require_current(request)
            metadata["status"] = "candidate"
            metadata["technical_validation"] = "exact_dimensions_and_decoded_image_verified"
        except Exception as exc:
            metadata["status"] = "failed"
            # Keep provider secrets and external exception text out of stored records.
            metadata["failure_type"] = type(exc).__name__
            self._write_manifest(directory, metadata)
            if isinstance(exc, ShotOpeningCandidateError | ShotOpeningPreparationError):
                raise
            raise ShotOpeningCandidateError(
                "Opening candidate generation failed; no automatic retry was attempted"
            ) from exc
        self._write_manifest(directory, metadata)
        return self.inspect(request, configuration, consent.attempt_id)

    def current_candidates(
        self, request: ShotOpeningRequest, configuration: OpeningImageConfiguration
    ) -> tuple[ShotOpeningCandidate, ...]:
        """Find reusable valid attempts for the exact current request without provider calls."""
        self.require_current(request)
        configuration.validate(request)
        fingerprint = _attempt_fingerprint(request, configuration)
        root = self._attempt_directory(request, fingerprint, "0" * 32).parent
        if not root.is_dir():
            return ()
        candidates = []
        for attempt in sorted(root.iterdir()):
            try:
                candidate = self.inspect(request, configuration, attempt.name)
            except ShotOpeningCandidateError:
                continue
            candidates.append(candidate)
        return tuple(candidates)

    def inspect(
        self,
        request: ShotOpeningRequest,
        configuration: OpeningImageConfiguration,
        attempt_id: str,
    ) -> ShotOpeningCandidate:
        """Read exact current bytes for human review without submitting another job."""
        self.require_current(request)
        return self.inspect_current_request(request, configuration, attempt_id)

    @classmethod
    def inspect_current_request(
        cls, request: ShotOpeningRequest, configuration: OpeningImageConfiguration, attempt_id: str
    ) -> ShotOpeningCandidate:
        """Inspect an attempt against a freshly reconstructed governed request."""
        configuration.validate(request)
        fingerprint = _attempt_fingerprint(request, configuration)
        directory = cls._attempt_directory(request, fingerprint, attempt_id)
        path = directory / "attempt.json"
        if path.is_symlink() or not path.is_file():
            raise ShotOpeningCandidateError("Opening attempt manifest is unavailable")
        try:
            metadata = json.loads(path.read_text(encoding="utf-8"))
            if (
                metadata["status"] != "candidate"
                or metadata["request_fingerprint"] != request.fingerprint
                or metadata["attempt_fingerprint"] != fingerprint
                or metadata["consent"]["attempt_id"] != attempt_id
                or metadata["consent"]["request_fingerprint"] != fingerprint
                or not str(metadata["consent"]["actor"]).strip()
                or canonical_json(metadata["request"]) != canonical_json(asdict(request))
                or canonical_json(metadata["provider"]) != canonical_json(asdict(configuration))
            ):
                raise ValueError("Candidate is stale, failed or incomplete")
            image = metadata["image"]
            name = image["filename"]
            if name not in {"candidate.png", "candidate.jpg", "candidate.webp"}:
                raise ValueError("Invalid candidate filename")
            image_path = directory / name
            if image_path.is_symlink() or image_path.is_junction():
                raise ValueError("Linked candidate file")
            if image_path.stat().st_size > 40 * 1024 * 1024:
                raise ValueError("Oversized candidate")
            content = image_path.read_bytes()
            _, width, height = verified_raster(content)
            if (
                digest(content) != image["sha256"]
                or (width, height) != (request.width, request.height)
                or (image["width"], image["height"]) != (width, height)
            ):
                raise ValueError("Opening candidate bytes changed")
            from vscs.application.production_execution import spatial_opening
            from vscs.application.production_execution.opening_refinement import (
                REFINEMENT,
                protect_frame,
                refinement_inputs,
            )
            from vscs.application.production_execution.reference_anchored_opening import (
                PROVIDER_ID,
                validate_configuration,
            )

            if configuration.workflow_id == REFINEMENT:
                protect_frame(*refinement_inputs(request, configuration), content, inspect=True)
            if configuration.provider_id == spatial_opening.PROVIDER_ID:
                spatial = spatial_opening.restore_layout(request, configuration)
                if spatial.preview(request) != content:
                    raise ValueError("Spatial candidate does not reproduce reviewed layout")
            if configuration.provider_id == PROVIDER_ID:
                provider = validate_configuration(request, configuration)
                if digest(provider.preview(request)) != digest(content):
                    raise ValueError("Anchored candidate does not reproduce reviewed source")
        except (KeyError, OSError, TypeError, ValueError) as exc:
            raise ShotOpeningCandidateError(
                "Opening candidate is invalid, stale or incomplete"
            ) from exc
        return ShotOpeningCandidate(
            request.fingerprint,
            fingerprint,
            attempt_id,
            image_path,
            image["sha256"],
            width,
            height,
        )
