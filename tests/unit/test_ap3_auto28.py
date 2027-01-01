"""Published continuity review from planning through opening resolution."""

from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from vscs.application.continuity_compiler import ContinuityCompilerError, ContinuityCompilerService
from vscs.application.production_execution.shot_boundary_keyframes import (
    GovernedClosingBoundaryFrame,
    GovernedShotBoundaryError,
    GovernedShotBoundaryStore,
)
from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)

OLD = "EP-001-SCN-001-SHT-001"
SHOT = "EP-001-SCN-002-SHT-001"
PLANET = "CAP-PLN-002"
LEAD = "CAP-SHP-001"
LATER = "CAP-SHP-006"
OPENING = "The Mauritania continues toward Xorix with its established design, scale, approach direction and spatial relationship to the planet preserved."
END = "The Mauritania and Xorix are both clearly established, with the carrier's identity, approach direction and relationship to the planet readable under stable starlight."


@pytest.fixture
def case(tmp_path):
    assets = tuple(
        {
            "production": {
                "asset_id": key,
                "requirement": name + " is required by the governed Shot.",
            }
        }
        for key, name in ((PLANET, "Xorix"), (LEAD, "Mauritania"), (LATER, "Zagkron Battleship"))
    )
    rows = (
        TimedAssetPresence(PLANET, TimedAssetKind.PLANET, 0, 359),
        TimedAssetPresence(LEAD, TimedAssetKind.SHIP, 0, 359),
        TimedAssetPresence(LATER, TimedAssetKind.SHIP, 96, 359, AssetPresenceIntroduction.REVEAL),
    )
    old = SimpleNamespace(
        shot_id=OLD,
        package_id="1",
        assets=assets[:2],
        shot={},
        camera={"screen_direction": "left_to_right"},
        lighting={"key_direction": "front_side", "continuity_notes": "Keep starlight stable."},
        action_performance={"closing_state": END},
        continuity={},
        environment={},
        timed_asset_presence=TimedAssetPresencePlan(OLD, 24, 360, rows[:2]).to_dict(),
    )
    current = SimpleNamespace(
        shot_id=SHOT,
        package_id="2",
        assets=assets,
        shot={},
        camera={"screen_direction": "preserve_previous", "movement": "track"},
        lighting={
            "key_direction": "front_side",
            "continuity_notes": "Match Arrival's lighting and preserve Xorix's blue-green appearance across the cut.",
        },
        action_performance={
            "opening_state": OPENING,
            "closing_state": "Defensive formations are established.",
        },
        continuity={},
        environment={},
        timed_asset_presence=TimedAssetPresencePlan(SHOT, 24, 360, rows).to_dict(),
    )
    packages = Mock()
    packages.current_package.side_effect = {SHOT: current, OLD: old}.get
    packages.require_current_package.side_effect = packages.current_package.side_effect
    packages.planning.list_packages.return_value = [current, old]
    compiler = ContinuityCompilerService(SimpleNamespace(project_directory=tmp_path), packages)
    store = GovernedShotBoundaryStore(tmp_path)
    (tmp_path / "frame.png").write_bytes(b"frame")
    (tmp_path / "source.mp4").write_bytes(b"source")
    frame = GovernedClosingBoundaryFrame(
        "boundary",
        OLD,
        "frame.png",
        sha256(b"frame").hexdigest(),
        "media",
        "execution",
        4,
        "source.mp4",
        sha256(b"source").hexdigest(),
        359,
        360,
        1280,
        720,
        "24/1",
        "operator",
        "2027-01-01",
    )
    store.save(frame)
    return SimpleNamespace(
        compiler=compiler, store=store, frame=frame, current=current, old=old, rows=rows
    )


def test_refresh_existing_encounter_and_resolve(case, monkeypatch):
    compiler = case.compiler
    draft = compiler.create_from_current_package(SHOT)
    legacy = replace(
        draft,
        production_notes="Keep this",
        continuity=compiler._build_continuity(case.current, case.old),
    )
    compiler._replace(legacy)
    assert not compiler.is_current(legacy)
    with pytest.raises(ContinuityCompilerError, match="stale"):
        compiler.mark_ready(SHOT)
    refreshed = compiler.rebase_to_current_package(SHOT)
    assert refreshed.production_notes == "Keep this"
    data = refreshed.continuity_value()
    assert data["carry_forward_required_asset_ids"] == [PLANET, LEAD]
    assert data["later_introductions"] == [f"{LATER} · reveal from frame 96"]
    assert data["continuity_conflicts"] == []
    assert data["current_opening_state"] == OPENING
    assert data["effective_opening_state"] == END
    derive = Mock()
    monkeypatch.setattr(compiler, "_derive", derive)
    compiler.mark_ready(SHOT)
    production = derive.call_args.args[1]["production"]
    assert production["screen_direction"] == "left_to_right"
    assert production["boundary_evidence"]["source_media_revision"] == 4
    resolved = case.store.resolve_opening(SHOT, {"continuity": production})
    assert (
        resolved.inherited and resolved.source_shot_id == OLD and resolved.boundary_id == "boundary"
    )
    case.store.save(replace(case.frame, boundary_id="replacement"))
    assert not compiler.is_current(compiler.draft(SHOT))
    with pytest.raises(GovernedShotBoundaryError, match="changed since"):
        case.store.resolve_opening(SHOT, {"continuity": production})


