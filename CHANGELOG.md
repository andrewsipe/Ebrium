# Changelog

## [4.4.0] - 2026-12-22

### Added
- `ebrium view` opens a page in your browser. Drop fonts or folders on it to see the metrics in the files drawn over the ones Ebrium would write, with guides you can pin. Fonts stay on your computer and are not changed.

### Changed
- **A family always gets one box.** Every style shares it, centered on the tallest capital. Before, styles with different heights or depths could end up in two or more boxes, so the text jumped between them. Most families get the same numbers as before. About 1 in 12 change, usually by less than 5% of the em. If you add a style to a family you have already run, run the whole family again.
- Only full alphabets shape the box. Fractions, swashes and a style much deeper than the rest get the box without changing it.
- Fonts of ornaments, icons or frames keep the spacing they have, and the run names them. A font counts as ornaments when its name says so and its shapes, or the maker's own "pictorial" mark, agree. A font with real accented letters never counts. `--no-cluster` still includes every file.
- The Win box covers the outlines of every style in the family. Swash and shadow files used to be allowed to clip.
- The review names the files whose descenders sit past the line box. It no longer reports scripts, layers and unicase fonts, because they are not planned separately anymore.
- `-vv` on a normal run does the same as `-v`. The extra debug lines described the old plan.

### Fixed
- Previewing and then applying could give a variable font a Win box too small for its axis ends. A run also said "All families already normalized!" about a font in that state. Run Ebrium again to repair affected fonts.
- The check for "nothing to change" and the write now use the same calculation. A font that only lacks `USE_TYPO_METRICS` is updated, and a font whose line box varies by design no longer asks for confirmation on every run.
- `--span 0` keeps the line spacing a font has. It used to copy the typo values over hhea, set the line gap to 0 and turn on `USE_TYPO_METRICS`. The Win box can still grow to cover the outlines, but it never shrinks. A `--line-gap` you ask for is still written.
- A font that can't be opened counts as a problem in the closing line, and the run exits 1.
- `--no-cluster` covers every axis end of a variable font.
- A font with symbol name records, or with no English name, is grouped by its family name instead of its filename.
- A family name with square brackets no longer stops the run.
- Ctrl-C exits 130. It exited 0 while measuring.
- The docs said Caption and Display don't split a family. They do, and `--match` joins them.

### Removed
- The saved measurements in `.metrics_checkpoint.json`. Every run measures the fonts again. You can delete any copies left in your folders.

## [4.3.0] - 2026-11-26

### Fixed
- A variable font's Win box now covers every axis pole, not only the default instance. The write used to set `usWinAscent` and `usWinDescent` from the default outlines, which added clipping at an axis extreme to about a quarter of the variable fonts in a trial run (18 of 68 newly clipped, on top of 10 that already clipped). `ebrium probe` finds none after the write.
- A line box the design already varies (MVAR `hasc`, `hdsc` or `hlgp`) is left alone: typo, hhea and the line gap are not rewritten for that font. If the design already varies the clipping box (`hcla`, `hcld`), the Win box is not touched either.

## [4.2.0] - 2026-11-25

FontCore 0.8.2 vendored (see `FontCore/VENDOR.md`).

### Changed
- A run ends with one sentence ("Updated 3, unchanged 1, no problems.", or "Would update ..." in a preview), and the chip turns to a warning when a font could not be written. It replaces "Processing Completed!".
- Ebrium exits 1 when any font could not be written (it exited 0).

## [4.1.0] - 2026-11-25

FontCore 0.7.0 vendored (see `FontCore/VENDOR.md`).

### Changed
- File collection follows one set of rules: macOS junk (`._*`, `__MACOSX`) and hidden files and folders are skipped, each real file is listed once (a symlink and its target are one file), and a path that does not exist gets a warning. Binary formats are the default; this tool asks for TTX where it handles it. TTX is read only with `--use-ttx`, as before.
- Install and update instructions use `uv tool install` / `uv tool upgrade` (pipx is no longer mentioned).

## [4.0.4] - 2026-11-22

