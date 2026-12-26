"""Native Streamlit launch and history for the local matched and DoH experiments."""
from __future__ import annotations

import re

import plotly.graph_objects as go
import streamlit as st

from .theme import WIDE

from .evaluation_data import METRICS, SPECS, averages, effects, folders, metadata, validated
from .experiment_controls import run_cli
from .theme import PALETTE

TITLES = {
    "doh_check": "Single worker",
    "doh_load": "Under load",
    "matched": "Matched protocols",
}
LABELS = {("do53", "na"): "Do53 · UDP", ("dot", "na"): "DoT",
          ("doh", "default"): "DoH · default", ("doh", "on"): "DoH · NODELAY",
          ("doq", "na"): "DoQ"}
COLORS = ("#647991", "#008879", "#9C63C8", "#245BBB")
ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError)


def render_doh():
    selected = st.radio("DoH test", ["Single worker", "Under load"],
                        horizontal=True, key="doh_view")
    workspace("doh_check" if selected == "Single worker" else "doh_load")


def _launch(family, count, rounds, total):
    bar = st.progress(0, text="Checking the local fixture and resolver…")
    done = 0

    def update(line):
        nonlocal done
        if (re.match(r"^\s*\d+/\d+\s+round\s", line)
                or re.match(r"^\s*\d+\s+(on|off)\s+(fresh|reused)\s", line)):
            done += 1
            bar.progress(min(done / total, 1.0), text=f"{done} of {total} batches finished")

    try:
        code, output = run_cli([family, "--count", str(count), "--rounds", str(rounds)],
                               on_line=update, timeout=1800)
    finally:
        bar.empty()
    with st.expander("Measurement log", expanded=bool(code)):
        st.code(output[-16000:], language="text")
    match = re.search(r"(?m)^Output:?\s+.*?/([0-9]{8}T[0-9]{6}Z_[a-f0-9]{8})\s*$", output)
    if match:
        st.session_state["lab_" + family + "_run"] = match.group(1)
    if code or not match:
        st.error("Measurement did not finish cleanly. Inspect the log. "
                 "Check the run ID before reading earlier results.")
    else:
        st.success("Measurement saved. The new run is selected below.")


def workspace(family):
    counts, rounds, levels, size = SPECS[family]
    if family == "matched":
        st.subheader("Four protocols under the same workload")
        st.caption("One UDP reference plus fresh and reused DoT, DoQ and two DoH clients. "
                   "DoH default uses the standard client. NODELAY uses the instrumented client.")
    else:
        st.subheader("DoH over HTTP/2 · TCP_NODELAY off vs on")
        st.caption("Compare fresh and reused connections with the same instrumented DoH client. "
                   "Every batch checks HTTP/2 responses and TCP opens.")
    with st.container(border=True):
        a, b, c = st.columns([1, 1, 1.35])
        n = a.selectbox("Queries per batch", counts, index=counts.index(100 if family == "doh_load" else 20), key=family+"_n")
        r = b.selectbox("Rounds", rounds, disabled=len(rounds) == 1, key=family+"_rounds")
        total = r * size * len(levels)
        c.markdown(f"**{total * n:,} planned queries**")
        c.caption(f"{total} batches  ·  Workers " + " / ".join(map(str, levels)))
        st.caption("Start the local fixture and AdGuard Home for new runs. "
                   "Warm-up queries are excluded. Keep other measurements idle.")
        if n == 20 and len(levels) > 1:
            st.caption("Quick check only. At 20 workers each worker gets one query. "
                       "Choose 100 for five queries per worker at this level.")
        left, right = st.columns([3, 1])
        run = left.button(f"Run {TITLES[family].lower()} · {total*n:,} queries", type="primary",
                          key="run_"+family, **WIDE)
        right.button("Refresh history", key="refresh_"+family, **WIDE)
    if run:
        _launch(family, n, r, total)
    history(family, "lab")


def _chart(avg, family, metric, key):
    fig = go.Figure()
    if family == "doh_check":
        for i, policy in enumerate(("off", "on")):
            values = avg[avg.policy == policy].sort_values("requested_mode")
            fig.add_bar(name="NODELAY " + policy, marker_color=COLORS[i],
                        x=values.requested_mode.str.title(), y=values[metric],
                        texttemplate="%{y:.3f}", textposition="outside", cliponaxis=False)
        fig.update_layout(barmode="group", bargap=0.32)
    else:
        if family == "matched":
            mode = st.radio("Connection policy", ["fresh", "reused"], format_func=str.title,
                            horizontal=True, key=key+"_mode")
            view = avg[avg.requested_mode.isin([mode, "connectionless"])].copy()
            view["Series"] = [LABELS[p, t] for p, t in zip(view.protocol, view.policy)]
            names = LABELS.values()
        else:
            view = avg.copy()
            view["Series"] = view.requested_mode.str.title() + " · " + view.policy
            names = ["Fresh · off", "Fresh · on", "Reused · off", "Reused · on"]
        colors = (PALETTE["do53"], PALETTE["dot"], PALETTE["doh"], "#A13E85",
                  PALETTE["doq"]) if family == "matched" else COLORS
        for i, name in enumerate(names):
            values = view[view.Series == name].sort_values("workers")
            fig.add_scatter(x=values.workers, y=values[metric], name=name,
                            mode="lines+markers", marker=dict(size=8),
                            line=dict(color=colors[i], width=3,
                                      dash=["solid", "dash", "dot", "dashdot", "longdash"][i]))
        fig.update_xaxes(title_text="Workers", tickvals=[1, 5, 10, 20])
    fig.update_yaxes(title_text=METRICS[metric], rangemode="tozero",
                     gridcolor="#EAEEED", zerolinecolor="#D1DAD5")
    fig.update_layout(hovermode="x unified", height=365, margin=dict(l=8, r=24, t=48, b=15),
                      legend=dict(orientation="h", y=1.05, yanchor="bottom", x=0),
                      plot_bgcolor="white", paper_bgcolor="white", font=dict(color="#222B28"))
    st.plotly_chart(fig, **WIDE, key=key+"_chart")
    if family == "matched":
        st.caption("The same UDP reference appears in both views. Each worker level shares "
                   "a fixed total query count per batch.")
        return view[["Series", "workers", "requested_mode", *METRICS]].rename(
            columns={"workers": "Workers", "requested_mode": "Connection", **METRICS})
    return effects(avg)


