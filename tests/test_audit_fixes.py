"""Whole runs on small fonts: what the check says, what the write does and how the run ends must agree."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.ttLib import TTFont

from ebrium import cli
from ebrium.application import ApplyStatus, apply_metrics
from ebrium.models import FontMeasures
from ebrium.planning import analyze_family_impact
from tests.test_probe import _write_variable

ROOT = Path(__file__).resolve().parents[1]
USE_TYPO = 1 << 7


def _run(folder: Path, *flags: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "ebrium", *flags, "."],
        capture_output=True, text=True, cwd=folder, timeout=300, stdin=subprocess.DEVNULL,
        env={**os.environ, "PYTHONPATH": str(ROOT), "COLUMNS": "200"},
    )


def _edit(path: Path, change) -> None:
    font = TTFont(str(path), recalcTimestamp=False)
    change(font)
    font.save(str(path))
    font.close()


def _static(path: Path, change=None) -> None:
    _write_variable(path, win_ascent=900, raise_top=0)

    def strip(font) -> None:
        del font["fvar"]
        if change:
            change(font)

    _edit(path, strip)


def _rename(name: str, *, encoding: int = 1):
    def change(font) -> None:
        table = font["name"]
        table.names = []
        table.setName(name, 1, 3, encoding, 0x409)
        table.setName("Regular", 2, 3, encoding, 0x409)

    return change


def _box(path: Path) -> tuple[int, ...]:
    font = TTFont(str(path))
    os2, hhea = font["OS/2"], font["hhea"]
    return (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap, hhea.ascent, hhea.descent, hhea.lineGap, os2.fsSelection & USE_TYPO)


class AuditFixes(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "Probe.ttf"

    def test_a_preview_first_writes_the_same_box_and_leaves_no_file(self) -> None:
        _write_variable(self.path, win_ascent=700, raise_top=600)  # the bold end reaches 1300
        _run(self.folder, "-n")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["Probe.ttf"])
        _run(self.folder, "-y")
        self.assertGreaterEqual(TTFont(str(self.path))["OS/2"].usWinAscent, 1300)

    def test_a_clipping_box_too_short_for_the_axis_ends_is_repaired(self) -> None:
        _write_variable(self.path, win_ascent=700, raise_top=600)
        _run(self.folder, "-y")
        _edit(self.path, lambda font: setattr(font["OS/2"], "usWinAscent", 1000))
        self.assertNotIn("already normalized", _run(self.folder, "-y").stdout)
        self.assertGreaterEqual(TTFont(str(self.path))["OS/2"].usWinAscent, 1300)

    def test_a_missing_use_typo_metrics_is_a_change(self) -> None:
        _static(self.path)
        _run(self.folder, "-y")
        _edit(self.path, lambda font: setattr(font["OS/2"], "fsSelection", font["OS/2"].fsSelection & ~USE_TYPO))
        _run(self.folder, "-y")
        self.assertTrue(TTFont(str(self.path))["OS/2"].fsSelection & USE_TYPO)
        self.assertIn("already normalized", _run(self.folder, "-y").stdout)

    def test_a_line_box_the_design_moves_is_not_a_change(self) -> None:
        _write_variable(self.path, win_ascent=1300, raise_top=0)
        fm = FontMeasures(str(self.path), 1000)
        fm.target_typo_asc, fm.target_typo_desc, fm.target_win_asc, fm.target_win_desc = 1000, -300, 1300, 200
        fm.line_box_moves = True
        self.assertFalse(analyze_family_impact([fm])[3])
        self.assertIs(apply_metrics(fm.path, fm, dry_run=True)[0], ApplyStatus.UNCHANGED)

    def test_span_zero_keeps_the_spacing(self) -> None:
        def differ(font) -> None:
            font["OS/2"].sTypoAscender, font["OS/2"].sTypoDescender, font["OS/2"].sTypoLineGap = 750, -250, 200
            font["hhea"].ascent, font["hhea"].descent, font["hhea"].lineGap = 950, -250, 0

        _static(self.path, differ)
        before = _box(self.path)
        _run(self.folder, "-y", "--span", "0")
        self.assertEqual(_box(self.path), before)
        self.assertEqual(TTFont(str(self.path))["OS/2"].usWinAscent, 900)  # already clears the outlines
        _run(self.folder, "-y", "--span", "0", "--line-gap", "5")  # a gap that was asked for is still written
        self.assertEqual((_box(self.path)[2], _box(self.path)[5]), (50, 50))

    def test_a_font_that_cannot_be_opened_is_a_problem(self) -> None:
        _static(self.path)
        (self.folder / "Broken.ttf").write_bytes(b"not a font")
        first = _run(self.folder, "-y")
        self.assertEqual(first.returncode, 1)
        self.assertIn("Updated 1, unchanged 0, 1 problem.", first.stdout)
        again = _run(self.folder, "-y")  # nothing left to change, but still not a clean run
        self.assertEqual(again.returncode, 1)
        self.assertNotIn("already normalized", again.stdout)

    def test_no_cluster_covers_the_axis_ends(self) -> None:
        _write_variable(self.path, win_ascent=700, raise_top=600)
        _run(self.folder, "-y", "--no-cluster")
        self.assertGreaterEqual(_box(self.path)[0], 1300)
        self.assertGreaterEqual(_box(self.path)[3], 1300)

    def test_an_ornament_file_is_named_and_left_alone(self) -> None:
        def pictorial(font) -> None:
            _rename("Probe")(font)
            font["OS/2"].panose.bFamilyType = 5

        ornaments = self.folder / "Probe-Ornaments.ttf"
        _static(self.path, _rename("Probe"))
        _static(ornaments, pictorial)
        before = ornaments.read_bytes()
        out = _run(self.folder, "-y")
        self.assertIn("so the spacing stays as it is: Probe-Ornaments.ttf", out.stdout)
        self.assertIn("1 style matched", out.stdout)
        self.assertEqual(ornaments.read_bytes(), before)
        self.assertNotEqual(_box(self.path), _box(ornaments))
        self.assertIn("already normalized", _run(self.folder, "-y").stdout)
        _run(self.folder, "-y", "--no-cluster")  # asked to fit everything, so it includes them
        self.assertNotEqual(ornaments.read_bytes(), before)

    def test_symbol_name_records_still_name_the_family(self) -> None:
        for name in ("Probe-A.ttf", "Probe-B.ttf"):
            _static(self.folder / name, _rename("Probe Symbol", encoding=0))
        out = _run(self.folder, "-n").stdout
        self.assertIn("Found 1 family group(s)", out)
        self.assertIn("Probe Symbol", out)

    def test_a_family_name_with_square_brackets(self) -> None:
        _static(self.path, _rename("Probe [/b]"))
        for command in ((), ("probe",)):
            result = subprocess.run(
                [sys.executable, "-m", "ebrium", *command, "-v", *(() if command else ("-n",)), "."],
                capture_output=True, text=True, cwd=self.folder, timeout=300,
                env={**os.environ, "PYTHONPATH": str(ROOT), "COLUMNS": "200"},
            )
            self.assertEqual(result.returncode, 0, result.stderr[-400:])
            self.assertIn("Probe [/b]", result.stdout)

    def test_ctrl_c_is_not_a_success(self) -> None:
        _static(self.path)
        with patch.object(sys, "argv", ["ebrium", "-n", str(self.path)]), \
                patch("ebrium.measurements._read_ttfont", side_effect=KeyboardInterrupt), \
                self.assertRaises(SystemExit) as stopped:
            cli.main()
        self.assertEqual(stopped.exception.code, 130)


if __name__ == "__main__":
    unittest.main()
