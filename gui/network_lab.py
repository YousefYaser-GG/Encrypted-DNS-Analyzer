"""Experiment 01. Each plotted condition keeps its own measured run."""

from __future__ import annotations

import time

import pandas as pd
import streamlit as st
from edns_analyzer.network_scenarios import (
    MAX_LOSS_PCT,
    MAX_RTT_MS,
    PRESETS,
    create_custom,
)

from edns_analyzer import lab_worker as worker

from .charts import plot_bar
from .data import protocol_summary
from .replay import render_replay

TITLES = {
    "normal": "Normal",
    "delay_50": "50 ms delay",
    "delay_100": "100 ms delay",
    "loss_1": "1% loss",
    "loss_3": "3% loss",
    "combined_100ms_3pct": "100 ms + 3% loss",
    "custom": "Custom",
}
MODES = {"preset": "One preset", "custom": "Custom", "full": "Full suite"}
METRICS = {
    "median_ms": "Median latency (ms)",
    "p95_ms": "P95 latency (ms)",
    "success_pct": "Completion (%)",
    "observed_qps": "Completed queries per second",
}


def _log(expanded=False):
    if worker.LOG.is_file():
        with st.expander("Worker log", expanded=expanded):
            st.code(worker.LOG.read_text(encoding="utf-8", errors="replace")[-6000:])


@st.fragment(run_every=2)
def _watch(job_id: str):
    status = worker.read_json(worker.STATUS)
    heartbeat = worker.read_json(worker.HEARTBEAT)
    if (
        status.get("id") != job_id
        or status.get("state") not in {"queued", "running"}
        or time.time() - float(heartbeat.get("timestamp", 0)) > 7
    ):
        st.rerun()
        return
    st.info(f"Job {job_id} · {status['state']}. Check the Ubuntu terminal for sudo prompts.")
    _log(True)


def network_controls() -> None:
    st.markdown("### 01 · Network conditions")
    status = worker.read_json(worker.STATUS)
    heartbeat = worker.read_json(worker.HEARTBEAT)
    online = time.time() - float(heartbeat.get("timestamp", 0)) <= 7
    busy = status.get("state") in {"queued", "running"}
    mode = st.radio(
        "Run mode",
        list(MODES),
        format_func=MODES.get,
        horizontal=True,
        key="network_mode",
        disabled=busy,
    )
    left, right = st.columns(2)
    cache = left.selectbox("DNS cache", ["existing", "cold", "warm", "both"],
                           format_func={"existing": "As configured", "cold": "Cold", "warm": "Warm",
                                        "both": "Cold vs Warm"}.get, key="net_cache", disabled=busy)
    options = ["fresh", "reused"] + (["both"] if cache != "existing" else [])
    connection = right.selectbox("Connection mode", options, format_func=str.title,
                                 key="net_connection_" + cache, disabled=busy)
    st.session_state["network_cache_active"] = cache != "existing"
    kwargs = {"mode": mode, "cache_mode": cache, "connection_mode": connection}
    st.caption("Do53 uses UDP without a connection. Both measures it once per cache state. "
               "Choose a controlled cache state to compare both connection policies.")
    if mode == "preset":
        name = st.selectbox(
            "Network preset",
            list(PRESETS),
            format_func=TITLES.get,
            key="network_preset",
            disabled=busy,
        )
        kwargs["scenario"] = name
        plans = [PRESETS[name]]
    elif mode == "custom":
        left, right = st.columns(2)
        rtt = left.slider(
            "Added round-trip time (ms)", 0, MAX_RTT_MS, 75, 1, key="network_rtt", disabled=busy
        )
        loss = right.slider(
            "Packet loss per direction (%)",
            0.0,
            float(MAX_LOSS_PCT),
            2.5,
            0.1,
            format="%.1f%%",
            key="network_loss",
            disabled=busy,
        )
        kwargs.update(added_rtt_ms=rtt, loss_pct=loss)
        plans = [create_custom(rtt, loss)]
    else:
        plans = list(PRESETS.values())
    count = st.select_slider(
        "Queries per protocol in each scenario",
        options=worker.ALLOWED_COUNTS,
        value=10,
        key="network_count",
        disabled=busy,
    )
    st.caption(
        "The lab splits added RTT equally between directions. Each direction applies "
        "its own random loss. Completion is measured from DNS responses."
    )
    if len(plans) == 1:
        item = plans[0]
        a, b, c = st.columns(3)
        a.metric("Added RTT", f"{item.added_rtt_ms:g} ms")
        b.metric("Delay each way", f"{item.added_rtt_ms / 2:g} ms")
        c.metric("Loss each way", f"{item.loss_pct:g}%")
    else:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Scenario": TITLES.get(p.name, p.name),
                        "Added RTT (ms)": p.added_rtt_ms,
                        "Delay each way (ms)": p.added_rtt_ms / 2,
                        "Loss each way (%)": p.loss_pct,
                    }
                    for p in plans
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )
    groups = 7 if connection == "both" else 4
    phases = 2 if cache == "both" else 1
    total = len(plans) * groups * count * phases
    st.caption(
        f"{len(plans)} scenario(s) × {groups} transport groups × {phases} phase(s) × {count} = "
        f"{total} planned attempts, excluding readiness checks."
    )
    if cache == "warm":
        st.caption(f"{total} additional priming requests are excluded from the metrics.")
    if cache != "existing":
        st.caption("Use the updated fixture. Cache results appear below, separately from earlier runs.")
    if not online:
        st.warning("Worker offline. Start it in Ubuntu as your normal user and refresh here.")
        st.code(
            "cd ~/Encrypted-DNS-Analyzer\nsource .venv/bin/activate\n"
            "python -m edns_analyzer.lab_worker",
            language="bash",
        )
    elif not busy:
        st.caption("Worker online · AdGuard Home and the local fixture must be running.")
    launch, refresh = st.columns([3, 1])
    if launch.button(
        f"Run {MODES[mode].lower()} · {total} queries",
        type="primary",
        key="run_network",
        disabled=busy or not online,
        use_container_width=True,
    ):
        try:
            job_id = worker.enqueue_network(count, **kwargs)
            if cache == "existing":
                st.session_state["pending_network_job"] = job_id
            else:
                st.session_state["pending_cache_job"] = job_id
        except (ValueError, RuntimeError, OSError) as exc:
            st.error(str(exc))
        else:
            st.rerun()
    refresh.button("Refresh", key="refresh_network", use_container_width=True)
    if busy and online:
        _watch(str(status.get("id", "")))
    elif busy:
        st.warning("Job status is stale. Check the worker terminal before starting a new run.")
    elif status.get("state") in {"complete", "failed"}:
        if status["state"] == "failed":
            st.error(
                f"Last job failed. {status.get('error', 'Check the log below.')} "
                "Earlier and partially recorded runs remain available."
            )
        else:
            st.success(f"Job {status.get('id', '')} finished. See measured completion below.")
        _log()


