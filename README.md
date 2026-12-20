# RMG Sans

**RMG Sans** is a neo-grotesque sans-serif font family derived from [Inter](https://github.com/rsms/inter) (SIL OFL 1.1) for [Rail Map Toolkit](https://railmapgen.org).

It ships with the full reproducible build pipeline, upstream `Inter` TTF sources, verification checks, and prebuilt **TTF** (for desktop / Tauri / `resvg` / native rendering) and **WOFF2** (for web) font binaries.

## Faces

| Style | Weight | TTF | WOFF2 |
| --- | --- | --- | --- |
| Regular | 400 | `dist/ttf/RMGSans-Regular.ttf` | `dist/woff2/RMGSans-Regular.woff2` |
| Bold | 700 | `dist/ttf/RMGSans-Bold.ttf` | `dist/woff2/RMGSans-Bold.woff2` |
| Italic | 400 | `dist/ttf/RMGSans-Italic.ttf` | `dist/woff2/RMGSans-Italic.woff2` |
| Bold Italic | 700 | `dist/ttf/RMGSans-BoldItalic.ttf` | `dist/woff2/RMGSans-BoldItalic.woff2` |

## Key Modifications from Inter

- **Metric calibration**: Calibrates UPM scaling and advance widths across printable ASCII (`0x20–0x7E`) and common transit punctuation (`·`, `•`, `–`, `—`) while keeping native `Inter` outlines intact whenever proportional sidebearing adjustment suffices.
- **Tabular transit numerals**: Standardizes digits `0–9` and `*.tf` to `0.5562em` advance width with controlled ink width; derives a clean uniform-shaft `1` (`0.728em` cap height, no bottom serif) and softly curved `7` from `Inter`'s native outlines.
- **Kerning cleanup**: Zeroes all digit-involving GPOS kerning pairs and dampens residual non-digit micro-kerning.
- **OFL metadata**: Writes full `RMG Sans` family identity, `OS/2.achVendID = "RMG "`, dual SIL OFL 1.1 copyright notices, attribution-only trademark/designer notices, and an embedded modification and SIL OFL 1.1 section 4 non-endorsement description (`nameID=10`) into Windows Unicode `(3, 1, 0x409)` `name` records while removing legacy Mac `platformID=1` and upstream `nameID=12` records.

## Directory Layout

- `sources/` — Upstream `Inter` `.ttf` source fonts and `Inter-LICENSE.txt`.
- `scripts/config.json` — Calibration parameters and face specifications.
- `scripts/build.py` — Reproducible build & verification script generating both `.ttf` and `.woff2`.
- `scripts/test_build.py` — Unit and regression tests for geometry, spacing, GPOS, and OFL metadata.
- `dist/ttf/` — Final TrueType (`.ttf`) fonts for desktop and `resvg` rendering.
- `dist/woff2/` — Final WOFF2 (`.woff2`) web fonts.
- `LICENSE` — SIL Open Font License 1.1 for RMG Sans.

## Build & Verify

Requires Python 3.10+ with dependencies in `requirements.txt`:

```sh
python3 -m pip install -r requirements.txt

# Build dist/ttf/*.ttf and dist/woff2/*.woff2 from sources/
python3 scripts/build.py

# Verify committed dist/ fonts without modifying files
python3 scripts/build.py --check

# Run regression unit tests
python3 -m unittest discover -s scripts -p "test_*.py" -v
```

## License

RMG Sans is licensed under the **SIL Open Font License, Version 1.1** (see [`LICENSE`](LICENSE)).

- Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter)
- Copyright (c) 2026 Rail Map Toolkit (https://railmapgen.org)

In accordance with SIL OFL 1.1 section 4, upstream authors are acknowledged solely for attribution and do not endorse this modified version.
