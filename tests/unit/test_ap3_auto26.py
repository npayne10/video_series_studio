"""AP3-AUTO-26 — no provider, mutation or approval required."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from vscs.application.cinematic_reveal import propose, reviewed_reveal_plan, span_reveal
from vscs.application.production_execution.internal_render_spans import (
    GovernedInternalRenderSpanCompiler,
)
from vscs.application.timed_asset_presence import (
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)

IDS = ("CAP-PLN-002", "CAP-SHP-001", "CAP-SHP-006")
ASSETS = tuple(
    {
        "production": {
            "asset_id": key,
            "requirement": f"{name} is required by the governed Shot.",
            "category": "planet" if i == 0 else "ship",
        }
    }
    for i, (key, name) in enumerate(
        zip(IDS, ("Xorix", "Mauritania", "Zagkron Battleship"), strict=True)
    )
)
ACTION = {
    "timing_notes": "0\u20134 seconds: Continue the approach. 4\u201310 seconds: The distant formations become visible. 10\u201315 seconds: Hold the guarded approach and defensive posture. One continuous 15-second shot.",
    "temporal_narrative": "The Mauritania continues its established approach. Distant Zagkron warship formations become visible ahead, holding a deliberate defensive posture.",
    "opening_state": "The Mauritania continues toward Xorix.",
    "source": "human-reviewed-action-performance",
}


def defaults(fps=24):
    return TimedAssetPresencePlan(
        "EP-001-SCN-002-SHT-001",
        fps,
        15 * fps,
        tuple(
            TimedAssetPresence(
                key,
                TimedAssetKind.PLANET if i == 0 else TimedAssetKind.SHIP,
                0,
                15 * fps - 1,
                canonical_reference_ids=(f"ref{i}",),
            )
            for i, key in enumerate(IDS)
        ),
    )


@pytest.mark.parametrize("fps", [24, 30])
def test_encounter(fps):
    original = defaults(fps)
    result = propose(original, ASSETS, ACTION, "package")
    assert original.change_frames == ()
    plan = result.plan
    assert plan.change_frames == (4 * fps,)
    assert plan.presences[-1].through_frame == 15 * fps - 1
    assert plan.presences[-1].canonical_reference_ids == ("ref2",)
    assert plan.presences[-1].introduction.value == "reveal"
    assert reviewed_reveal_plan(plan.to_dict()) == plan
    assert reviewed_reveal_plan(original.to_dict()) is None
    first, second = GovernedInternalRenderSpanCompiler().compile(plan).spans
    assert first.through_frame == 4 * fps - 1 and IDS[-1] not in first.active_asset_ids
    assert second.introduced_asset_ids == (IDS[-1],)
    hidden, direction = span_reveal(plan, 0, first.through_frame, first.active_asset_ids)
    assert "formations" in hidden and not direction
    assert (
        "6 seconds"
        in span_reveal(plan, second.start_frame, second.through_frame, second.active_asset_ids)[1]
    )
    assert "established" in span_reveal(plan, 10 * fps, 15 * fps - 1, IDS)[1]
    with pytest.raises(ValueError):
        span_reveal(plan, 4 * fps, 15 * fps - 1, IDS[:2])


@pytest.mark.parametrize(
    "changes",
    [
        {"timing_notes": ""},
        {"timing_notes": "4\u201316 seconds: Formations become visible."},
        {"timing_notes": "4\u20138 seconds: Formations become visible. 7\u201315 seconds: Hold."},
        {"timing_notes": "4.01\u20138 seconds: Formations become visible."},
        {"timing_notes": "4\u20138 seconds: Do not reveal the formations."},
        {"opening_state": "The formations are visible."},
        {"temporal_narrative": "Unknown ships."},
        {"temporal_narrative": "Zagkron formations and Mauritania formations are visible."},
    ],
)
def test_conflicts_leave_defaults(changes):
    plan = defaults()
    with pytest.raises(ValueError):
        propose(plan, ASSETS, ACTION | changes, "current")
    assert not plan.change_frames


def test_named_ship_and_non_reveal():
    assert propose(defaults(), ASSETS, {}, "a") is None
    named = ACTION | {"timing_notes": "2.5-4 seconds: Reveal Zagkron Battleship."}
    assert propose(defaults(), ASSETS, named, "a").plan.change_frames == (60,)


def test_scoped_provider_prompt():
    from vscs.application.production_execution.span_scoped_provider_inputs import (
        SpanScopedProviderInputCompiler,
    )

    plan = propose(defaults(), ASSETS, ACTION, "current").plan
    refs = [
        {
            "asset_id": key,
            "reference_id": f"ref{i}",
            "role": "identity",
            "source_path": f"{key}.png",
        }
        for i, key in enumerate(IDS)
    ]
    from vscs.application.production_execution.timed_reference_activation import (
        TimedCanonicalReferenceActivationCompiler,
    )

    spans = GovernedInternalRenderSpanCompiler().compile(plan)
    activation = TimedCanonicalReferenceActivationCompiler().compile(
        plan, spans, {"references": refs}
    )
    source = SimpleNamespace(
        frame_count=360,
        internal_render_spans=spans.to_dict(),
        timed_reference_activation=activation.to_dict(),
        shot_id=plan.shot_id,
        package_fingerprint="source",
        timed_asset_presence=plan.to_dict(),
        reference_plan={"references": refs},
        production_authority={"assets": [a["production"] for a in ASSETS]},
        composition_plan={},
        positive_prompt=ACTION["temporal_narrative"],
        negative_prompt="flicker",
        motion_prompt=ACTION["timing_notes"],
    )
    before, after = SpanScopedProviderInputCompiler().compile(source).spans
    assert len(before.reference_slots) == 2
    for forbidden in ("Zagkron", "formation", "4\u201310", IDS[-1]):
        assert forbidden not in before.positive_prompt + before.motion_prompt
    assert len(after.reference_slots) == 3 and "6 seconds" in after.motion_prompt
    assert "4\u201310" not in after.motion_prompt


def test_proposal_review_and_freshness(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox, QTabWidget, QWidget

    from vscs.application.timed_asset_presence_authoring import (
        TimedAssetPresenceAuthoringContext,
    )
    from vscs.presentation.widgets.timed_asset_presence_workspace import (
        install_timed_asset_presence_workspace,
    )

    plan = defaults()
    ctx = TimedAssetPresenceAuthoringContext(plan.shot_id, 24, 360, IDS, {}, plan, False)
    result = propose(plan, ASSETS, ACTION, "a")
    service = Mock()
    service.context.return_value = ctx
    service.reveal_proposal.return_value = result
    service.passing_reference_plan.return_value = None
    monkeypatch.setattr(
        "vscs.presentation.widgets.timed_asset_presence_workspace.TimedAssetPresenceAuthoringService",
        lambda *_: service,
    )

    class Workspace(QWidget):
        def __init__(self):
            super().__init__()
            self.packages = Mock()
            self.projects = Mock()
            self.compiler_tabs = QTabWidget(self)
            self._selected_shot_id = plan.shot_id

        def refresh(self):
            pass

        def _selection_changed(self):
            pass

    install_timed_asset_presence_workspace(Workspace)
    ui = Workspace()
    qtbot.addWidget(ui)
    assert ui._timed_presence_plan_from_editor() == result.plan
    assert not ui.timed_presence_save_button.isEnabled()
    service.passing_reference_plan.return_value = {"status": "passed"}
    ui.refresh()
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.No)
    ui.timed_presence_save_button.click()
    service.persist.assert_not_called()
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    service.reveal_proposal.return_value = replace(result, package_fingerprint="changed")
    ui.timed_presence_save_button.click()
    warning.assert_called_once()
    service.persist.assert_not_called()
    service.reveal_proposal.return_value = result
    ui.timed_presence_save_button.click()
    service.persist.assert_called_once()
    service.context.return_value = replace(ctx, persisted=True)
    ui.refresh()
    assert ui._timed_presence_plan_from_editor() == plan
    assert not ui.reveal_button.isEnabled()


def test_boundary_review_and_explicit_persistence(tmp_path):
    from hashlib import sha256

    from vscs.application.production_execution.shot_boundary_keyframes import (
        GovernedClosingBoundaryFrame,
        GovernedShotBoundaryError,
        GovernedShotBoundaryStore,
    )
    from vscs.application.timed_asset_presence_authoring import (
        TimedAssetPresenceAuthoringError,
        TimedAssetPresenceAuthoringService,
    )

    shot = defaults().shot_id
    prev = SimpleNamespace(
        shot_id="EP-001-SCN-001-SHT-001", assets=ASSETS[:2], timed_asset_presence={}
    )
    current = SimpleNamespace(
        shot_id=shot,
        package_fingerprint="current",
        assets=ASSETS,
        shot={"target_runtime_seconds": 15},
        timed_asset_presence={},
        continuity={},
        action_performance=ACTION,
        validation={"action_performance_complete": True, "assets_complete": True},
    )
    packages = Mock()
    packages.projects.project_directory = tmp_path
    packages.planning.list_packages.return_value = [current, prev]
    packages.planning.is_current.return_value = True
    packages.current_package.side_effect = {shot: current, prev.shot_id: prev}.get
    source = Mock()
    source.reference_plan_for_shot.return_value = None
    service = TimedAssetPresenceAuthoringService(packages, source)
    ctx = service.context(shot)
    del current.action_performance
    assert service.reveal_proposal(ctx) is None
    current.action_performance = ACTION
    with pytest.raises(TimedAssetPresenceAuthoringError, match="No published"):
        service.reveal_proposal(ctx)
    (tmp_path / "image.png").write_bytes(b"image")
    (tmp_path / "video.mp4").write_bytes(b"video")
    record = GovernedClosingBoundaryFrame(
        "boundary",
        prev.shot_id,
        "image.png",
        sha256(b"image").hexdigest(),
        "media",
        "exec",
        4,
        "video.mp4",
        sha256(b"video").hexdigest(),
        359,
        360,
        1280,
        720,
        "24/1",
        "operator",
        "2027-01-01",
    )
    GovernedShotBoundaryStore(tmp_path).save(record)
    result = service.reveal_proposal(ctx)
    assert result.boundary == "boundary"
    with pytest.raises(TimedAssetPresenceAuthoringError, match="ReferencePlan"):
        service.persist(shot, result.plan)
    source.reference_plan_for_shot.return_value = {
        "status": "passed",
        "references": [
            {"asset_id": key, "reference_id": f"ref{i}", "role": "identity"}
            for i, key in enumerate(IDS)
        ],
    }
    ready = service.reveal_proposal(service.context(shot))
    assert ready.plan == propose(defaults(), ASSETS, ACTION, "current").plan
    prev.assets = ASSETS
    with pytest.raises(TimedAssetPresenceAuthoringError, match="carried"):
        service.reveal_proposal(ctx)
    prev.assets = ASSETS[:2]
    packages.derive_timed_asset_presence.assert_not_called()
    service.persist(shot, ready.plan)
    packages.derive_timed_asset_presence.assert_called_once()
    (tmp_path / "video.mp4").write_bytes(b"changed")
    with pytest.raises(GovernedShotBoundaryError, match="checksum"):
        service.reveal_proposal(ctx)
