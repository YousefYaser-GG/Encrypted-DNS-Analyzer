"""Controls for the cache factor, using the existing dashboard and charts."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import streamlit as st

from edns_analyzer.cache_lab import COUNTS, OUTPUT, POLICIES, combinations, differences
from edns_analyzer.network_scenarios import PRESETS
from .charts import plot_bar
from .experiment_controls import run_cli


def render_cache():
    st.markdown("### 02 · Cold vs Warm cache")
    st.caption("Each protocol gets new local names. The first batch primes the repeat. "
               "Use a caching resolver and the updated fixture on port 15353.")
    server = st.selectbox("Resolver", ["adguard", "dnsproxy", "both"],
                          format_func={"adguard": "AdGuard Home", "dnsproxy": "dnsproxy",
                                       "both": "Both servers"}.get, key="cache_server")
    mode = st.selectbox("Connection mode", POLICIES, format_func=str.title, key="cache_connection")
    count = st.select_slider("Queries per batch", COUNTS, value=10, key="cache_count")
    attempts = len(list(combinations(mode))) * count * 2 * (2 if server == "both" else 1)
    st.caption(f"{attempts} measured attempts, excluding preflight. UDP is connectionless.")
    if server != "adguard":
        st.caption("Restart dnsproxy with EDNS_DNSPROXY_CACHE=1 bash scripts/start_dnsproxy.sh "
                   "to test its cache. Default startup leaves caching disabled.")
    if st.button("Run cache comparison", type="primary", key="run_cache"):
        line = st.empty()
        with st.spinner("Running local cache measurements"):
            code, log = run_cli(["cache", "--server", server, "--count", str(count),
                                 "--connection-mode", mode], timeout=1800, on_line=line.text)
        line.empty()
        if code:
            st.error("Run failed. Any results below are from earlier runs.")
        else:
            st.session_state.pop("cache_saved_servers", None)
            st.success("Measurements saved. Check the verified batch count below.")
        with st.expander("Cache log", expanded=bool(code)):
            st.code(log[-6000:])
    recorded("servers")


def available(kind, base):
    groups = {}
    for path in sorted(base.glob(f"{kind}_*/*/summary.csv"), reverse=True):
        try:
            info = json.loads(path.with_name("metadata.json").read_text())
            if (not isinstance(info, dict) or info.get("kind") != kind
                    or info.get("suite_id") != path.parent.parent.name
                    or info.get("scenario") != path.parent.name):
                continue
            groups.setdefault(info["suite_id"], {})[path.parent.name] = (path, info)
        except (ValueError, OSError):
            continue
    return groups


def recorded(kind, base: Path = OUTPUT, *, explorer=False):
    st.markdown("### Recorded cache measurements")
    if kind == "network" and not explorer:
        st.caption("Select As configured above to return to the original network results.")
    groups = available(kind, base)
    if not groups:
        st.info("No cache runs yet. Earlier experiments have no verified cache state.")
        return
    key = "cache_saved_" + kind
    pending = st.session_state.get("pending_cache_job") if kind == "network" and not explorer else None
    if pending:
        match = next((g for g, block in groups.items()
                      if next(iter(block.values()))[1].get("job_id") == pending), None)
        if match:
            st.session_state[key] = match
            st.session_state.pop("pending_cache_job", None)
        else:
            st.caption("Showing earlier runs until a complete batch group is saved.")

    def label(g):
        meta = next(iter(groups[g].values()))[1]
        return (f"{g} · {', '.join(meta['servers'])} · cache {meta['cache_mode']} · "
                f"connections {meta['connection_mode']} · {len(groups[g])} scenario(s)")

    suite = st.selectbox("Recorded cache suite", list(groups), format_func=label, key=key)
    block = groups[suite]
    meta = next(iter(block.values()))[1]
    if meta["network_mode"] == "full" and set(block) != set(PRESETS):
        st.warning(f"Partial suite. {len(block)} of {len(PRESETS)} scenarios saved.")
    order = [k for k in [*PRESETS, "custom", "baseline"] if k in block]
    if len(order) > 1:
        picked = st.multiselect("Scenarios (empty shows all)", order, key="phase_" + suite)
        if picked:
            order = picked
    if "custom" in block:
        imp = meta["network_impairment"]
        st.caption(f"Added RTT {imp['added_rtt_ms']:g} ms · "
                   f"{imp['configured_per_direction_loss_pct']:g}% packet loss each way.")
    try:
        stats = pd.concat([pd.read_csv(block[k][0]) for k in order], ignore_index=True)
    except (OSError, ValueError) as exc:
        st.error(f"Could not load the selected run: {exc}")
        return
    checks = stats.verified.astype(str).str.lower().eq("true")
    stats["verified"] = checks
    a, b, c, d = st.columns(4)
    n, passed = int(stats.attempts.sum()), int(stats.successes.sum())
    a.metric("Attempts", f"{n:,}")
    b.metric("Successful", f"{passed:,}")
    c.metric("Completion", f"{100 * passed / n:.2f}%" if n else "—")
    d.metric("Verified batches", f"{int(checks.sum())} / {len(stats)}")
    if not checks.all():
        st.warning("Unverified batches are diagnostic only. Check forwarding and cache settings. "
                   "Loss, expiry and a failed first pass can also prevent confirmation.")
    valid = stats.loc[checks].copy()
    if not valid.empty:
        fields = {"median_latency_ms": "Median latency (ms)", "p95_latency_ms": "P95 (ms)",
                  "success_rate_pct": "Completion (%)", "observed_qps": "Completed queries/s"}
        metric = st.radio("Metric", list(fields), format_func=fields.get, horizontal=True,
                          key=kind + "_cache_metric")
        available_axes = {
            "cache_request": ("Cache", "warm - cold"),
            "connection_policy": ("Connection", "reused - fresh"),
            "server": ("Server", "dnsproxy - adguard"),
            "scenario": ("Network scenario", ""),
        }
        axes = [k for k in available_axes if valid.loc[valid[k] != "connectionless", k].nunique() > 1] or ["cache_request"]
        axis = st.radio("Compare", axes, format_func=lambda k: available_axes[k][0],
                        key=kind + "_cache_axis", horizontal=True)
        view = valid.copy()
        for field, (name, _) in available_axes.items():
            if field == axis:
                continue
            options = list(view[field].unique())
            if field == "connection_policy" and len(options) > 1:
                # Keep connectionless UDP as context when an encrypted policy is selected.
                options = [v for v in options if v != "connectionless"]
            chosen = options[0]
            if len(options) > 1:
                chosen = st.selectbox(name, options, key=f"{kind}_fixed_{axis}_{field}")
            else:
                st.caption(f"{name} · {chosen}")
            keep = view[field] == chosen
            if field == "connection_policy":
                keep |= view[field] == "connectionless"
            view = view.loc[keep]
        if axis == "connection_policy":
            view = view.loc[view.protocol != "do53"]
            st.caption("UDP is connectionless and has no Fresh vs Reused difference.")
        if not view.empty:
            plot_bar(view, axis, metric, fields[metric])
            delta = differences(view)
            delta = delta.loc[delta[axis] == available_axes[axis][1]]
            if not delta.empty:
                st.markdown("#### " + available_axes[axis][1])
                st.caption("Negative latency means faster for the first item in the subtraction. "
                           "Completion changes use percentage points.")
                st.dataframe(delta[["protocol", "delta_median_latency_ms", "delta_p95_latency_ms",
                                    "delta_completion_pp", "delta_observed_qps"]], hide_index=True)
            elif axis != "scenario":
                st.caption("No matched, verified pair in this selection.")
    delta = differences(stats)
    if not delta.empty:
        st.download_button("Download all matched differences", delta.to_csv(index=False),
                           "differences.csv", "text/csv", key="delta_" + kind)
    st.markdown("#### All measured batches")
    st.caption("Cache request is the target. A verified batch has evidence for every success. "
               "Failures count toward completion. Latency uses successes only. "
               "The connection column describes the requested transport policy.")
    st.dataframe(stats[["scenario", "server", "protocol", "connection_policy", "cache_request",
                        "verified", "confirmed", "fixture_queries", "attempts", "successes",
                        "success_rate_pct", "median_latency_ms", "p95_latency_ms", "observed_qps"]],
                 hide_index=True)
    st.download_button("Download cache summary", stats.to_csv(index=False), "cache-summary.csv",
                       "text/csv", key="stats_" + kind)
    st.caption(f"Raw queries and metadata · results/cache/{suite}/")