def group_key(frame: pd.DataFrame) -> pd.Series:
    """Never pool old records with a missing suite ID."""
    suite = frame["suite_id"].fillna("").astype(str).str.strip()
    return ("suite/" + suite).where(suite.ne(""), "run/" + frame["run"].astype(str))


def network_stats(frame: pd.DataFrame) -> pd.DataFrame:
    """Use a separate measured batch duration for each run and protocol."""
    rows = []
    for run, block in frame.groupby("run", sort=False):
        scenario = str(block.iloc[0]["scenario"])
        for metric in protocol_summary(block).to_dict("records"):
            part = block[block["protocol"] == metric["protocol"]]
            rate = float("nan")
            if "scenario_elapsed_seconds" in part:
                wall = pd.to_numeric(part["scenario_elapsed_seconds"], errors="coerce")
                if wall.notna().all() and wall.nunique() == 1 and wall.iloc[0] > 0:
                    rate = metric["completed"] / wall.iloc[0]
            rows.append({"scenario": scenario, **metric, "observed_qps": rate, "run": run})
    return pd.DataFrame(rows).round(3)


def _title(row) -> str:
    name = str(row["scenario"])
    rtt = row.get("added_rtt_ms")
    loss = row.get("loss_pct")
    if name == "custom" and pd.notna(rtt) and pd.notna(loss):
        return f"Custom · {rtt:g} ms / {loss:g}%"
    return TITLES.get(name, name)


