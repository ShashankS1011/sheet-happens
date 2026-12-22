# Worked Example: Auditing `cursed-biomarker-workbook`

This example walks through auditing the bundled example directory `examples/cursed-biomarker-workbook/`, which contains both a defective `.xlsx` workbook and a semicolon-delimited European `.csv` export.

## Input files

- `biomarker_study_raw.xlsx`: Contains a 2-row merged header (`A1:B1`, `C1:E1`, `F1:G1`), a hidden column (`H`), a hidden excluded-patient row (`hidden="1"`), a hidden worksheet (`Old_Draft_DoNotUse`), yellow/red fill colors without status text, `MARCH1`/`SEPT2`/`DEC1` gene symbols stored as Excel date serials, a stale cached `<v>` on `=SUM(D4:D7)`, a `#REF!` error cell, a stripped leading-zero code, and a scientific-notation barcode (`1.23457E+15`).
- `lab_export_eu.csv`: Semicolon-delimited file with CP1252/UTF-8 mojibake (`Ã©`), European decimals (`1.234,56`), mixed sentinels (`-999`, `N/A`, `#DIV/0!`), and string date coercion (`1-Mar`, `2-Sep`).

## Command

```bash
sheetfix examples/cursed-biomarker-workbook \
  --export-clean out/clean \
  --receipt out/sheetfix-receipt.json \
  --html out/crime-scene-dossier.html \
  --extract-color-labels \
  --config sheet-happens/assets/sheetfix.config.example.json \
  --verbose \
  --fail-on corruption
```

## Expected behavior

1. Exits with code `1` because `--fail-on corruption` triggered on gene-date coercions, stale formula cache drift, `#REF!`/`#DIV/0!`, scientific-notation ID loss, and mojibake.
2. Writes clean UTF-8 CSV and JSONL exports into `out/clean/`:
   - Multi-row merged headers flattened into `patient_info__patient_id`, `patient_info__gene_symbol`, `biomarker_readings__baseline_val`, `biomarker_readings__week4_val`, `biomarker_readings__delta_sum`, etc.
   - Hidden excluded-patient row omitted (logged in `hidden_rows_skipped`).
   - `_cell_highlight_color` and `_color_label` columns added because `--extract-color-labels` and `--config` were supplied.
   - European decimals converted (`1.234,56` -> `1234.56`), mojibake repaired (`CafÃ©` -> `Café`), and sentinel/error tokens cleared to empty strings.
3. Writes `out/sheetfix-receipt.json` with SHA-256 hashes of inputs and outputs plus cell-level accounting for every repair and flag.
4. Writes `out/crime-scene-dossier.html`, an offline dark-mode interactive report with tabs for both files, color swatches, flattened header pills, and before/after tables.

## Checking the clean CSV

Running `sheetfix` on the exported clean CSV produces zero corruption findings (exit code `0`) when no unrecoverable raw source defects remain in the clean table:

```bash
sheetfix out/clean/lab_export_eu_clean.csv --fail-on corruption
```
