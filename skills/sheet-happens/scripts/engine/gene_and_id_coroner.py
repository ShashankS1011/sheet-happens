"""Forensic checks for Excel gene-to-date coercion, sci-notation IDs, and leading zeros."""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from .models import CellFinding, ParsedCell, ParsedSheet, Severity

_DEFAULT_HGNC_PATH = Path(__file__).resolve().parents[2] / "assets" / "hgnc_date_vulnerable_genes.json"

_GENE_COL_RE = re.compile(r"(gene|hgnc|symbol|marker|protein|target|locus|feature|orf)", re.I)
_ID_COL_RE = re.compile(
    r"(^id$|_id$|patient|sample|subject|barcode|accession|zip|postal|icd|mrn|ndc|nct|isbn|sku|code|phone|account|gtin|upc|ensg|rsid|refseq|uniprot|lot)",
    re.I,
)
_LEADING_ZERO_COL_RE = re.compile(r"(zip|postal|icd|mrn|fips|accession|code|ndc|phone|ext)", re.I)

_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_DAY_MON_RE = re.compile(r"^(\d{1,2})[-/\s]([A-Za-z]{3,9})(?:[-/\s](\d{2,4}))?$")
_MON_DAY_RE = re.compile(r"^([A-Za-z]{3,9})[-/\s](\d{1,2})(?:[-/\s,](\d{2,4}))?$")
_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$")
_SLASH_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$")
_SCI_NOTATION_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?[eE][+-]?\d+$")


def load_hgnc_date_map(path: Path | None = None) -> dict[tuple[int, int], list[dict[str, str]]]:
    """Load HGNC vulnerable gene table indexed by (month, day)."""
    target = path or _DEFAULT_HGNC_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    by_md: dict[tuple[int, int], list[dict[str, str]]] = {}
    for entry in data.get("genes", []):
        key = (int(entry["month"]), int(entry["day"]))
        by_md.setdefault(key, []).append(entry)
    return by_md


def _extract_month_day_from_text(text: str) -> tuple[int, int] | None:
    s = text.strip()
    m = _ISO_DATE_RE.match(s)
    if m:
        return int(m.group(2)), int(m.group(3))
    m = _DAY_MON_RE.match(s)
    if m:
        mon = _MONTH_MAP.get(m.group(2).lower())
        if mon:
            return mon, int(m.group(1))
    m = _MON_DAY_RE.match(s)
    if m:
        mon = _MONTH_MAP.get(m.group(1).lower())
        if mon:
            return mon, int(m.group(2))
    m = _SLASH_DATE_RE.match(s)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if 1 <= a <= 12 and 1 <= b <= 31:
            return a, b
        if 1 <= b <= 12 and 1 <= a <= 31:
            return b, a
    return None


def _month_day_from_iso(date_iso: str) -> tuple[int, int] | None:
    m = _ISO_DATE_RE.match(date_iso)
    if not m:
        return None
    return int(m.group(2)), int(m.group(3))


def _check_gene_candidate(
    file_label: str,
    sheet_name: str,
    ref: str,
    row: int,
    col: int,
    header: str,
    raw_value: Any,
    date_iso: str | None,
    md: tuple[int, int],
    hgnc_map: dict[tuple[int, int], list[dict[str, str]]],
) -> CellFinding | None:
    entries = hgnc_map.get(md)
    is_gene_col = bool(_GENE_COL_RE.search(header))
    if not entries:
        if is_gene_col and date_iso:
            return CellFinding(
                file=file_label,
                sheet=sheet_name,
                cell=ref,
                row=row,
                col=col,
                code="DATE_IN_GENE_COLUMN",
                severity=Severity.CORRUPTION,
                message=f"Date value {date_iso} detected inside gene column '{header}'. Excel likely coerced a symbol into a calendar date.",
                raw_value=raw_value,
                suggested_fix="Recover original symbol from raw instrument/text source and format column as Text (@).",
                details={"header": header, "date_iso": date_iso},
            )
        return None

    # Only flag if column looks like a gene column OR cell is clearly a short gene-date coercion
    if not is_gene_col:
        return None

    old_syms = ", ".join(e["old_symbol"] for e in entries)
    new_syms = ", ".join(e["hgnc_safe_symbol"] for e in entries)
    shown = date_iso or str(raw_value)
    return CellFinding(
        file=file_label,
        sheet=sheet_name,
        cell=ref,
        row=row,
        col=col,
        code="GENE_DATE_COERCION",
        severity=Severity.CORRUPTION,
        message=(
            f"Excel turned a gene symbol into a Tuesday (well, {shown}) in column '{header}'. "
            f"Likely original HGNC symbol: {old_syms} -> modern safe alias: {new_syms}."
        ),
        raw_value=raw_value,
        suggested_fix=f"Verify original source and migrate {old_syms} to {new_syms} (text-formatted).",
        details={
            "header": header,
            "date_iso": shown,
            "likely_old_symbols": [e["old_symbol"] for e in entries],
            "hgnc_safe_symbols": [e["hgnc_safe_symbol"] for e in entries],
        },
    )


