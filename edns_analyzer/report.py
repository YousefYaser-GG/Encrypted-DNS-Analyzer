"""Standalone report generated from recorded values, not narrative templates."""
from __future__ import annotations

from html import escape
from pathlib import Path
import json
import pandas as pd

from .plots import generate_charts


def build_report(run_dir: str | Path) -> Path:
    root = Path(run_dir)
    metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    summary = pd.read_csv(root / "summary.csv")
    charts = generate_charts(root)
    columns = [
        "scenario", "server", "protocol", "workers", "attempts", "success_rate_pct",
        "median_latency_ms", "p95_latency_ms", "observed_qps",
    ]
    rows = "".join(
        "<tr>" + "".join(f"<td>{escape(str(row[key]))}</td>" for key in columns) + "</tr>"
        for _, row in summary.iterrows()
    )
    images = "".join(
        f'<section><img alt="{escape(p.stem)}" src="charts/{escape(p.name)}"></section>'
        for p in charts
    )
    title = "Encrypted DNS Performance & Reliability Analyzer"
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
body{{font:15px system-ui,sans-serif;margin:0;background:#081624;color:#e6f4fa}}
main{{max-width:1250px;margin:35px auto;padding:0 22px}}h1{{font-size:2.4em}}
h2{{color:#63e0d2}}.tag{{color:#adc3d1}}table{{border-collapse:collapse;display:block;overflow:auto}}
th,td{{padding:11px;border-bottom:1px solid #355063;text-align:left}}
th{{color:#68dcca}}.card{{background:#122538;padding:24px;border-radius:14px;margin:22px 0}}
img{{max-width:100%;border-radius:10px}}section{{margin:25px 0}}code{{color:#74eadd}}
</style></head><body><main>
<h1>{title}</h1><p class="tag">Measured experiment report · {escape(root.name)}</p>
<div class="card"><h2>Run provenance</h2>
<p>Experiment: <b>{escape(str(metadata['kind']))}</b> · Scenario: <b>{escape(str(metadata['scenario']))}</b></p>
<p>Connection policy: {escape(str(metadata['connection_policy']))}</p>
<p>TLS verification: {escape(str(metadata['tls_validation']))}</p></div>
<div class="card"><h2>Performance measurements</h2>
<table><thead><tr>{''.join(f'<th>{escape(k)}</th>' for k in columns)}</tr></thead><tbody>{rows}</tbody></table></div>
<div class="card"><h2>Charts</h2>{images}</div>
<div class="card"><h2>Interpretation boundaries</h2><ul>{''.join('<li>'+escape(x)+'</li>' for x in metadata['methodological_limits'])}</ul>
<p>Source data: <code>raw.csv</code>; aggregates: <code>summary.csv</code>; provenance: <code>metadata.json</code>.</p>
</div></main></body></html>"""
    target = root / "report.html"
    target.write_text(html, encoding="utf-8")
    return target
