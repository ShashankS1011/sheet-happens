"""Pure-stdlib CSV forensics: encoding, mojibake, locale, ragged rows, sentinels."""

from __future__ import annotations

import codecs
import csv
import io
import re
from pathlib import Path
from typing import Any

from .models import CellFinding, Severity

EXCEL_ERRORS = {"#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!"}
DEFAULT_SENTINELS = {
    "-999", "-999.0", "-9999", "9999", "99999", ".", "TBD", "N/A", "NA",
    "NaN", "NULL", "null", "n/a", "missing", "MISSING",
}

# Common UTF-8-decoded-as-Latin1/CP1252 mojibake sequences
_MOJIBAKE_RE = re.compile(
    r"(?:Ã[\x80-\xbf©¨ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿¡¢£¤¥¦§]"
    r"|Â[\xa0\xb0\xb1\xb2\xb3\xb5\xb7\xbc\xbd\xbe\xbf]"
    r"|â€[™œ”˜–—•¦…]|â„¢|ï»¿|Ã©|Ã¨|Ãª|Ã±|Ã¶|Ã¼|Ã¤|Ã§|Ã¡|Ã³|Ãº)"
)
_EU_DECIMAL_RE = re.compile(r"^[+-]?(?:\d{1,3}(?:\.\d{3})+,\d+|\d+,\d{1,6})$")
_US_DECIMAL_RE = re.compile(r"^[+-]?(?:\d{1,3}(?:,\d{3})+\.\d+|\d+\.\d{1,6})$")
_EU_GROUPED_RE = re.compile(r"^[+-]?\d{1,3}(?:\.\d{3})+,\d+$")
_US_GROUPED_RE = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+\.\d+$")


def detect_encoding_and_decode(raw_bytes: bytes) -> tuple[str, str]:
    """Detect BOM/encoding cleanly without external chardet."""
    if raw_bytes.startswith(codecs.BOM_UTF8):
        return "utf-8-sig", raw_bytes.decode("utf-8-sig", errors="replace")
    if raw_bytes.startswith(codecs.BOM_UTF16_LE) or raw_bytes.startswith(codecs.BOM_UTF16_BE):
        return "utf-16", raw_bytes.decode("utf-16", errors="replace")
    try:
        text = raw_bytes.decode("utf-8", errors="strict")
        return "utf-8", text
    except UnicodeDecodeError:
        try:
            text = raw_bytes.decode("cp1252", errors="strict")
            return "cp1252", text
        except UnicodeDecodeError:
            return "latin-1", raw_bytes.decode("latin-1", errors="replace")


def sniff_delimiter(sample: str) -> str:
    """Sniff among comma, semicolon, tab, and pipe with count tie-breaking."""
    candidates = [",", ";", "\t", "|"]
    lines = [ln for ln in sample.splitlines() if ln.strip()][:20]
    if not lines:
        return ","
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines), delimiters="".join(candidates))
        if dialect.delimiter in candidates:
            # Guard against csv.Sniffer picking decimal comma on semicolon EU files
            if dialect.delimiter == ",":
                semi_counts = [ln.count(";") for ln in lines]
                comma_counts = [ln.count(",") for ln in lines]
                if min(semi_counts) >= 2 and len(set(semi_counts)) == 1:
                    return ";"
            return dialect.delimiter
    except csv.Error:
        pass
    # Deterministic consistency fallback
    best = ","
    best_score = -1.0
    for d in candidates:
        counts = [ln.count(d) for ln in lines]
        if max(counts) == 0:
            continue
        consistency = 1.0 if len(set(counts)) == 1 else 0.5
        score = (sum(counts) / len(counts)) * consistency
        if score > best_score:
            best_score = score
            best = d
    return best


def repair_mojibake_cell(text: str) -> tuple[str, bool]:
    """Attempt lossless cp1252/latin-1 -> utf-8 repair only when mojibake improves."""
    before_hits = len(_MOJIBAKE_RE.findall(text))
    if before_hits == 0:
        return text, False
    for enc in ("latin-1", "cp1252"):
        try:
            candidate = text.encode(enc).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        after_hits = len(_MOJIBAKE_RE.findall(candidate))
        if after_hits < before_hits and "\ufffd" not in candidate:
            return candidate, True
    return text, False


