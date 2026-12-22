# Ebrium

**Version 4.3.0** · [Docs](https://www.andrewsipe.com/Ebrium/)

When the fonts in a family come from different sources, or were made at different times, their line spacing often doesn't agree. Switch from Regular to Bold and the text jumps; accents get clipped at the top of a text box; one weight sits higher on the line than the others.

`ebrium` measures every font in a family and gives them all one shared, centered line spacing. It only changes the spacing settings: the letters themselves stay exactly as they are.

## What it does

- **Measures** the tallest and deepest parts of the letters: capitals, lowercase, ascenders, descenders and accented capitals.
- **Shares** one line box across every style of a family, so switching styles doesn't move your text.
- **Keeps extras from taking over.** Swash, shadow and fraction fonts get the family's box, but they don't shape it. Fonts of ornaments, icons or frames keep the spacing they have, and the run names them.
- **Writes it so apps agree.** The same spacing is written to each of the settings Mac, Windows and web browsers read.

Fonts are grouped by family name. Variable fonts are included too.

## Install

You need [uv](https://docs.astral.sh/uv/), a small tool that installs Python command-line apps:

```bash
uv tool install "git+https://github.com/andrewsipe/Ebrium.git"
```

To update later, run `uv tool upgrade ebrium`.

## Try it safely

Ebrium saves its changes over your original fonts, with no backup. Preview first, and work on copies:

```bash
ebrium -r -n fonts/        # preview; changes nothing
ebrium probe -r fonts/     # just read the current spacing
ebrium view                # see it: drop fonts on a page in your browser
ebrium -r fonts/           # apply
```

`ebrium view` draws the spacing your fonts have now over the spacing Ebrium would give them, for a whole family side by side. Line up the baselines to compare the boxes, or the tops of the text boxes to see how far the text jumps between styles. Click to pin a guide. Fonts stay on your computer, and nothing is changed.

Run it last, after the names are final, because it groups fonts by their family name.

## Part of a set of font tools

Ebrium is one of a few small tools for collecting and cleaning up fonts. Each does one job, and they're meant to run in this order:

| Tool | What it does |
|---|---|
| [FontCatalyst](https://github.com/andrewsipe/FontCatalyst) | Turns web fonts (WOFF, WOFF2) back into fonts you can install |
| [Filename_Tools](https://github.com/andrewsipe/Filename_Tools) | Tidies filenames into one pattern |
| [FileRenamer](https://github.com/andrewsipe/FileRenamer) | Renames font files from the names inside them, and sets aside duplicates |
| [FontNameID](https://github.com/andrewsipe/FontNameID) | Fixes the names inside the fonts |
| [FontFixer](https://github.com/andrewsipe/FontFixer) | Fixes italic, bold and other technical settings |
| **Ebrium** | Evens out line spacing across a family |

The [run order](https://andrewsipe.github.io/FontCore/run-order.html) page explains why. For variable fonts, [VarFontStudio](https://github.com/andrewsipe/VarFontStudio) is a Mac app for the step after these: planning instances and their names.

## Reference

```bash
ebrium -r --no-cluster fonts/                      # fit the very tallest and deepest marks, so nothing clips
ebrium -r --match "Family A,Family B" fonts/       # give two family names one shared box
```

- The box is written to the typo and hhea metrics, with a line gap of 0 and `USE_TYPO_METRICS` on (OS/2 version 4 or later). The Windows clipping box (`usWinAscent` and `usWinDescent`) covers the outlines, and for a variable font every end of every axis. `unitsPerEm` is never changed.
- A family name that adds Caption or Display counts as its own family. `--match` joins it to the others.
- Works with TTF, OTF, WOFF and WOFF2, and TTX files with `--use-ttx`.

The [docs site](https://www.andrewsipe.com/Ebrium/) explains the line box with pictures, how to read a run, and every option. `ebrium --help` lists the options too.

## Development

From a clone: `uv tool install --editable .`. Tests: `python -m unittest discover -s tests`. Ebrium was called FontMetricsNormalizer. Changes are listed in the [changelog](CHANGELOG.md).
