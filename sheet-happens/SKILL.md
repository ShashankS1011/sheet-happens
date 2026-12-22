---
name: sheet-happens
description: Audit and rescue corrupted .xlsx workbooks and .csv/.tsv exports using pure Python stdlib OpenXML forensics before analysis. Detects Excel gene-to-date coercions (MARCH1/SEPT2/DEC1/OCT4), stale cached formula values, hidden sheets/rows/columns, merged multi-row headers, color-only status fills, scientific-notation and leading-zero ID loss, CP1252 mojibake, European decimals, ragged rows, and mixed sentinel tokens. Exports clean UTF-8 CSV/JSONL, an offline dark-mode HTML Crime Scene Dossier, and a SHA-256 repair receipt. Use when asked to inspect, audit, debug, clean, rescue, or validate spreadsheets, Excel workbooks, supplementary tables, or messy CSVs.
---

# Sheet Happens

Excel quietly turns genes into Tuesdays. **Sheet Happens** (`sheetfix` / `/sheetfix`) inspects raw `.xlsx` OpenXML archives and `.csv`/`.tsv` byte streams using zero third-party dependencies, exposes silent corruption before your analysis code sees it, and writes clean UTF-8 tables with a SHA-256 receipt.

## When to use this skill

- Before ingesting any `.xlsx`, `.xlsm`, `.csv`, or `.tsv` file into Python, R, SQL, or a paper supplement.
- When gene symbols (`MARCH1`, `SEPT2`, `DEC1`, `OCT4`, `SEP15`) turned into dates or numeric IDs look truncated (`1.23457E+15`, missing leading zeros).
- When formulas look suspicious, rows appear to vanish (`hidden="1"`), or lab analysts encode status purely through yellow/red cell highlights.
- When CSVs contain mojibake (`Ã©`), European decimals (`1.234,56`), semicolon delimiters, ragged rows, or mixed sentinels (`-999`, `N/A`, `#DIV/0!`).

## Core workflow

1. **Inspect first (read-only dry run):**
   Run `scripts/sheetfix.py` against the file or directory with `--verbose` (add `--dry-run` if passing export flags during preview).
   ```bash
   python3 sheet-happens/scripts/sheetfix.py <path> --verbose --dry-run
   ```
   On Windows or installed CLI:
   ```bash
   sheetfix <path> --verbose --dry-run
   ```

2. **Check the forensic verdict:**
   Read every `CORRUPTION` and `WARNING` finding before changing anything.
   - `GENE_DATE_COERCION`: Never guess blindly. Check the raw upstream instrument/sequencing file and migrate old symbols to modern HGNC safe aliases using `assets/hgnc_date_vulnerable_genes.json`.
   - `STALE_FORMULA_CACHE`: Compare formula text `<f>`, cached XML `<v>`, and recomputed value. Flag drift to the workbook owner.
   - `HIDDEN_SHEET` / `HIDDEN_ROWS` / `HIDDEN_COLUMNS`: Confirm whether excluded patients or draft sheets should stay excluded or be retained with `--include-hidden`.
   - `COLOR_ONLY_ENCODING`: Map fill colors to explicit labels in a JSON config (`assets/sheetfix.config.example.json`) and pass `--extract-color-labels`.
   - `SCI_NOTATION_ID_LOSS` / `LEADING_ZERO_STRIPPED`: Demand the unrounded text export from upstream; never invent dropped digits.

3. **Export clean data, HTML dossier, and SHA-256 receipt:**
   ```bash
   sheetfix <path> \
     --export-clean clean_out \
     --receipt clean_out/sheetfix-receipt.json \
     --html clean_out/crime-scene-dossier.html \
     --extract-color-labels \
     --locale auto \
     --format markdown
   ```

4. **Gate downstream pipelines:**
   Pass `--fail-on corruption` (or `--fail-on warning`) in CI/reproducibility pipelines so exit code `1` blocks silent bad data from entering plots or tables.

## Bundled scripts, assets, and references

- `scripts/sheetfix.py`: Main CLI entry point (stdlib only, Python >=3.10).
- `scripts/engine/xlsx_openxml_inspector.py`: Safe OpenXML ZIP/XML reader (`date1904`, shared strings, rich text, styles, fills, merges, hidden rows/cols/sheets, ZIP-bomb guard).
- `scripts/engine/csv_forensics.py`: Encoding/BOM detection, delimiter sniffer, ragged-row checker, mojibake repair, US/EU locale detector, sentinel scanner.
- `scripts/engine/gene_and_id_coroner.py`: HGNC gene-date collision lookup, scientific-notation ID loss, >15-digit integer loss, stripped leading-zero detection.
- `scripts/engine/formula_and_header_rescuer.py`: Recursive-descent safe arithmetic evaluator (no `eval()`), merged multi-row header flattener, color extraction, UTF-8 CSV/JSONL exporter, SHA-256 receipt generator.
- `scripts/engine/html_dossier.py`: Offline dark-mode HTML **Workbook Crime Scene Dossier** renderer.
- `assets/hgnc_date_vulnerable_genes.json`: Curated HGNC vulnerable gene collision map.
- `assets/sheetfix.config.example.json`: Example config for `header_rows`, `extra_sentinels`, and `color_labels`.
- `references/spreadsheet-failure-modes.md`: Full technical catalog of failure modes and remediation rules.
- `references/worked-example.md`: End-to-end walkthrough on `cursed-biomarker-workbook`.

## Safety rules

- Never overwrite the original raw workbook or CSV.
- Never silently drop hidden rows without documenting them in `sheetfix-receipt.json`.
- Never fabricate digits lost to scientific notation or overwrite gene symbols without flagging for upstream confirmation.
- Report exact SHA-256 digests and finding counts to the user.