def detect_numeric_locale(rows: list[list[str]], forced: str = "auto") -> tuple[str, int, int]:
    if forced in ("us", "eu"):
        eu_hits = sum(1 for r in rows[1:] for v in r if _EU_DECIMAL_RE.match(v.strip()))
        us_hits = sum(1 for r in rows[1:] for v in r if _US_DECIMAL_RE.match(v.strip()))
        return forced, eu_hits, us_hits

    eu_strong = 0
    us_strong = 0
    eu_weak = 0
    us_weak = 0
    for row in rows[1:]:
        for val in row:
            s = val.strip()
            if _EU_GROUPED_RE.match(s):
                eu_strong += 1
            elif _US_GROUPED_RE.match(s):
                us_strong += 1
            elif re.match(r"^[+-]?\d+,\d{1,6}$", s):
                eu_weak += 1
            elif re.match(r"^[+-]?\d+\.\d{1,6}$", s):
                us_weak += 1
    eu_total = eu_strong * 3 + eu_weak
    us_total = us_strong * 3 + us_weak
    if eu_total > 0 and us_total > 0 and eu_strong > 0 and us_strong > 0:
        return "mixed", eu_strong + eu_weak, us_strong + us_weak
    if eu_total > us_total:
        return "eu", eu_strong + eu_weak, us_strong + us_weak
    return "us", eu_strong + eu_weak, us_strong + us_weak


def normalize_eu_number(value: str) -> tuple[str, bool]:
    s = value.strip()
    if _EU_GROUPED_RE.match(s):
        return s.replace(".", "").replace(",", "."), True
    if re.match(r"^[+-]?\d+,\d{1,6}$", s):
        return s.replace(",", "."), True
    return value, False


