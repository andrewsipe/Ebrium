"""One line box per family: the tallest capital, centered, down to the deepest normal descender."""

from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from statistics import median

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import _escape_markup, get_console
from FontCore.core_logging_config import Verbosity

from . import config
from . import font_io
from . import models
from .application import _span, planned_values
from .models import full_alphabets
from .review import emit_review, review_notes

console = get_console()
MetricsConfig = config.MetricsConfig
FontMeasures = models.FontMeasures

# Import font I/O for analyze_family_impact
_read_ttfont = font_io._read_ttfont


def detect_uniwidth_family(
    group: list[FontMeasures],
    threshold: float = 0.90,
) -> tuple[bool, float, int, int]:
    """Detect if fonts in a group share identical advance widths (uniwidth).

    A uniwidth family maintains identical advance widths per glyph across all
    styles (weights, slants), so text layout doesn't reflow when switching styles.

    Compares advance widths for sampled codepoints across all family members.
    For mixed-UPM families, widths are normalized before comparison.

    Args:
        group: Font measures to check (should be from the same family)
        threshold: Minimum fraction of consistent codepoints to flag as uniwidth

    Returns:
        (is_uniwidth, score, consistent_count, total_count)
    """
    fonts_with_widths = [
        fm for fm in group if fm.advance_widths and fm.upm > 0
    ]

    if len(fonts_with_widths) < 2:
        return (False, 0.0, 0, 0)

    upms = {fm.upm for fm in fonts_with_widths}
    same_upm = len(upms) == 1

    codepoint_sets = [set(fm.advance_widths.keys()) for fm in fonts_with_widths]
    common_codepoints = codepoint_sets[0]
    for s in codepoint_sets[1:]:
        common_codepoints = common_codepoints & s

    if not common_codepoints:
        return (False, 0.0, 0, 0)

    consistent_count = 0
    total_count = len(common_codepoints)

    for cp in sorted(common_codepoints):
        if same_upm:
            widths = {fm.advance_widths[cp] for fm in fonts_with_widths}
        else:
            widths = {
                round(fm.advance_widths[cp] * 1000 / fm.upm)
                for fm in fonts_with_widths
            }

        if len(widths) == 1:
            consistent_count += 1

    score = consistent_count / total_count if total_count > 0 else 0.0
    is_uniwidth = score >= threshold

    return (is_uniwidth, score, consistent_count, total_count)


def compute_family_normalized_extremes(
    measures: list[FontMeasures],
    axis_ends: bool = False,
) -> tuple[float, float]:
    """Compute family-wide extremes in normalized units (handles mixed UPMs).

    ``axis_ends`` also covers what a variable font reaches at the ends of its axes.
    """
    norm_mins: list[float] = []
    norm_maxs: list[float] = []

    for fm in measures:
        if fm.min_y is None or fm.max_y is None or fm.upm <= 0:
            continue
        norm_mins.append(fm.min_y / fm.upm)
        norm_maxs.append(fm.max_y / fm.upm)
        if axis_ends and fm.pole_min_y is not None and fm.pole_max_y is not None:
            norm_mins.append(fm.pole_min_y / fm.upm)
            norm_maxs.append(fm.pole_max_y / fm.upm)

    if not norm_mins or not norm_maxs:
        return (-1.0, 1.0)  # Conservative fallback

    return (min(norm_mins), max(norm_maxs))


