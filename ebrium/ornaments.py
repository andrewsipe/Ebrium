"""Tell a font of ornaments, icons or frames from a font of letters.

The name and the shapes have to agree. Most fonts named Banner or Swash hold letters, and some fonts of letters
are too odd to pass the shape test.
"""

from __future__ import annotations

import re

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

# Words that nearly always mean pictures.
PICTURES = re.compile(
    r"(ornament|icon|dingbat|pictogram|doodle|illustration|catchword|fleuron|splatter|frame|border|pattern|arrow"
    r"|badge|shape|element)s?|extras|goodies"
)
# Words that as often name a style of letters.
PERHAPS = re.compile(r"(symbol|banner)s?|(flourish|swash)(es)?")

# In almost any alphabet the first letter of each pair is at least as wide, or as tall, as the second.
WIDER = ("mn", "wv", "mi", "wi", "mr", "ni", "oi", "mj", "ur", "wr")
TALLER = ("ba", "da", "hn", "lo", "kx", "bo")
PANOSE_PICTORIAL = 5


def letter_likeness(font: TTFont) -> float | None:
    """Share of the pairs that compare the way letters do. None when too few of the letters exist."""
    cmap, glyphs, upm = font.getBestCmap() or {}, font.getGlyphSet(), font["head"].unitsPerEm
    boxes = {}
    for char in set("".join(WIDER + TALLER)):
        if ord(char) in cmap:
            pen = BoundsPen(glyphs)
            glyphs[cmap[ord(char)]].draw(pen)
            if pen.bounds:
                boxes[char] = pen.bounds
    width = {char: box[2] - box[0] for char, box in boxes.items()}
    results = [width[a] >= width[b] - 0.01 * upm for a, b in WIDER if a in boxes and b in boxes]
    results += [boxes[a][3] >= boxes[b][3] - 0.02 * upm for a, b in TALLER if a in boxes and b in boxes]
    return sum(results) / len(results) if len(results) >= 8 else None


def is_ornament_font(font: TTFont, *names: str) -> bool:
    words = [word.lower() for name in names for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", name)]
    pictures = any(PICTURES.fullmatch(word) for word in words)
    if not pictures and not any(PERHAPS.fullmatch(word) for word in words):
        return False
    panose = getattr(font["OS/2"], "panose", None) if "OS/2" in font else None
    if getattr(panose, "bFamilyType", 0) == PANOSE_PICTORIAL:  # the maker says so too
        return True
    likeness = letter_likeness(font)
    if likeness is None:
        return pictures
    return likeness < (0.9 if pictures else 0.7)
