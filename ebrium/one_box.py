"""One box per family, always: the tallest capital, centered, down to the deepest normal descender.

`ebrium view` compares this with the plan a run writes. A run does not use it yet.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from .config import MetricsConfig
from .models import FontMeasures
from .planning import cap_norm, compute_family_normalized_extremes, finalize_metrics


def plan_one_box(group: Sequence[FontMeasures], config: MetricsConfig) -> None:
    """Set the same box, as a share of the em, on every style in ``group``.

    A file of ornaments has no capitals to center, so it gets no plan and keeps the metrics it has.
    """
    fonts = [fm for fm in group if fm.upm > 0 and not fm.is_ornament]
    if not fonts:
        return

    def depth(fm: FontMeasures) -> float:
        return (fm.descender_min or 0) / fm.upm

    def has_lowercase(fm: FontMeasures) -> bool:
        cap = fm.cap_optical or fm.cap_height
        return not (cap and fm.x_height) or fm.x_height < 0.9 * cap

    # Every style gets the box, but only full alphabets shape it. Accented capitals are the sign of one:
    # files of fractions, swashes or pictures rarely have them.
    core = [fm for fm in fonts if not fm.accented_cap_missing] or fonts
    # A style far deeper than the others doesn't shape it either. All-capitals styles have no descenders,
    # so they don't count toward what is normal.
    usual = median(depth(fm) for fm in [fm for fm in core if has_lowercase(fm)] or core)
    core = [fm for fm in core if depth(fm) >= usual - config.companion_ink_extra]

    cap = max(cap_norm(fm) or 0.7 for fm in core)
    top = max(cap + config.top_margin, (config.target_span + cap) / 2)
    bottom = min(cap - top, min(depth(fm) for fm in core))
    ink_bottom, ink_top = compute_family_normalized_extremes(fonts, axis_ends=True)

    for fm in fonts:
        fm.target_typo_asc = round(top * fm.upm)
        fm.target_typo_desc = round(bottom * fm.upm)
        fm.target_line_gap = round(config.line_gap * fm.upm)
        fm.target_win_asc = round(max(ink_top, 0) * (1 + config.win_buffer) * fm.upm)
        fm.target_win_desc = round(max(-ink_bottom, 0) * (1 + config.win_buffer) * fm.upm)
        finalize_metrics(fm)