def plan_family_box(fonts: Sequence[FontMeasures], config: MetricsConfig) -> None:
    """Give every font the same box, as a share of the em. Only the full alphabets in the family shape it."""

    def cap(fm: FontMeasures) -> float:
        return (fm.cap_optical or fm.cap_height or 0) / fm.upm

    def depth(fm: FontMeasures) -> float:
        return (fm.descender_min or 0) / fm.upm

    def has_lowercase(fm: FontMeasures) -> bool:
        return not (cap(fm) and fm.x_height) or fm.x_height / fm.upm < 0.9 * cap(fm)

    core = full_alphabets(fonts)
    # A style far deeper than the others, such as a swash or a shadow, gets the box but doesn't shape it.
    # All-capitals styles have no descenders, so they don't count toward what is normal.
    usual = median(depth(fm) for fm in [fm for fm in core if has_lowercase(fm)] or core)
    core = [fm for fm in core if depth(fm) >= usual - config.deep_descender]

    tallest = max(cap(fm) or 0.7 for fm in core)
    top = max(tallest + config.top_margin, (config.target_span + tallest) / 2)
    bottom = min(tallest - top, min(depth(fm) for fm in core))
    ink_bottom, ink_top = compute_family_normalized_extremes(fonts, axis_ends=True)

    for fm in fonts:
        fm.target_typo_asc = round(top * fm.upm)
        fm.target_typo_desc = round(bottom * fm.upm)
        fm.target_win_asc = round(max(ink_top, 0) * (1 + config.win_buffer) * fm.upm)
        fm.target_win_desc = round(max(-ink_bottom, 0) * (1 + config.win_buffer) * fm.upm)
        fm.span_exceeded_target = top - bottom > config.target_span + 0.001
        finalize_metrics(fm)


def center_family_on_bbox(fonts: list[FontMeasures]) -> bool:
    """Shift each file so its ink sits in the middle of the family's span.

    The span stays the one the plan already chose, shared across the family.
    A file with no measured bounds keeps the cap-centered box.
    Returns True when at least one file was shifted.
    """
    span_norms = [
        (fm.target_typo_asc - fm.target_typo_desc) / fm.upm
        for fm in fonts
        if fm.upm > 0
        and fm.target_typo_asc is not None
        and fm.target_typo_desc is not None
    ]
    if not span_norms:
        return False
    span_norm = max(span_norms)
    shifted = False
    for fm in fonts:
        if fm.upm <= 0 or fm.min_y is None or fm.max_y is None:
            continue
        if fm.target_typo_asc is None or fm.target_typo_desc is None:
            continue
        span = int(round(span_norm * fm.upm))
        mid = (fm.min_y + fm.max_y) / 2.0
        asc = int(round(mid + span / 2.0))
        fm.target_typo_asc = asc
        fm.target_typo_desc = asc - span
        finalize_metrics(fm)
        shifted = True
    return shifted


def finalize_metrics(fm: FontMeasures) -> None:
    """Ensure Win >= Typo after all planning."""
    if fm.target_win_asc is not None and fm.target_typo_asc is not None:
        fm.target_win_asc = max(fm.target_win_asc, fm.target_typo_asc)
    if fm.target_win_desc is not None and fm.target_typo_desc is not None:
        fm.target_win_desc = max(fm.target_win_desc, abs(fm.target_typo_desc))


def plan_safe_metrics(group: list[FontMeasures], config: MetricsConfig) -> None:
    """Conservative bbox approach - all fonts get same normalized bounds.

    Win and Typo both use family extremes. This guarantees no clipping but
    wastes vertical space. Good for extremely decorative fonts or fonts with
    unexpected outliers (mathematical symbols, dingbats).
    """
    fam_min, fam_max = compute_family_normalized_extremes(group, axis_ends=True)

    for fm in group:
        upm = fm.upm
        # Win and Typo both use family extremes
        win_asc = int(round(fam_max * upm * (1.0 + config.win_buffer)))
        win_desc = int(round(abs(fam_min * upm) * (1.0 + config.win_buffer)))

        fm.target_win_asc = win_asc
        fm.target_win_desc = win_desc
        fm.target_typo_asc = win_asc
        fm.target_typo_desc = -win_desc
        # Finalize ensures consistency (should be no-op here, but safe)
        finalize_metrics(fm)


