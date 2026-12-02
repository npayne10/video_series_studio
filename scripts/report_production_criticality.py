"""Report advisory production criticality on an isolated copy of a closed project."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

from vscs.application.caps.production_criticality import ProductionCriticalityAdapter
from vscs.application.projects import ProjectService
from vscs.application.shots import ShotPlanningService
from vscs.application.story.bootstrap import register_governed_asset_resolution
from vscs.bootstrap import BootstrapOptions, StartupMode, build_application_context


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
        shutil.copytree(source, copied, symlinks=True)
        if any(path.is_symlink() for path in copied.rglob("*")):
            raise ValueError("Qualification copy contains symbolic links")
        options = BootstrapOptions(
            mode=StartupMode.TEST,
            config_path=root / "config.yaml",
            configure_logging=False,
            discover_plugins=False,
            load_plugins=False,
            validate_environment=False,
        )
        with build_application_context(options) as context:
            services = context.services
            projects = services.require(ProjectService)
            projects.open(copied)
            bindings = register_governed_asset_resolution(services)
            adapter = ProductionCriticalityAdapter(
                bindings.shots, bindings, services.require(ShotPlanningService)
            )
            snapshot = adapter.capture(args.story, args.episode)
            print(json.dumps(asdict(snapshot), indent=2, ensure_ascii=False))
            projects.close()


if __name__ == "__main__":
    main()
