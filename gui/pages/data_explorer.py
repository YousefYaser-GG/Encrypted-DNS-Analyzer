"""Transparent access to measured rows, run metadata and offline reports."""
from __future__ import annotations

from pathlib import Path
import json

import pandas as pd
import streamlit as st

from ..data import RESULTS_DIR
from ..theme import hero


def render(frame: pd.DataFrame, provenance: pd.DataFrame) -> None:
    hero("Results & provenance", "Reproducible datasets · downloadable raw observations · documented limitations", "RESEARCH DATA")
    if frame.empty:
        st.info("No data available. Use Live Lab to generate the first measured run.")
        return
    runs = sorted(frame["run"].dropna().unique().tolist(), reverse=True)
    selection = st.selectbox("Select a measurement run", runs)
    chosen = frame[frame["run"] == selection]
    successes = chosen[chosen["success"]]
    # Two rows avoid truncated labels/values on narrower laptop screens.
    m1, m2 = st.columns(2)
    m1.metric("DNS requests", str(len(chosen)))
    m2.metric("Successful responses", str(len(successes)))
    m3, m4 = st.columns(2)
    m3.metric("Success rate", f"{100*len(successes)/len(chosen):.2f}%")
    m4.metric("Median successful latency", f"{successes['latency_ms'].median():.2f} ms" if not successes.empty else "—")
    st.subheader("Raw query observations")
    st.dataframe(chosen, use_container_width=True, hide_index=True, height=380)
    st.download_button("Download raw data (CSV)", chosen.to_csv(index=False).encode("utf-8"),
                       file_name=f"{selection}_raw.csv", mime="text/csv")
    p = provenance[provenance["run"] == selection]
    st.subheader("Experiment provenance")
    if not p.empty:
        st.dataframe(p, use_container_width=True, hide_index=True)
    folder = RESULTS_DIR / selection
    metadata = folder / "metadata.json"
    if metadata.is_file():
        try:
            contents = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            contents = {}
        with st.expander("Run metadata (saved with measurement)"):
            st.json(contents)
    summary = folder / "summary.csv"
    if summary.is_file():
        st.download_button("Download experiment summary", summary.read_bytes(),
                           file_name=f"{selection}_summary.csv", mime="text/csv")
    html_report = folder / "report.html"
    if html_report.is_file():
        st.download_button("Download offline report (HTML)", html_report.read_bytes(),
                           file_name=f"{selection}_report.html", mime="text/html")
    st.caption("Only real recorded queries are displayed. Certificate keys and local credentials are excluded from repository exports.")
