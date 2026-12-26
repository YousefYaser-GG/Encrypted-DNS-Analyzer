"""Pure measurement math for the GUI; no Streamlit dependency.

Each completion percentage is calculated per comparison group using that
specific group's attempt count (never percentages of the global total).
"""
from __future__ import annotations

import pandas as pd


def summarize_groups(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame()
    work = frame.copy()
    work["success"] = work["success"].astype(str).str.lower().isin({"true", "1"})
    output = work.groupby(keys, dropna=False, sort=True).agg(
        attempts=("success", "size"), completed=("success", "sum")
    ).reset_index()
    output["success_pct"] = (100 * output["completed"] / output["attempts"]).round(2)
    median = (work[work["success"]].groupby(keys, dropna=False)["latency_ms"]
              .median().reset_index(name="median_ms"))
    return output.merge(median, on=keys, how="left")


def ordered_runs(frame):
    """Sort by measured UTC time across families, with dated IDs as a fallback."""
    runs = frame["run"].dropna().astype(str).unique()
    start = pd.Series(runs, index=runs).str.extract(r"(\d{8}T\d{6}Z)", expand=False)
    dates = pd.to_datetime(start, format="%Y%m%dT%H%M%SZ", utc=True, errors="coerce")
    if "timestamp_utc" in frame:
        recorded = pd.to_datetime(frame["timestamp_utc"], utc=True, errors="coerce")
        dates = recorded.groupby(frame.run).min().reindex(runs).fillna(dates)
    return dates.sort_values(ascending=False, kind="stable").index.tolist()


def batch_summary(frame, dimension):
    """Measurements from one standard run. Never invent a batch denominator."""
    import math
    from .data import protocol_summary

    if "run" in frame and frame.run.nunique(dropna=False) > 1:
        raise ValueError("Select one recorded run")
    rows = []
    for label, part in frame.groupby(dimension, dropna=False):
        for record in protocol_summary(part).to_dict("records"):
            batch = part[part.protocol == record["protocol"]]
            seconds = float("nan")
            if "scenario_elapsed_seconds" in batch:
                elapsed = pd.to_numeric(batch.scenario_elapsed_seconds, errors="coerce")
                if elapsed.notna().all() and elapsed.nunique() == 1:
                    t = float(elapsed.iloc[0])
                    if math.isfinite(t) and t > 0:
                        seconds = t
            rows.append({dimension: label, **record, "_seconds": seconds})
    stats = pd.DataFrame(rows)
    if not stats.empty:
        # Older exports can share an elapsed time across multiple batches.
        # In that case, a per-batch rate needs a separate time window.
        ambiguous = stats["_seconds"].duplicated(keep=False)
        stats["observed_qps"] = stats.completed / stats.pop("_seconds").mask(ambiguous)
    return stats


def doh_setting(frame):
    """Unrecorded socket options must stay distinct from an explicit off."""
    if "doh_tcp_policy" not in frame or "protocol" not in frame:
        return "not recorded"
    series = frame.loc[frame.protocol == "doh", "doh_tcp_policy"].dropna()
    options = set(series.astype(str).str.lower())
    if len(options) > 1:
        return "mixed client settings"
    return {"default": "default client (socket setting unspecified)",
            "off": "TCP_NODELAY off", "on": "TCP_NODELAY on"}.get(
                next(iter(options), None), "not recorded")