### Changed
- Vendored FontCore refreshed to v0.4.0. The modules this tool uses are byte-for-byte the same as in 0.3.1, so nothing changes in behavior; only the version stamp in `FontCore/VENDOR.md` moves.

## [4.0.3] - 2026-11-21

### Fixed
- Vendored FontCore is stamped as 0.3.1 (the 0.3.0 copy was labeled 0.2.4 in `FontCore/VENDOR.md`). No change to what the tool does.

## [4.0.2] - 2026-11-21

### Changed
- Vendored FontCore refreshed to v0.3.0 (console wording and counts: "1 file" / "3 files", `Finished`, one `Proceed?`). No change to what the tool does to fonts.

## [4.0.1] - 2026-11-20

### Fixed
- Writing metrics changed `head.modified` on every font. Fonts, including those rebuilt from `.ttx`, are now opened with `recalcTimestamp=False`.
- A regression test fails if a `TTFont()` open omits the flag.

## [4.0.0] - 2026-11-20

The command groups by family name and writes one centered line box.
`ebrium probe` reads metrics and does not write.

### Changed
- Capitals stay centered. If the box is under the span floor it grows
  while staying centered. A measured descender can lower the bottom past
  that floor. A tall accent does not raise the line box; Win covers it.
  The old 60/40 split and the x-height span bump are gone.
- A layer or swash is detected from the outlines, not the file name. When
  the cap still matches a sibling and the ink runs at least 10% of the em past
  that sibling, the file keeps the base line box and the extra ink may clip.
  Style words such as Caption or Display do not split the family.
  A color font family with a color table copies one box across its files.
  `--match` treats a filename form as the same family name: FamilyShort
  is Family Short.
- A family with no shared core still gets its line gap and still appears in
  the change report. The report follows the largest per-font move, so one
  changed style is not averaged away. Stopping a measurement keeps the fonts
  already measured.
- A family whose styles do not cluster still shares one line box, centered
  on the tallest cap. An ordinary weight spread inside one cluster does not.
  A shorter height cluster still joins that box when the tall cut is the core.
  A font with no readable family name is grouped by its filename.
  `--use-ttx` reads and writes `.ttx` XML.
- Cap height and x-height come from the outlines. `sCapHeight` and `sxHeight`
  are updated when they disagree and the OS/2 table is version 2 or newer.
  Use Typo Metrics is set only on version 4 or newer. An older table is left
  alone, and the run says the bit is not set.
- `--span 0` keeps each file's current ascender and descender. The line gap
  still follows `--line-gap`.
- `-y` reuses a checkpoint only while each file's size and modification time
  still match, and it skips the confirmation.
- A Review block lists only what is worth a look. It does not change the plan.
  A script or layer that leaves the shared box is listed with how much
  the line box would have moved if that file had stayed.
- A family with more than one cap height, such as Short and Tall under one
  name, shares one line box centered on the tallest cap.
- A script is an outline at least twice the em and heavier below the baseline.
  A face that only just crosses that line stays in the core.

- Vendored FontCore refreshed to v0.2.0 (see `FontCore/VENDOR.md`). A filename
  containing square brackets is no longer read as a console style tag. The copy
  is now produced by FontCore's `tools/vendor_fontcore.py`, with the module list
  under `[tool.fontcore-vendor]` in `pyproject.toml`.

### Removed
- `springy`, and the grouping commands `individual`, `family`, and
  `superfamily`. There is one command.
- The specialist flags: `--assume`, `--ignore-term`,
  `--exclude`, `--measure-only`, `--line-box`, `--line-box-from`,
  `--letter-height`, `--top-margin`, and `--max-adjustment`.

### Added
- `--span` sets the letter-span floor as a percent of the em (default 130).
- `--line-gap` adds space between lines as a percent of the em (default 0).
- `--no-cluster` skips the centered plan and sets one box from the
  family's outline extremes so nothing clips. Formerly `--safe-max`.
- `--match` pairs families whose names do not already group, so they
  share one line box. Formerly `--merge`. The old spelling still parses.
  A comma joins names that do not share text. Without a comma, the text is
  a key matched in the family name or filename. The first flag keeps a file.