def _check_id_corruption(
    file_label: str,
    sheet_name: str,
    ref: str,
    row: int,
    col: int,
    header: str,
    cell_val: Any,
    raw_text: str | None,
) -> list[CellFinding]:
    found: list[CellFinding] = []
    text = (raw_text if raw_text is not None else ("" if cell_val is None else str(cell_val))).strip()
    if not text:
        return found

    is_id_col = bool(_ID_COL_RE.search(header))

    # Scientific notation truncation (string literal OR large float)
    if _SCI_NOTATION_RE.match(text):
        found.append(
            CellFinding(
                file=file_label,
                sheet=sheet_name,
                cell=ref,
                row=row,
                col=col,
                code="SCI_NOTATION_ID_LOSS",
                severity=Severity.CORRUPTION if is_id_col else Severity.WARNING,
                message=f"Scientific-notation string {text!r} in column '{header}'. Trailing digits may already be rounded away by IEEE-754 float limits.",
                raw_value=text,
                suggested_fix="Re-import original ID column as Text before Excel touches it.",
                details={"header": header},
            )
        )
    elif is_id_col and isinstance(cell_val, (int, float)):
        digits = re.sub(r"[^0-9]", "", text.split(".")[0].lstrip("-"))
        if len(digits) >= 16:
            found.append(
                CellFinding(
                    file=file_label,
                    sheet=sheet_name,
                    cell=ref,
                    row=row,
                    col=col,
                    code="FLOAT_PRECISION_ID_LOSS",
                    severity=Severity.CORRUPTION,
                    message=f"Numeric ID {text!r} has {len(digits)} digits (>15 IEEE-754 significant digits). Excel silently zeroes trailing digits.",
                    raw_value=cell_val,
                    suggested_fix="Recover unrounded ID from upstream source and store as string.",
                    details={"header": header, "digits": len(digits)},
                )
            )
    return found


def scan_xlsx_genes_and_ids(
    file_label: str,
    sheet: ParsedSheet,
    headers: list[str],
    header_depth: int,
    hgnc_map: dict[tuple[int, int], list[dict[str, str]]],
) -> list[CellFinding]:
    findings: list[CellFinding] = []
    # Pre-scan leading-zero candidates per ID column (mix of numeric lengths or short numeric zip/code)
    col_numeric_lengths: dict[int, list[tuple[ParsedCell, int]]] = {}
    col_str_with_leading_zero: dict[int, int] = {}

    for r_idx in sorted(sheet.rows):
        if r_idx <= header_depth:
            continue
        row_cells = sheet.rows[r_idx]
        for c_idx, cell in row_cells.items():
            header = headers[c_idx - 1] if 0 <= c_idx - 1 < len(headers) else f"col_{c_idx}"

            # 1) Gene coerced to Excel serial date
            if cell.is_date_fmt and cell.date_iso:
                md = _month_day_from_iso(cell.date_iso)
                if md:
                    f = _check_gene_candidate(
                        file_label, sheet.name, cell.ref, cell.row, cell.col,
                        header, cell.cached_value, cell.date_iso, md, hgnc_map,
                    )
                    if f:
                        findings.append(f)
                        continue
            # 2) Gene coerced to date-like string (e.g. "1-Mar", "02-Sep", "2026-03-01")
            elif isinstance(cell.value, str):
                md = _extract_month_day_from_text(cell.value)
                if md and _GENE_COL_RE.search(header):
                    f = _check_gene_candidate(
                        file_label, sheet.name, cell.ref, cell.row, cell.col,
                        header, cell.value, None, md, hgnc_map,
                    )
                    if f:
                        findings.append(f)
                        continue

            # 3) Scientific notation / >15-digit numeric ID loss
            findings.extend(
                _check_id_corruption(
                    file_label, sheet.name, cell.ref, cell.row, cell.col,
                    header, cell.value, cell.raw_text,
                )
            )

            # 4) Gather leading-zero evidence
            if _LEADING_ZERO_COL_RE.search(header):
                if isinstance(cell.value, int) and cell.value >= 0:
                    col_numeric_lengths.setdefault(c_idx, []).append((cell, len(str(cell.value))))
                elif isinstance(cell.value, str) and re.match(r"^0\d+$", cell.value.strip()):
                    col_str_with_leading_zero[c_idx] = col_str_with_leading_zero.get(c_idx, 0) + 1

    # Detect stripped leading zeros in ID/ZIP/accession columns
    for c_idx, entries in col_numeric_lengths.items():
        header = headers[c_idx - 1] if 0 <= c_idx - 1 < len(headers) else f"col_{c_idx}"
        has_str_zeros = col_str_with_leading_zero.get(c_idx, 0) > 0
        lengths = {ln for _, ln in entries}
        looks_zip = bool(re.search(r"zip|postal|fips", header, re.I))
        for cell, ln in entries:
            if (has_str_zeros) or (looks_zip and ln in (3, 4)) or (len(lengths) > 1 and ln < max(lengths)):
                target_len = max(5 if looks_zip else max(lengths), ln + 1)
                findings.append(
                    CellFinding(
                        file=file_label,
                        sheet=sheet.name,
                        cell=cell.ref,
                        row=cell.row,
                        col=cell.col,
                        code="LEADING_ZERO_STRIPPED",
                        severity=Severity.WARNING,
                        message=(
                            f"Numeric ID {cell.value} in column '{header}' likely lost leading zero(s) "
                            f"(length {ln}; expected text code such as '{str(cell.value).zfill(target_len)}')."
                        ),
                        raw_value=cell.value,
                        suggested_fix=f"Format '{header}' as Text and zero-pad to verified code width.",
                        details={"header": header, "observed_length": ln, "candidate_padded": str(cell.value).zfill(target_len)},
                    )
                )
    return findings


