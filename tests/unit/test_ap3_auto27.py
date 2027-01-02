"""AP3-AUTO-27. No media jobs or real project writes."""

import hashlib
import json
from dataclasses import asdict, replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from vscs.application.acpp.reference_roles import (
    ReferenceClass,
    ReferencePriority,
    ReferenceRole,
    ReferenceSubjectType,
)
from vscs.application.cinematic_reveal import opening_intent, span_reveal
from vscs.application.governed_reference_plan_source import (
    GovernedReferencePlanSourceError,
    PersistedGovernedReferencePlanSource,
)
from vscs.application.governed_reference_suitability_authoring import (
    GovernedReferenceCandidate,
    GovernedReferenceSuitabilityAuthoringService,
    SuitabilityReviewTarget,
)
from vscs.application.reference_inheritance import Advice, Reuse, cinematic_roles, compatible
from vscs.application.timed_asset_presence import (
    AssetPresenceIntroduction,
    TimedAssetKind,
    TimedAssetPresence,
    TimedAssetPresencePlan,
)

SHOT = "EP-001-SCN-002-SHT-001"
OLD = "EP-001-SCN-001-SHT-001"
LEAD = "CAP-SHP-001"
FLEET = "CAP-SHP-006"
TARGET = SuitabilityReviewTarget(provider_id="minimax-h3-ref2va")


def timing():
    return TimedAssetPresencePlan(
        SHOT,
        24,
        360,
        (
            TimedAssetPresence(LEAD, TimedAssetKind.SHIP, 0, 359),
            TimedAssetPresence(
                FLEET,
                TimedAssetKind.SHIP,
                96,
                359,
                AssetPresenceIntroduction.REVEAL,
                notes="Gradual reveal through frame 239 (formation).",
            ),
        ),
    )


def test_formation_authority_and_conditioning():
    plan = timing()
    roles, summary = cinematic_roles(plan, {LEAD})
    assert roles == {LEAD: ReferenceRole.PRIMARY_IDENTITY, FLEET: ReferenceRole.GROUP_IDENTITY}
    assert "96\u2013239" in summary
    assert LEAD not in cinematic_roles(plan, set())[0]
    hidden, before = span_reveal(plan, 0, 95, (LEAD,))
    assert "fleet" in hidden and not before
    _, after = span_reveal(plan, 96, 359, (LEAD, FLEET))
    assert "multiple distinct vessels" in after and "6 seconds" in after
    assert plan.change_frames == (96,)
    assets = ({"production": {"asset_id": FLEET, "requirement": "Zagkron Battleship is required"}},)
    intent = {
        "objective": "Reveal the fleet",
        "opening_state": "Mauritania approaches Xorix.",
        "camera": {"composition": "Track right. Reveal Zagkron ships."},
        "constraints": ["Continuous motion.", "Reveal the formation."],
    }
    result = opening_intent(intent, plan, assets)
    assert result["camera"]["composition"] == "Track right."
    assert "Continuous motion." in result["constraints"]
    assert all(token not in str(result) for token in ("Zagkron", "formation", "fleet"))
    assert "fleet" in intent["objective"]
    with pytest.raises(ValueError, match="Opening state"):
        opening_intent(dict(intent, opening_state="Zagkron already visible"), plan, assets)


def test_history_scope(tmp_path):
    store = PersistedGovernedReferencePlanSource(SimpleNamespace(project_directory=tmp_path))
    store.store_file.parent.mkdir(parents=True)
    records = [
        {"shot_id": key} for key in (OLD, SHOT, "EP-001-SCN-003-SHT-001", "EP-000-SCN-001-SHT-001")
    ]
    store.store_file.write_text(json.dumps({"governed_reference_plans": records}))
    assert store.review_history(SHOT) == (records[0],)
    store.store_file.write_text(json.dumps({"governed_reference_plans": [*records, records[0]]}))
    with pytest.raises(GovernedReferencePlanSourceError):
        store.review_history(SHOT)


@pytest.mark.parametrize(
    "change",
    [
        "ok",
        "bytes",
        "review",
        "target",
        "readiness",
        "plan",
        "scope",
        "path",
        "duplicate",
        "unpassed",
    ],
)
def test_exact_evidence(tmp_path, change):
    path = tmp_path / "master.png"
    cov = {
        "framing_type": "full_asset",
        "coverage": "full_required_asset",
        "required_features_visible": True,
        "identity_visible": True,
        "full_required_asset_visible": True,
    }
    ref = {
        "reference_id": "r",
        "asset_id": LEAD,
        "canonical_source_id": LEAD,
        "subject_type": "ship",
        "role": "background_identity",
        "priority": "preferred",
        "reference_class": "canonical_master",
        "provider_ready": change != "readiness",
        "provider_profiles": [TARGET.profile_id],
        "width": 1280,
        "height": 720,
        "file_checksum": "a" * 64,
        "source_path": str(path),
        "coverage": cov,
    }
    if change == "scope":
        ref["contains_subjects"] = [FLEET]
    raw = json.dumps({"shot_id": OLD, "target": asdict(TARGET), "references": [ref]})
    plan = {
        "status": "failed" if change == "unpassed" else "passed",
        "target": asdict(TARGET),
        "references": [ref],
    }
    record = {
        "shot_id": OLD,
        "reference_plan": plan,
        "provenance": {
            "source": "live-explicit-suitability",
            "suitability_file_checksum": hashlib.sha256(raw.encode()).hexdigest(),
        },
    }
    if change == "duplicate":
        plan["references"].append(ref)
    if change == "plan":
        ref["role"] = "primary_identity"
    args = (
        record,
        raw + " " if change == "review" else raw,
        replace(TARGET, width=1920) if change == "target" else TARGET,
        LEAD,
        tmp_path / "changed.png" if change == "path" else path,
        "b" * 64 if change == "bytes" else "a" * 64,
        1280,
        720,
        "ship",
    )
    if change == "ok":
        assert compatible(*args).framing == "full_asset"
    else:
        with pytest.raises(ValueError):
            compatible(*args)