@pytest.mark.parametrize(
    "field",
    [
        "heading",
        "lighting",
        "missing",
        "early",
        "reverse",
        "unavailable",
        "ambiguous",
        "image",
        "media",
    ],
)
def test_uncertain_or_conflicting_evidence(case, tmp_path, field):
    current = case.current
    if field == "heading":
        current.camera["screen_direction"] = "right_to_left"
    if field == "lighting":
        current.lighting["key_direction"] = "back"
    if field == "missing":
        current.timed_asset_presence = TimedAssetPresencePlan(
            SHOT, 24, 360, case.rows[1:]
        ).to_dict()
    if field == "early":
        current.timed_asset_presence = {}
    if field == "reverse":
        current.action_performance["opening_state"] = (
            "Mauritania continues away from Xorix at the same scale."
        )
    if field == "unavailable":
        case.store.path.unlink()
    if field == "ambiguous":
        current.action_performance["opening_state"] = "The ships wait."
    if field == "image":
        (tmp_path / "frame.png").write_bytes(b"edited")
    if field == "media":
        (tmp_path / "source.mp4").write_bytes(b"edited")
    compiler = case.compiler
    data = compiler.create_from_current_package(SHOT).continuity_value()
    assert data["blocking_continuity_conflicts"]
    with pytest.raises(ContinuityCompilerError):
        compiler.mark_ready(SHOT)
    if field != "ambiguous":
        assert compiler.rebase_to_current_package(SHOT, choice="continuous").continuity_value()[
            "blocking_continuity_conflicts"
        ]


def test_cut_override_and_reset(case):
    compiler = case.compiler
    compiler.create_from_current_package(SHOT)
    cut = compiler.rebase_to_current_package(
        SHOT, choice="new_composition", notes="Intentional cut"
    )
    production = compiler._compile_continuity(cut.continuity_value())["production"]
    assert production["source_shot_id"] == ""
    assert "boundary_evidence" not in production
    assert not case.store.resolve_opening(SHOT, {"continuity": production}).inherited
    assert (
        compiler.rebase_to_current_package(SHOT).continuity_value()["shot_boundary_mode"]
        == "continuous"
    )


def test_intentional_cut(case):
    case.current.action_performance["opening_state"] = "Cut to a new angle of Mauritania."
    data = case.compiler.create_from_current_package(SHOT).continuity_value()
    assert data["shot_boundary_mode"] == "new_composition"
    assert not data["blocking_continuity_conflicts"]


def test_decision_resolves_ambiguous_prose(case):
    case.current.action_performance["opening_state"] = "The ship is in view."
    compiler = case.compiler
    assert compiler.create_from_current_package(SHOT).continuity_value()[
        "blocking_continuity_conflicts"
    ]
    data = compiler.rebase_to_current_package(SHOT, choice="continuous").continuity_value()
    assert data["source_shot_id"] == OLD
    assert not data["blocking_continuity_conflicts"]


def test_changed_media_after_preview(case, tmp_path):
    compiler = case.compiler
    compiler.create_from_current_package(SHOT)
    (tmp_path / "source.mp4").write_bytes(b"changed")
    with pytest.raises(ContinuityCompilerError, match="stale"):
        compiler.mark_ready(SHOT)


def test_boundary_review_controls(case, qtbot):
    from PySide6.QtWidgets import QTabWidget, QWidget

    from vscs.presentation.widgets.continuity_compiler_workspace import (
        ContinuityCompilerWorkspace as Workspace,
    )

    class Panel(QWidget):
        _build_continuity_tab = Workspace._build_continuity_tab
        _set_continuity_editor_enabled = Workspace._set_continuity_editor_enabled
        _populate_continuity_table = Workspace._populate_continuity_table
        _load_continuity_draft = Workspace._load_continuity_draft
        _apply_boundary_choice = Workspace._apply_boundary_choice
        _continuity_refresh = Workspace._continuity_refresh
        _continuity_create = Workspace._continuity_create
        _continuity_return_to_draft = Workspace._continuity_return_to_draft
        _continuity_ready = Workspace._continuity_ready
        _continuity_save = Workspace._continuity_save
        _run_continuity = Workspace._run_continuity

        def refresh(self):
            self._load_continuity_draft()

    panel = Panel()
    qtbot.addWidget(panel)
    panel.compiler_tabs = QTabWidget(panel)
    panel.continuity_compiler = case.compiler
    panel._selected_shot_id = SHOT
    panel._build_continuity_tab()
    panel.refresh()
    panel.continuity_create_button.click()
    assert "frame 359" in panel.boundary_summary.text()
    assert panel.continuity_ready_button.isEnabled()
    panel.continuity_notes.setPlainText("Retain this")
    panel.boundary_choice.activated.emit(2)
    assert case.compiler.draft(SHOT).continuity_value()["shot_boundary_mode"] == "new_composition"
    assert panel.continuity_notes.toPlainText() == "Retain this"
    panel.boundary_choice.activated.emit(0)
    assert case.compiler.draft(SHOT).continuity_value()["shot_boundary_mode"] == "continuous"
    assert case.compiler.draft(SHOT).status.value == "draft"
