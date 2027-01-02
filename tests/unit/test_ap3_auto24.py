"""Qualification without provider calls or production writes."""

import itertools

import pytest
from PIL import Image, ImageDraw

from vscs.infrastructure.production_execution.h3_adaptive_tracking import (
    adaptive_guides,
    compare_motion,
    legacy_offset,
    offset_at,
    projected_offset,
    validate_continuous_close,
)


def scene(y: int = 65) -> Image.Image:
    im = Image.new("RGB", (608, 352))
    pen = ImageDraw.Draw(im)
    pen.polygon([(15, 164), (360, 164), (418, 200), (360, 234), (15, 234)], fill="grey")
    pen.rectangle((80, 183, 95, 209), fill="white")
    pen.ellipse((436, y, 544, y + 108), fill="skyblue")
    return im


def test_swept_clearance():
    im = scene()
    guides = adaptive_guides(im)
    assert guides[0][1].tobytes() == im.tobytes()
    assert [i for i, _, _ in guides] == [0, 96, 192, 288, 359]
    assert guides[-1][1].tobytes() != guides[-2][1].tobytes()
    old = adaptive_guides(im, legacy=True)
    assert old[-1][1].tobytes() == old[-2][1].tobytes() == guides[-1][1].tobytes()
    distance = guides[-1][-1]["advance_px"]
    assert distance > 30
    for frame, image, m in guides:
        x = m["advance_px"]
        assert x == offset_at(frame, distance)
        assert image.crop((436, 65, 545, 174)).tobytes() == im.crop((436, 65, 545, 174)).tobytes()
        assert (
            image.crop((15 + x, 164, 360 + x, 235)).tobytes()
            == im.crop((15, 164, 360, 235)).tobytes()
        )
    assert all(0 <= offset_at(i + 1, distance) - offset_at(i, distance) <= 1 for i in range(359))


def test_blocked_corridor():
    with pytest.raises(ValueError, match="safe travel"):
        adaptive_guides(scene(145))


def test_motion_screen():
    im = scene()

    def sample(x):
        shifted = Image.new("RGB", im.size)
        shifted.paste(im.crop((0, 0, 420, 352)), (x, 0))
        shifted.paste(im.crop((430, 0, 608, 174)), (430, 0))
        frame = Image.new("RGB", (256, 144))
        frame.paste(shifted.resize((248, 144)), (4, 0))
        return frame.tobytes()

    assert "weak motion" in compare_motion((sample(0),) * 360, 44)
    frames = tuple(sample(offset_at(i, 44)) for i in range(360))
    assert "Within screening" in compare_motion(frames, 44)
    frozen = frames[:288] + (frames[288],) * 72
    assert "Possible stationary" in compare_motion(frozen, 44)
    assert "Possible stationary" in compare_motion(
        frames[:96] + (frames[96],) * 72 + frames[168:], 44
    )
    old = tuple(sample(legacy_offset(i, 44)) for i in range(360))
    assert "Within screening" in compare_motion(old, 44, continuous=False)
    assert "Possible stationary" in compare_motion(old, 44)
    assert "drift" in compare_motion((*frames[:160], frames[0], *frames[161:]), 44)


def test_preview(qtbot):
    from vscs.presentation.widgets.h3_trajectory_review_dialog import TrackPreview

    panel = TrackPreview([15, 164, 418, 234], [436, 65, 544, 173], 44)
    qtbot.addWidget(panel)
    panel.start()
    assert panel.timer.isActive()
    panel.timer.stop()
    panel.slider.setValue(359)
    assert "44.00/44" in panel.caption.text()
    assert "continuous approach" in panel.caption.text()
    panel.slider.setValue(288)
    assert "closing hold" not in panel.caption.text()


def test_continuous_path():
    assert [offset_at(i, 44) for i in (0, 96, 192, 288, 359)] == [0, 13, 26, 37, 44]
    for travel in range(24, 56):
        positions = [projected_offset(i, travel) for i in range(360)]
        assert positions[0] == 0 and positions[-1] == travel
        assert all(a < b for a, b in itertools.pairwise(positions))
        assert positions[-1] - positions[-2] < positions[1]
    validate_continuous_close("Hold the composition. Continue without stopping.")


@pytest.mark.parametrize(
    "instruction",
    ["Hold position", "The ship stops", "Come to a full stop", "The carrier remains stationary"],
)
def test_conflicting_close(instruction):
    with pytest.raises(ValueError, match="position hold"):
        validate_continuous_close(instruction)
