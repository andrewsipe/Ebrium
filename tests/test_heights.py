"""Short and Tall in one family share the tall cap's line box."""

from __future__ import annotations

import unittest

from ebrium.config import MetricsConfig
from ebrium.models import FontMeasures
from ebrium.planning import build_plans


def _fm(name: str, cap: int) -> FontMeasures:
    fm = FontMeasures(f"/tmp/{name}.ttf", 1750)
    fm.family_name = "Height"
    fm.cap_height = cap
    fm.cap_optical = cap
    fm.x_height = cap
    fm.descender_min = -300
    fm.max_y = cap + 200
    fm.min_y = -300
    return fm


class HeightFamilyTest(unittest.TestCase):
    def test_every_height_gets_the_box_of_the_tallest(self) -> None:
        short, tall = [_fm(f"Height-Short{i}", 700) for i in range(5)], _fm("Height-Tall", 1225)
        build_plans({"Height": [*short, tall]}, MetricsConfig(), emit_review_report=False)
        # Centered on cap 1225 in a 1750 em, span 130%: 1750 / -525.
        self.assertEqual({(fm.target_typo_asc, fm.target_typo_desc) for fm in [*short, tall]}, {(1750, -525)})

    def test_a_tight_span_still_clears_the_tall_cap(self) -> None:
        short = [_fm(f"Height-Short{i}", 1225) for i in range(3)]
        tall = _fm("Height-Tall", 1575)
        config = MetricsConfig(target_span=1.0)
        build_plans({"Height": short + [tall]}, config, emit_review_report=False)
        # Cap 1575 plus the 25% headroom, in a 1750 em.
        self.assertGreaterEqual(short[0].target_typo_asc, 1575 + int(1750 * 0.25))
        self.assertEqual(tall.target_typo_asc, short[0].target_typo_asc)
