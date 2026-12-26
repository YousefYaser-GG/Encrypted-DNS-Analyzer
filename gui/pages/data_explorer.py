"""Transparent access to measured rows, run metadata and offline reports."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from ..data import RESULTS_DIR
from ..experiment_metrics import doh_setting, ordered_runs
from ..theme import WIDE, hero


def render(frame: pd.DataFrame, provenance: pd.DataFrame) -> None:
    hero("Results & provenance", "Reproducible datasets · downloadable raw observations · documented limitations", "RESEARCH DATA")
    collection = st.radio("Collection", ["Standard runs", "Matched protocols",
                                          "DoH single worker", "DoH under load",
                                          "Network cache", "Server cache"],
                          horizontal=True, key="explorer_collection")
    if collection in {"Network cache", "Server cache"}:
        from ..cache_lab import recorded
        recorded("network" if collection == "Network cache" else "servers", explorer=True)
        return
    if collection != "Standard runs":
        from ..evaluation import history
        history({"Matched protocols": "matched", "DoH single worker": "doh_check",
                 "DoH under load": "doh_load"}[collection], "explorer")
        return
    if frame.empty:
        st.info("No standard runs yet. Choose another collection or run a benchmark.")
        return
    runs = ordered_runs(frame)
    selection = st.selectbox("Select a measurement run", runs)
    chosen = frame[frame["run"] == selection]
    if chosen.protocol.eq("doh").any():
        st.caption("Recorded DoH policy · " + doh_setting(chosen))
    successes = chosen[chosen["success"]]
    # Two rows avoid truncated labels/values on narrower laptop screens.
    m1, m2 = st.columns(2)
    m1.metric("DNS requests", str(len(chosen)))
    m2.metric("Successful responses", str(len(successes)))
    m3, m4 = st.columns(2)
    m3.metric("Success rate", f"{100*len(successes)/len(chosen):.2f}%")
    m4.metric("Failed requests", str(len(chosen) - len(successes)))
    st.subheader("Raw query observations")
    if len(chosen) != len(successes) and st.checkbox("Show failed requests only"):
        st.dataframe(chosen[~chosen.success], hide_index=True, **WIDE)
        st.caption("The raw CSV download includes every request in this run.")
    else:
        st.dataframe(chosen, **WIDE, hide_index=True, height=380)
    st.download_button("Download raw data (CSV)", chosen.to_csv(index=False).encode("utf-8"),
                       file_name=f"{selection}_raw.csv", mime="text/csv")
    p = provenance[provenance["run"] == selection]
    st.subheader("Experiment provenance")
    if not p.empty:
        st.dataframe(p, **WIDE, hide_index=True)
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
    st.caption("Review local names and file paths before sharing metadata.")
