"""Three independent, real-measurement experiment workspaces.

Experiment 01 is run through an explicit user-owned terminal worker because
NetEm requires sudo; 02 and 03 can execute directly from the GUI.
"""
from __future__ import annotations

import re
import time

import pandas as pd
import streamlit as st

from ..charts import plot_bar, plot_line
from ..data import load_measurements
from ..experiment_controls import run_cli, smoke_ok, two_servers_ready
from ..experiment_metrics import summarize_groups as _summarize
from ..navigation import open_live_lab
from ..replay import render_replay
from ..theme import hero
from edns_analyzer.lab_worker import (
    ALLOWED_COUNTS, HEARTBEAT, LOG, STATUS, enqueue_network, read_json,
)

LABELS = {
    "network": "01 · Network conditions",
    "servers": "02 · Server comparison",
    "concurrency": "03 · Concurrent queries",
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


def _network_controls() -> None:
    st.markdown("### Run Experiment 01 · isolated Linux network")
    st.caption("A real NetEm experiment needs elevated network permissions. "
               "Streamlit itself must NOT be run as root. A separate local Ubuntu worker "
               "runs the fixed lab script after you approve sudo in its terminal.")
    count = st.select_slider("DNS queries per protocol per scenario", options=ALLOWED_COUNTS,
                             value=10, key="network_count")
    st.code("cd ~/Encrypted-DNS-Analyzer\n"
            "source .venv/bin/activate\n"
            "python -m edns_analyzer.lab_worker", language="bash")
    heartbeat = read_json(HEARTBEAT)
    online = bool(heartbeat) and time.time() - float(heartbeat.get("timestamp", 0)) < 8
    status = read_json(STATUS)
    busy = status.get("state") in {"queued", "running"}
    if busy:
        st.info(f"Network job {status.get('id', '?')} · **{status['state'].upper()}**. "
                "Follow its sudo prompts in the Ubuntu worker terminal. Refresh here for updates.")
    elif online:
        st.success("Network lab worker online · ready to accept a new run")
    else:
        st.warning("Network lab worker offline. Start it using the one command above and keep its terminal open.")
    if st.button("▶ Run Network Conditions · 6 measured scenarios", type="primary",
                 use_container_width=True, key="run_network", disabled=(not online or busy)):
        try:
            token = enqueue_network(count)
            st.success(f"Network experiment queued: {token}. Monitor the worker terminal.")
        except (RuntimeError, ValueError) as exc:
            st.error(str(exc))
    if LOG.is_file():
        with st.expander("Network worker log (real output)", expanded=busy):
            st.code(LOG.read_text(encoding="utf-8", errors="replace")[-13000:], language="text")
    if status.get("state") in {"complete", "failed"}:
        (st.success if status["state"] == "complete" else st.error)(
            f"Most recent network job: {status['state']} · exit={status.get('exit_code', '?')}")
    st.button("↻ Refresh job status / new results", key="refresh_network", use_container_width=True)
    st.caption("If the relay fails preflight, **no benchmark will be claimed as completed**. "
               "The worker log explains whether host DNS, namespace connectivity or TLS failed.")


def _server_controls() -> None:
    st.markdown("### Run Experiment 02 · AdGuard Home vs dnsproxy")
    st.caption("Both server programs and the local fixture must already be running. "
               "The GUI checks all eight protocol/server combinations before measuring.")
    count = st.select_slider("DNS queries per server and protocol", options=[5, 10, 20, 30, 50],
                             value=10, key="servers_count")
    if st.button("▶ Run Server Comparison", type="primary", use_container_width=True,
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
    if st.button("▶ Run Concurrent Queries", type="primary", use_container_width=True,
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
              use_container_width=True)


def _visualize(kind: str, all_measurements: pd.DataFrame) -> None:
    section = all_measurements[all_measurements["experiment"] == kind].copy() if not all_measurements.empty else pd.DataFrame()
    if section.empty:
        st.info("No saved measurements for this experiment yet. Run it above to create real data.")
        return
    st.divider()
    if kind == "network":
        # The script stores one raw.csv per impairment scenario. A suite id
        # ties six real scenarios to one experiment without mixing other runs.
        suite_ids = (section["suite_id"].fillna("").astype(str).unique().tolist()
                     if "suite_id" in section.columns else [])
        suite_ids = sorted((s for s in suite_ids if s), reverse=True)
        if suite_ids:
            picked_suite = st.selectbox("Choose recorded network suite · six scenarios", suite_ids,
                                        key="network_suite_selection")
            chosen = section[section["suite_id"] == picked_suite].copy()
            st.caption("Combined comparison across independently measured scenarios in the selected suite.")
        else:
            st.warning("Older network data have no suite identifier. Showing ONE recorded scenario; "
                       "do not merge unrelated measurements as a six-scenario comparison.")
            chosen = _saved_run_selector(section, kind)
    else:
        st.markdown("### Recorded results · select a single run")
        chosen = _saved_run_selector(section, kind)
    successes = int(chosen["success"].sum())
    m1, m2, m3 = st.columns(3)
    m1.metric("Queries", len(chosen))
    m2.metric("Successful", successes)
    m3.metric("Completion rate", f"{100 * successes / len(chosen):.1f}%")
    st.caption("Success percentages use the number of attempts **within each comparison group**, "
               "not the grand total of the experiment.")
    stats_keys = (["server", "protocol"] if kind == "servers" else
                  ["workers", "protocol"] if kind == "concurrency" else
                  ["scenario", "protocol"])
    stats = _summarize(chosen, stats_keys)
    st.markdown("### Comparative performance")
    if kind == "concurrency":
        plot_line(stats, "workers", "median_ms", "Median successful latency (ms)")
        plot_line(stats, "workers", "success_pct", "Request completion (%)")
    else:
        x = "server" if kind == "servers" else "scenario"
        plot_bar(stats, x, "median_ms", "Median successful latency (ms)")
        plot_bar(stats, x, "success_pct", "Request completion (%)")
    st.dataframe(stats, use_container_width=True, hide_index=True)
    st.markdown("### Interactive replay of real saved queries")
    st.caption("Replay visualizes existing observations. Run Experiment sends fresh queries.")
    if kind == "network" and chosen["run"].nunique() > 1:
        candidates = sorted(chosen["run"].unique().tolist(), reverse=True)
        replay_run = st.selectbox("Choose one scenario for replay", candidates,
                                  key="network_replay_one")
        playback = chosen[chosen["run"] == replay_run].copy()
    else:
        playback = chosen
    render_replay(playback, kind=kind, heading=f"{LABELS[kind]} · recorded query replay")
    if kind == "servers":
        st.caption("AdGuard Home and dnsproxy is a methodological adaptation, not a BIND/CoreDNS/Technitium replication. "
                   "Cache and filtering policies must be matched.")


def render(frame: pd.DataFrame) -> None:
    hero("Three independent experiments",
         "Execute real benchmarks, inspect saved runs, compare metrics and replay observed DNS queries.",
         "MEASURED NETWORK RESEARCH")
    kind = st.radio("Choose experiment", list(LABELS),
                    format_func=lambda x: LABELS[x], horizontal=True,
                    key="experiment_family")
    st.divider()
    if kind == "network":
        _network_controls()
    elif kind == "servers":
        _server_controls()
    else:
        _concurrency_controls()
    # GUI state is loaded fresh so newly written real measurements appear on the same page.
    fresh, _ = load_measurements()
    _visualize(kind, fresh)
