"""Font measurement functions for extracting metrics from font files."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from fontTools.ttLib import TTFont

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import get_console

from . import config
from . import font_io
from . import models
from .ornaments import is_ornament_font

console = get_console()


# Import constants from config
CAP_HEIGHT_GLYPHS = config.CAP_HEIGHT_GLYPHS
U_LOWER_X = config.U_LOWER_X
UPPER_A = config.UPPER_A
UPPER_Z = config.UPPER_Z
LOWERCASE_XHEIGHT_SAMPLES = config.LOWERCASE_XHEIGHT_SAMPLES
UPPERCASE_CAPHEIGHT_SAMPLES = config.UPPERCASE_CAPHEIGHT_SAMPLES
LOWER_ASCENDER_CODEPOINTS = config.LOWER_ASCENDER_CODEPOINTS
LOWER_DESCENDER_CODEPOINTS = config.LOWER_DESCENDER_CODEPOINTS
ACCENTED_CAP_CODEPOINTS = config.ACCENTED_CAP_CODEPOINTS
UNIWIDTH_SAMPLE_CODEPOINTS = config.UNIWIDTH_SAMPLE_CODEPOINTS

# Import font I/O functions
_read_ttfont = font_io._read_ttfont
_get_upm = font_io._get_upm
_codepoint_bounds = font_io._codepoint_bounds
_font_overall_bounds = font_io._font_overall_bounds
_glyph_advance_widths = font_io._glyph_advance_widths

FontMeasures = models.FontMeasures


def _os2_height(font: TTFont, field: str) -> Optional[int]:
    """Stored OS/2 height, used only when the glyphs cannot be measured."""
    try:
        os2 = font["OS/2"]
        value = int(getattr(os2, field, 0) or 0)
        if value > 0:
            return value
    except Exception:
        pass
    return None


def _cap_height(font: TTFont) -> Optional[int]:
    """Cap height from the uppercase outlines, then OS/2 if those glyphs are absent."""
    measured = _get_cap_height_from_glyphs_robust(font)
    if measured is not None:
        return measured[0]
    return _os2_height(font, "sCapHeight")


def _cap_height_optical(font: TTFont) -> Optional[int]:
    """Estimate optical cap height using median yMax across A–Z."""
    ymax_values: list[int] = []
    for cp in range(UPPER_A, UPPER_Z + 1):
        b = _codepoint_bounds(font, cp)
        if not b:
            continue
        ymax_values.append(int(round(b[3])))
    if len(ymax_values) < 3:
        return _cap_height(font)
    ymax_values.sort()
    n = len(ymax_values)
    if n % 2 == 1:
        return ymax_values[n // 2]
    return int(round((ymax_values[n // 2 - 1] + ymax_values[n // 2]) / 2))


def _ascender_max(font: TTFont) -> Optional[int]:
    """Measure maximum ascender height from lowercase letters (b, d, h, k, l).

    Returns None if fewer than 2 ascenders found (unreliable measurement).
    """
    max_y = None
    count = 0
    for cp in LOWER_ASCENDER_CODEPOINTS:
        b = _codepoint_bounds(font, cp)
        if not b:
            continue
        _, _, _, yMax = b
        count += 1
        if max_y is None or yMax > max_y:
            max_y = yMax
    # Require at least 2 ascenders for reliable measurement
    if max_y is None or count < 2:
        return None
    return int(round(max_y))


def _descender_min(font: TTFont) -> Optional[int]:
    min_y = None
    for cp in LOWER_DESCENDER_CODEPOINTS:
        b = _codepoint_bounds(font, cp)
        if not b:
            continue
        _, yMin, _, _ = b
        if min_y is None or yMin < min_y:
            min_y = yMin
    if min_y is None:
        return None
    return int(round(min_y))


def _accented_cap_max(font: TTFont) -> tuple[Optional[int], bool]:
    """Tallest accented-capital yMax (hard typo-ascender floor).

    Returns (yMax, missing). missing=True when none of the sample glyphs exist.
    """
    max_y = None
    for cp in ACCENTED_CAP_CODEPOINTS:
        b = _codepoint_bounds(font, cp)
        if not b:
            continue
        _, _, _, yMax = b
        if max_y is None or yMax > max_y:
            max_y = yMax
    if max_y is None:
        return None, True
    return int(round(max_y)), False


def _x_height(font: TTFont) -> Optional[int]:
    """x-height from the lowercase outlines, then OS/2 if those glyphs are absent."""
    measured = _get_x_height_from_glyphs_robust(font)
    if measured is not None:
        return measured[0]
    return _os2_height(font, "sxHeight")


def _get_x_height_from_glyphs_robust(font: TTFont) -> Optional[tuple[int, int, int]]:
    """Get x-height by measuring multiple lowercase glyphs (robust sampling).

    Samples multiple lowercase letters to get a more representative x-height,
    using median to ignore outliers (e.g., 'o' with overshoot).

    Returns:
        Tuple of (median, min, max) x-heights, or None if insufficient data
    """
    heights: list[int] = []

    for cp in LOWERCASE_XHEIGHT_SAMPLES:
        b = _codepoint_bounds(font, cp)
        if b:
            heights.append(int(round(b[3])))  # yMax

    if len(heights) < 3:
        # Fallback to single 'x' measurement
        b = _codepoint_bounds(font, U_LOWER_X)
        if b:
            height = int(round(b[3]))
            return (height, height, height)
        return None

    heights.sort()
    n = len(heights)

    # Calculate median
    median = (
        heights[n // 2] if n % 2 == 1 else (heights[n // 2 - 1] + heights[n // 2]) // 2
    )

    return (median, heights[0], heights[-1])


def _get_cap_height_from_glyphs_robust(font: TTFont) -> Optional[tuple[int, int, int]]:
    """Get cap-height by measuring multiple uppercase glyphs (robust sampling).

    Samples multiple uppercase letters to get a more representative cap-height,
    using median to ignore outliers.

    Returns:
        Tuple of (median, min, max) cap-heights, or None if insufficient data
    """
    heights: list[int] = []

    for cp in UPPERCASE_CAPHEIGHT_SAMPLES:
        b = _codepoint_bounds(font, cp)
        if b:
            heights.append(int(round(b[3])))  # yMax

    if len(heights) < 3:
        # Fallback to 'H' or 'I'
        for cp in CAP_HEIGHT_GLYPHS:
            b = _codepoint_bounds(font, cp)
            if b:
                height = int(round(b[3]))
                return (height, height, height)
        return None

    heights.sort()
    n = len(heights)

    # Calculate median
    median = (
        heights[n // 2] if n % 2 == 1 else (heights[n // 2 - 1] + heights[n // 2]) // 2
    )

    return (median, heights[0], heights[-1])


def measure_fonts(filepaths: list[str]) -> list[FontMeasures]:
    """Measure fonts and read their family names. A font that can't be read prints an error and is left out."""
    measures: list[FontMeasures] = []

    with cs.create_progress_bar(console) as progress:
        task = progress.add_task("Measuring fonts...", total=len(filepaths))

        for fp in filepaths:
            progress.console.print(f"[dim]→ {Path(fp).name}[/dim]", end="\r")
            font = None
            try:
                font = _read_ttfont(fp)
            except Exception as e:
                cs.StatusIndicator("error").add_file(
                    fp, filename_only=False
                ).with_explanation(f"failed to open: {e}").emit(console)
                progress.advance(task)
                continue

            try:
                upm = _get_upm(font)
                fm = FontMeasures(fp, upm)

                # Extract family name (prefer name ID 16, fallback to ID 1)
                fam = None
                try:
                    if "name" in font:
                        name_tbl = font["name"]
                        for name_id in (16, 1):
                            rec = name_tbl.getName(name_id, 3, 1, 0x409) or name_tbl.getName(name_id, 1, 0, 0)
                            # Symbol fonts and fonts named in another language have neither record.
                            fam = str(rec.toUnicode()) if rec else name_tbl.getDebugName(name_id)
                            if fam and fam.strip():
                                break
                except Exception:
                    pass
                fm.family_name = (
                    unicodedata.normalize("NFC", fam)
                    if isinstance(fam, str) and fam.strip()
                    else Path(fp).stem
                )

                # Measure bounds and metrics
                overall = _font_overall_bounds(font)
                if overall:
                    fm.min_y = int(round(overall[0]))
                    fm.max_y = int(round(overall[1]))

                if "fvar" in font:
                    # A variable font is measured at its default, but the Win box must cover every axis pole, and a
                    # line box the design already varies is the designer's.
                    try:
                        from .variation_probe import (
                            CLIP_TAGS,
                            LINE_BOX_TAGS,
                            design_moves,
                            pole_ink_range,
                        )

                        poles = pole_ink_range(font)
                        if poles is not None:
                            fm.pole_min_y, fm.pole_max_y = poles
                        fm.line_box_moves = design_moves(font, LINE_BOX_TAGS)
                        fm.clip_moves = design_moves(font, CLIP_TAGS)
                    except Exception:
                        pass

                fm.cap_height = _cap_height(font)
                fm.cap_optical = _cap_height_optical(font)
                fm.ascender_max = _ascender_max(font)
                fm.descender_min = _descender_min(font)
                fm.x_height = _x_height(font)
                accented_max, accented_missing = _accented_cap_max(font)
                fm.accented_cap_max = accented_max
                fm.accented_cap_missing = accented_missing
                style = font["name"].getBestSubFamilyName() if "name" in font else None
                fm.is_ornament = is_ornament_font(font, fm.family_name, style or "", Path(fp).stem)
                fm.advance_widths = _glyph_advance_widths(
                    font, UNIWIDTH_SAMPLE_CODEPOINTS
                )

                measures.append(fm)
            except Exception as e:
                cs.StatusIndicator("error").add_file(
                    fp, filename_only=False
                ).with_explanation(f"measure error: {e}").emit(console)
            finally:
                try:
                    if font is not None:
                        font.close()
                except Exception:
                    pass
                progress.advance(task)

    return measures