- `--bbox-centered` keeps the family's span and centers each file on its
  bounding box instead of the cap height. Styles do not share a baseline.

## [3.2.2] - 2026-09-21

### Changed
- `--safe-max` help and its group title (`clustering override`) now make clear
  that clustering is the default under `family`, and `--safe-max` is an
  advanced opt-out for unpredictable or incorrectly detected metrics — not
  the primary clustering control.

## [3.2.1] - 2026-09-21

### Changed
- Reordered `--help` argument groups so non-metrics options come first
  (input → preview → grouping/clustering → detection) and metrics knobs
  last before `general` (vertical spacing → line box). Display-only;
  flag behavior unchanged. `probe` is unchanged (input → general).

## [3.2.0] - 2026-09-21

### Changed (breaking)
- Renamed `--ignore-prefix` to `--ignore-term` (`-i`). The old flag described
  stripping a "leading" token, but `FontSorter` drops a whole word
  case-sensitively wherever it appears in the family name. `grouping.py` and
  `validation.py` now read `args.ignore_term`.

### Changed
- `--combine` help and `family`/`superfamily` notes now state that each flag
  is one complete merge group: `--combine "A,B"` merges A and B, but
  `-c A -c B` creates two one-family groups (skipped with a warning), unlike
  `-i` / `--exclude` where repeats flatten the same way.
- `--letter-height` and `--top-margin` help document silent overrides:
  letter-height is a floor when auto-adjust is on (default); top-margin can
  be ignored when actual ascenders already exceed the requested margin.

## [3.1.0] - 2026-09-21

