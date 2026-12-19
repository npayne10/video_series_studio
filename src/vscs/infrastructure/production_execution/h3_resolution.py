"""AP2-RES-01 bounded H3 native-to-governed spatial resolution authority."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import ClassVar


class H3ResolutionError(ValueError):
    """Unqualified native canvas or incompatible governed spatial target."""


@dataclass(frozen=True, slots=True)
class H3ResolutionPlan:
    """Pin the observed baseline, not an extrapolated selector formula.

    Only the previously observed 0.20 MP selector configuration is qualified
    statically. Actual decoded dimensions still require independent observation.
    Fit the whole native raster within the governed widescreen target, with
    symmetric chroma-aligned neutral black padding; no crop or anisotropic fill.
    """

    target_width: int
    target_height: int
    native_width: ClassVar[int] = 608
    native_height: ClassVar[int] = 352
    policy: ClassVar[str] = "h3-baseline-020mp-fit-pad-v1"

    def __post_init__(self) -> None:
        if (
            type(self.target_width) is not int
            or type(self.target_height) is not int
            or self.target_width <= 0
            or self.target_height <= 0
            or self.target_width % 2
            or self.target_height % 2
            or self.target_width * 9 != self.target_height * 16
        ):
            raise H3ResolutionError(
                "H3 baseline requires an explicit positive even 16:9 governed output. "
                "Qualify another resolution policy before using a different aspect ratio."
            )
        if self.fit_width <= 0 or self.fit_width > self.target_width:
            raise H3ResolutionError("H3 output is too small for a chroma-aligned fitted raster")

    @property
    def fit_width(self) -> int:
        # The known native raster is slightly narrower than 16:9. Round the
        # fitted width to the nearest value allowing two equal even side pads.
        desired = Fraction(self.native_width * self.target_height, self.native_height)
        return self.target_width - 4 * round((self.target_width - desired) / 4)

    @property
    def pad_left(self) -> int:
        return (self.target_width - self.fit_width) // 2

    @property
    def spatial_filter(self) -> str:
        return (
            f"scale={self.fit_width}:{self.target_height}:flags=lanczos,"
            f"pad={self.target_width}:{self.target_height}:{self.pad_left}:0:color=black,"
            "setsar=1"
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy,
            "native_width_expected": self.native_width,
            "native_height_expected": self.native_height,
            "target_width": self.target_width,
            "target_height": self.target_height,
            "fitted_width": self.fit_width,
            "fitted_height": self.target_height,
            "pad_left": self.pad_left,
            "pad_right": self.pad_left,
            "selector": self.selector_inputs(),
            "spatial_filter": self.spatial_filter,
            "native_dimensions_evidence": "historical-observation; verify decoded output",
        }

    @staticmethod
    def selector_inputs() -> dict[str, object]:
        return {"aspect_ratio": "16:9 (Widescreen)", "megapixels": 0.2, "multiple": 32}
