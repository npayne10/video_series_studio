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
from vscs.application.caps.production_criticality import ProductionCriticalityAdapter
from vscs.application.projects import ProjectService
from vscs.application.shots import ShotPlanningService
from vscs.application.story.bootstrap import register_governed_asset_resolution
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context
from vscs.domain.projects import ProjectMetadata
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
    args = parser.parse_args()
    source = args.project.resolve(strict=True)
    if not (source / "project.vscs").is_file():
        parser.error("Expected an existing project directory")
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
            print(json.dumps(asdict(snapshot), indent=2, ensure_ascii=False))
            projects.close()


if __name__ == "__main__":
    main()
