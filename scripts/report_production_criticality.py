"""Report advisory production criticality on an isolated copy of a closed project."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

import yaml

from vscs.application.asset_resolution import register_asset_resolution
from vscs.application.caps.asset_criticality import AssetUsage
from vscs.application.caps.correction_prioritisation import (
    CorrectionEstimateFile,
    prioritize_corrections,
)
from vscs.application.caps.hybrid_criticality import propose_unresolved
from vscs.application.caps.production_criticality import (
    CriticalityReview,
    ProductionCriticalityAdapter,
)
from vscs.application.caps.proportional_cinematic_acceptance import (
    CinematicReviewFile,
    assess_cinematic,
)
from vscs.application.caps.reference_service import CanonicalReferenceService
from vscs.application.caps.shot_reference_requirements import ViewRequest, plan_shot_references
from vscs.application.projects import ProjectService
from vscs.application.shots import ShotPlanningService
from vscs.application.story.bootstrap import register_governed_asset_resolution
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.domain.caps import CanonicalReferenceView
from vscs.domain.projects import ProjectMetadata
from vscs.infrastructure.ai.credentials import AICredentialStore
from vscs.infrastructure.ai.criticality_provider import OpenAICriticalityProvider
from vscs.infrastructure.configuration import ConfigurationService


def _copy_file(source: Path, target: Path, relative: Path, *, required: bool = True) -> None:
    original = source / relative
    if not original.resolve().is_relative_to(source):
        raise ValueError(f"Project evidence escapes its root: {relative}")
    for path in (original, *original.parents):
        if path == source:
            break
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"Linked project evidence is not supported: {relative}")
    if not original.is_file():
        if required:
            raise FileNotFoundError(original)
        return
    destination = target / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(original, destination)


def copy_evidence(source: Path, target: Path) -> None:
    """Copy only metadata, planning and database records; no images or renders."""
    _copy_file(source, target, Path("project.vscs"))
    metadata = ProjectMetadata.model_validate(
        yaml.safe_load((target / "project.vscs").read_text(encoding="utf-8"))
    )
    database = metadata.paths.database
    _copy_file(source, target, database)
    for suffix in ("-wal", "-shm", "-journal"):
        _copy_file(source, target, database.with_name(database.name + suffix), required=False)
    for name in ("episode_plans", "scene_plans", "shot_plans", "asset_resolutions"):
        _copy_file(source, target, Path("planning") / f"{name}.json")
    _copy_file(source, target, Path("story/stories.json"))
    _copy_file(source, target, Path("story/shots.json"), required=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("story")
    parser.add_argument("episode")
    parser.add_argument("--semantic-model", help="Opt in to paid OpenAI semantic proposals")
    parser.add_argument("--cache-dir", type=Path, help="External semantic proposal cache")
    parser.add_argument("--max-requests", type=int, default=1)
    parser.add_argument("--review-file", type=Path, help="Operator decisions bound to snapshot")
    parser.add_argument("--reference-requirements", action="store_true")
    parser.add_argument("--cinematic-acceptance", action="store_true")
    parser.add_argument("--cinematic-review-file", type=Path)
    parser.add_argument("--correction-priorities", action="store_true")
    parser.add_argument("--correction-estimate-file", type=Path)
    args = parser.parse_args()
    if args.correction_priorities and not args.cinematic_acceptance:
        parser.error("Correction priorities require cinematic acceptance")
    if args.correction_estimate_file and not args.correction_priorities:
        parser.error("Correction estimates require correction priorities")
    if args.cinematic_acceptance and not args.reference_requirements:
        parser.error("Cinematic acceptance requires current reference requirements")
    if args.cinematic_review_file and not args.cinematic_acceptance:
        parser.error("Cinematic review file requires cinematic acceptance mode")
    if args.reference_requirements and not args.review_file:
        parser.error("Reference requirements require an evidence-bound review file")
    if args.max_requests < 0:
        parser.error("Request budget cannot be negative")
    if args.semantic_model and args.cache_dir is None:
        parser.error("Semantic mode requires an explicit external cache directory")
    source = args.project.resolve(strict=True)
    if not (source / "project.vscs").is_file():
        parser.error("Expected an existing project directory")
    if args.cache_dir is not None and args.cache_dir.resolve().is_relative_to(source):
        parser.error("Cache directory must be outside the source project")
    with tempfile.TemporaryDirectory(prefix="vscs-criticality-") as directory:
        root = Path(directory)
        copied = root / "project"
        copy_evidence(source, copied)
        configuration = ConfigurationService(root / "config.yaml")
        environment = configuration.settings.environment
        environment.workspace_root = root / "workspace"
        environment.config_root = root / "config"
        environment.projects_root = root / "projects"
        environment.logs_root = root / "logs"
        environment.cache_root = root / "cache"
        environment.xcic_root = root / "xcic"
        configuration.save()
        options = BootstrapOptions(
            mode=StartupMode.TEST,
            config_path=configuration.config_path,
            configure_logging=False,
            discover_plugins=False,
            load_plugins=False,
            validate_environment=False,
        )
        with build_application_context(options) as context:
            services = context.services
            projects = services.require(ProjectService)
            projects.open(copied)
            register_asset_resolution(services)
            bindings = register_governed_asset_resolution(services)
            adapter = ProductionCriticalityAdapter(
                bindings.shots, bindings, services.require(ShotPlanningService)
            )
            snapshot = adapter.capture(args.story, args.episode)
            report = asdict(snapshot)
            if args.semantic_model:
                provider = OpenAICriticalityProvider(
                    api_key=AICredentialStore().get_openai_api_key(), model=args.semantic_model
                )
                hybrid = propose_unresolved(
                    snapshot, provider, args.cache_dir, max_requests=args.max_requests
                )
                adapter.assert_fresh(snapshot)
                report["hybrid"] = json.loads(
                    json.dumps(asdict(hybrid), default=lambda value: value.model_dump(mode="json"))
                )
            if args.review_file:
                review = json.loads(args.review_file.read_text(encoding="utf-8-sig"))
                if review["snapshot_fingerprint"] != snapshot.fingerprint:
                    raise ValueError("Review belongs to a different evidence revision")
                decisions = tuple(
                    CriticalityReview(**{**item, "usage": AssetUsage(item["usage"])})
                    for item in review["decisions"]
                )
                report["reviewed_assessments"] = [
                    asdict(item) for item in adapter.review(snapshot, decisions)
                ]
                if args.reference_requirements:
                    view_requests = tuple(
                        ViewRequest(
                            **{
                                **item,
                                "view": CanonicalReferenceView(item["view"])
                                if item["view"] is not None
                                else None,
                            }
                        )
                        for item in review.get("view_requests", [])
                    )
                    reference_report = plan_shot_references(
                        adapter,
                        snapshot,
                        decisions,
                        view_requests,
                        source,
                        services.require(CanonicalReferenceService),
                    )
                    report["reference_requirements"] = asdict(reference_report)
                    if args.cinematic_acceptance:
                        cinematic_review = (
                            CinematicReviewFile.model_validate_json(
                                args.cinematic_review_file.read_text(encoding="utf-8-sig")
                            )
                            if args.cinematic_review_file
                            else None
                        )
                        cinematic = assess_cinematic(reference_report, cinematic_review)
                        report["cinematic_acceptance"] = json.loads(
                            json.dumps(
                                asdict(cinematic),
                                default=lambda value: value.model_dump(mode="json"),
                            )
                        )
                        if args.correction_priorities:
                            estimates = (
                                CorrectionEstimateFile.model_validate_json(
                                    args.correction_estimate_file.read_text(encoding="utf-8-sig")
                                )
                                if args.correction_estimate_file
                                else None
                            )
                            durations = {
                                shot_id: plan.target_runtime_seconds
                                for shot_id, _ in snapshot.shot_context
                                if (plan := bindings.shots.plan(shot_id)) is not None
                            }
                            priorities = prioritize_corrections(
                                cinematic, reference_report, durations, estimates
                            )
                            adapter.assert_fresh(snapshot)
                            report["correction_priorities"] = json.loads(
                                json.dumps(
                                    asdict(priorities),
                                    default=lambda value: value.model_dump(mode="json"),
                                )
                            )
            print(json.dumps(report, indent=2, ensure_ascii=False))
            projects.close()


if __name__ == "__main__":
    main()
