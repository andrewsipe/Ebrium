"""Application functions for applying metrics to font files."""

import os
import shutil
from enum import Enum
from typing import Optional

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import get_console

from . import font_io
from . import models

console = get_console()
FontMeasures = models.FontMeasures


class ApplyStatus(Enum):
    UPDATED = "updated"
    UNCHANGED = "unchanged"
    ERROR = "error"
    PREVIEW = "preview"


def _or_old(new: Optional[int], old: int) -> int:
    """A planned 0 is a real value. Only a missing plan keeps the stored number."""
    return old if new is None else int(new)


def measured_os2_heights(fm: FontMeasures, os2) -> dict[str, int]:
    """Glyph x-height and cap height, when the OS/2 table can store them.

    Version 2 added ``sxHeight`` and ``sCapHeight``. An older table drops
    those fields on save, so writing them would change nothing and the next
    run would try again. A missing glyph measurement is left alone.
    """
    if os2 is None or int(getattr(os2, "version", 0) or 0) < 2:
        return {}
    heights: dict[str, int] = {}
    if fm.x_height and fm.x_height > 0:
        heights["sxHeight"] = int(fm.x_height)
    if fm.cap_height and fm.cap_height > 0:
        heights["sCapHeight"] = int(fm.cap_height)
    return heights


def _note_old_os2(indicator, os2) -> None:
    """Say when the typo box cannot be selected. Versioning stays elsewhere."""
    if os2 is None:
        return
    version = int(getattr(os2, "version", 0) or 0)
    if version >= 4:
        return
    indicator.add_item(
        "Use Typo Metrics is not set (OS/2 is older than version 4)",
        indent_level=1,
    )


_OS2_FIELDS = (
    "usWinAscent",
    "usWinDescent",
    "sTypoAscender",
    "sTypoDescender",
    "sTypoLineGap",
    "sxHeight",
    "sCapHeight",
    "fsSelection",
)
_HHEA_FIELDS = ("ascent", "descent", "lineGap")
USE_TYPO_METRICS = 1 << 7


def planned_values(fm: FontMeasures, os2, hhea) -> tuple[dict[str, int], dict[str, int]]:
    """Stored values and the values the plan would write, for the tables the font has.

    The "anything to change?" check and the write both use this, so they can't disagree.
    """
    old: dict[str, int] = {}
    if os2 is not None:
        old.update({name: int(getattr(os2, name, 0) or 0) for name in _OS2_FIELDS})
    if hhea is not None:
        old.update({f"hhea.{name}": int(getattr(hhea, name, 0) or 0) for name in _HHEA_FIELDS})

    # A font with no plan is left alone, including its line gap.
    targets = (fm.target_win_asc, fm.target_win_desc, fm.target_typo_asc, fm.target_typo_desc)
    if all(value is None for value in targets):
        return old, dict(old)

    new: dict[str, int] = {}
    # --span 0 plans a Win box and no line box, so the spacing the file has stays.
    keep_span = fm.target_typo_asc is None and fm.target_typo_desc is None

    win_asc = _or_old(fm.target_win_asc, old.get("usWinAscent", 0))
    win_desc = _or_old(fm.target_win_desc, old.get("usWinDescent", 0))
    if keep_span:  # Windows may take its spacing from this box, so it only grows to cover the outlines
        win_asc = max(win_asc, old.get("usWinAscent", 0))
        win_desc = max(win_desc, old.get("usWinDescent", 0))
    # The Win box must cover every end of every axis, unless the design already moves it (MVAR hcla/hcld).
    if not fm.clip_moves:
        if fm.pole_max_y is not None:
            win_asc = max(win_asc, int(fm.pole_max_y))
        if fm.pole_min_y is not None:
            win_desc = max(win_desc, -int(fm.pole_min_y))
    new.update(usWinAscent=win_asc, usWinDescent=win_desc)
    new.update(measured_os2_heights(fm, os2))

    # A line box the design already varies (MVAR hasc/hdsc/hlgp) is the designer's.
    if not fm.line_box_moves:
        if fm.target_line_gap is not None:
            new["sTypoLineGap"] = new["hhea.lineGap"] = int(fm.target_line_gap)
        if not keep_span:
            asc = _or_old(fm.target_typo_asc, old.get("sTypoAscender", 0))
            desc = _or_old(fm.target_typo_desc, old.get("sTypoDescender", 0))
            new["sTypoAscender"] = new["hhea.ascent"] = asc
            new["sTypoDescender"] = new["hhea.descent"] = desc
            if os2 is not None and int(getattr(os2, "version", 0) or 0) >= 4:
                new["fsSelection"] = old["fsSelection"] | USE_TYPO_METRICS

    return old, {name: new.get(name, value) for name, value in old.items()}


