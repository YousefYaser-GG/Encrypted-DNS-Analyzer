"""Four independent, real-measurement experiment workspaces.

Experiment 01 is run through an explicit user-owned terminal worker because
NetEm requires sudo; 02 to 04 can execute directly from the GUI.
"""
from __future__ import annotations

import re
import time

import pandas as pd
import streamlit as st

from ..theme import WIDE

from ..charts import plot_bar, plot_line
from ..data import load_measurements
from ..experiment_controls import run_cli, smoke_ok, two_servers_ready
from ..experiment_metrics import batch_summary, doh_setting
from ..navigation import open_live_lab
from ..replay import render_replay
from ..theme import hero
from ..network_lab import network_controls as _network_controls, network_results

LABELS = {
    "network": "01 · Network conditions",
    "servers": "02 · Server comparison",
    "concurrency": "03 · Concurrent queries",
    "doh": "04 · DoH optimization",
}


def _saved_run_selector(frame: pd.DataFrame, kind: str) -> pd.DataFrame:
    runs = sorted(frame["run"].dropna().astype(str).unique().tolist(), reverse=True)
    selected = st.selectbox("Choose an actual recorded run", runs, key=f"selected_{kind}_run")
    return frame.loc[frame["run"].astype(str) == selected].copy()


def _run_and_refresh(command: list[str], label: str, timeout: int = 600) -> None:
    last = st.empty()
    progress = st.progress(0, text=f"{label} · starting")
    messages: list[str] = []
    observed = 0

    def on_line(line: str) -> None:
        nonlocal observed
        if line.strip():
            messages.append(line)
            messages[:] = messages[-18:]
            if "successful" in line:
                observed += 1
            progress.progress(min(.97, .02 + observed / (16 if command[0] == "concurrency" else 8)),
                              text=f"{label} · {observed} measured batches finished")
            last.code("\n".join(messages), language="text")

    code, output = run_cli(command, timeout=timeout, on_line=on_line)
    progress.empty()
    last.code(output[-12000:] if output else "No CLI output", language="text")
    st.session_state["recent_experiment_result"] = {
        "label": label, "success": code == 0, "output": output[-12000:],
        "when": time.time(),
    }
    if code == 0:
        match = re.search(r"Raw measurements:\s+(results/[^\s]+)/raw\.csv", output)
        if match:
            new_run_name = match.group(1).split("/")[-1]
            st.session_state[f"selected_{command[0]}_run"] = new_run_name
        else:
            st.warning("No saved raw-data path was printed; verify output files before interpreting charts.")
        st.success(f"{label}: real measurement saved. Latest run selected below.")
        failures = [(int(a), int(b)) for a, b in re.findall(r"(\d+)/(\d+) successful", output)]
        if failures and any(a < b for a, b in failures):
            st.warning("Some queries failed in this run. They are included in completion rate. "
                       "Inspect the error field before explaining the result.")
    else:
        st.error(f"{label} failed (exit {code}). Read the error output above.")





def _server_controls() -> None:
    st.markdown("### Run Experiment 02 · AdGuard Home vs dnsproxy")
    st.caption("Both server programs and the local fixture must already be running. "
               "The GUI checks all eight protocol/server combinations before measuring.")
    count = st.select_slider("DNS queries per server and protocol", options=[5, 10, 20, 30, 50],
                             value=10, key="servers_count")
    if st.button("▶ Run Server Comparison", type="primary", **WIDE,
                 key="run_servers"):
        with st.spinner("Preflight: querying both servers on all four real transports…"):
            good, preflight = two_servers_ready()
        with st.expander("Preflight results", expanded=not good):
            st.code(preflight, language="text")
        if not good:
            st.error("Measurement NOT started. Check fixture, dnsproxy, AdGuard and port settings.")
        else:
            _run_and_refresh(["servers", "--config", "config/controlled.yaml", "--count", str(count)],
                             "Server comparison", timeout=600)


