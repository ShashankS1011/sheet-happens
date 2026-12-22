<p align="center">
  <img src="assets/logo.png" width="220" alt="Sheet Happens logo">
</p>

<h1 align="center">Sheet Happens</h1>

<p align="center"><em>Excel quietly turns genes into Tuesdays.</em></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License"></a>
  <a href="https://github.com/himanshu5trpth/sheet-happens/releases/tag/v0.1.0"><img src="https://img.shields.io/badge/version-0.1.0-informational.svg" alt="Version 0.1.0"></a>
  <a href="#install"><img src="https://img.shields.io/badge/platforms-ChatGPT%20%7C%20Codex%20%7C%20Claude%20%7C%20Antigravity-2ea44f.svg" alt="Platforms: ChatGPT, Codex, Claude, Antigravity"></a>
  <a href=".github/workflows/ci.yml"><img src="https://img.shields.io/badge/CI-unittest%20%28py3.10--3.12%29-brightgreen.svg" alt="CI status"></a>
</p>

**Sheet Happens** (`sheetfix` / `/sheetfix`) audits `.xlsx`, `.xlsm`, `.csv`, and `.tsv` files before analysis scripts touch them. It runs on Python 3.10+ standard library modules alone, with zero `openpyxl` and zero `pandas` dependencies. The tool parses raw OpenXML archives and CSV bytes, catches silent spreadsheet corruption, writes clean UTF-8 CSV and JSONL exports, renders an offline dark-mode HTML **Workbook Crime Scene Dossier**, and seals every run with a SHA-256 `sheetfix-receipt.json`.

## Why it matters and who benefits

Spreadsheets break silently. A gene symbol becomes a date serial, a hidden row conceals an excluded patient, a yellow cell carries the entire review status, or an unrefreshed formula cache serves a stale sum to headless readers.

- **Bioinformaticians and biologists** catch `MARCH1`, `SEPT2`, `DEC1`, `OCT4`, and `SEP15` date coercions and get modern HGNC safe aliases (`MARCHF1`, `SEPTIN2`, `DELEC1`, `POU5F1`, `SELENOF`) before publishing supplements.
- **Data engineers and analysts** detect hidden sheets, hidden rows, hidden columns, merged multi-row headers, stale `<v>` formula caches, stripped leading zeros, and IEEE-754 scientific-notation ID loss.
- **Students and researchers working across locales** fix CP1252 mojibake (`Ã©` to `é`), convert European decimals (`1.234,56` to `1234.56`), and clear mixed missing sentinels (`-999`, `N/A`, `#DIV/0!`).
- **CI and reproducibility teams** add `--fail-on corruption` so exit code `1` stops defective tables from entering plots, models, or manuscripts.

## How it works

<p align="center">
  <img src="assets/overview.png" width="900" alt="Sheet Happens quick overview diagram">
</p>

## See it run

![Sheet Happens terminal audit, dark-mode HTML Crime Scene Dossier, and SHA-256 receipt pass](assets/demo.gif)

Read the verbatim CLI output from the bundled `examples/cursed-biomarker-workbook` fixture in [assets/demo-transcript.txt](assets/demo-transcript.txt).

## Install

| Platform | Command or steps | Slash / CLI syntax |
| --- | --- | --- |
| **Claude** | `claude plugin marketplace add himanshu5trpth/sheet-happens` then `claude plugin install sheet-happens@sheet-happens-marketplace` | `/sheetfix` or `/sheet-happens` |
| **Antigravity** | Install from marketplace manifest `.agents/plugins/marketplace.json`, or clone into your skills directory | `/sheetfix` or `/sheet-happens` |
| **ChatGPT / Codex** | Add this repository as a plugin/skill using root `plugin.json` | Ask for `sheet-happens` / `sheetfix` |
| **Direct ZIP / CLI** | Download the repo ZIP or clone it, then run `pip install -e .` (or invoke `./sheetfix` / `sheetfix.cmd` directly) | `sheetfix --help` |

### Clone and run locally

```bash
git clone https://github.com/himanshu5trpth/sheet-happens.git
cd sheet-happens
pip install -e .
sheetfix --help
```

No `pip install`? Run the launchers directly:

```bash
# macOS / Linux
./sheetfix examples/cursed-biomarker-workbook --verbose --dry-run

# Windows
sheetfix.cmd examples\cursed-biomarker-workbook --verbose --dry-run
```

## Quick start

Audit a folder of raw files without writing outputs:

```bash
sheetfix examples/cursed-biomarker-workbook --verbose --dry-run
```