def inspect_csv_file(
    path: Path,
    locale_mode: str = "auto",
    extra_sentinels: list[str] | None = None,
) -> tuple[list[list[str]], dict[str, Any], list[CellFinding]]:
    """Read a CSV/TSV file and return rows, metadata, and forensic findings."""
    raw_bytes = path.read_bytes()
    encoding, text = detect_encoding_and_decode(raw_bytes)
    delimiter = sniff_delimiter(text[:8192])
    file_label = str(path)
    sheet_label = path.stem

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    rows = [row for row in reader]

    findings: list[CellFinding] = []
    sentinels = set(DEFAULT_SENTINELS)
    if extra_sentinels:
        sentinels.update(extra_sentinels)

    if encoding in ("cp1252", "latin-1"):
        findings.append(
            CellFinding(
                file=file_label,
                sheet=sheet_label,
                cell="-",
                row=0,
                col=0,
                code="NON_UTF8_ENCODING",
                severity=Severity.WARNING,
                message=f"File is encoded as {encoding}, not UTF-8. Re-encode on export to avoid cross-platform character loss.",
                suggested_fix="Export clean CSV as UTF-8.",
            )
        )

    if delimiter != ",":
        findings.append(
            CellFinding(
                file=file_label,
                sheet=sheet_label,
                cell="-",
                row=0,
                col=0,
                code="NON_COMMA_DELIMITER",
                severity=Severity.INFO,
                message=f"Detected delimiter {delimiter!r} instead of comma.",
                details={"delimiter": delimiter},
            )
        )

    if not rows:
        return [], {"encoding": encoding, "delimiter": delimiter, "locale": "us"}, findings

    expected_cols = len(rows[0])
    for r_idx, row in enumerate(rows, start=1):
        if len(row) != expected_cols:
            findings.append(
                CellFinding(
                    file=file_label,
                    sheet=sheet_label,
                    cell=f"Row {r_idx}",
                    row=r_idx,
                    col=0,
                    code="RAGGED_ROW",
                    severity=Severity.CORRUPTION,
                    message=f"Row {r_idx} has {len(row)} columns; header has {expected_cols}. Likely unescaped delimiter or truncated line.",
                    raw_value=delimiter.join(row)[:120],
                    suggested_fix="Check quoting around text fields containing delimiters or newlines.",
                    details={"expected_cols": expected_cols, "actual_cols": len(row)},
                )
            )

    detected_locale, eu_hits, us_hits = detect_numeric_locale(rows, forced=locale_mode)
    if detected_locale == "eu":
        findings.append(
            CellFinding(
                file=file_label,
                sheet=sheet_label,
                cell="-",
                row=0,
                col=0,
                code="EU_DECIMAL_LOCALE",
                severity=Severity.WARNING,
                message=f"Detected European decimal formatting ({eu_hits} comma-decimal values like 1.234,56). Naive parsers will read these as strings or misplace factors of 1000.",
                suggested_fix="Normalize European numbers to dot-decimal floats on export (--locale eu).",
                details={"eu_hits": eu_hits, "us_hits": us_hits},
            )
        )
    elif detected_locale == "mixed":
        findings.append(
            CellFinding(
                file=file_label,
                sheet=sheet_label,
                cell="-",
                row=0,
                col=0,
                code="MIXED_DECIMAL_LOCALE",
                severity=Severity.CORRUPTION,
                message=f"Mixed US ({us_hits}) and European ({eu_hits}) decimal formats detected in the same file.",
                suggested_fix="Split by source locale or inspect numeric columns manually before conversion.",
                details={"eu_hits": eu_hits, "us_hits": us_hits},
            )
        )

    mojibake_hits = 0
    sentinel_hits = 0
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, cell_val in enumerate(row, start=1):
            stripped = cell_val.strip()
            ref = f"R{r_idx}C{c_idx}"
            if _MOJIBAKE_RE.search(cell_val):
                repaired, ok = repair_mojibake_cell(cell_val)
                mojibake_hits += 1
                findings.append(
                    CellFinding(
                        file=file_label,
                        sheet=sheet_label,
                        cell=ref,
                        row=r_idx,
                        col=c_idx,
                        code="MOJIBAKE_ENCODING",
                        severity=Severity.CORRUPTION,
                        message=f"Encoding corruption (mojibake) found: {cell_val!r}." + (f" Repaired candidate: {repaired!r}." if ok else ""),
                        raw_value=cell_val,
                        suggested_fix=f"Replace with {repaired!r}" if ok else "Re-export source file as UTF-8.",
                        details={"repaired": repaired if ok else None},
                    )
                )
            if stripped in EXCEL_ERRORS:
                findings.append(
                    CellFinding(
                        file=file_label,
                        sheet=sheet_label,
                        cell=ref,
                        row=r_idx,
                        col=c_idx,
                        code="EXCEL_ERROR_CELL",
                        severity=Severity.CORRUPTION,
                        message=f"Excel error literal {stripped!r} exported into CSV at {ref}.",
                        raw_value=stripped,
                        suggested_fix="Fix upstream spreadsheet formula or convert explicitly to empty/NA.",
                    )
                )
            elif r_idx > 1 and stripped in sentinels:
                sentinel_hits += 1
                findings.append(
                    CellFinding(
                        file=file_label,
                        sheet=sheet_label,
                        cell=ref,
                        row=r_idx,
                        col=c_idx,
                        code="SENTINEL_MISSING_TOKEN",
                        severity=Severity.WARNING,
                        message=f"Mixed missing-value sentinel {stripped!r} at {ref}. Numeric sentinels like -999 poison means and regressions.",
                        raw_value=stripped,
                        suggested_fix="Standardize missing tokens to empty string on export.",
                    )
                )

    meta = {
        "encoding": encoding,
        "delimiter": delimiter,
        "locale": detected_locale,
        "eu_hits": eu_hits,
        "us_hits": us_hits,
        "mojibake_hits": mojibake_hits,
        "sentinel_hits": sentinel_hits,
    }
    return rows, meta, findings
