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
# In an alphabet an accented letter is the plain letter with something on top.
ACCENTED = ("ée", "ñn", "üu", "öo", "àa", "ÉE", "ÑN", "ÜU", "ÖO", "ÀA")
PANOSE_PICTORIAL = 5


def _boxes(font: TTFont, chars: str) -> dict[str, tuple]:
    cmap, glyphs, boxes = font.getBestCmap() or {}, font.getGlyphSet(), {}
    for char in set(chars):
        if ord(char) in cmap:
            pen = BoundsPen(glyphs)
            glyphs[cmap[ord(char)]].draw(pen)
            if pen.bounds:
                boxes[char] = pen.bounds
    return boxes


def has_accented_letters(font: TTFont) -> bool:
    boxes, upm = _boxes(font, "".join(ACCENTED)), font["head"].unitsPerEm
    pairs = [(boxes[a], boxes[b]) for a, b in ACCENTED if a in boxes and b in boxes]
    fits = sum(abs(a[1] - b[1]) < 0.03 * upm and a[3] - b[3] > 0.05 * upm for a, b in pairs)
    return len(pairs) >= 5 and fits >= 0.8 * len(pairs)


def letter_likeness(font: TTFont) -> float | None:
    """Share of the pairs that compare the way letters do. None when too few of the letters exist."""
    boxes, upm = _boxes(font, "".join(WIDER + TALLER)), font["head"].unitsPerEm
    width = {char: box[2] - box[0] for char, box in boxes.items()}
    results = [width[a] >= width[b] - 0.01 * upm for a, b in WIDER if a in boxes and b in boxes]
    results += [boxes[a][3] >= boxes[b][3] - 0.02 * upm for a, b in TALLER if a in boxes and b in boxes]
    return sum(results) / len(results) if len(results) >= 8 else None


def is_ornament_font(font: TTFont, *names: str) -> bool:
    words = [word.lower() for name in names for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", name)]
    pictures = any(PICTURES.fullmatch(word) for word in words)
    if not pictures and not any(PERHAPS.fullmatch(word) for word in words):
        return False
    if has_accented_letters(font):
        return False
    panose = getattr(font["OS/2"], "panose", None) if "OS/2" in font else None
    if getattr(panose, "bFamilyType", 0) == PANOSE_PICTORIAL:  # the maker says so too
        return True
    likeness = letter_likeness(font)
    if likeness is None:
        return pictures
    return likeness < (0.9 if pictures else 0.7)