Export clean UTF-8 CSV/JSONL files, extract cell highlight colors, generate the offline HTML dossier, save the SHA-256 receipt, and enforce the corruption gate:

```bash
sheetfix examples/cursed-biomarker-workbook \
  --export-clean out/clean \
  --receipt out/sheetfix-receipt.json \
  --html out/crime-scene-dossier.html \
  --extract-color-labels \
  --config sheet-happens/assets/sheetfix.config.example.json \
  --fail-on corruption
```

Re-audit an exported clean CSV to confirm zero corruption findings (exit code `0`):

```bash
sheetfix out/clean/lab_export_eu_clean.csv --fail-on corruption
```

## Command options

| Flag | Purpose |
| --- | --- |
| `FILES...` | Audit one or more `.xlsx`, `.xlsm`, `.csv`, or `.tsv` files or directories |
| `--sheet NAME_OR_INDEX` | Inspect only the named worksheet or 1-based sheet index |
| `--config FILE` | Load custom `header_rows`, `extra_sentinels`, and `color_labels` from JSON |
| `--export-clean DIR` | Write clean UTF-8 CSV and JSONL files into `DIR` |
| `--receipt FILE` | Write SHA-256 repair receipt JSON to `FILE` |
| `--include-hidden` | Retain hidden rows on export and mark them with `_row_hidden=true` |
| `--extract-color-labels` | Write non-default cell fill colors into `_cell_highlight_color` (and `_color_label` with config) |
| `--locale {auto,us,eu}` | Set CSV decimal parser mode |
| `--output FILE`, `-o FILE` | Write the text, JSON, or Markdown report to `FILE` |
| `--html FILE` | Write the offline dark-mode HTML **Workbook Crime Scene Dossier** |
| `--format {text,json,markdown}` | Choose report serialization format |
| `--fail-on {corruption,warning}` | Exit with code `1` when findings meet or exceed the selected severity |
| `--dry-run` | Run the full audit without writing `--export-clean`, `--receipt`, or `--html` |
| `--verbose`, `-v` | Print suggested fixes, flattened header previews, and per-file progress |
| `--version` | Print installed version (`0.1.0`) |
| `--help`, `-h` | Show CLI usage and exit |

## Checks performed

| Check code | Severity | What it catches |
| --- | --- | --- |
| `GENE_DATE_COERCION` | `CORRUPTION` | Serial dates or date strings inside gene columns matching HGNC date-vulnerable symbols |
| `DATE_IN_GENE_COLUMN` | `CORRUPTION` | Any other date serial stored inside a gene-named column |
| `STALE_FORMULA_CACHE` | `CORRUPTION` | Arithmetic formula `<f>` whose cached XML `<v>` disagrees with recomputed value |
| `EXCEL_ERROR_CELL` | `CORRUPTION` | Baked `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!`, or `#NULL!` tokens |
| `SCI_NOTATION_ID_LOSS` | `CORRUPTION` / `WARNING` | Scientific-notation IDs such as `1.23457E+15` that drop precision |
| `FLOAT_PRECISION_ID_LOSS` | `CORRUPTION` | Numeric IDs with 16+ digits exceeding IEEE-754 float precision |
| `MOJIBAKE_ENCODING` | `CORRUPTION` | UTF-8 bytes misread as CP1252/Latin-1 (for example `CafÃ©` instead of `Café`) |
| `RAGGED_ROW` | `CORRUPTION` | CSV rows whose column count disagrees with the header row |
| `MIXED_DECIMAL_LOCALE` | `CORRUPTION` | US (`1,234.56`) and European (`1.234,56`) decimals mixed in one file |
| `HIDDEN_SHEET` | `WARNING` | Worksheets with `state="hidden"` or `state="veryHidden"` |
| `HIDDEN_ROWS` | `WARNING` | Rows with `hidden="1"` (omitted on export unless `--include-hidden`) |
| `HIDDEN_COLUMNS` | `WARNING` | Columns with `hidden="1"` in worksheet XML |
| `COLOR_ONLY_ENCODING` | `WARNING` | Non-default cell fill colors carrying status meaning in data rows |
| `LEADING_ZERO_STRIPPED` | `WARNING` | Numeric ZIP, FIPS, ICD, or accession codes missing leading zeros |
| `EU_DECIMAL_LOCALE` | `WARNING` | Comma-decimal European formatting normalized on clean export |
| `SENTINEL_MISSING_TOKEN` | `WARNING` | Mixed missing tokens (`-999`, `9999`, `N/A`, `.`, `TBD`, `NaN`) |
| `NON_UTF8_ENCODING` | `WARNING` | Files encoded as CP1252 or Latin-1 instead of UTF-8 |
| `DATE_1904_EPOCH` | `WARNING` | Workbooks using Mac Excel `date1904="1"` epoch |
| `NON_COMMA_DELIMITER` | `INFO` | Semicolon, tab, or pipe delimiter detected in CSV/TSV |