def _files(folder, key):
    with st.expander("Run files and metadata"):
        for col, name in zip(st.columns(3), ("raw.csv", "summary.csv", "metadata.json")):
            file = folder / name
            if file.is_file() and not file.is_symlink():
                col.download_button(name, file.read_bytes(), file_name=f"{folder.name}_{name}",
                                    key=key+"_"+name)
        st.json(metadata(folder))


def history(family, prefix, *, title=True):
    key = prefix + "_" + family
    if title:
        st.subheader("Saved runs · " + TITLES[family])
    by_name = {p.name: p for p in folders(family)}
    if not by_name:
        st.info(f"No saved runs in results/{family}/ yet. Start a run in Experiments.")
        return

    def label(name):
        try:
            meta = metadata(by_name[name])
            count = meta.get("count", meta.get("count_per_batch", "?"))
            return f"{name}  ·  {meta.get('rounds', '?')} rounds × {count}  ·  {meta.get('state', '?')}"
        except ERRORS:
            return name + "  ·  unavailable"

    name = st.selectbox("Recorded run", list(by_name), format_func=label, key=key+"_run")
    folder = by_name[name]
    try:
        meta, stats = validated(folder)
    except ERRORS as exc:
        st.warning(f"Comparison withheld. {exc}. Check the run files or select a complete run.")
        try:
            _files(folder, key)
        except ERRORS:
            st.caption("Some run files are missing or unreadable.")
        return
    n = int(stats.attempts.sum())
    successful = int(stats.successes.sum())
    a, b, c, d = st.columns(4)
    a.metric("Measured queries", f"{n:,}")
    b.metric("Successful", f"{successful:,}")
    c.metric("Completion", f"{100*successful/n:.2f}%")
    d.metric("Checked batches", f"{len(stats)} / {len(stats)}")
    st.caption(f"AdGuard Home  ·  Local fixture  ·  {meta['rounds']} rounds  ·  "
               "Resolver cache hits were not independently verified.")
    if meta.get("count_per_batch") == 20:
        st.caption("At 20 workers each connection carries only one query. "
                   "This level cannot show savings from repeated use.")
    metric = st.radio("Chart metric", list(METRICS), format_func=METRICS.get,
                      key=key+"_metric", horizontal=True)
    table = _chart(averages(stats), family, metric, key)
    if family != "matched":
        levels = sorted(table.Workers.unique())
        level = levels[0]
        if len(levels) > 1:
            level = st.select_slider("Inspect a worker count", levels, key=key+"_detail")
        for column, (_, row) in zip(st.columns(2), table[table.Workers == level].iterrows()):
            drop = row["Median drop (%)"]
            column.markdown(f"**{row.Connection.title()} · {int(level)} worker(s)**")
            column.write(f"Median with NODELAY off → on  ·  {row['Median off']:.3f} → "
                         f"{row['Median on']:.3f} ms")
            if drop == drop and abs(drop) >= 0.005:
                direction = "lower" if drop > 0 else "higher"
                column.caption(f"{abs(drop):.2f}% {direction} median latency")
            elif drop == drop:
                column.caption("No change in median latency at this precision.")
            else:
                column.caption("Relative change unavailable for a zero baseline.")
    st.markdown("#### Round averages")
    st.caption("Latency columns show the mean of round medians or P95 values in ms. "
               "QPS includes client work and batch setup.")
    if family != "matched":
        st.caption("Positive drop means lower latency with NODELAY. QPS × is on divided by off.")
    if family == "matched":
        table = table.sort_values(["Workers", "Series"], ignore_index=True)
    st.dataframe(table.round(3), hide_index=True, **WIDE)
    suffix = st.session_state[key+"_mode"] if family == "matched" else "view"
    st.download_button("Download displayed comparison", table.to_csv(index=False).encode(),
                       file_name=f"{name}_{suffix}.csv", mime="text/csv", key=key+"_export")
    with st.expander("Individual batches"):
        st.dataframe(stats, hide_index=True, **WIDE)
    _files(folder, key)
