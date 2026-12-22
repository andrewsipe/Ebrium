"""Validation and reporting functions."""

import sys
import argparse

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import _escape_markup, get_console

from . import grouping
from . import planning

console = get_console()

analyze_family_impact = planning.analyze_family_impact


def validate_args(args: argparse.Namespace) -> None:
    """Reject a negative span. Zero means keep the file's current span."""
    span = getattr(args, "span", None)
    if span is not None and span < 0:
        cs.StatusIndicator("error").add_message(
            "Span cannot be negative. Use 0 to keep each file's current span."
        ).emit(console)
        sys.exit(2)


def confirm_or_exit(count: int) -> None:
    """Prompt for confirmation, looping until clear yes/no response."""
    while True:
        try:
            cs.emit("", console=console)
            response = (
                cs.prompt_input(
                    f"About to modify {cs.fmt_count(count)} file(s). Proceed? [y/N]: "
                )
                .strip()
                .lower()
            )

            if response in ["y", "yes"]:
                cs.emit("", console=console)
                return  # Proceed
            elif response in ["n", "no"]:
                cs.StatusIndicator("error").add_message("Aborted by user").emit(console)
                sys.exit(3)
            elif response == "":
                # Empty string - treat as mistake, re-prompt
                cs.StatusIndicator("warning").add_message(
                    "Please enter 'y' for yes or 'n' for no"
                ).emit(console)
                continue
            else:
                # Invalid input - re-prompt
                cs.StatusIndicator("warning").add_message(
                    f"Invalid input '{response}'. Please enter 'y' for yes or 'n' for no"
                ).emit(console)
                continue
        except (EOFError, KeyboardInterrupt):
            cs.StatusIndicator("error").add_message("Aborted by user").emit(console)
            sys.exit(3)


def report_changes(families, args, forced_groups) -> bool:
    """Report planned changes per family."""
    impacts = {
        fam: analyze_family_impact(families[fam]) for fam in families
    }

    def impact_rank(fam: str) -> tuple[int, str]:
        typo_pct, _span, _count, has_changes = impacts[fam]
        if not has_changes:
            return (0, fam)
        if typo_pct < 2.0:
            return (1, fam)
        if typo_pct < 8.0:
            return (2, fam)
        return (3, fam)

    any_changes_needed = False
    for fam in sorted(families, key=impact_rank):
        # Ornament files have no plan. The run has already named them.
        group = [fm for fm in families[fam] if fm.target_win_asc is not None or fm.target_typo_asc is not None]
        if not group:
            continue
        num_fonts = len(group)
        typo_pct, span_pct, _count, has_changes = impacts[fam]

        family_label = f"[bold]{_escape_markup(fam)}[/bold]"
        if forced_groups and any(
            grouping.spec_covers_group(spec, fam) for spec in forced_groups
        ):
            family_label += " [darktext.dim](matched)[/darktext.dim]"

        if any(fm.is_uniwidth for fm in group):
            family_label += " [darktext.dim](uniwidth)[/darktext.dim]"

        verbose = int(getattr(args, "verbose", 0) or 0)
        style_word = "style" if num_fonts == 1 else "styles"
        share_word = "shares" if num_fonts == 1 else "share"
        box = next(
            (
                fm
                for fm in group
                if fm.target_typo_asc is not None and fm.target_typo_desc is not None
            ),
            None,
        )
        if verbose >= 1 and box is not None:
            detail = f" — {box.target_typo_asc} / {box.target_typo_desc}"
        else:
            detail = ""

        if not has_changes:
            cs.StatusIndicator("info").add_message(
                f"{family_label} — {cs.fmt_count(num_fonts)} {style_word} already {share_word} a plan{detail}"
            ).emit(console)
            continue

        any_changes_needed = True

        if typo_pct < 2.0:
            impact_type = "minimal"
        elif typo_pct < 8.0:
            impact_type = "moderate"
        else:
            impact_type = "major"

        if abs(span_pct) < 1.0:
            span_info = "Line spacing stays about the same, gaps removed"
        elif span_pct > 0:
            span_info = f"Line spacing grows by up to ~[count]{span_pct:.0f}[/count]%, gaps removed"
        else:
            span_info = f"Line spacing shrinks by up to ~[count]{abs(span_pct):.0f}[/count]%, gaps removed"
        if verbose >= 1:
            span_info += f" (edges moved up to ~[count]{typo_pct:.0f}[/count]% of the em)"

        cs.StatusIndicator("info").add_message(
            f"{family_label} — {cs.fmt_count(num_fonts)} {style_word} matched, one shared plan{detail}"
        ).emit(console)
        cs.StatusIndicator(impact_type).add_message(span_info).emit(console)

    return any_changes_needed