## Detailed workflow

<p align="center">
  <img src="assets/architecture.png" width="960" alt="Sheet Happens full component architecture diagram">
</p>

1. **Archive and byte inspection** (`xlsx_openxml_inspector.py`, `csv_forensics.py`):
   - Open `.xlsx` / `.xlsm` ZIP archives under size, path-traversal, and compression-ratio guards.
   - Read `workbook.xml` (`date1904`, sheet visibility), `workbook.xml.rels`, `sharedStrings.xml` (including rich text `<r><t>`), `styles.xml` (`numFmts`, `cellXfs`, RGB/indexed/theme fills), and worksheet XML (`cols`, `rows`, `mergeCells`, `<f>`, `<v>`).
   - Detect BOM/UTF-8/CP1252/Latin-1, sniff delimiters, verify row widths, classify numeric locale, and flag mojibake and sentinel tokens in CSV/TSV inputs.
2. **Gene and identifier forensics** (`gene_and_id_coroner.py`):
   - Map Excel serial dates and date-like text inside gene columns against `sheet-happens/assets/hgnc_date_vulnerable_genes.json`.
   - Flag scientific-notation IDs, 16+ digit numeric IDs, and stripped leading-zero codes without inventing lost digits.
3. **Safe formula verification, header flattening, and export** (`formula_and_header_rescuer.py`):
   - Evaluate `SUM`, `AVERAGE`, `MIN`, `MAX`, `COUNT`, `PRODUCT`, `ABS`, `ROUND`, and basic `+ - * /` cell references with a recursive-descent parser (no `eval()`).
   - Broadcast merged top-row header spans into `parent__child` `snake_case` columns.
   - Optionally append `_cell_highlight_color` and `_color_label`, omit or mark hidden rows, repair verified mojibake, convert EU decimals, clear sentinels, and emit UTF-8 CSV + JSONL + SHA-256 `sheetfix-receipt.json`.
4. **Dossier rendering and CI gate** (`html_dossier.py`, `sheetfix.py`):
   - Write an offline dark-mode HTML **Workbook Crime Scene Dossier** with tabs, color swatches, header pills, and before/after tables.
   - Return exit code `1` when `--fail-on` triggers, or `0` when the audit clears.

## Bundled example fixture

Explore `examples/cursed-biomarker-workbook/`:

- `biomarker_study_raw.xlsx`: Real binary OpenXML workbook with merged 2-row headers, hidden column `H`, hidden excluded-patient row (`PT-004`), hidden sheet (`Old_Draft_DoNotUse`), yellow/red status fills, `MARCH1`/`SEPT2`/`DEC1` serial dates, stale `=SUM(D4:D7)` cache (`46.4` vs `151.4`), `#REF!`, stripped leading zero (`419`), and `1.23457E+15`.
- `lab_export_eu.csv`: Semicolon-delimited file with mojibake (`CafÃ©`, `RenÃ©`), European decimals (`1.234,56`), and mixed sentinels (`-999`, `N/A`, `#DIV/0!`).
- `clean/`: Expected clean exports, `sheetfix-receipt.json`, and `crime-scene-dossier.html` generated by running `sheetfix`.

## Development and tests

```bash
python -m unittest discover -s tests -v
```

`tests/test_sheetfix.py` runs end-to-end checks on the OpenXML fixture, 1900/1904 date conversion, stale formula drift, hidden rows (`--include-hidden`), color extraction (`--extract-color-labels`), EU CSV cleaning and exit-0 re-audit, string gene-date coercion, ragged CSV rows, `--dry-run`, `--sheet`, `--format`, `--output`, `--html`, `--config`, `--version`, and `--help`.

## Repository layout

- `sheet-happens/`: Canonical skill folder (`SKILL.md`, `scripts/`, `assets/`, `references/`).
- `skills/sheet-happens/` and `skills/sheetfix/`: Mirrored skill folders for native Claude and Antigravity discovery.
- `plugin.json`, `.claude-plugin/`, `.agents/plugins/`: Multi-platform manifests.
- `examples/cursed-biomarker-workbook/`: Real fixture workbook, EU CSV, and clean outputs.
- `tests/`: Stdlib `unittest` suite.

## License

MIT License. Copyright (c) 2026 Himanshu Tripathi. See [LICENSE](LICENSE).
