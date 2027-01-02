"""Camera height is a distance from a named datum, independent of framing angle."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from enum import StrEnum


class CameraHeightFrame(StrEnum):
    GROUND = "ground"
    SHIP_RELATIVE = "ship_relative"
    ENVIRONMENT_RELATIVE = "environment_relative"

    @property
    def label(self) -> str:
        return {
            self.GROUND: "Ground / floor",
            self.SHIP_RELATIVE: "Ship centre",
            self.ENVIRONMENT_RELATIVE: "Environment datum",
        }[self]

    @property
    def minimum(self) -> float:
        return 0.05 if self is self.GROUND else 0.0


def height_frame(payload: Mapping[str, object]) -> CameraHeightFrame:
    """Only upgrade an explicit legacy datum. Never infer a frame from zero or a ship name."""
    if "camera_height_frame" in payload:
        return CameraHeightFrame(str(payload["camera_height_frame"]))
    notes = str(payload.get("continuity_notes", "")).casefold()
    declarations = re.findall(
        r"(?:^|[.!?]\s+)camera height uses (?:a |an |the )?(ship[- ]cent(?:ered|red) framing datum|environment[- ]relative datum)(?=[.,;]|$)",
        " ".join(notes.split()),
    )
    if len(declarations) == 1:
        return (
            CameraHeightFrame.SHIP_RELATIVE
            if declarations[0].startswith("ship")
            else CameraHeightFrame.ENVIRONMENT_RELATIVE
        )
    return CameraHeightFrame.GROUND


def checked_height(value: object, frame: CameraHeightFrame) -> float:
    frame = CameraHeightFrame(frame)
    if (
        isinstance(value, bool)
        or not isinstance(value, (float, int))
        or not frame.minimum <= value <= 100.0
        or not math.isfinite(value)
    ):
        raise ValueError(
            f"Camera height for {frame.label} must be between {frame.minimum:g} m and 100 m."
        )
    return round(float(value), 3)


def relative_height_text(camera: Mapping[str, object]) -> str:
    frame = height_frame(camera)
    if frame is CameraHeightFrame.GROUND:
        return ""
    height = checked_height(camera.get("camera_height_m"), frame)
    datum = (
        "the ship centre" if frame is CameraHeightFrame.SHIP_RELATIVE else "the environment datum"
    )
    return f"at {datum} level" if height == 0 else f"{height:g} m above {datum}"
