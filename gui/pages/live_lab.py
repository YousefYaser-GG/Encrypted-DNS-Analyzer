"""Functional DNS lab, with honest live protocol statuses and animated data path.

The animation is illustrative. Green/failed states only appear on actual CLI
output. It never claims to capture real packets, nor fabricates results.
Network shaping remains in an isolated Linux namespace, outside Streamlit.
"""
from __future__ import annotations

from pathlib import Path
from queue import Empty, Queue
import re
import socket
import subprocess
import sys
from threading import Thread
from time import monotonic

import streamlit as st

from ..animation import PROTOCOLS, flow_html, render_flow
from ..data import ROOT, load_measurements
from ..replay import render_replay
from ..theme import hero


SMOKE_RE = re.compile(r"^\[(PASS|FAIL)\]\s+(do53|dot|doh|doq)\b")
# run_suite prints one row for every real protocol / concurrency-level batch.
BENCH_RE = re.compile(
    r"^\s+concurrency\s+\S+\s+(do53|dot|doh|doq)\s+workers=(\d+)\s+(\d+)/(\d+)\s+successful"
)


def tcp_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=.35):
            return True
    except OSError:
        return False


def _stream_cli(args: list[str], timeout: int, on_line) -> tuple[int, str]:
    """Stream progress without hiding stderr, and enforce a bounded runtime."""
    try:
        process = subprocess.Popen(
            [sys.executable, "-u", "-m", "edns_analyzer.cli", *args],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except OSError as exc:
        return 127, f"Cannot start test: {exc}"

    messages: Queue[str | None] = Queue()

    def _read() -> None:
        assert process.stdout is not None
        try:
            for line in process.stdout:
                messages.put(line)
        finally:
            messages.put(None)

    reader = Thread(target=_read, daemon=True)
    reader.start()
    output: list[str] = []
    start = monotonic()
    done_reading = False
    hit_timeout = False
    while not done_reading or process.poll() is None:
        elapsed = monotonic() - start
        if elapsed > timeout and process.poll() is None:
            hit_timeout = True
            process.kill()
        try:
            item = messages.get(timeout=.20)
        except Empty:
            if hit_timeout and process.poll() is not None:
                break
            continue
        if item is None:
            done_reading = True
            continue
        line = item.rstrip("\r\n")
        output.append(line)
        on_line(line)
        # Do not keep unbounded logs from long benchmark jobs.
        if len(output) > 700:
            output = output[-600:]
    try:
        code = process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        code = 124
    if hit_timeout:
        code = 124
        output.append(f"ERROR: Test exceeded {timeout}s safety time limit and was stopped.")
    return code, "\n".join(output)[-18000:]


def _smoke_run(*, heading: str, timeout: int = 60, config_path: str = "config/default.yaml") -> tuple[bool, str]:
    """Show per-protocol status only after the CLI actually reports it."""
    progress_area = st.empty()
    animation = st.empty()
    state = {key: "pending" for key, _, _ in PROTOCOLS}
    progress_area.progress(0, text="Running the four local DNS requests…")
    animation.markdown(flow_html(state, running=True, job=True, heading=heading), unsafe_allow_html=True)

    def received(line: str) -> None:
        match = SMOKE_RE.match(line)
        if not match:
            return
        result, proto = match.groups()
        state[proto] = "pass" if result == "PASS" else "fail"
        finished = sum(v in ("pass", "fail") for v in state.values())
        progress_area.progress(finished / 4, text=f"Transport checks completed: {finished}/4")
        animation.markdown(flow_html(state, running=True, job=True, heading=heading), unsafe_allow_html=True)

    code, output = _stream_cli(["smoke", "--config", config_path], timeout, received)
    for proto, value in state.items():
        if value == "pending":
            state[proto] = "fail"  # no result was returned / process interrupted
    animation.markdown(flow_html(state, running=False, job=True, heading="Transport validation results"),
                       unsafe_allow_html=True)
    progress_area.empty()
    all_passed = code == 0 and all(value == "pass" for value in state.values())
    return all_passed, output

def _benchmark_run(
    count: int,
    cfg: str,
    mode: str = "fresh"
) -> tuple[bool, str]:
    """Animate only real completed batches; never invent success if all DNS queries fail."""
    animation = st.empty()
    progress = st.empty()
    log_placeholder = st.empty()
    state = {key: "pending" for key, _, _ in PROTOCOLS}
    completed: set[tuple[str, int]] = set()
    queries_ok = 0
    queries_total = 0
    levels = (1, 5, 10, 20) if cfg == "config/default.yaml" else (1, 5, 10, 20)
    expected_batches = len(PROTOCOLS) * len(levels)
    animation.markdown(flow_html(state, running=True, job=True,
                                 heading="Recording DNS performance"), unsafe_allow_html=True)
    progress.progress(0, text="Preparing measured batches…")
    last_lines: list[str] = []

    def received(line: str) -> None:
        nonlocal queries_ok, queries_total
        if line:
            last_lines.append(line)
            if len(last_lines) > 8:
                last_lines.pop(0)
        match = BENCH_RE.match(line)
        if not match:
            return
        proto, workers_s, good_s, total_s = match.groups()
        workers, good, total = int(workers_s), int(good_s), int(total_s)
        key = (proto, workers)
        if key not in completed:
            completed.add(key)
            queries_ok += good
            queries_total += total
        state[proto] = "pass" if good > 0 else "fail"
        animation.markdown(flow_html(state, running=True, job=True,
                                     heading=f"Testing with {workers} concurrent worker(s)"),
                           unsafe_allow_html=True)
        progress.progress(min(1., len(completed) / expected_batches),
                          text=f"Real batches completed: {len(completed)}/{expected_batches} · successful queries: {queries_ok}/{queries_total}")
        log_placeholder.code("\n".join(last_lines), language="text")

    code, output = _stream_cli(
    [
        "concurrency",
        "--config", cfg,
        "--count", str(count),
        "--connection-mode", mode
    ],
    timeout=900,
    on_line=received
)
    result_ok = code == 0 and queries_ok > 0 and len(completed) == expected_batches
    # final status is an honest aggregate across observed batches, not a speculative win.
    final_states = {key: ("pass" if any(f"concurrency" in s and f" {key}" in s and
                                             re.search(r"\b[1-9]\d*/\d+ successful", s)
                                             for s in output.splitlines()) else "fail")
                    for key, _, _ in PROTOCOLS}
    animation.markdown(flow_html(final_states, running=False, job=True,
                                 heading="Completed benchmark batches"), unsafe_allow_html=True)
    progress.empty()
    log_placeholder.empty()
    return result_ok, output


def _troubleshooting() -> None:
    st.error("All four requests timed out. This usually means the resolver is not answering, "
             "or its configured upstream / local fixture is unavailable. This is not a GUI colour issue.")
    with st.expander("Fix the DNS timeouts — 2 quick checks", expanded=True):
        st.markdown("**1. Check the running DNS service and direct UDP reply (Ubuntu terminal)**")
        st.code("sudo ss -lntup | grep -E ':(1053|8443|8853)\\b'\n"
                "dig @127.0.0.1 -p 1053 example.com A +time=3 +tries=1", language="bash")
        st.markdown("**2. If the service is listening but `dig` times out:** "
                    "open AdGuard Home → **Settings → DNS → Upstream DNS servers**, "
                    "and check that the chosen upstream answers. If you set it to "
                    "`127.0.0.1:15353`, the local fixture must be running. Also check **Query log**.")
        st.caption("Do not change Windows or WSL system DNS settings. Do not benchmark "
                   "until a direct UDP request returns an answer.")


def render() -> None:
    hero("Live laboratory", "Verify actual DNS answers, then record a measured concurrency run", "EXECUTION CENTER")
    st.subheader("Local environment")
    checks = [("Admin web UI", 3001), ("DoH/2 TLS", 8443), ("DoT TLS", 8853), ("Plain DNS TCP", 1053)]
    cols = st.columns(4)
    for column, (label, port) in zip(cols, checks):
        column.metric(label, "Listening" if tcp_open(port) else "Offline", f"TCP {port}")
    st.caption("TCP ports show listeners only. A DNS upstream can still be broken. DoQ uses UDP/8853.")
    st.divider()
    if not (ROOT / "certs/server.crt").is_file():
        st.error("Local TLS trust certificate missing: certs/server.crt. Keep your existing Ubuntu certificate.")
        return
    st.subheader("01 · Transport health check")
    st.write("Run an actual DNS query over Do53, DoT, DoH/2 and DoQ. Watch the result for each transport below.")
    if st.button("▶ Run four-protocol smoke test", type="primary", use_container_width=True):
        all_passed, output = _smoke_run(heading="Verifying four DNS transports")
        (st.success if all_passed else st.error)(
            "All four real DNS queries passed with verified TLS." if all_passed
            else "The transport check failed; review the DNS server before benchmarking."
        )
        st.code(output, language="text")
        if not all_passed and output.count("Timeout") + output.count("ReadTimeout") >= 3:
            _troubleshooting()
    else:
        render_flow(job=True, running=False,
                    heading="Ready to verify transports",
                    detail="Press Run to start the animation and real status updates")
    st.divider()
    st.subheader("02 · Concurrent query benchmark")
    st.write(
        "Measured requests at 1 / 5 / 10 / 20 workers. "
        "Choose fresh or reused encrypted connections."
    )
    count = st.slider(
        "Queries per protocol per worker level",
        min_value=20,
        max_value=100,
        value=50,
        step=5
    )
    cfg = st.selectbox("Workload", ["config/default.yaml", "config/fixture-single.yaml"],
                       help="Use fixture-single only after enabling the local fixture upstream.")
    mode = st.selectbox(
        "Connection Mode",
        ["fresh", "reused"],
        key="live_connection_mode"
    )
    if st.button("▶ Run measured concurrency experiment", use_container_width=True):
        st.info("Checking transport health first so a broken DNS upstream cannot create a large all-timeout dataset…")
        all_passed, preflight = _smoke_run(heading="Preflight · validating DNS", config_path=cfg)
        if not all_passed:
            st.error("Benchmark cancelled: DNS preflight failed. No benchmark was started.")
            st.code(preflight, language="text")
            if preflight.count("Timeout") + preflight.count("ReadTimeout") >= 3:
                _troubleshooting()
        else:
            ok, output = _benchmark_run(count, cfg,mode)
            (st.success if ok else st.error)(
                "Measured run saved. Open Experiments or Results Explorer." if ok
                else "Benchmark incomplete or all queries failed. Inspect the output."
            )
            st.code(output[-13000:], language="text")
            observed = [BENCH_RE.match(line) for line in output.splitlines()]
            observed = [match for match in observed if match]
            if observed:
                successes = sum(int(match.group(3)) for match in observed)
                attempted = sum(int(match.group(4)) for match in observed)
                if successes < attempted:
                    st.warning(f"Recorded {attempted - successes} failed requests out of {attempted}. "
                               "The run is saved, but it was NOT a 100%-successful benchmark. "
                               "Inspect the failed batches, then repeat under controlled conditions.")
    st.divider()
    st.subheader("Recorded-run playback · Play / Pause / Stop / Replay")
    data, _ = load_measurements()
    recorded = data.loc[data["experiment"] == "concurrency"].copy() if not data.empty else data
    if recorded.empty:
        st.caption("Once a concurrency run is saved, you can loop its observed outcomes here. "
                   "The controls operate a replay, not the actual DNS requests.")
    else:
        runs = sorted(recorded["run"].dropna().astype(str).unique().tolist(), reverse=True)
        chosen = st.selectbox("Saved concurrency run", runs, key="live_replay_run")
        render_replay(recorded[recorded["run"].astype(str) == chosen], kind="concurrency",
                      heading="Recorded concurrency run · detailed replay")
    st.divider()
    st.subheader("03 · Controlled research suites")
    a, b = st.columns(2)
    with a:
        st.markdown("**Network conditions**")
        st.write("Use isolated NetEm namespace: no changes to host `lo`, Windows, or WSL `eth0`.")
        st.code("bash scripts/run_network_suite.sh", language="bash")
    with b:
        st.markdown("**Resolver implementations**")
        st.write("Start the local fixture and second resolver before comparing matched configurations.")
        st.code("edns servers --config config/controlled.yaml --count 30", language="bash")
    st.caption("Visual route animation is illustrative, never a packet capture. Every status is driven by the real CLI output.")