def test_review_proposes_without_consent(qtbot, monkeypatch, tmp_path):
    from PIL import Image
    from PySide6.QtWidgets import QLabel, QMessageBox

    from vscs.presentation.widgets.shot_opening_suitability_dialog import (
        ShotOpeningSuitabilityDialog,
    )

    path = tmp_path / "ship.png"
    Image.new("RGB", (32, 18)).save(path)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    author = GovernedReferenceSuitabilityAuthoringService(
        SimpleNamespace(project_directory=tmp_path), Mock()
    )
    author.load_review = Mock(return_value=None)
    author.candidates_for_package = Mock(
        return_value=tuple(
            GovernedReferenceCandidate(
                key,
                "Vehicle/Ship",
                "ship",
                str(path),
                key,
                key,
                ReferenceRole.BACKGROUND_IDENTITY,
                ReferenceClass.CANONICAL_MASTER,
                ReferenceSubjectType.SHIP,
                ReferencePriority.PREFERRED,
                checksum,
            )
            for key in (LEAD, FLEET)
        )
    )
    author.save_review = Mock()
    roles, summary = cinematic_roles(timing(), {LEAD})
    advice = Advice(
        "frame 359",
        summary,
        roles,
        {LEAD: (Reuse(OLD, "a", "full_asset", "full_required_asset", True, True, True),)},
        {},
        "current",
    )
    monkeypatch.setattr(ShotOpeningSuitabilityDialog, "_discover", lambda _: advice)
    ui = ShotOpeningSuitabilityDialog(
        author, SimpleNamespace(shot_id=SHOT, package_id="pkg"), Mock()
    )
    qtbot.addWidget(ui)
    assert "frame 359" in ui.findChild(QLabel, "reference_inheritance_status").text()
    lead, group = ui._selected_reviews()
    assert lead.identity_visible and lead.role == ReferenceRole.PRIMARY_IDENTITY
    assert group.role == ReferenceRole.GROUP_IDENTITY and not group.identity_visible
    assert not lead.provider_ready and not group.provider_ready
    assert not lead.reviewed_by and not group.reviewed_by
    ui.target_width.setValue(1920)
    monkeypatch.setattr(QMessageBox, "warning", Mock())
    ui._save_review()
    author.save_review.assert_not_called()


def test_persisted_review_to_discovery(tmp_path):
    from vscs.application.governed_reference_suitability_authoring import (
        GovernedReferenceSuitabilityAuthoringError,
        SuitabilityReferenceReview,
    )
    from vscs.application.reference_inheritance import discover

    projects = SimpleNamespace(project_directory=tmp_path)
    author = GovernedReferenceSuitabilityAuthoringService(projects)
    path = tmp_path / "ship.png"
    path.write_bytes(b"ship")
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    old = SimpleNamespace(
        shot_id=OLD,
        assets=(
            {
                "production": {
                    "asset_id": LEAD,
                    "category": "ship",
                    "canonical_reference": str(path),
                }
            },
        ),
        references=(),
        timed_asset_presence={},
    )
    current = SimpleNamespace(
        shot_id=SHOT,
        continuity={},
        action_performance={},
        shot={},
        package_fingerprint="current",
        timed_asset_presence=timing().to_dict(),
    )
    packages = Mock()
    packages.planning.list_packages.return_value = [old, current]
    packages.current_package.side_effect = {OLD: old, SHOT: current}.get
    review = SuitabilityReferenceReview(
        "r",
        LEAD,
        ReferenceRole.BACKGROUND_IDENTITY,
        ReferenceClass.CANONICAL_MASTER,
        ReferenceSubjectType.SHIP,
        ReferencePriority.REQUIRED,
        str(path),
        LEAD,
        "carrier",
        1280,
        720,
        True,
        (TARGET.profile_id,),
        "full_asset",
        "full_required_asset",
        True,
        True,
        True,
        expected_file_checksum=checksum,
    )
    author.approve_and_resolve(old, target=TARGET, references=(review,))
    args = (packages, author, current, TARGET, {LEAD: (path, checksum, 1280, 720, "ship")}, 24)
    result = discover(*args)
    assert result.history[LEAD][0].source == OLD
    assert result.roles[LEAD] == ReferenceRole.PRIMARY_IDENTITY
    assert not author.review_file(SHOT).exists()
    author.review_file(OLD).write_text("{}")
    assert LEAD in discover(*args).issues
    path.write_bytes(b"changed")
    with pytest.raises(GovernedReferenceSuitabilityAuthoringError, match="changed"):
        author.save_review(old, target=TARGET, references=(review,))
