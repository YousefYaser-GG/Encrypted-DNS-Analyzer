"""Load and validate real benchmark runs from the results directory.

No synthetic rows and no silently generated measurements appear in the dashboard.
"""
from __future__ import annotations

from pathlib import Path
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
REQUIRED = frozenset({"success", "protocol", "experiment", "latency_ms"})


def load_measurements(directory: Path = RESULTS_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    frames: list[pd.DataFrame] = []
    provenance: list[dict] = []
    if not directory.exists():
        return pd.DataFrame(), pd.DataFrame()
    for path in sorted(directory.glob("*/raw.csv")):
        try:
            frame = pd.read_csv(path)
            if frame.empty or not REQUIRED.issubset(frame.columns):
                continue
            frame["run"] = path.parent.name
            frame["success"] = frame["success"].astype(str).str.lower().isin({"true", "1"})
            frame["latency_ms"] = pd.to_numeric(frame["latency_ms"], errors="coerce")
            frame["workers"] = pd.to_numeric(frame.get("workers", 1), errors="coerce")
            frames.append(frame)
            meta_path = path.parent / "metadata.json"
            meta: dict = {}
            if meta_path.is_file():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pass
            if not isinstance(meta, dict):
                meta = {}
            frame["suite_id"] = str(meta.get("suite_id") or "")
            frame["network_mode"] = str(meta.get("network_mode") or "")
            frame["network_job_id"] = str(meta.get("network_job_id") or "")
            profile = meta.get("network_impairment")
            if not isinstance(profile, dict):
                profile = {}
            for column, field in (("added_rtt_ms", "added_rtt_ms"),
                                  ("loss_pct", "configured_per_direction_loss_pct")):
                value = profile.get(field)
                frame[column] = float(value) if type(value) in (int, float) else float("nan")
            provenance.append({
                "run": path.parent.name,
                "suite_id": meta.get("suite_id", ""),
                "type": meta.get("kind", "unknown"),
                "scenario": meta.get("scenario", ""),
                "TLS validation": meta.get("tls_validation", "unknown"),
                "connection policy": meta.get("connection_policy", "unknown"),
                "measurement": meta.get("data_kind", "unverified"),
            })
        except (OSError, ValueError, pd.errors.ParserError):
            continue
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(),
            pd.DataFrame(provenance))


def protocol_summary(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty:
        return pd.DataFrame(columns=["protocol", "attempts", "completed", "success_pct", "median_ms", "p95_ms"])
    rows = []
    for proto, frame in data.groupby("protocol", sort=True):
        completed = frame.loc[frame["success"]]
        values = completed["latency_ms"].dropna().sort_values()
        # Nearest-rank: ceil(0.95*N); matches the command-line analyzer.
        p95 = float(values.iloc[max(0, -(-95 * len(values) // 100) - 1)]) if len(values) else float('nan')
        rows.append({
            "protocol": proto,
            "attempts": len(frame),
            "completed": len(completed),
            "success_pct": 100 * len(completed) / len(frame),
            "median_ms": float(values.median()) if len(values) else float('nan'),
            "p95_ms": p95,
        })
    return pd.DataFrame(rows)


def runs_summary(provenance: pd.DataFrame) -> dict[str, int]:
    return (provenance["type"].value_counts().to_dict() if not provenance.empty else {})
