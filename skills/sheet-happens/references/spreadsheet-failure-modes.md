# Spreadsheet Failure Modes Caught by Sheet Happens

This reference catalogs silent corruption classes found in real `.xlsx` workbooks and `.csv` exports, how OpenXML stores them, and how `sheetfix` handles each one.

## 1. Gene-to-Date Coercion (`GENE_DATE_COERCION`, `DATE_IN_GENE_COLUMN`)

- **What happens:** Excel parses symbols such as `MARCH1`, `SEPT2`, `DEC1`, `OCT4`, and `SEP15` as calendar dates and replaces them with serial integers (`46082` for `2026-03-01` under the 1900 epoch) styled with a date `numFmtId`.
- **How `sheetfix` detects it:** Parses `xl/styles.xml` (`numFmts` and `cellXfs`), converts serial integers using the workbook's `date1904` setting, checks date-formatted strings (`1-Mar`, `02-Sep`, `2026-03-01`) inside gene-like columns, and maps `(month, day)` against `assets/hgnc_date_vulnerable_genes.json`.
- **Remediation:** Never auto-rename silently without checking the raw instrument or sequencing source. Confirm against upstream IDs and migrate symbols to date-safe HGNC aliases (`MARCHF1`, `SEPTIN2`, `DELEC1`, `POU5F1`, `SELENOF`) stored as text (`@`).

## 2. Stale Formula Cache (`STALE_FORMULA_CACHE`)

- **What happens:** OpenXML stores both the formula `<f>` and the last calculated value `<v>`. Programmatic edits or disabled auto-recalculation leave `<v>` stale. Libraries that read `data_only=True` silently consume the wrong number.
- **How `sheetfix` detects it:** Parses `<f>` and `<v>` directly from worksheet XML and runs a recursive-descent arithmetic evaluator (`SUM`, `AVERAGE`, `MIN`, `MAX`, `COUNT`, `PRODUCT`, `ABS`, `ROUND`, `+ - * /`) without `eval()`.
- **Remediation:** Recalculate in Excel or LibreOffice, or use `--export-clean` which writes the recomputed safe numeric value into the clean CSV/JSONL and records the drift in `sheetfix-receipt.json`.

## 3. Hidden Sheets, Rows, and Columns (`HIDDEN_SHEET`, `HIDDEN_ROWS`, `HIDDEN_COLUMNS`)

- **What happens:** Reviewers hide excluded patients (`hidden="1"`), scratch columns (`cols/col hidden="1"`), or obsolete tabs (`state="hidden"` / `veryHidden`). Naive scripts ingest hidden rows and drop exclusions.
- **How `sheetfix` handles it:** Reports every hidden sheet, row, and column. By default, `--export-clean` omits hidden rows and logs them in `hidden_rows_skipped`. Pass `--include-hidden` to keep them with `_row_hidden=true`.

## 4. Color-Only Status Encoding (`COLOR_ONLY_ENCODING`)

- **What happens:** Labs highlight outlier or pending samples in yellow (`#FFF59D`) or red (`#FFCDD2`) without adding a status column. Exporting to CSV drops fills entirely.
- **How `sheetfix` handles it:** Resolves RGB, indexed, and theme fills (with tint) from `xl/styles.xml`. Pass `--extract-color-labels` to add `_cell_highlight_color`, and optionally map hex codes or color names to semantic labels through `--config`.

## 5. Merged Multi-Row Headers

- **What happens:** Top-row banner merges (`A1:B1`, `C1:E1`) leave empty cells in `pandas.read_excel()` or shift column associations.
- **How `sheetfix` handles it:** Reads `<mergeCells>`, broadcasts anchor text horizontally across spanned columns, combines multi-row headers into deterministic `parent__child` `snake_case` names, and logs every merge in the receipt.

## 6. Scientific-Notation and Leading-Zero ID Loss (`SCI_NOTATION_ID_LOSS`, `FLOAT_PRECISION_ID_LOSS`, `LEADING_ZERO_STRIPPED`)

- **What happens:** Barcodes, ZIP/FIPS codes, ICD codes, and accession IDs saved as numbers lose leading zeros (`01234` -> `1234`) or round past IEEE-754's 15-digit limit (`1.23457E+15`).
- **How `sheetfix` handles it:** Flags scientific-notation strings and integers with 16+ digits in ID-like columns as `CORRUPTION`, and flags shorter numeric codes in ZIP/ICD/accession columns where leading zeros likely disappeared.

## 7. CSV Encoding, Mojibake, Locale, and Sentinels

- **What happens:** Windows CP1252 exports decoded as UTF-8 turn `é` into `Ã©`. European decimals (`1.234,56`) parse as strings or shift by 1000x. Mixed sentinels (`-999`, `N/A`, `#DIV/0!`) break means and regressions.
- **How `sheetfix` handles it:** Detects BOM/UTF-8/CP1252/Latin-1, sniffs delimiter (`,`, `;`, `\t`, `|`), flags ragged rows, repairs verified mojibake sequences, normalizes EU decimals under `--locale auto|eu`, and replaces sentinel/error tokens with empty strings in clean exports while logging every change.

## 8. Mac 1904 Date Epoch (`DATE_1904_EPOCH`)

- **What happens:** Workbooks with `<workbookPr date1904="1"/>` use 1904-01-01 as serial 0 instead of 1900-01-01. Copying serials across systems shifts dates by 4 years and 1 day.
- **How `sheetfix` handles it:** Reads `date1904` from `xl/workbook.xml`, warns explicitly, and decodes serials using the matching epoch (including Excel's phantom `1900-02-29` serial 60 quirk).
