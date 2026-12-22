"""A family gets one box, and the view server only answers its own page."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont

from ebrium.config import MetricsConfig
from ebrium.models import FontMeasures
from ebrium.ornaments import is_ornament_font
from ebrium.planning import build_plans
from ebrium.view import make_server
from tests.test_probe import _box, _write_variable


def _style(cap: float, depth: float, *, top: float = 1.0, bottom: float = -0.3, upm: int = 1000) -> FontMeasures:
    fm = FontMeasures("/tmp/Probe.ttf", upm)
    fm.cap_height = fm.cap_optical = round(cap * upm)
    fm.descender_min = round(depth * upm)
    fm.max_y, fm.min_y = round(top * upm), round(bottom * upm)
    return fm


def _boxes(group):
    build_plans({"Probe": group}, MetricsConfig(), emit_review_report=False)
    return [(fm.target_typo_asc / fm.upm, fm.target_typo_desc / fm.upm) for fm in group]


class OneBoxTest(unittest.TestCase):
    def test_every_style_gets_the_same_box(self) -> None:
        for group in (
            [_style(0.7, -0.2), _style(0.7, -0.2, upm=2000)],
            [_style(0.49, -0.13), _style(0.95, -0.35)],  # heights this far apart used to end in two boxes
        ):
            self.assertEqual(len(set(_boxes(group))), 1)

    def test_the_capital_is_centered_in_at_least_130_percent(self) -> None:
        self.assertEqual(_boxes([_style(0.7, -0.2)]), [(1.0, -0.3)])

    def test_a_swash_does_not_deepen_the_box_and_still_fits_the_clipping_box(self) -> None:
        swash = _style(0.7, -0.6, bottom=-0.7)
        group = [_style(0.7, -0.2), _style(0.7, -0.2), swash]
        self.assertEqual(set(_boxes(group)), {(1.0, -0.3)})
        self.assertGreaterEqual(swash.target_win_desc, 700)

    def test_a_file_without_a_full_alphabet_does_not_shape_the_box(self) -> None:
        strokes = _style(0.4, -0.05)
        strokes.accented_cap_missing = True
        self.assertEqual(set(_boxes([_style(0.9, -0.4), strokes])), {(1.15, -0.4)})

    def test_capitals_do_not_make_a_normal_descender_look_too_deep(self) -> None:
        capitals = [_style(0.7, 0.0), _style(0.7, 0.0)]
        for fm in capitals:
            fm.x_height = 700
        self.assertEqual(set(_boxes([_style(0.7, -0.4), *capitals])), {(1.0, -0.4)})

    def test_ornaments_keep_their_metrics_and_do_not_shape_the_family(self) -> None:
        letters, ornaments = _style(0.7, -0.2), _style(1.4, -1.2, top=1.4, bottom=-1.2)
        ornaments.is_ornament = True
        build_plans({"Probe": [letters, ornaments]}, MetricsConfig(), emit_review_report=False)
        self.assertIsNone(ornaments.target_typo_asc)
        self.assertIsNone(ornaments.target_win_asc)
        self.assertEqual(letters.target_typo_asc, 1000)
        self.assertLess(letters.target_win_desc, 400)


class OrnamentNameAndShapeTest(unittest.TestCase):
    def _font(self, pictures: bool, accents: str = "") -> TTFont:
        """Letters: m and w are wide, i and j narrow, b d h k l tall. Pictures: the other way around."""
        chars = "abdehijklmnoruvwx" + accents
        fb = FontBuilder(1000, isTTF=True)
        fb.setupGlyphOrder([".notdef", *chars])
        fb.setupCharacterMap({ord(c): c for c in chars})
        width = {c: 800 if c in "mw" else 200 if c in "ijl" else 350 if c == "r" else 500 for c in chars}
        height = {c: 700 if c in "bdhkl" else 500 for c in chars}
        height.update(dict.fromkeys(accents, 900))
        if pictures:
            width, height = {c: 1000 - w for c, w in width.items()}, {c: 1200 - h for c, h in height.items()}
        fb.setupGlyf({".notdef": _box(0, 0, 100, 100), **{c: _box(0, 0, width[c], height[c]) for c in chars}})
        fb.setupHorizontalMetrics({c: (900, 0) for c in [".notdef", *chars]})
        fb.setupHorizontalHeader()
        fb.setupOS2()
        return fb.font

    def test_the_name_and_the_shapes_must_agree(self) -> None:
        letters, pictures = self._font(False), self._font(True)
        for name in ("Probe Banner", "Probe Swash", "Probe Icons", "Probe Frame"):
            self.assertFalse(is_ornament_font(letters, name), name)
        for name in ("Probe Banners", "ProbeFlourishes-Regular", "Probe Symbols", "Probe Ornaments", "ProbeFrames"):
            self.assertTrue(is_ornament_font(pictures, name), name)
        for name in ("Probe Regular", "Probe Extra Bold", "Probe Iconic"):
            self.assertFalse(is_ornament_font(pictures, name), name)

    def test_real_accented_letters_outrank_everything_else(self) -> None:
        # Some makers mark swash letters as pictorial.
        font = self._font(False, accents="éñüöà")
        font["OS/2"].panose.bFamilyType = 5
        self.assertFalse(is_ornament_font(font, "Probe Symbols"))
        self.assertFalse(is_ornament_font(font, "Probe Icons"))

    def test_the_makers_own_mark_backs_up_the_name(self) -> None:
        font = self._font(False)
        font["OS/2"].panose.bFamilyType = 5
        self.assertTrue(is_ornament_font(font, "Probe Borders"))
        self.assertFalse(is_ornament_font(font, "Probe Regular"))


class ServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = make_server(0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def _status(self, path: str, data=None, **headers) -> int:
        try:
            return urllib.request.urlopen(urllib.request.Request(self.url + path, data, headers), timeout=30).status
        except urllib.error.HTTPError as error:
            return error.code

    def test_a_dropped_font_comes_back_with_its_boxes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Probe.ttf"
            _write_variable(path, win_ascent=700, raise_top=600)
            self.assertEqual(self._status("/font?name=..%2FProbe.ttf", path.read_bytes()), 200)
        self.assertEqual(self._status("/font?name=Broken.ttf", b"not a font"), 422)
        (family,) = json.load(urllib.request.urlopen(self.url + "/families", timeout=30))
        (font,) = family["fonts"]
        self.assertEqual((family["name"], font["file"]), ("Probe", "Probe.ttf"))
        self.assertEqual(font["boxes"]["now"], {"mac": [800, -200, 0], "windows": [700, -200, 100], "clip": [700, -200]})
        self.assertEqual(font["boxes"]["new"]["windows"], font["boxes"]["new"]["mac"])
        self.assertGreaterEqual(font["boxes"]["new"]["clip"][0], 1300)
        self.assertEqual(self._status("/clear", b""), 200)
        self.assertEqual(json.load(urllib.request.urlopen(self.url + "/families", timeout=30)), [])

    def test_another_site_is_refused(self) -> None:
        self.assertEqual(self._status("/"), 200)
        self.assertEqual(self._status("/clear", b"", Origin="http://example.com"), 403)
        self.assertEqual(self._status("/families", Host="example.com"), 403)


if __name__ == "__main__":
    unittest.main()