def network_results(frame: pd.DataFrame) -> None:
    st.markdown("### Recorded network results")
    if "scenario" not in frame:
        st.warning("No recorded scenario names available.")
        return
    data = frame.copy()
    data["_group"] = group_key(data)
    records = data.drop_duplicates("run").set_index("run", drop=False)
    records = records.sort_index(ascending=False)
    choices = records["_group"].unique().tolist()
    labels = {}
    for group, block in records.groupby("_group", sort=False):
        first = block.iloc[0]
        mode = first.get("network_mode", "")
        title = (
            "Full suite"
            if mode == "full"
            else (_title(first) if len(block) == 1 else "Network suite")
        )
        prefix = "Single run · " if group.startswith("run/") else ""
        encrypted = data.loc[(data["_group"] == group) & (data.protocol != "do53")]
        if "connection_mode" in encrypted and not encrypted.empty:
            policy = str(encrypted["connection_mode"].iloc[0])
            if "reus" in policy.lower():
                prefix += "Reused · "
            elif "fresh" in policy.lower() or "new_connection" in policy.lower():
                prefix += "Fresh · "
        labels[group] = f"{prefix}{title} · {len(block)} recorded · {group.split('/', 1)[1]}"
    manual = "compare/legacy"
    older = records[records["_group"].str.startswith("run/")]
    if len(older) > 1:
        choices.append(manual)
        labels[manual] = "Compare older runs manually · no shared suite ID"
    pending = st.session_state.get("pending_network_job")
    if pending and "network_job_id" in records:
        match = records.loc[records["network_job_id"] == pending]
        if not match.empty:
            st.session_state["network_suite_selection"] = match.iloc[0]["_group"]
            st.session_state.pop("pending_network_job", None)
        else:
            st.caption("The requested job has no saved run yet. Showing earlier results.")
    key = "network_suite_selection"
    if st.session_state.get(key) not in choices:
        st.session_state[key] = choices[0]
    group = st.selectbox("Recorded suite or single run", choices, format_func=labels.get, key=key)
    if group == manual:
        st.warning(
            "These older runs have no shared suite ID. Confirm that their settings "
            "are comparable. Each run keeps its own metrics."
        )
        sub = older.sort_index()
    else:
        sub = records[records["_group"] == group].sort_index()
    order = {name: idx for idx, name in enumerate(PRESETS)}
    ids = sorted(sub.index, key=lambda k: order.get(sub.at[k, "scenario"], len(order)))
    names = {k: _title(sub.loc[k]) for k in ids}
    if group == manual or len(set(names.values())) < len(ids):
        names = {k: f"{v} · {k}" for k, v in names.items()}
    if (
        group != manual
        and sub.iloc[0].get("network_mode") == "full"
        and set(sub["scenario"]) != set(PRESETS)
    ):
        st.warning(f"Partial suite. {len(sub)} of {len(PRESETS)} scenarios recorded.")
    if len(ids) > 1:
        picked = st.multiselect(
            "Compare scenarios",
            ids,
            format_func=names.get,
            key="network_compare_" + group,
            help="Leave empty to display every recorded scenario.",
        )
        if picked:
            ids = [r for r in ids if r in picked]
    chosen = data.loc[data["run"].isin(ids)].copy()
    passed = int(chosen["success"].sum())
    a, b, c = st.columns(3)
    a.metric("Queries", len(chosen))
    b.metric("Successful", passed)
    c.metric("Completion rate", f"{100 * passed / len(chosen):.1f}%")
    stats = network_stats(chosen)
    # Keep repeat runs separate and the chart labels short.
    display = {k: _title(sub.loc[k]) for k in ids}
    if len(set(display.values())) < len(ids):
        display = {k: f"{i}. {display[k]}" for i, k in enumerate(ids, 1)}
    stats["condition"] = stats["run"].map(display)
    stats = stats.sort_values(
        "run", key=lambda col: col.map({r: i for i, r in enumerate(ids)}), kind="stable"
    )
    metric = st.radio(
        "Chart metric",
        list(METRICS),
        format_func=METRICS.get,
        key="network_metric",
        horizontal=True,
    )
    plot_bar(stats, "condition" if len(ids) > 1 else "protocol", metric, METRICS[metric])
    st.caption(
        "Median and P95 use successful queries. Completion includes all attempts. "
        "QPS uses successful queries divided by measured batch seconds."
    )
    table = ["condition", "protocol", "attempts", "completed", *METRICS]
    if group == manual:
        table.append("run")
    st.dataframe(stats[table], hide_index=True, use_container_width=True)
    st.download_button(
        "Download selected summary",
        stats.to_csv(index=False),
        "network-comparison.csv",
        "text/csv",
        key="network_summary_download",
    )
    replay = (
        ids[0]
        if len(ids) == 1
        else st.selectbox(
            "Replay one recorded scenario", ids, format_func=names.get, key="network_replay_one"
        )
    )
    render_replay(
        chosen[chosen["run"] == replay],
        kind="network",
        heading=f"{names[replay]} · recorded query replay",
    )