def analyze_family_impact(
    measures: list[FontMeasures],
) -> tuple[float, float, int, bool]:
    """Analyze the impact of planned changes.

    Returns the largest per-font typo move as a percent of the em, the span
    change for that same font, the font count, and whether anything differs.
    """
    span_at_largest = 0.0
    largest_typo = 0.0
    has_any_changes = False

    for fm in measures:
        font = None
        try:
            font = _read_ttfont(fm.path)
            old, new = planned_values(fm, font.get("OS/2"), font.get("hhea"))
            if new != old:
                has_any_changes = True

            old_span = _span(old)
            span_change_pct = (_span(new) - old_span) / float(old_span) * 100.0 if old_span > 0 else 0.0
            typo_change = sum(
                abs(new[name] - old[name]) for name in ("sTypoAscender", "sTypoDescender") if name in old
            )
            typo_change_pct = (
                (typo_change / float(fm.upm)) * 100.0 if fm.upm > 0 else 0.0
            )
            if typo_change_pct >= largest_typo:
                largest_typo = typo_change_pct
                span_at_largest = span_change_pct
        except Exception:
            continue
        finally:
            if font is not None:
                try:
                    font.close()
                except Exception:
                    pass

    return (largest_typo, span_at_largest, len(measures), has_any_changes)


def build_plans(
    families: dict[str, list[FontMeasures]],
    config: MetricsConfig,
    verbosity: Verbosity = Verbosity.BRIEF,
    grouping_mode: str = "family",
    emit_review_report: bool = True,
) -> None:
    """Set the targets on every font.

    ``conservative`` is --no-cluster: the box fits the outline extremes of every file. Otherwise a file of
    ornaments has no capitals to center, so it gets no targets and nothing in it is written.
    """
    review: dict[str, list[str]] = {}
    talk = verbosity >= Verbosity.BRIEF

    for fam, group in families.items():
        shown = _escape_markup(fam)
        majority = Counter(fm.upm for fm in group).most_common(1)[0][0] if group else None
        for fm in group:
            fm.family_upm_majority = majority

        is_uni, uni_score, uni_consistent, uni_total = detect_uniwidth_family(
            group, config.uniwidth_consistency_threshold
        )
        counted = f"{cs.fmt_count(uni_consistent)}/{cs.fmt_count(uni_total)} glyphs identical"
        if is_uni:
            for fm in group:
                fm.is_uniwidth = True
            if talk:
                cs.StatusIndicator("info").add_message(
                    f"[field]Family:[/field] '{shown}' — [bold]Uniwidth detected:[/bold] {uni_score:.0%} consistency "
                    f"({counted} across {cs.fmt_count(len(group))} fonts)"
                ).emit(console)
        elif uni_score >= 0.50 and talk:
            cs.StatusIndicator("info").add_message(
                f"[field]Family:[/field] '{shown}' — [bold]Partial uniwidth:[/bold] {uni_score:.0%} consistency "
                f"({counted}) — may contain distinct width classes"
            ).emit(console)

        if grouping_mode == "conservative":
            fonts = group
            plan_safe_metrics(fonts, config)
        else:
            fonts = [fm for fm in group if not fm.is_ornament]
            if fonts:
                plan_family_box(fonts, config)
            if talk and len(fonts) < len(group):
                names = ", ".join(_escape_markup(Path(fm.path).name) for fm in group if fm.is_ornament)
                cs.StatusIndicator("info").add_message(
                    f"[field]Family:[/field] '{shown}' — ornaments, not letters, so the spacing stays as it is: {names}"
                ).emit(console)

        if config.target_span <= 0:
            # --span 0 keeps each file's line box. The Win box still has to cover the family's outlines.
            low, high = compute_family_normalized_extremes(fonts)
            for fm in fonts:
                fm.target_typo_asc = fm.target_typo_desc = None
                fm.span_exceeded_target = False
                fm.target_win_asc = round(max(high, 0) * fm.upm)
                fm.target_win_desc = round(max(-low, 0) * fm.upm)
        elif config.bbox_centered and center_family_on_bbox(fonts) and talk:
            cs.StatusIndicator("info").add_message(
                f"[field]Family:[/field] '{shown}' — each file is centered on its bounding box, in the family's span"
            ).emit(console)

        for fm in fonts:
            fm.target_line_gap = round(config.line_gap * fm.upm)
            if config.target_span <= 0 and config.line_gap <= 0:
                fm.target_line_gap = None  # no gap was asked for, so the spacing stays as it is
        review[fam] = review_notes(fonts)

    if emit_review_report and talk:
        emit_review(review)
