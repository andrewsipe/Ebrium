"""One box per family, always: the tallest capital, centered, down to the deepest normal descender.

`ebrium view` compares this with the plan a run writes. A run does not use it yet.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from .clustering import peel_effect_outliers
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

    # A swash or layer, or a style far deeper than the others, gets the box but doesn't shape it.
    core, _swashes = peel_effect_outliers(list(fonts), config)
    lowest = median(depth(fm) for fm in core) - config.companion_ink_extra
    core = [fm for fm in core if depth(fm) >= lowest]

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
