"""
utils/report_helper.py
───────────────────────────────────────────────
Report enrichment helpers for both pytest-html and Allure.
Provides:
  • attach_screenshot()   — embed PNG into active report
  • attach_text()         — embed plain-text blob
  • step()                — context-manager for Allure steps
                            (falls back to a log line if allure not installed)
  • generate_html_summary() — post-run CSV → styled HTML summary
"""

from __future__ import annotations

import base64
import contextlib
from pathlib import Path
from typing import Iterator

from utils.logger import get_logger

log = get_logger(__name__)

# ── Allure (optional) ────────────────────────────────────────────
try:
    import allure  # type: ignore[import]
    _ALLURE = True
except ImportError:
    _ALLURE = False


def attach_screenshot(path: Path, name: str = "Screenshot") -> None:
    """Attach a PNG to the Allure report (no-op if allure not installed)."""
    if not _ALLURE:
        return
    if path.exists():
        allure.attach.file(str(path), name=name, attachment_type=allure.attachment_type.PNG)


def attach_text(content: str, name: str = "Info") -> None:
    """Attach plain text to Allure."""
    if not _ALLURE:
        return
    allure.attach(content, name=name, attachment_type=allure.attachment_type.TEXT)


@contextlib.contextmanager
def step(description: str) -> Iterator[None]:
    """Context manager that creates an Allure step or falls back to logging."""
    if _ALLURE:
        with allure.step(description):
            yield
    else:
        log.info("STEP ▶  %s", description)
        yield


# ── HTML Summary (standalone, no extra dependencies) ─────────────
_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Self-Healing Locator Summary</title>
<style>
  :root {{
    --bg: #0f1117; --surface: #1a1d27; --border: #2d3148;
    --green: #22d35a; --yellow: #f5c542; --red: #e05252;
    --text: #e2e8f0; --muted: #8892a4; --accent: #6c8cff;
    --font: 'Segoe UI', system-ui, sans-serif;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: var(--font);
         padding: 2rem; min-height: 100vh; }}
  h1 {{ font-size: 1.6rem; color: var(--accent); margin-bottom: .25rem; }}
  .subtitle {{ color: var(--muted); font-size: .875rem; margin-bottom: 2rem; }}
  .cards {{ display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 2rem; }}
  .card {{ background: var(--surface); border: 1px solid var(--border);
           border-radius: 10px; padding: 1.25rem 1.75rem; min-width: 150px; }}
  .card .num {{ font-size: 2rem; font-weight: 700; }}
  .card .lbl {{ color: var(--muted); font-size: .8rem; margin-top: .2rem; }}
  .card.green .num {{ color: var(--green); }}
  .card.yellow .num {{ color: var(--yellow); }}
  .card.red .num {{ color: var(--red); }}
  table {{ width: 100%; border-collapse: collapse; font-size: .85rem; }}
  th {{ background: var(--surface); color: var(--accent); text-align: left;
       padding: .6rem .75rem; border-bottom: 2px solid var(--border); }}
  td {{ padding: .55rem .75rem; border-bottom: 1px solid var(--border); }}
  tr:hover td {{ background: rgba(108,140,255,.06); }}
  .badge {{ display:inline-block; padding:.2rem .55rem; border-radius:999px;
            font-size:.75rem; font-weight:600; }}
  .llm       {{ background:#1a3a6e; color:#7eb8ff; }}
  .yaml_fallback {{ background:#2a3a1a; color:#9fe077; }}
  .none      {{ background:#3a1a1a; color:#e05252; }}
  .ts        {{ color: var(--muted); font-size:.78rem; }}
</style>
</head>
<body>
<h1>🩹 Self-Healing Locator Report</h1>
<p class="subtitle">Generated: {generated_at} &nbsp;|&nbsp; CSV: {csv_path}</p>

<div class="cards">
  <div class="card green"><div class="num">{total}</div><div class="lbl">Total Events</div></div>
  <div class="card yellow"><div class="num">{healed}</div><div class="lbl">Healed</div></div>
  <div class="card red"><div class="num">{unhealed}</div><div class="lbl">Unrecoverable</div></div>
  <div class="card"><div class="num">{llm_count}</div><div class="lbl">LLM Healed</div></div>
  <div class="card"><div class="num">{yaml_count}</div><div class="lbl">YAML Fallback</div></div>
</div>

<table>
<thead>
<tr>
  <th>#</th><th>Timestamp</th><th>Test</th><th>Key</th>
  <th>Failed Locator</th><th>Healed Locator</th><th>Source</th><th>URL</th>
</tr>
</thead>
<tbody>
{rows}
</tbody>
</table>
</body></html>
"""

_ROW_TEMPLATE = """<tr>
  <td>{idx}</td>
  <td class="ts">{timestamp}</td>
  <td>{test_name}</td>
  <td><code>{locator_key}</code></td>
  <td><code>{failed_type}:{failed_value}</code></td>
  <td><code>{healed_type}:{healed_value}</code></td>
  <td><span class="badge {source_cls}">{healing_source}</span></td>
  <td style="max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"
      title="{page_url}">{page_url_short}</td>
</tr>"""


def generate_html_summary(csv_path: Path, output_path: Path) -> Path:
    """
    Read *csv_path* and write a self-contained HTML summary to *output_path*.
    Returns *output_path*.
    """
    from datetime import datetime

    try:
        import csv as _csv
        rows_html = []
        total = healed = unhealed = llm_count = yaml_count = 0

        with open(csv_path, newline="", encoding="utf-8") as fh:
            reader = _csv.DictReader(fh)
            for idx, row in enumerate(reader, 1):
                total += 1
                src = row.get("healing_source", "none")
                if src == "llm":
                    healed += 1; llm_count += 1
                elif src == "yaml_fallback":
                    healed += 1; yaml_count += 1
                else:
                    unhealed += 1

                url = row.get("page_url", "")
                rows_html.append(
                    _ROW_TEMPLATE.format(
                        idx=idx,
                        timestamp=row.get("timestamp", ""),
                        test_name=row.get("test_name", ""),
                        locator_key=row.get("locator_key", ""),
                        failed_type=row.get("failed_type", ""),
                        failed_value=row.get("failed_value", ""),
                        healed_type=row.get("healed_type", ""),
                        healed_value=row.get("healed_value", ""),
                        healing_source=src,
                        source_cls=src.replace("_", ""),
                        page_url=url,
                        page_url_short=url[-55:] if len(url) > 55 else url,
                    )
                )

        html = _HTML_TEMPLATE.format(
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            csv_path=csv_path,
            total=total, healed=healed, unhealed=unhealed,
            llm_count=llm_count, yaml_count=yaml_count,
            rows="\n".join(rows_html) if rows_html else "<tr><td colspan='8' style='text-align:center;color:var(--muted)'>No events recorded</td></tr>",
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")
        log.info("📊  Self-healing HTML summary → %s", output_path)
        return output_path

    except Exception as exc:  # noqa: BLE001
        log.error("Could not generate HTML summary: %s", exc)
        return output_path
