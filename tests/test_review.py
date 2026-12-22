"""The review names what is worth a look."""

from __future__ import annotations

import unittest

from ebrium.models import FontMeasures
from ebrium.review import review_notes


def _fm(
    name: str,
    *,
    cap: int = 700,
    x: int = 480,
    typo_asc: int = 1000,
    typo_desc: int = -300,
    ymax: int = 1100,
    ymin: int = -250,
) -> FontMeasures:
    fm = FontMeasures(f"/tmp/{name}.ttf", 1000)
    fm.family_name = "Stack"
    fm.cap_optical = cap
    fm.cap_height = cap
    fm.x_height = x
    fm.accented_cap_max = cap + 80
    fm.max_y = ymax
    fm.min_y = ymin
    fm.target_typo_asc = typo_asc
    fm.target_typo_desc = typo_desc
    fm.target_win_asc = ymax
    fm.target_win_desc = abs(ymin)
    return fm


class ReviewTest(unittest.TestCase):
    def test_spread_and_low_x_are_notes_only(self) -> None:
        regular = _fm("Text-Regular", cap=700, x=400)
        bold = _fm("Text-Bold", cap=760, x=430)
        notes = review_notes([regular, bold])
        self.assertTrue(any(note.startswith("Cross-weight spread: cap height") for note in notes))
        self.assertTrue(any(note.startswith("x-height/cap-height") for note in notes))

    def test_quiet_when_inside_the_band(self) -> None:
        regular = _fm("Text-Regular", cap=700, x=480)
        bold = _fm("Text-Bold", cap=706, x=484)
        self.assertEqual(review_notes([regular, bold]), [])

    def test_a_descender_past_the_box_is_named(self) -> None:
        shadow = _fm("Text-Shadow")
        shadow.descender_min = -500
        self.assertEqual(
            review_notes([_fm("Text-Regular"), shadow]),
            ["Descenders sit past the line box in Text-Shadow.ttf. Win covers them."],
        )


if __name__ == "__main__":
    unittest.main()
