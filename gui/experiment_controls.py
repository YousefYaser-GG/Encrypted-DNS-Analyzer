"""Bounded, explicit launch controls for real experiments.

Only allow known, fixed CLI arguments. Never execute a user-provided shell command.
Experiment 01 requires privileged NetEm, and is delegated to the user-started
lab worker in a separate terminal. Experiments 02 to 04 run as the Streamlit user.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
PROTOCOLS = ("do53", "dot", "doh", "doq")


def run_cli(cmd: list[str], *, timeout: int = 600, on_line=None) -> tuple[int, str]:
    """Run an approved CLI command with bounded time and incremental output."""
    from .evaluation_data import SPECS
    if not cmd or (cmd[0] not in SPECS and cmd[0] not in {"smoke", "servers", "concurrency", "cache"}):
        raise ValueError("Only approved unprivileged experiment commands can run here")
    if timeout < 1 or timeout > 1800:
        raise ValueError("Invalid timeout")
    if cmd[0] in SPECS:
        counts, rounds, _, _ = SPECS[cmd[0]]
        if (len(cmd) != 5 or cmd[1] != "--count" or cmd[3] != "--rounds"
                or cmd[2] not in tuple(map(str, counts)) or cmd[4] not in tuple(map(str, rounds))):
            raise ValueError("Invalid evaluation command")
        if cmd[0] == "doh_load":
            args = [sys.executable, "-u", "scripts/check_doh_load.py", "--count", cmd[2]]
        else:
            module = "compare_doh" if cmd[0] == "doh_check" else "matched"
            args = [sys.executable, "-u", "-m", "edns_analyzer." + module, *cmd[1:]]
    elif cmd[0] == "cache":
        if (len(cmd) != 7 or cmd[1] != "--server" or cmd[2] not in ("adguard", "dnsproxy", "both")
                or cmd[3] != "--count" or cmd[4] not in ("5", "10", "20", "30")
                or cmd[5] != "--connection-mode" or cmd[6] not in ("fresh", "reused", "both")):
            raise ValueError("Invalid cache job")
        args = [sys.executable, "-u", "-m", "edns_analyzer.cache_lab", "servers", *cmd[1:]]
    else:
        args = [sys.executable, "-u", "-m", "edns_analyzer.cli", *cmd]
    try:
        process = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1)
    except OSError as exc:
        return 127, f"Could not launch experiment: {exc}"
    queue: Queue[str | None] = Queue()

    def reader():
        try:
            if process.stdout:
                for line in process.stdout:
                    queue.put(line)
        finally:
            queue.put(None)

    Thread(target=reader, daemon=True).start()
    lines: list[str] = []
    ended = False
    cutoff = monotonic() + timeout
    timed_out = False
    while not ended or process.poll() is None:
        if monotonic() > cutoff and process.poll() is None:
            process.kill()
            timed_out = True
        try:
            line = queue.get(timeout=0.15)
            if line is None:
                ended = True
            else:
                lines.append(line)
                if on_line:
                    on_line(line.rstrip("\n"))
        except Empty:
            pass
    process.wait()
    if timed_out:
        lines.append(f"ERROR: experiment exceeded {timeout} seconds and was stopped.\n")
        return 124, "".join(lines)
    return process.returncode, "".join(lines)


def smoke_ok(output: str) -> bool:
    return all(any(line.startswith(f"[PASS] {proto}") for line in output.splitlines())
               for proto in PROTOCOLS)


def two_servers_ready(config_path: str = "config/controlled.yaml") -> tuple[bool, str]:
    """Require that each server passes four real protocol requests before benchmarking."""
    outputs = []
    for server in ("adguard", "dnsproxy"):
        code, output = run_cli(["smoke", "--config", config_path, "--server", server], timeout=65)
        outputs.append(f"== {server} ==\n{output}")
        if code != 0 or not smoke_ok(output):
            return False, "\n".join(outputs)
    return True, "\n".join(outputs)
