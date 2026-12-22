"""Offline dark-mode HTML Workbook Crime Scene Dossier renderer."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .models import WorkbookAuditReport


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def render_html_dossier(reports: list[WorkbookAuditReport], out_path: Path) -> None:
    """Write a self-contained offline HTML forensic dossier with interactive tabs."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total_corr = sum(r.corruption_count for r in reports)
    total_warn = sum(r.warning_count for r in reports)
    total_info = sum(r.info_count for r in reports)

    tab_buttons: list[str] = []
    tab_panels: list[str] = []

    for idx, rep in enumerate(reports):
        active = "active" if idx == 0 else ""
        fname = Path(rep.file).name
        tab_buttons.append(
            f'<button class="tab-btn {active}" onclick="showTab({idx})">'
            f'{_esc(fname)} <span class="badge badge-c">{rep.corruption_count}</span></button>'
        )

        # Findings rows
        f_rows: list[str] = []
        for f in rep.findings:
            sev_cls = f"sev-{f.severity.value.lower()}"
            f_rows.append(
                f"<tr>"
                f"<td><span class='pill {sev_cls}'>{_esc(f.severity.value)}</span></td>"
                f"<td><code>{_esc(f.code)}</code></td>"
                f"<td>{_esc(f.sheet)}</td>"
                f"<td><code>{_esc(f.cell)}</code></td>"
                f"<td>{_esc(f.message)}</td>"
                f"<td>{_esc(f.suggested_fix or '-')}</td>"
                f"</tr>"
            )
        if not f_rows:
            f_rows.append("<tr><td colspan='6' class='clean-row'>Zero forensic defects found. Miracles happen.</td></tr>")

        # Header map cards
        header_cards: list[str] = []
        color_items: list[str] = []
        for sh in rep.sheets:
            if sh.flattened_headers:
                hdr_pills = " ".join(f"<span class='hdr-pill'>{_esc(h)}</span>" for h in sh.flattened_headers)
                header_cards.append(
                    f"<div class='mini-card'><h4>{_esc(sh.name)} ({_esc(sh.state)})</h4>"
                    f"<p class='muted'>Header rows: {_esc(sh.header_rows)} | Hidden rows: {sh.hidden_rows} | Hidden cols: {sh.hidden_cols}</p>"
                    f"<div class='hdr-wrap'>{hdr_pills}</div></div>"
                )
            for ck, cnt in sh.color_counts.items():
                hex_match = ck.split("(")[-1].rstrip(")") if "(" in ck else "#666666"
                color_items.append(
                    f"<div class='color-chip'><span class='swatch' style='background:{_esc(hex_match)}'></span>"
                    f"{_esc(sh.name)}: {_esc(ck)} <strong>x{cnt}</strong></div>"
                )
        if not color_items:
            color_items.append("<p class='muted'>No color-only status fills detected.</p>")

        # Before / After previews
        preview_blocks: list[str] = []
        for sname, after_obj in rep.preview_after.items():
            before_rows = rep.preview_before.get(sname, [])
            b_html = "".join(
                "<tr>" + "".join(f"<td>{_esc(c)}</td>" for c in r) + "</tr>"
                for r in before_rows[:12]
            )
            a_hdr = "".join(f"<th>{_esc(h)}</th>" for h in after_obj.get("headers", []))
            a_body = "".join(
                "<tr>" + "".join(f"<td>{_esc(c)}</td>" for c in r) + "</tr>"
                for r in after_obj.get("rows", [])[:12]
            )
            preview_blocks.append(
                f"<div class='ba-grid'>"
                f"<div class='card'><h4>Before ({_esc(sname)})</h4><div class='tbl-wrap'><table>{b_html}</table></div></div>"
                f"<div class='card card-clean'><h4>After ({_esc(sname)})</h4><div class='tbl-wrap'><table><thead><tr>{a_hdr}</tr></thead><tbody>{a_body}</tbody></table></div></div>"
                f"</div>"
            )

        panel = f"""
        <section class="tab-panel {active}" id="tab-{idx}">
          <div class="meta-bar">
            <div><strong>File:</strong> <code>{_esc(rep.file)}</code></div>
            <div><strong>Type:</strong> {_esc(rep.file_type.upper())}</div>
            <div><strong>SHA-256:</strong> <code>{_esc(rep.sha256[:16])}...</code></div>
            <div><strong>Encoding/Locale:</strong> {_esc(rep.encoding or 'OpenXML')} / {_esc(rep.detected_locale or 'n/a')}</div>
          </div>

          <h3>Evidence Board</h3>
          <div class="tbl-wrap card">
            <table>
              <thead><tr><th>Severity</th><th>Code</th><th>Sheet</th><th>Cell</th><th>Crime Scene Note</th><th>Fix</th></tr></thead>
              <tbody>{''.join(f_rows)}</tbody>
            </table>
          </div>

          <div class="two-col">
            <div class="card">
              <h3>Flattened Header Map</h3>
              {''.join(header_cards) or "<p class='muted'>No header metadata available.</p>"}
            </div>
            <div class="card">
              <h3>Color-Legend Audit</h3>
              <div class="chip-wrap">{''.join(color_items)}</div>
            </div>
          </div>

          <h3>Before / After Preview</h3>
          {''.join(preview_blocks) or "<p class='muted'>Run audit on a populated table to see preview rows.</p>"}
        </section>
        """
        tab_panels.append(panel)

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sheet Happens — Workbook Crime Scene Dossier</title>
<style>
  :root {{
    --bg: #0f1419; --panel: #161d26; --panel-2: #1e2835; --line: #2d3a4b;
    --text: #e6edf3; --muted: #93a4b8; --accent: #f5b942; --teal: #2dd4bf;
    --red: #f87171; --amber: #fbbf24; --blue: #60a5fa; --green: #34d399;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.45;
  }}
  header {{
    padding: 24px 32px; border-bottom: 1px solid var(--line);
    background: linear-gradient(120deg, #111822 0%, #1a2433 100%);
    display: flex; flex-wrap: wrap; justify-content: space-between; gap: 16px; align-items: center;
  }}
  h1 {{ margin: 0; font-size: 1.55rem; letter-spacing: -0.02em; }}
  .tagline {{ color: var(--accent); font-style: italic; margin-top: 4px; font-size: 0.95rem; }}
  .stats {{ display: flex; gap: 12px; flex-wrap: wrap; }}
  .stat {{
    background: var(--panel-2); border: 1px solid var(--line); border-radius: 10px;
    padding: 10px 16px; min-width: 110px; text-align: center;
  }}
  .stat strong {{ display: block; font-size: 1.4rem; }}
  .stat.c strong {{ color: var(--red); }}
  .stat.w strong {{ color: var(--amber); }}
  .stat.i strong {{ color: var(--blue); }}
  main {{ padding: 24px 32px 48px; max-width: 1440px; margin: 0 auto; }}
  .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 20px; }}
  .tab-btn {{
    background: var(--panel); color: var(--text); border: 1px solid var(--line);
    padding: 10px 16px; border-radius: 8px; cursor: pointer; font-weight: 600;
  }}
  .tab-btn.active {{ background: var(--panel-2); border-color: var(--accent); color: var(--accent); }}
  .badge {{ display: inline-block; padding: 2px 7px; border-radius: 99px; font-size: 0.75rem; margin-left: 6px; }}
  .badge-c {{ background: rgba(248,113,113,0.18); color: var(--red); }}
  .tab-panel {{ display: none; }}
  .tab-panel.active {{ display: block; }}
  .meta-bar {{
    display: flex; gap: 20px; flex-wrap: wrap; padding: 12px 16px;
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
    font-size: 0.88rem; margin-bottom: 18px;
  }}
  .card {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 12px;
    padding: 16px; margin-bottom: 18px;
  }}
  .card-clean {{ border-color: rgba(52,211,153,0.45); }}
  .tbl-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
  th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
  th {{ background: var(--panel-2); color: var(--teal); position: sticky; top: 0; }}
  code {{ font-family: Consolas, "Cascadia Code", monospace; background: rgba(255,255,255,0.06); padding: 1px 5px; border-radius: 4px; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 99px; font-weight: 700; font-size: 0.74rem; }}
  .sev-corruption {{ background: rgba(248,113,113,0.2); color: var(--red); }}
  .sev-warning {{ background: rgba(251,191,36,0.2); color: var(--amber); }}
  .sev-info {{ background: rgba(96,165,250,0.2); color: var(--blue); }}
  .two-col, .ba-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }}
  .mini-card {{ background: var(--panel-2); border-radius: 8px; padding: 12px; margin-bottom: 10px; }}
  .hdr-wrap, .chip-wrap {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .hdr-pill {{ background: rgba(45,212,191,0.14); color: var(--teal); padding: 3px 8px; border-radius: 6px; font-family: Consolas, monospace; font-size: 0.8rem; }}
  .color-chip {{ display: flex; align-items: center; gap: 8px; background: var(--panel-2); padding: 6px 10px; border-radius: 8px; font-size: 0.84rem; }}
  .swatch {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.3); display: inline-block; }}
  .clean-row {{ color: var(--green); font-weight: 600; text-align: center; padding: 18px; }}
  .muted {{ color: var(--muted); font-size: 0.85rem; }}
  h3 {{ margin: 16px 0 10px; font-size: 1.05rem; color: #f8fafc; }}
  h4 {{ margin: 0 0 8px; }}
</style>
</head>
<body>
  <header>
    <div>
      <h1>Sheet Happens: Workbook Crime Scene Dossier</h1>
      <div class="tagline">Excel quietly turns genes into Tuesdays. We keep the receipts.</div>
    </div>
    <div class="stats">
      <div class="stat c"><strong>{total_corr}</strong><span>Corruption</span></div>
      <div class="stat w"><strong>{total_warn}</strong><span>Warnings</span></div>
      <div class="stat i"><strong>{total_info}</strong><span>Info</span></div>
      <div class="stat"><strong>{len(reports)}</strong><span>Files</span></div>
    </div>
  </header>
  <main>
    <div class="tabs">{''.join(tab_buttons)}</div>
    {''.join(tab_panels)}
  </main>
<script>
function showTab(idx) {{
  document.querySelectorAll('.tab-btn').forEach((b, i) => b.classList.toggle('active', i === idx));
  document.querySelectorAll('.tab-panel').forEach((p, i) => p.classList.toggle('active', i === idx));
}}
</script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
