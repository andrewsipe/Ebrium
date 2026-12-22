"""Font measurement data models."""

from collections.abc import Sequence
from typing import Optional


class FontMeasures:
    def __init__(self, path: str, upm: int):
        self.path = path
        self.upm = upm
        self.family_name: str = "Unknown"

        # Measured geometry
        self.min_y: Optional[int] = None
        self.max_y: Optional[int] = None
        self.cap_height: Optional[int] = None
        self.cap_optical: Optional[int] = None
        self.x_height: Optional[int] = None
        self.ascender_max: Optional[int] = None
        self.descender_min: Optional[int] = None
        # Tallest accented capital yMax (hard typo-ascender floor). None if unmeasured.
        self.accented_cap_max: Optional[int] = None
        # True when no accented-cap sample existed; estimate was used / needs re-check.
        self.accented_cap_missing: bool = False

        # Horizontal metrics (for uniwidth detection)
        self.advance_widths: Optional[dict[int, int]] = None

        # Detection flags (set during measurement)
        self.is_ornament: bool = False  # pictures, not letters, so there is nothing to plan
        self.is_uniwidth: bool = False
        # Report-only: typo span exceeded the configured letter-height floor
        self.span_exceeded_target: bool = False

        # Variable fonts: cmap ink across the axis poles (default excluded), and whether the design already varies
        # the line box (MVAR hasc/hdsc/hlgp) or the clipping box (hcla/hcld). None / False for a static font.
        self.pole_min_y: Optional[int] = None
        self.pole_max_y: Optional[int] = None
        self.line_box_moves: bool = False
        self.clip_moves: bool = False

        # Computed targets
        self.target_typo_asc: Optional[int] = None
        self.target_typo_desc: Optional[int] = None
        self.target_win_asc: Optional[int] = None
        self.target_win_desc: Optional[int] = None
        self.target_line_gap: Optional[int] = 0  # None keeps the gaps the file has

        # Family context (for status reporting)
        self.family_upm_majority: Optional[int] = None


def full_alphabets(fonts: Sequence[FontMeasures]) -> list[FontMeasures]:
    """The fonts that may shape the family's box, or all of them when none qualify.

    Accented capitals are the sign of a full alphabet. Files of fractions, swashes or pictures rarely have them.
    """
    return [fm for fm in fonts if not fm.accented_cap_missing] or list(fonts)