def _concurrency_controls() -> None:
    st.markdown("### Run Experiment 03 · concurrent request load")
    st.caption("1 / 5 / 10 / 20 workers with a fixed number of queries per protocol. "
               "Handshake cost depends on connection mode. Results include client-side scheduling; do not claim server maximum QPS.")

    count = st.select_slider(
    "DNS queries per worker level and protocol",
    options=[20, 30, 50, 100],
    value=50,
    key="concurrency_count_exp"
    )

    cfg = st.selectbox("Workload", ["config/fixture-single.yaml", "config/default.yaml"],
                       key="concurrency_config_exp")
    mode = st.selectbox(
        "Connection Mode",
        ["fresh", "reused"],
        key="concurrency_connection_mode"
    )
    if st.button("▶ Run Concurrent Queries", type="primary", **WIDE,
                 key="run_concurrency_exp"):
        with st.spinner("Checking four protocols before the measured workload…"):
            code, output = run_cli(["smoke", "--config", cfg], timeout=60)
        if code != 0 or not smoke_ok(output):
            st.error("Measurement NOT started; transport preflight failed.")
            st.code(output, language="text")
        else:
           _run_and_refresh(
                [
                    "concurrency",
                    "--config", cfg,
                    "--count", str(count),
                    "--connection-mode", mode
                ],
                "Concurrent queries",
                timeout=900
            )
    st.button("Open Live Lab and animated smoke checks", key="go_live_lab", on_click=open_live_lab,
              **WIDE)


def _visualize(kind: str, all_measurements: pd.DataFrame) -> None:
    section = all_measurements[all_measurements["experiment"] == kind].copy() if not all_measurements.empty else pd.DataFrame()
    if section.empty:
        st.info("No saved measurements for this experiment yet. Run it above to create real data.")
        return
    st.divider()
    if kind == "network":
        network_results(section)
        return
    st.markdown("### Recorded results · select a single run")
    chosen = _saved_run_selector(section, kind)
    if chosen.protocol.eq("doh").any():
        st.caption("Recorded DoH policy · " + doh_setting(chosen))
    successes = int(chosen["success"].sum())
    m1, m2, m3 = st.columns(3)
    m1.metric("Queries", len(chosen))
    m2.metric("Successful", successes)
    m3.metric("Completion rate", f"{100 * successes / len(chosen):.1f}%")
    dimension = "workers" if kind == "concurrency" else "server"
    if dimension not in chosen:
        st.warning("Missing comparison field in this saved file.")
        return
    stats = batch_summary(chosen, dimension)
    fields = {"median_ms": "Median latency (ms)", "p95_ms": "P95 latency (ms)",
              "success_pct": "Completion (%)", "observed_qps": "Completed queries per second"}
    if stats.observed_qps.isna().any():
        fields.pop("observed_qps")
        st.caption("Per-batch timing is incomplete or ambiguous. Some rates are unavailable.")
    metric = st.radio("Chart metric", list(fields), format_func=fields.get, horizontal=True,
                      key=kind + "_standard_metric")
    plot = plot_line if kind == "concurrency" else plot_bar
    plot(stats, dimension, metric, fields[metric])
    st.caption("Each group counts all attempts for completion and successful responses for latency.")
    st.dataframe(stats.round(3), **WIDE, hide_index=True)
    st.download_button("Download group summary", stats.to_csv(index=False),
                       str(chosen.run.iloc[0]) + "_groups.csv", "text/csv", key=kind + "_export")
    st.markdown("### Interactive replay of real saved queries")
    st.caption("Replay visualizes existing observations. Run Experiment sends fresh queries.")
    render_replay(chosen, kind=kind, heading=f"{LABELS[kind]} · recorded query replay")
    if kind == "servers":
        st.caption("AdGuard Home and dnsproxy is a methodological adaptation, not a BIND/CoreDNS/Technitium replication. "
                   "Cache and filtering policies must be matched.")


def render(frame: pd.DataFrame) -> None:
    hero("Experiments",
         "Choose a workload, run a measurement or inspect a previous result.",
         "DNS research lab  /  Benchmarks")
    kind = st.radio("Choose experiment", list(LABELS),
                    format_func=lambda x: LABELS[x], horizontal=True,
                    key="experiment_family")
    st.divider()
    if kind == "network":
        _network_controls()
        if st.session_state.get("network_cache_active"):
            from ..cache_lab import recorded
            recorded("network")
            return
    elif kind == "servers":
        mode = st.radio("Resolver experiment", ["Server comparison", "Cold vs Warm cache"],
                        horizontal=True, key="resolver_experiment")
        if mode == "Cold vs Warm cache":
            from ..cache_lab import render_cache
            render_cache()
            return
        st.caption("Match cache policies before comparing servers. Use Cold vs Warm cache "
                   "to check each resolver independently.")
        _server_controls()
    elif kind == "doh":
        from ..evaluation import render_doh
        render_doh()
        return
    else:
        view = st.radio("Comparison", ["Standard run", "Matched protocols"],
                        key="load_view", horizontal=True)
        if view == "Matched protocols":
            from ..evaluation import workspace
            workspace("matched")
            return
        _concurrency_controls()
    # GUI state is loaded fresh so newly written real measurements appear on the same page.
    fresh, _ = load_measurements()
    _visualize(kind, fresh)
