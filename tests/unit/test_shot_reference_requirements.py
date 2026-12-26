"""Shot-scoped proportional demand and current approved reference coverage."""

from unittest.mock import MagicMock

import pytest

from vscs.application.caps.asset_criticality import (
    AssetCriticality,
    AssetShotEvidence,
    AssetUsage,
    assess_asset_criticality,
)
from vscs.application.caps.production_criticality import ProductionCriticalitySnapshot
from vscs.application.caps.reference_library import ReferenceLibraryStore
from vscs.application.caps.shot_reference_requirements import (
    ApprovedCoverage,
    ReferenceAction,
    ViewRequest,
    build_requirements,
    read_approved_coverage,
)
from vscs.domain.caps import CanonicalReferenceStatus, CanonicalReferenceType
from vscs.domain.caps.production_contract import (
    CanonicalReferenceFamily,
    CanonicalReferenceLifecycle,
    CanonicalReferenceOrigin,
    CanonicalReferenceView,
)
from vscs.domain.caps.reference_library import ReferenceLibraryEntry, ReferenceLibrarySnapshot

VIEW = CanonicalReferenceView
ACTION = "From a three-quarter front-left view, the camera approaches the console."


def assessment(asset, shot, usage, visible):
    evidence = AssetShotEvidence(
        asset, "story", "scene", shot, "review", "revision", usage=usage, visible=visible
    )
    return assess_asset_criticality(
        asset_id=asset, scope_id="scope", evidence=(evidence,), expected_shot_ids=(shot,)
    )


def snapshot():
    assessments = (
        assessment("console", "shot", AssetUsage.PRIMARY, True),
        assessment("bay", "shot", AssetUsage.PRIMARY, True),
        assessment("workstation", "shot", AssetUsage.SECONDARY, True),
        assessment("ship", "shot", AssetUsage.CONTEXT_ONLY, False),
        assessment("camera", "shot", AssetUsage.CONTEXT_ONLY, False),
        assessment("background", "shot", AssetUsage.INCIDENTAL, True),
        assessment("unknown", "shot", AssetUsage.UNKNOWN, None),
    )
    return ProductionCriticalitySnapshot(
        "story",
        "episode",
        assessments,
        (),
        "fingerprint",
        shot_context=(("shot", (("required_action", ACTION),)),),
    )


def test_proportional_requirements():
    original = snapshot()
    coverage = (ApprovedCoverage("console", "master", VIEW.MASTER, "hash", "1"),)
    result = build_requirements(original, original.assessments, coverage)
    actions = {(item.asset_id, item.view): item.action for item in result}
    assert actions[("console", VIEW.MASTER)] is ReferenceAction.REUSE
    assert actions[("bay", VIEW.MASTER)] is ReferenceAction.REQUIRED
    assert actions[("workstation", VIEW.MASTER)] is ReferenceAction.REQUIRED
    assert actions[("ship", None)] is ReferenceAction.NONE
    assert actions[("camera", None)] is ReferenceAction.NONE
    assert actions[("background", VIEW.MASTER)] is ReferenceAction.OPTIONAL
    assert actions[("unknown", None)] is ReferenceAction.REVIEW
    assert actions[("console", None)] is ReferenceAction.REVIEW


def request(asset="console", view=VIEW.PRIMARY_THREE_QUARTER, orientation="front-left"):
    return ViewRequest(
        asset, "shot", view, "required_action", ACTION, "operator", "Shot target", orientation
    )


def test_generic_three_quarter_does_not_prove_direction():
    original = snapshot()
    coverage = (
        ApprovedCoverage("console", "master", VIEW.MASTER, "hash", "1"),
        ApprovedCoverage("console", "three-quarter", VIEW.PRIMARY_THREE_QUARTER, "hash", "1"),
    )
    result = build_requirements(original, original.assessments, coverage, (request(),))
    view = next(item for item in result if item.view is VIEW.PRIMARY_THREE_QUARTER)
    assert view.action is ReferenceAction.REVIEW
    assert view.reference_ids == ("three-quarter",)
    assert view.orientation == "front-left"


@pytest.mark.parametrize("asset", ["ship", "unknown", "unbound"])
def test_reject_invalid_view_scope(asset):
    original = snapshot()
    with pytest.raises(ValueError):
        build_requirements(original, original.assessments, (), (request(asset),))


def test_missing_shot_not_erased():
    original = snapshot()
    evidence = original.assessments[0].shots[0].evidence
    aggregate = assess_asset_criticality(
        asset_id="console",
        scope_id="scope",
        evidence=evidence,
        expected_shot_ids=("shot", "missing"),
    )
    result = build_requirements(original, (aggregate,), ())
    assert any(
        item.shot_id == "missing" and item.action is ReferenceAction.REVIEW for item in result
    )
    assert aggregate.highest_evidenced_class is AssetCriticality.FEATURED


def test_current_library_coverage_and_stale_lineage(tmp_path):
    master = ReferenceLibraryEntry(
        reference_record_id=1,
        asset_id="console",
        reference_id="master",
        family=CanonicalReferenceFamily.MASTER,
        view=VIEW.MASTER,
        origin=CanonicalReferenceOrigin.CHATGPT_MASTER,
        lifecycle=CanonicalReferenceLifecycle.LOCKED,
        approved_by="operator",
    )
    derived = ReferenceLibraryEntry(
        reference_record_id=2,
        asset_id="console",
        reference_id="front",
        family=CanonicalReferenceFamily.PRODUCTION_VIEW,
        view=VIEW.FRONT,
        origin=CanonicalReferenceOrigin.VSCS_DERIVED,
        lifecycle=CanonicalReferenceLifecycle.APPROVED,
        parent_reference_id="master",
        source_master_version="1",
        approved_by="operator",
    )
    store = ReferenceLibraryStore(tmp_path)
    store.save(ReferenceLibrarySnapshot(entries=(master, derived)))
    refs = MagicMock()
    refs.caps.get.return_value.id = 9
    records = {}
    for record_id, filename in ((1, "master.png"), (2, "front.png")):
        path = tmp_path / filename
        path.write_bytes(b"reference image")
        record = MagicMock(
            cap_id=9,
            status=CanonicalReferenceStatus.APPROVED,
            reference_type=CanonicalReferenceType.IMAGE,
            locked=True,
            approved_by="operator",
            version="1",
            file_path=path,
        )
        records[record_id] = record
    refs.get.side_effect = records.__getitem__
    before = store.path.read_bytes()
    coverage, warnings = read_approved_coverage(tmp_path, refs, ("console",))
    assert {item.view for item in coverage} == {VIEW.MASTER, VIEW.FRONT}
    assert not warnings
    records[1].version = "2"
    coverage, warnings = read_approved_coverage(tmp_path, refs, ("console",))
    assert [item.view for item in coverage] == [VIEW.MASTER]
    assert warnings
    records[1].file_path.unlink()
    coverage, warnings = read_approved_coverage(tmp_path, refs, ("console",))
    assert not coverage and warnings
    assert store.path.read_bytes() == before
    refs.approve.assert_not_called()