def scan_csv_genes_and_ids(
    file_label: str,
    sheet_label: str,
    rows: list[list[str]],
    hgnc_map: dict[tuple[int, int], list[dict[str, str]]],
) -> list[CellFinding]:
    if not rows:
        return []
    headers = rows[0]
    findings: list[CellFinding] = []
    col_int_vals: dict[int, list[tuple[int, str, int]]] = {}
    col_str_zeros: dict[int, int] = {}

    for r_idx, row in enumerate(rows[1:], start=2):
        for c_idx, val in enumerate(row, start=1):
            header = headers[c_idx - 1] if c_idx - 1 < len(headers) else f"col_{c_idx}"
            ref = f"R{r_idx}C{c_idx}"
            s = val.strip()
            if not s:
                continue

            if _GENE_COL_RE.search(header):
                md = _extract_month_day_from_text(s)
                if md:
                    iso = s if _ISO_DATE_RE.match(s) else None
                    f = _check_gene_candidate(
                        file_label, sheet_label, ref, r_idx, c_idx,
                        header, s, iso, md, hgnc_map,
                    )
                    if f:
                        findings.append(f)

            # Check numeric coercion loss / scientific notation
            parsed_num: Any = s
            if re.match(r"^\d{16,}$", s):
                parsed_num = int(s)
            findings.extend(
                _check_id_corruption(file_label, sheet_label, ref, r_idx, c_idx, header, parsed_num, s)
            )

            if _LEADING_ZERO_COL_RE.search(header):
                if re.match(r"^0\d+$", s):
                    col_str_zeros[c_idx] = col_str_zeros.get(c_idx, 0) + 1
                elif re.match(r"^[1-9]\d*$", s):
                    col_int_vals.setdefault(c_idx, []).append((r_idx, s, len(s)))

    for c_idx, entries in col_int_vals.items():
        header = headers[c_idx - 1] if c_idx - 1 < len(headers) else f"col_{c_idx}"
        has_str_zeros = col_str_zeros.get(c_idx, 0) > 0
        lengths = {ln for _, _, ln in entries}
        looks_zip = bool(re.search(r"zip|postal|fips", header, re.I))
        for r_idx, s, ln in entries:
            if has_str_zeros or (looks_zip and ln in (3, 4)):
                target_len = max(5 if looks_zip else max(lengths), ln + 1)
                findings.append(
                    CellFinding(
                        file=file_label,
                        sheet=sheet_label,
                        cell=f"R{r_idx}C{c_idx}",
                        row=r_idx,
                        col=c_idx,
                        code="LEADING_ZERO_STRIPPED",
                        severity=Severity.WARNING,
                        message=f"Value {s!r} in column '{header}' may have lost leading zero(s).",
                        raw_value=s,
                        suggested_fix=f"Verify and restore text code like '{s.zfill(target_len)}'.",
                        details={"header": header, "candidate_padded": s.zfill(target_len)},
                    )
                )
    return findings
