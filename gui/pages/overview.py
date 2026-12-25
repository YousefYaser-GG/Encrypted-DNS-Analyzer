"""Project home with polished architecture and real-measurement preview."""
from __future__ import annotations

import streamlit as st

from ..replay import render_replay
from ..charts import plot_bar
from ..data import protocol_summary
from ..theme import hero
from ..navigation import open_experiment


def render(frame, provenance) -> None:
    hero("Encrypted DNS Performance & Reliability Analyzer",
         "A controlled research environment for Do53, DoT, DoH/2 and DoQ. "
         "Benchmark transport latency, resilience and concurrent workloads.",
         "ENCRYPTED NETWORK PERFORMANCE  /  ANALYSIS SUITE")

    st.markdown('''<div class="protocol-chip-row">
    <span class="protocol-chip">Do53 / UDP</span><span class="protocol-chip">DoT / TLS</span>
    <span class="protocol-chip">DoH / HTTP/2</span><span class="protocol-chip">DoQ / QUIC</span>
    </div>''', unsafe_allow_html=True)
    st.markdown("<div class='divider'></div>", unsafe_allow_html=True)

    # Real Streamlit buttons, not decorative HTML cards. Entire card is clickable.
    a, b, c = st.columns(3, gap="medium")
    with a:
        st.button(
            "**01 / NETWORK LAB**\n\n**Network conditions**\n\n"
            "Delay + packet loss • 6 scenarios  →",
            key="open_exp_network", use_container_width=True,
            help="Open Experiment 01: isolated NetEm lab and measured scenarios",
            on_click=open_experiment, args=("network",),
        )
    with b:
        st.button(
            "**02 / RESOLVER LAB**\n\n**Server comparison**\n\n"
            "AdGuard Home vs dnsproxy  →",
            key="open_exp_servers", use_container_width=True,
            help="Open Experiment 02: two-resolver comparison under matched conditions",
            on_click=open_experiment, args=("servers",),
        )
    with c:
        st.button(
            "**03 / LOAD LAB**\n\n**Concurrent queries**\n\n"
            "1 · 5 · 10 · 20 workers  →",
            key="open_exp_concurrency", use_container_width=True,
            help="Open Experiment 03: run or replay measured concurrent workloads",
            on_click=open_experiment, args=("concurrency",),
        )
    st.caption("Open an experiment to run new measurements or replay a saved run. "
               "Experiment 01 uses a local NetEm worker; 02 and 03 launch directly from this GUI.")

    st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
    st.markdown("### Interactive experiment replay")
    st.caption("▶ Play loops saved DNS observations until you choose Pause or Stop. "
               "The replay illustrates query-level traffic, not a live packet capture.")
    if not frame.empty and "run" in frame:
        runs = sorted(frame["run"].dropna().astype(str).unique().tolist(), reverse=True)
        selected_run = st.selectbox("Saved measurement run", runs, key="home_replay_run")
        recorded = frame[frame["run"].astype(str) == selected_run]
        kind = str(recorded.iloc[0]["experiment"])
        render_replay(recorded, kind=kind if kind in {"network", "servers", "concurrency"} else "concurrency",
                      heading="From DNS query to recorded outcome")
    else:
        st.info("No recorded experiment yet. Use Live Lab to measure concurrency, "
                "then return here for a detailed looping replay.")

    st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
    if frame.empty:
        st.markdown('''<div class="status-banner"><b>Ready for the first measurement.</b> &nbsp;
        Go to <b>Live Lab</b>, run the four-protocol smoke test, and then launch the
        concurrency benchmark. Plots appear only after real data has been recorded.</div>''',
        unsafe_allow_html=True)
        return

    good = frame.loc[frame["success"]]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("DNS attempts", f"{len(frame):,}")
    m2.metric("Successful", f"{len(good):,}")
    m3.metric("Completion rate", f"{(100 * len(good) / len(frame)):.1f}%")
    m4.metric("Measurement runs", str(frame["run"].nunique()))
    st.markdown("### Transport summary")
    summary = protocol_summary(frame)
    a, b = st.columns(2)
    with a:
        plot_bar(summary, "protocol", "median_ms", "Observed median latency")
    with b:
        plot_bar(summary, "protocol", "success_pct", "Query completion rate")
    st.caption("Overview aggregates may mix different conditions. Use Experiments to compare matched runs.")
    st.markdown("### Latest experiment runs")
    st.dataframe(provenance.tail(8), use_container_width=True, hide_index=True)
