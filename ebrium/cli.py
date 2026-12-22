"""CLI parsing and main orchestration."""

import argparse
import sys
import time
from pathlib import Path
from collections.abc import Iterable

# Checkout fallback: product root (sibling FontCore/) on path when not installed
_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import get_console
from FontCore.core_file_collector import collect_font_files
from FontCore.core_logging_config import Verbosity

from . import application
from . import config
from . import grouping
from . import measurements
from . import planning
from . import validation

console = get_console()
MetricsConfig = config.MetricsConfig

# Import functions from modules
measure_fonts = measurements.measure_fonts
group_families = grouping.group_families
build_plans = planning.build_plans
report_changes = validation.report_changes
process_all = application.process_all
confirm_or_exit = validation.confirm_or_exit
validate_args = validation.validate_args


def scan_fonts(paths: Iterable[str], recursive: bool, include_ttx: bool) -> list[str]:
    from FontCore.core_file_collector import BINARY_EXTENSIONS, SUPPORTED_EXTENSIONS

    missing: list = []
    files = collect_font_files(
        paths,
        recursive,
        allowed_extensions=SUPPORTED_EXTENSIONS if include_ttx else BINARY_EXTENSIONS,
        on_missing=missing.append,
    )
    for path in missing:
        cs.StatusIndicator("warning").add_message(f"Path not found: {path}").emit(console)
    return files


def parse_args() -> argparse.Namespace:
    import sys
    from .cli_parser import build_parser, build_probe_parser, build_view_parser, finalize_args

    argv = sys.argv[1:]
    if argv and argv[0] == "probe":
        args = build_probe_parser().parse_args(argv[1:])
        args.mode = "probe"
    elif argv and argv[0] == "view":
        args = build_view_parser().parse_args(argv[1:])
        args.mode = "view"
        return args
    else:
        args = build_parser().parse_args(argv)
        args.mode = None
    finalize_args(args)
    return args



def main() -> None:
    try:
        _run()
    except KeyboardInterrupt:
        cs.emit("", console=console)
        cs.StatusIndicator("warning").add_message(
            "Stopped. Fonts already reported as updated keep their changes."
        ).emit(console)
        sys.exit(130)


def _run() -> None:
    start_time = time.time()
    args = parse_args()

    if args.mode == "view":
        from .view import run

        run()
        return

    if args.mode == "probe":
        source_paths = args.paths or ["."]
        files_probe = scan_fonts(source_paths, args.recursive, args.use_ttx)
        if not files_probe:
            cs.StatusIndicator("error").add_message("No font files found").emit(console)
            sys.exit(1)
        from .probe_report import collect_groups, present

        groups = collect_groups(files_probe, args)
        if not groups:
            cs.StatusIndicator("error").add_message("No measurable fonts found").emit(console)
            sys.exit(2)
        present(
            groups,
            quiet=bool(getattr(args, "quiet", False)),
            output=getattr(args, "output", None),
            source_paths=source_paths,
            verbose=int(args.verbose or 0),
        )
        elapsed = time.time() - start_time
        cs.emit(
            f"{cs.INDENT}[darktext.dim]Total time: [bold]{elapsed:.1f}[/bold]s[/darktext.dim]",
            console=console,
        )
        sys.exit(0)

    validate_args(args)

    # Convert percentage inputs to internal fraction representation
    config = MetricsConfig(
        target_span=args.span / 100.0,
        line_gap=(args.line_gap / 100.0) if args.line_gap > 0 else 0.0,
        bbox_centered=bool(getattr(args, "bbox_centered", False)),
    )

    files = scan_fonts(args.paths or ["."], args.recursive, args.use_ttx)
    if not files:
        cs.StatusIndicator("error").add_message("No font files found").emit(console)
        sys.exit(1)

    cs.StatusIndicator("info").add_message(
        f"Measuring {cs.fmt_count(len(files))} file(s) for bounds and metrics"
    ).emit(console)
    measures = measure_fonts(
        files,
        unicase_threshold=config.unicase_threshold,
        script_span_threshold=config.script_span_threshold,
        script_asymmetry_ratio=config.script_asymmetry_ratio,
        exclusion_margin=config.optical_threshold / 2.0,
        decorative_span_threshold=config.decorative_span_threshold,
    )
    # Each of these already printed its own error while measuring.
    unreadable = len(files) - len(measures)

    if not measures:
        cs.StatusIndicator("error").add_message("No measurable fonts found").emit(
            console
        )
        sys.exit(2)

    cs.emit("", console=console)
    matched = grouping.parse_matched_groups(args)
    families = group_families(args, measures, matched)
    cs.emit("", console=console)

    # Map verbose count to Verbosity enum: 0=BRIEF, 1=VERBOSE, 2+=DEBUG
    verbosity = (
        Verbosity.DEBUG
        if args.verbose >= 2
        else (Verbosity.VERBOSE if args.verbose >= 1 else Verbosity.BRIEF)
    )
    family_plans = build_plans(
        families,
        config,
        verbosity=verbosity,
        grouping_mode=getattr(args, "plan_mode", None) or args.grouping_mode,
    )

    any_changes_needed = report_changes(families, family_plans, args, matched)

    if not any_changes_needed:
        elapsed = time.time() - start_time
        cs.emit("")
        if unreadable:
            cs.StatusIndicator("warning").add_message(
                f"Nothing to change in the fonts that opened. {cs.fmt_count(unreadable)} could not be read."
            ).emit(console)
        else:
            cs.StatusIndicator("success").add_message(
                "All families already normalized!"
            ).emit(console)
        cs.emit(
            f"{cs.INDENT}[darktext.dim]Total time: [bold]{elapsed:.1f}[/bold]s[/darktext.dim]",
            console=console,
        )
        sys.exit(1 if unreadable else 0)

    if args.dry_run:
        _u, _n, problems = process_all(measures, dry_run=True, unreadable=unreadable)
        cs.emit(
            f"{cs.INDENT}[darktext.dim]Total time: [bold]{time.time() - start_time:.1f}[/bold]s[/darktext.dim]",
            console=console,
        )
        sys.exit(1 if problems else 0)

    if not args.yes:
        confirm_or_exit(len(measures))

    _u, _n, problems = process_all(measures, dry_run=False, unreadable=unreadable)
    cs.emit(
        f"{cs.INDENT}[darktext.dim]Total time: [bold]{time.time() - start_time:.1f}[/bold]s[/darktext.dim]",
        console=console,
    )
    if problems:
        sys.exit(1)