### Changed (breaking)
- Consolidated `--assume-script` / `--assume-decorative` / `--assume-unicase` /
  `--assume-uniwidth` into one repeatable flag:
  `-a, --assume TYPE:PATTERN` (e.g. `-a script:'*Swash*'`). A font can still
  match more than one type (script and decorative aren't exclusive), so this
  stays append-style rather than a single-choice flag. Bad types are argparse
  errors. `--exclude-measuring` stays separate — it excludes from calculations
  rather than classifying. `finalize_args` splits `--assume` back into the
  four list attributes `measurements.py` already expects.
- Added short flags where a letter means the same thing in every subcommand
  that exposes it: `-l`/`-t`/`-c`/`-i`/`-e`/`-b`/`-a` for `--letter-height`,
  `--top-margin`, `--combine`, `--ignore-prefix`, `--exclude`, `--line-box`,
  `--assume`. Left long-only: `--max-adjustment`, `--safe-max`,
  `--no-auto-adjust`, `--use-ttx`, `--line-box-from`.

## [3.0.1] - 2026-09-21

### Fixed
- Subcommand usage lines doubled on Python &lt; 3.14
  (`usage: ebrium {individual,...} [options] [PATH ...] individual [options]...`)
  because `add_subparsers()` built each subparser's `prog` from the parent's
  custom `usage=` string. Pass `prog=PROG` so each expands to
  `ebrium individual` / `ebrium family` / etc. (3.14 already ignored the
  custom usage when building the prefix; this matches that on older
  versions.)

### Changed
- Dropped `--max-adjustment` from `ebrium individual`. The pull check in
  `plan_identical_metrics` only fires when `len(main_cluster) > 1`, and
  individual mode always plans one font at a time, so the flag was a
  silent no-op — the same class of problem the subcommand split was meant
  to turn into an argparse error. Still present under `family` /
  `superfamily`.
- `ebrium probe -v` help now notes that repeating (`-vv`) has no extra
  effect (`cli.py` only checks `verbose >= 1` for probe).

## [3.0.0] - 2026-09-21

### Changed (breaking)
- Replaced the flat flag surface with required subcommands:
  `ebrium {individual,family,superfamily,probe} [options] [PATH ...]`.
  There's no default subcommand — `ebrium fonts/ -r` (implicit `family`)
  no longer works; use `ebrium family fonts/ -r`.
- `--grouping {family, family-safe-max, superfamily, individual}` is gone.
  `family`/`superfamily`/`individual` are now subcommand names;
  `family-safe-max` is `--safe-max`, a plain boolean scoped to the
  `family` subcommand.
- `--probe-variation-metrics` is gone; use the `probe` subcommand
  (`ebrium probe fonts/ -r`). It never touched grouping, measurement, or
  config, so it was always a separate tool wearing a flag.
- `--exclude` only exists under `superfamily` now (previously accepted
  everywhere with a runtime warning that it "only applies to
  `--grouping superfamily`").
- `--combine`, `--ignore-prefix`, `--line-box`, `--line-box-from`, and
  `--report` only exist under `family`/`superfamily`. Using them under
  `individual` or `probe` is now an "unrecognized arguments" error instead
  of a silent no-op with a runtime warning.
- All parsers set `allow_abbrev=False`. Previously, `--exclude` typed under
  `individual` silently prefix-matched `--exclude-measuring` (the only
  flag there starting with `--exclude`) instead of erroring, since
  argparse's default abbreviation matching doesn't check whether the two
  flags mean the same thing.

### Fixed
- `--help` sections built from `FontCore.core_cli_help`'s shared grid
  (examples, notes) could silently drop text: Rich's default column
  `overflow="ellipsis"` truncated an over-long final word instead of
  wrapping it (e.g. `--line-box-from`'s help used to end
  "...--line-box force-baselin…" with `e)` dropped). Grids now use
  `overflow="fold"`.

### Added
- `RichHelp`'s `panel` parameter accepts `False` to omit the safety panel
  entirely; used by `probe`, which never writes anything.

## [2.1.0] - 2026-09-21

### Changed (breaking)
- Folded `--force-baseline-main-cluster` into `--line-box` as a fourth
  choice, `force-baseline-main-cluster`. It never had a value of its own —
  it only ever narrowed which font `--force-baseline` uses as a reference
  — so it reads better as a mode than a sibling flag (same reasoning as
  folding `--safe-max` into `--grouping` in 2.0.0)
- `--line-box-from PATH_OR_GLOB` now implies `--line-box force-baseline`
  when `--line-box` is left at its default (`auto`), instead of silently
  doing nothing until both flags were passed together

### Added
- `--help` now prints the `--grouping modes` and `--line-box modes` tables
  immediately after their own argument group instead of only at the very
  end, via a new `inline` hook on `RichHelp` and a per-group
  `HelpFormatter` pass in `FontCore.core_cli_help`

## [2.0.0] - 2026-09-21

### Changed (breaking)
- Consolidated the grouping-mode flags into one choice argument:
  `--family`/`--superfamily`/`--individual`/`--safe-max` are gone; use
  `--grouping {family, family-safe-max, superfamily, individual}`
  (default unchanged: `family`)
- Consolidated the line-box flags into one choice argument:
  `--force-baseline`/`--safe-hhea` are gone; use
  `--line-box {auto, force-baseline, safe-hhea}` (default unchanged: `auto`).
  These were already mutually exclusive at runtime (`--safe-hhea` silently
  overrode `--force-baseline`); the parser now enforces that instead of
  hiding it.
- Renamed `--force-baseline-from` → `--line-box-from` and
  `--force-baseline-main-cluster` → `--line-box-main-cluster` to read as
  sub-options of `--line-box`
- `--help` gained `--grouping modes` and `--line-box modes` footer tables
  explaining each choice (via new `FontCore.core_cli_help.choices_section`)

## [1.0.1] - 2026-09-21

### Changed
- FontFixer-style `--help`: grouped options, safety panel, examples, notes, exit codes
- Shared `FontCore.core_cli_help`; parser lives in `ebrium.cli_parser`
- `--safe-max` is a real mutually exclusive grouping-mode flag
- One-line option help; interaction rules moved to notes footer
- Pinned `prog=ebrium`, hand-written usage, `--version`

## [1.0.0] - 2026-09-21

### Added
- Initial standalone ebrium package (from FontMetricsNormalizer)
- Vendored FontCore subset for GitHub-installable packaging
