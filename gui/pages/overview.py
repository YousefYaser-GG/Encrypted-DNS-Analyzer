"""Home. Each chart describes one recorded run or one verified comparison."""
from __future__ import annotations

import streamlit as st

from ..charts import plot_bar
from ..data import protocol_summary
from ..evaluation import history
from ..evaluation_data import folders
from ..experiment_metrics import doh_setting, ordered_runs
from ..navigation import open_experiment
from ..replay import render_replay
from ..theme import WIDE, hero

CARDS = (
    ("network", "01 / NETWORK LAB", "Network conditions", "Set delay and packet loss."),
    ("servers", "02 / RESOLVER LAB", "Server comparison", "Compare resolvers and cache states."),
    ("concurrency", "03 / LOAD LAB", "Concurrent queries", "Compare four protocols at equal load."),
    ("doh", "04 / DOH LAB", "DoH optimization", "Test TCP_NODELAY off and on."),
)


def _standard(frame, provenance):
    runs = ordered_runs(frame)
    selection = st.selectbox("Saved measurement run", runs, key="home_replay_run")
    view = frame.loc[frame.run == selection]
    kind = str(view.iloc[0].experiment)
    if view.protocol.eq("doh").any():
        st.caption("Recorded DoH policy · " + doh_setting(view))
    if not provenance.empty:
        policy = provenance.loc[provenance.run == selection, "connection policy"]
        if len(policy):
            st.caption(f"Connection policy · {policy.iloc[0]}")
    for col in ("server", "workers", "scenario"):
        if col not in view:
            continue
        options = sorted(view[col].dropna().unique())
        if len(options) > 1:
            value = st.selectbox(col.title(), options, key=f"home_{col}_{selection}")
            view = view.loc[view[col] == value]
    if view.empty:
        st.warning("No rows match these settings.")
        return
    a, b, c, d = st.columns(4)
    passed = int(view.success.sum())
    a.metric("Attempts", f"{len(view):,}")
    b.metric("Successful", f"{passed:,}")
    c.metric("Failed", f"{len(view)-passed:,}")
    d.metric("Completion", f"{100*passed/len(view):.2f}%")
    summary = protocol_summary(view)
    metrics = {"median_ms": "Median latency (ms)", "p95_ms": "P95 latency (ms)",
               "success_pct": "Completion (%)"}
    metric = st.radio("Chart metric", list(metrics), format_func=metrics.get,
                      horizontal=True, key="home_metric")
    plot_bar(summary, "protocol", metric, metrics[metric])
    st.caption("Latency uses successful queries. Every attempt counts toward completion.")
    st.dataframe(summary, hide_index=True, **WIDE)
    if kind in {"network", "servers", "concurrency"}:
        with st.expander("Replay these queries"):
            render_replay(view, kind=kind, heading="Recorded query outcomes")


def render(frame, provenance):
    hero("Encrypted DNS Analyzer",
         "Compare latency, completion and throughput across four DNS transports. "
         "Choose an experiment or explore a saved run.",
         "Computer networks  /  Performance & reliability")
    for col, (kind, label, title, detail) in zip(st.columns(4), CARDS):
        col.button(f"**{label}**\n\n**{title}**\n\n{detail}", key="open_exp_" + kind,
                   on_click=open_experiment, args=(kind,), **WIDE)
    options = {name: family for name, family in (
        ("Matched protocols", "matched"), ("DoH under load", "doh_load"),
        ("DoH single worker", "doh_check")) if folders(family)}
    if not frame.empty:
        options["Standard runs"] = "standard"
    if not options:
        st.info("Open Live Lab to check the local resolver. Results Explorer also lists cache runs.")
        return
    st.markdown("### Measurement history")
    if len(options) > 1:
        category = st.radio("Saved comparisons", list(options), horizontal=True,
                            key="home_collection", label_visibility="collapsed")
    else:
        category = next(iter(options))
    family = options[category]
    if family == "standard":
        _standard(frame, provenance)
    else:
        history(family, "home", title=False)
    st.caption("Open Results Explorer for cache comparisons and individual run files.")
