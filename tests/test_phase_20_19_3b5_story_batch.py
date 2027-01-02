"""Project Story authority and batch CAP proposal protection."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from vscs.application.caps.story_batch import StoryBatchError, StoryCAPBatchService
from vscs.application.story.lifecycle import StorySourceType, StoryStatus


def _story(status=StoryStatus.APPROVED, description="A control room and vessel"):
    return SimpleNamespace(
        story_id="STORY-001",
        title="The Quiet Console",
        status=status,
        description=description,
    )


def test_batch_refuses_unapproved_or_missing_stories():
    stories = Mock()
    generator = Mock()
    service = StoryCAPBatchService(stories, generator)
    for story in (None, _story(StoryStatus.DRAFT)):
        stories.story.return_value = story
        with pytest.raises(StoryBatchError, match="Approved or Locked"):
            service.preview("STORY-001", ("CAP-LOC-001",))
    generator.propose.assert_not_called()


def test_batch_deduplicates_and_skips_existing_specifications():
    stories = Mock()
    stories.story.return_value = _story()
    generator = Mock()
    generator.specifications.get.side_effect = lambda asset_id: (
        object() if asset_id == "CAP-LOC-001" else None
    )
    generator.propose.return_value = Mock()
    batch = StoryCAPBatchService(stories, generator).preview(
        "STORY-001", ("CAP-LOC-001", "cap-prp-001", "CAP-PRP-001")
    )
    assert len(batch.candidates) == 1
    assert batch.candidates[0].asset_id == "CAP-PRP-001"
    assert len(batch.candidates[0].story_fingerprint) == 64
    assert len(batch.skipped) == 1
    generator.propose.assert_called_once_with("CAP-PRP-001", "A control room and vessel")
    generator.specifications.save_draft.assert_not_called()


def test_empty_approved_story_description_fails_closed():
    stories = Mock()
    stories.story.return_value = _story(description="")
    generator = Mock()
    with pytest.raises(StoryBatchError, match="description is empty"):
        StoryCAPBatchService(stories, generator).preview("STORY-001", ("CAP-LOC-001",))
    generator.propose.assert_not_called()


def test_locked_story_may_be_previewed_without_writes():
    stories = Mock()
    stories.story.return_value = _story(status=StoryStatus.LOCKED)
    generator = Mock()
    generator.specifications.get.return_value = None
    generator.propose.return_value = Mock()
    result = StoryCAPBatchService(stories, generator).preview("STORY-001", ("CAP-LOC-001",))
    assert len(result.candidates) == 1
    generator.specifications.save_draft.assert_not_called()


def test_full_story_source_is_read_and_fingerprinted_for_cap_cache(tmp_path):
    source = tmp_path / "blue_signal.txt"
    source.write_text("The dial's outermost surface stays below the shelf plane.", encoding="utf-8")
    story = _story()
    story.source_type = StorySourceType.PLAIN_TEXT
    story.source_path = str(source)
    stories = Mock()
    stories.story.return_value = story
    batch = StoryCAPBatchService(stories, Mock())

    before = batch.current_story_fingerprint("STORY-001")
    assert "outermost surface" in batch.approved_source_text("STORY-001")
    assert "outermost surface" in batch.approved_story_context("STORY-001")

    source.write_text("The dial is visibly raised above the shelf plane.", encoding="utf-8")
    after = batch.current_story_fingerprint("STORY-001")
    assert after != before
    assert "visibly raised" in batch.approved_story_context("STORY-001")

    source.unlink()
    with pytest.raises(StoryBatchError, match="source cannot be read"):
        batch.current_story_fingerprint("STORY-001")


@pytest.mark.parametrize("status", [StoryStatus.APPROVED, StoryStatus.LOCKED])
def test_source_only_story_supplies_grounded_prose_without_retyping(tmp_path, status):
    source = tmp_path / "perimeter.md"
    source.write_text("Xorix fills the view.", encoding="utf-8")
    story = _story(status=status, description="  ")
    story.source_path = str(source)
    story.source_type = StorySourceType.MARKDOWN
    stories = Mock()
    stories.story.return_value = story
    service = StoryCAPBatchService(stories, Mock())

    initial = service.current_story_fingerprint(story.story_id)
    assert service.approved_story_context(story.story_id) == (
        "APPROVED STORY SOURCE TEXT:\nXorix fills the view."
    )
    assert story.description == "  "
    source.write_text("Xorix appears at sunrise.", encoding="utf-8")
    assert service.current_story_fingerprint(story.story_id) != initial

    source.write_text("  ", encoding="utf-8")
    with pytest.raises(StoryBatchError, match="source cannot be read"):
        service.current_story_fingerprint(story.story_id)
    source.unlink()
    with pytest.raises(StoryBatchError, match="source cannot be read"):
        service.current_story_fingerprint(story.story_id)
