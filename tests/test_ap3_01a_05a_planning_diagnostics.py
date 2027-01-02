"""Offline CAP discovery must explain its blocker without changing planning data."""

import pytest

from vscs.application.caps.authoritative_shot_text import ShotTextAuthorityError
from vscs.application.caps.context_preparation import assert_unique_planning_ownership


def test_missing_episode_plan_points_to_planner_without_writing(tmp_path):
    with pytest.raises(ShotTextAuthorityError, match="Missing planning file") as error:
        assert_unique_planning_ownership(tmp_path)
    assert "Episode Planner" in str(error.value)
    assert "episode_plans.json" in str(error.value)
    assert not (tmp_path / "planning").exists()


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"{", "line 1, column 2"),
        (b"\xff", "Invalid UTF-8"),
        (b'{"episodes":{}}', "Expected a list under 'episodes'"),
        (b'{"episodes":[{}]}', "Invalid episode_id"),
        (b'{"episodes":[{"episode_id":" "}]}', "Invalid episode_id"),
        (b'{"episodes":[{"episode_id":"A"},{"episode_id":"A"}]}', "Duplicate episode_id"),
    ],
)
def test_invalid_plan_identifies_failure_and_keeps_bytes(tmp_path, content, reason):
    path = tmp_path / "planning" / "episode_plans.json"
    path.parent.mkdir()
    path.write_bytes(content)
    with pytest.raises(ShotTextAuthorityError) as error:
        assert_unique_planning_ownership(tmp_path)
    assert reason in str(error.value)
    assert path.name in str(error.value)
    assert path.read_bytes() == content


def test_unreadable_plan_is_distinct_from_missing(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError(13, "Access denied")

    monkeypatch.setattr(type(tmp_path), "read_text", denied)
    with pytest.raises(ShotTextAuthorityError, match="Access denied"):
        assert_unique_planning_ownership(tmp_path)
