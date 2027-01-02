"""AP3-AUTO-24. Project a parallel track against a distant orbital background."""

from __future__ import annotations

import re
from statistics import median

from PIL import Image, ImageChops, ImageFilter

from .h3_tracking_guides import TRACK_FRAMES, measure

LEGACY_ADAPTIVE = "h3-orbital-adaptive-track-v1"
ADAPTIVE = "h3-orbital-adaptive-track-v2"


def validate_continuous_close(prompt: str) -> None:
    """The orbital contract already establishes direction and a composition hold."""
    text = " ".join(prompt.casefold().split())
    text = re.sub(
        r"\b(?:(?:do not|never|no) stop|without stopping|without a full stop)\b", "", text
    )
    if re.search(
        r"\b(?:stops?|stopping|stopped|halts?|standstill|holds? (?:its |the |their )?position|(?:remain|remains|become|becomes|stay|stays) (?:completely )?(?:stationary|motionless)|freeze frame)\b",
        text,
    ):
        raise ValueError(
            "Explicit stop or position hold conflicts with continuous tracking. Review the governed closing instructions."
        )


def projected_offset(frame: int, travel: int) -> float:
    """Continuous residual travel at 24 fps. Match the speed at the ease boundary."""
    if not 0 <= frame <= 359 or travel <= 0:
        raise ValueError("Invalid orbital tracking frame or travel")
    speed = 26 / 192
    if frame <= 192:
        return travel * (speed * frame) / 44
    # Smooth deceleration with a positive terminal velocity.
    u = (frame - 192) / 167
    return travel * (26 + speed * 167 * u + (18 - speed * 167) * u * u) / 44


def offset_at(frame: int, travel: int) -> int:
    return round(projected_offset(frame, travel))


def legacy_offset(frame: int, travel: int) -> int:
    # Constant velocity through the first two intervals, ease into the hold.
    t = min(frame, 288) / 288
    return round(travel * (1.2 * t if t <= 2 / 3 else 1 - 1.8 * (1 - t) ** 2))


