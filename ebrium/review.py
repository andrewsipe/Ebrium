"""The end-of-run review.

It does not change the plan. It lists facts the run already measured: ink past the line box, a span that had to
exceed the floor, cross-weight spread, and an x-height/cap-height ratio outside the usual band.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional
from collections.abc import Sequence

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import _escape_markup, get_console

from .models import FontMeasures, full_alphabets

console = get_console()

# Cross-weight: a few percent of UPM. Low x/cap: outside a typical Latin text band.
CROSS_WEIGHT_SPREAD = 0.03
X_CAP_LOW = 0.65
X_CAP_HIGH = 0.78

def _spread(values: list[float]) -> Optional[float]:
    if len(values) < 2:
        return None
    return max(values) - min(values)


def review_notes(group: Sequence[FontMeasures]) -> list[str]:
    """Facts to surface. Empty when nothing in this group needs a look."""
    notes: list[str] = []
    core = full_alphabets(group)
    tall_accent = [
        fm
        for fm in core
        if fm.accented_cap_max
        and fm.target_typo_asc
        and fm.accented_cap_max > fm.target_typo_asc
    ]
    if tall_accent:
        notes.append(
            "Accented capitals sit past the line box. Win covers them."
        )
    deep = [
        Path(fm.path).name
        for fm in group
        if fm.descender_min and fm.target_typo_desc and fm.target_typo_desc - fm.descender_min > 0.01 * fm.upm
    ]
    if deep:
        notes.append(f"Descenders sit past the line box in {', '.join(deep)}. Win covers them.")
    if any(fm.span_exceeded_target for fm in group):
        notes.append(
            "Typo span exceeds the letter-height floor to clear measured outlines"
        )

    caps = [fm.cap_optical / fm.upm for fm in core if fm.cap_optical and fm.upm > 0]
    xs = [fm.x_height / fm.upm for fm in core if fm.x_height and fm.upm > 0]
    accents = [
        fm.accented_cap_max / fm.upm
        for fm in core
        if fm.accented_cap_max and fm.upm > 0
    ]
    for label, values in (
        ("cap height", caps),
        ("x-height", xs),
        ("accented-cap height", accents),
    ):
        spread = _spread(values)
        if spread is not None and spread > CROSS_WEIGHT_SPREAD:
            notes.append(
                f"Cross-weight spread: {label} varies {spread * 100:.1f}% of UPM "
                f"across styles (threshold {CROSS_WEIGHT_SPREAD * 100:.0f}%)"
            )

    ratios = [
        fm.x_height / fm.cap_optical
        for fm in core
        if fm.x_height and fm.cap_optical and fm.cap_optical > 0
    ]
    if ratios:
        ratios.sort()
        mid = ratios[len(ratios) // 2]
        if mid < X_CAP_LOW or mid > X_CAP_HIGH:
            notes.append(
                f"x-height/cap-height is {mid:.2f}, outside {X_CAP_LOW:.2f}–{X_CAP_HIGH:.2f}. "
                "Cap-centering may not suit this file; consider x-height or a midpoint"
            )
    return notes


def emit_review(notes_by_family: dict[str, list[str]]) -> None:
    """Print the accumulated review once, after planning."""
    flagged = {fam: notes for fam, notes in notes_by_family.items() if notes}
    if not flagged:
        return
    cs.emit("", console=console)
    for fam, notes in flagged.items():
        indicator = cs.StatusIndicator("info").add_message(
            f"[field]Review:[/field] '{_escape_markup(fam)}'"
        )
        for note in notes:
            indicator.add_item(_escape_markup(note), indent_level=1)  # notes can hold filenames
        indicator.emit(console)
