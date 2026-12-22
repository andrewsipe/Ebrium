"""Font I/O helper functions for reading and analyzing font files."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional
from collections.abc import Sequence

if TYPE_CHECKING:
    from fontTools.ttLib import TTFont


def _read_ttfont(path: str):
    from fontTools.ttLib import TTFont

    if str(path).lower().endswith(".ttx"):
        font = TTFont(recalcTimestamp=False)
        font.importXML(path)
        return font
    return TTFont(path, recalcTimestamp=False)


def _get_upm(font: TTFont) -> int:
    upm = int(font["head"].unitsPerEm)
    if upm <= 0:
        raise ValueError("the font's em size is 0")
    return upm


def _get_best_cmap(font: TTFont) -> dict[int, str]:
    try:
        cmap = font.getBestCmap()
        if cmap:
            return dict(cmap)
    except Exception:
        pass
    # fallback: merge all subtables
    mapping: dict[int, str] = {}
    try:
        for st in font["cmap"].tables:
            if getattr(st, "cmap", None):
                mapping.update(st.cmap)
    except Exception:
        pass
    return mapping


def _glyph_bounds(
    font: TTFont, glyph_name: str
) -> Optional[tuple[float, float, float, float]]:
    try:
        glyph_set = font.getGlyphSet()
        if glyph_name not in glyph_set:
            return None
        from fontTools.pens.boundsPen import BoundsPen

        pen = BoundsPen(glyph_set)
        glyph_set[glyph_name].draw(pen)
        if pen.bounds is None:
            return None
        xMin, yMin, xMax, yMax = pen.bounds
        return float(xMin), float(yMin), float(xMax), float(yMax)
    except Exception:
        return None


def _codepoint_bounds(
    font: TTFont, codepoint: int
) -> Optional[tuple[float, float, float, float]]:
    cmap = _get_best_cmap(font)
    name = cmap.get(codepoint)
    if not name:
        return None
    return _glyph_bounds(font, name)


def _font_cmap_glyph_names(font: TTFont) -> list[str]:
    try:
        cmap = _get_best_cmap(font)
        names = list({name for name in cmap.values() if isinstance(name, str)})
        if names:
            return names
    except Exception:
        pass
    # fallback: enumerate glyphOrder
    try:
        return list(font.getGlyphOrder())
    except Exception:
        return []


def _glyph_advance_widths(
    font: TTFont, codepoints: Sequence[int]
) -> dict[int, int]:
    """Get advance widths for specified codepoints from the hmtx table."""
    cmap = _get_best_cmap(font)
    hmtx = font.get("hmtx")
    if not hmtx:
        return {}
    metrics = hmtx.metrics
    result: dict[int, int] = {}
    for cp in codepoints:
        glyph_name = cmap.get(cp)
        if glyph_name and glyph_name in metrics:
            advance_width, _ = metrics[glyph_name]
            result[cp] = int(advance_width)
    return result


def _font_overall_bounds(font: TTFont) -> Optional[tuple[float, float]]:
    names = _font_cmap_glyph_names(font)
    if not names:
        return None
    min_y = None
    max_y = None
    for gn in names:
        b = _glyph_bounds(font, gn)
        if not b:
            continue
        _, yMin, _, yMax = b
        if min_y is None or yMin < min_y:
            min_y = yMin
        if max_y is None or yMax > max_y:
            max_y = yMax
    if min_y is None or max_y is None:
        return None
    return float(min_y), float(max_y)