def adaptive_guides(
    native: Image.Image, *, legacy: bool = False
) -> list[tuple[int, Image.Image, dict[str, object]]]:
    hull, disc = measure(native)
    width = hull[2] - hull[0]
    seconds = (TRACK_FRAMES[-1] + 1) / 24
    # Projected residual velocity after camera tracking, in hull lengths/s.
    target = round(
        min(0.09 * native.width, (0.009 * width * 12 if legacy else 0.0072 * width * seconds))
    )
    minimum = max(24, round(width * 0.065))
    # Keep the centre left of mid-frame. At orbital distance, treat the
    # background as effectively fixed. Never assume a physical distance.
    cap = min(target, (608 - hull[0] - hull[2] - 1) // 2, 604 - hull[2])
    grey = native.convert("L")
    mask = grey.point([0] * 10 + [255] * 246).filter(ImageFilter.MedianFilter(3))
    left, top, right, bottom = hull
    region = (0, max(0, top - 12), right + 5, min(352, bottom + 12))
    moving = Image.new("L", native.size)
    moving.paste(mask.crop(region), region)
    moving = moving.filter(ImageFilter.MaxFilter(5))
    # Fill dark hull interiors while retaining the bow profile on each row.
    for y in range(native.height):
        bounds = moving.crop((0, y, 608, y + 1)).getbbox()
        if bounds:
            moving.paste(255, (bounds[0], y, bounds[2], y + 1))
    background = ImageChops.subtract(
        grey.point([0] * 16 + [255] * 240).filter(ImageFilter.MedianFilter(3)), moving
    )
    protected = background.filter(ImageFilter.MaxFilter(13))
    base = native.copy()
    base.paste((0, 0, 0), mask=moving)
    safe = 0
    for x in range(1, cap + 1):
        test = Image.new("L", native.size)
        test.paste(moving, (x, 0))
        if ImageChops.multiply(test, protected).getbbox():
            break
        safe = x
    if safe < minimum:
        raise ValueError(
            f"Only {safe}px safe travel, need {minimum}px. Review a wider opening with more separation."
        )
    result = []
    previous = -1
    for frame in TRACK_FRAMES:
        dx = legacy_offset(frame, safe) if legacy else offset_at(frame, safe)
        still = base.copy()
        still.paste(native, (dx, 0), moving)
        metrics: dict[str, object] = {
            "frame": frame,
            "hull_box": (left + dx, top, right + dx, bottom),
            "planet_box": disc,
            "advance_px": dx,
            "horizontal_box_gap_px": disc[0] - right - dx,
            "clearance_floor_px": 6,
            "minimum_px": minimum,
            "target_px": target,
            "travel_px": safe,
            "projection": "parallel camera, residual rightward hull motion, distant background at infinity",
        }
        if not legacy:
            metrics["closing_behaviour"] = "continuous_decelerating_track"
            if dx <= previous:
                raise ValueError("Unintended stationary interval in tracking guides")
        previous = dx
        result.append((frame, still, metrics))
    return result


def stationary_interval(values: list[float]) -> str:
    # 256-wide screening yields ~2.45 native px per horizontal sample.
    # Use short medians to suppress jitter around a single quantisation boundary.
    for start in range(len(values) - 71):
        stop = start + 72
        first = median(values[start : start + 5])
        last = median(values[stop - 5 : stop])
        if last - first < 1.2:
            return f"Possible stationary or reversed interval {start}-{stop - 1} ({start / 24:.2f}-{(stop - 1) / 24:.2f}s). "
    return ""


def compare_motion(frames: tuple[bytes, ...], travel: int, *, continuous: bool = True) -> str:
    """Estimate rigid hull displacement by matching the opening in the padded delivery."""
    if len(frames) != 360:
        return "Motion comparison unavailable for this duration."

    def canvas(raw: bytes) -> Image.Image:
        return Image.frombytes("RGB", (256, 144), raw).convert("L").crop((4, 0, 252, 144))

    first = canvas(frames[0])
    try:
        hull, _ = measure(first.resize((608, 352)).convert("RGB"))
    except ValueError:
        return "Opening silhouettes uncertain. Inspect motion manually."
    left, t, r, b = hull
    box = (
        round(left * 248 / 608) + 4,
        round(t * 144 / 352),
        round(r * 248 / 608) - 6,
        round(b * 144 / 352),
    )
    patch = first.crop(box)
    values = []
    for i, raw in enumerate(frames):
        im = canvas(raw)

        def error(x: int, im: Image.Image = im) -> float:
            candidate = im.crop((box[0] + x, box[1], box[2] + x, box[3]))
            hist = ImageChops.difference(candidate, patch).histogram()
            return sum(j * n for j, n in enumerate(hist)) / (patch.width * patch.height)

        score, x = min((error(x), x) for x in range(-6, 33))
        if score > 22:
            return f"Hull match uncertain at frame {i}. Inspect manually."
        values.append(x * 608 / 248)
    if continuous:
        end = round(median(values[-5:]))
        drift = max(abs(x - projected_offset(i, travel)) for i, x in enumerate(values))
        closing = median(values[-5:]) - median(values[286:291])
        planned = travel - offset_at(288, travel)
        warning = stationary_interval(values)
        flag = (
            "Check weak motion"
            if end < travel * 0.7
            else "Check drift"
            if drift > 6
            else "Check closing travel"
            if closing < planned * 0.5
            else "Inspect interval"
            if warning
            else "Within screening tolerance"
        )
        return f"{warning}{flag}. Estimated hull {end}/{travel} native px, closing travel {closing:.1f}/{planned}px, max deviation {drift:.1f}px. Confirm visually."
    end = round(median(values[288:]))
    drift = max(abs(x - legacy_offset(i, travel)) for i, x in enumerate(values))
    hold = max(values[288:]) - min(values[288:])
    flag = (
        "Check weak motion"
        if end < max(24, travel * 0.7)
        else "Check drift"
        if drift > 6 or hold > 5
        else "Within screening tolerance"
    )
    return f"{flag}. Estimated hull {end}/{travel} native px, max deviation {drift:.1f}px, hold range {hold:.1f}px. Confirm visually."
