"""Offline wide orbital composition proxies. Never infer depth or redraw an asset."""

from __future__ import annotations

from itertools import groupby

from PIL import Image, ImageFilter

TRACK_POLICY = "h3-wide-orbital-parallel-track-v1"
TRACK_FRAMES = (0, 96, 192, 288, 359)
Box = tuple[int, int, int, int]


def measure(image: Image.Image) -> tuple[Box, Box]:
    """Conservative silhouette estimates on dark space. Coordinates are half-open."""
    if image.size != (608, 352) or image.mode != "RGB":
        raise ValueError("Tracking requires the reviewed 608 by 352 RGB canvas")
    mask = image.convert("L").point([0] * 16 + [255] * 240).filter(ImageFilter.MedianFilter(3))
    # Remove isolated stars. Require separate horizontal footprints, even near the bow.
    columns = mask.resize((image.width, 1), Image.Resampling.BOX).tobytes()
    regions = []
    for active, group in groupby(range(image.width), lambda x: columns[x] >= 3):
        indexes = list(group)
        if active and len(indexes) >= 3:
            regions.append((indexes[0], indexes[-1] + 1))
    if len(regions) != 2:
        raise ValueError("Cannot isolate exactly two separate silhouettes on dark space")
    boxes: list[Box] = []
    for left, right in regions:
        band = mask.crop((left, 0, right, image.height))
        rows = band.resize((1, image.height), Image.Resampling.BOX).tobytes()
        occupied = [i for i, level in enumerate(rows) if level >= 3]
        bounds = (left, occupied[0], right, occupied[-1] + 1) if occupied else None
        if not bounds or min(left, bounds[1], image.width - right, image.height - bounds[3]) < 4:
            raise ValueError("Opening or projected silhouette reaches the safety margin")
        boxes.append((left, bounds[1], right, bounds[3]))
    hull, disc = boxes
    w, h = disc[2] - disc[0], disc[3] - disc[1]
    if not (
        2 * (hull[3] - hull[1]) < hull[2] - hull[0]
        and hull[2] - hull[0] >= 180
        and 32 <= w <= 160
        and 0.85 * h <= w <= 1.15 * h
        and disc[0] - hull[2] >= 6
        and disc[0] >= image.width // 2
        and hull[0] + hull[2] < image.width
    ):
        raise ValueError("Expected a wide left hull and a separate distant right disc")
    return hull, disc


def tracking_guides(native: Image.Image) -> list[tuple[int, Image.Image, dict[str, object]]]:
    """Suggest a small parallel advance with constant scale and a closing hold."""
    hull, disc = measure(native)
    advance = min(9, (disc[0] - hull[2] - 6) // 2)
    if advance < 3:
        raise ValueError("Insufficient clear space for a bounded tracking proposal")
    # Translate a rigid strip through a dark gap. Reject bright seams instead of
    # erasing another object. No zoom, reflection, inpainting or change of pose.
    edge = hull[2] + 3
    if max(native.crop((edge, 0, edge + advance, native.height)).convert("L").tobytes()) > 40:
        raise ValueError("Tracking corridor contains visible detail")
    top, bottom = hull[1] - 4, hull[3] + 4
    strip = native.crop((0, top, edge, bottom))
    result = []
    for frame in TRACK_FRAMES:
        offset = round(advance * min(frame, 288) / 288)
        image = native.copy()
        if offset:
            image.paste((0, 0, 0), (0, top, offset, bottom))
            image.paste(strip, (offset, top))
        ship, planet = measure(image)
        if ship != (hull[0] + offset, hull[1], hull[2] + offset, hull[3]) or planet != disc:
            raise ValueError("Guide changes estimated scale, position or coverage")
        metrics: dict[str, object] = {
            "frame": frame,
            "hull_box": ship,
            "planet_box": planet,
            "advance_px": offset,
            "gap_px": planet[0] - ship[2],
        }
        result.append((frame, image, metrics))
    return result
