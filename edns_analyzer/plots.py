"""Plot real measurements; never fabricate data or infer missing results."""
from __future__ import annotations

from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TRANSPORT_ORDER = ["do53", "dot", "doh", "doq"]


def generate_charts(run_dir: str | Path) -> list[Path]:
    root = Path(run_dir)
    source = root / "summary.csv"
    if not source.exists():
        raise FileNotFoundError(source)
    df = pd.read_csv(source)
    if df.empty:
        raise ValueError("Nothing to plot")
    out = root / "charts"
    out.mkdir(exist_ok=True)
    files: list[Path] = []
    for metric, label, name in (
        ("median_latency_ms", "Median latency (ms) · successful queries", "latency"),
        ("p95_latency_ms", "P95 latency (ms) · successful queries", "p95"),
        ("success_rate_pct", "Success rate (%) · all attempts", "success_rate"),
        ("observed_qps", "Completed queries per second · measured wall time", "qps"),
    ):
        pivot = df.pivot_table(
            index=["scenario", "server", "workers"],
            columns="protocol", values=metric, aggfunc="mean"
        )
        present = [x for x in TRANSPORT_ORDER if x in pivot.columns]
        if pivot.empty or not present:
            continue
        pivot = pivot[present]
        fig, ax = plt.subplots(figsize=(11, 5.5))
        pivot.plot(kind="bar", ax=ax, width=0.76)
        ax.set_title(label, fontsize=15, fontweight="bold", pad=16)
        ax.set_xlabel("Scenario / server / concurrent workers")
        ax.set_ylabel(label)
        ax.tick_params(axis="x", labelrotation=18)
        ax.grid(axis="y", alpha=0.2)
        ax.legend(title="Transport", frameon=False, ncol=4)
        fig.tight_layout()
        target = out / f"{name}.png"
        fig.savefig(target, dpi=160)
        plt.close(fig)
        files.append(target)
    return files