def _span(values: dict[str, int]) -> int:
    return values.get("sTypoAscender", 0) + abs(values.get("sTypoDescender", 0))


def _change_report(indicator, fm: FontMeasures, os2, old: dict[str, int], new: dict[str, int]) -> str:
    """The per-font block, the same for a preview and a real run."""
    if fm.family_upm_majority is not None and fm.upm != fm.family_upm_majority:
        indicator.add_message(f"[dim](UPM: {fm.upm}, family majority: {fm.family_upm_majority})[/dim]")
    changed = [name for name in old if old[name] != new[name]]
    for title, in_hhea in (("OS/2", False), ("hhea", True)):
        names = [name for name in changed if name.startswith("hhea.") == in_hhea]
        if names:
            indicator.add_item(f"[bold]{title} table:[/bold]", indent_level=0)
        for name in names:
            if name == "fsSelection":
                line = "fsSelection (USE_TYPO_METRICS): clear → set"
            else:
                line = f"{name.removeprefix('hhea.')}: {cs.fmt_change(str(old[name]), str(new[name]))}"
            indicator.add_item(line, indent_level=1)
    diff = (_span(new) - _span(old)) / float(fm.upm) * 100 if fm.upm > 0 else 0
    indicator.add_item(
        f"[dim]vertical span:[/dim] {_span(old)} → {_span(new)} ({diff:+.1f}% UPM)",
        indent_level=1,
    )
    _note_old_os2(indicator, os2)
    return indicator.build()


def apply_metrics(fp: str, fm: FontMeasures, dry_run: bool) -> tuple[ApplyStatus, str]:
    """Apply computed metrics to font file."""
    font = None
    tmp = None
    try:
        font = font_io._read_ttfont(fp)
        orig_flavor = getattr(font, "flavor", None)
        os2 = font["OS/2"] if "OS/2" in font else None
        hhea = font["hhea"] if "hhea" in font else None
        old, new = planned_values(fm, os2, hhea)

        if new == old:
            indicator = (
                cs.StatusIndicator("unchanged")
                .add_file(fp, filename_only=False)
                .add_message("(no metric changes)")
            )
            _note_old_os2(indicator, os2)
            return ApplyStatus.UNCHANGED, indicator.build()

        # Built before the write, while the font is still open.
        report = _change_report(
            cs.StatusIndicator("updated", dry_run=dry_run).add_file(fp, filename_only=False),
            fm, os2, old, new,
        )
        if dry_run:
            return ApplyStatus.PREVIEW, report

        for name, value in new.items():
            if value != old[name]:
                table = hhea if name.startswith("hhea.") else os2
                setattr(table, name.removeprefix("hhea."), value)

        font.flavor = orig_flavor
        # Write through a symlink to the real file, and replace that file only
        # after the font handle is closed. Windows refuses to replace an open file.
        real = os.path.realpath(fp)
        tmp = f"{real}.ebrium-tmp"
        if str(real).lower().endswith(".ttx"):
            font.saveXML(tmp)
        else:
            font.save(tmp)
        font.close()
        font = None
        shutil.copymode(real, tmp)
        os.replace(tmp, real)
        tmp = None
        return ApplyStatus.UPDATED, report

    except Exception as e:
        indicator = (
            cs.StatusIndicator("error")
            .add_file(fp, filename_only=False)
            .with_explanation(str(e))
        )
        return ApplyStatus.ERROR, indicator.build()
    finally:
        if font is not None:
            try:
                font.close()
            except Exception:
                pass
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def process_all(measures, dry_run=False, unreadable=0):
    """Write (or preview) every font. ``unreadable`` fonts failed while measuring and count as problems."""
    updated = unchanged = 0
    errors = unreadable
    for fm in measures:
        status, msg = apply_metrics(fm.path, fm, dry_run=dry_run)
        if status in (ApplyStatus.UPDATED, ApplyStatus.PREVIEW):
            updated += 1
        elif status is ApplyStatus.ERROR:
            errors += 1
        else:
            unchanged += 1
        cs.emit(msg, console=console)

    cs.fmt_processing_summary(
        dry_run=dry_run,
        updated=updated,
        unchanged=unchanged,
        errors=errors,
        console=console,
    )

    return updated, unchanged, errors
