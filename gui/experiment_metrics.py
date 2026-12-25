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
