"""Check both isolated veth qdiscs before any labelled network measurement."""

from __future__ import annotations

import math
import os
import re
import subprocess

# Only the simple, symmetric delay + independent random loss profile created by lab.sh.
# LC_ALL=C is set on both tc commands. Older tc versions omit zero-valued fields.
_NUM = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_ROOT = r"qdisc (?P<kind>\w+) [0-9a-fA-F]+: root(?: refcnt \d+)?"
_PROFILE = re.compile(
    _ROOT
    + r"(?: limit \d+)?"
    + rf"(?: delay (?P<delay>{_NUM})(?P<unit>ns|us|ms|s))?"
    + rf"(?: loss (?:random )?(?P<loss>{_NUM})%)?"
    + r"(?: seed \d+)?"
)
_MS = {"ns": 0.000001, "us": 0.001, "ms": 1.0, "s": 1000.0}


def check_direction(text: str, device: str, rtt: float, loss: float) -> dict:
    """Reject missing devices, extra impairments, jitter and ambiguous profiles."""
    line = " ".join(text.split())
    match = _PROFILE.fullmatch(line)
    if match is None:
        raise ValueError(f"{device}: missing or unsupported tc output: {line[:240]!r}")
    kind = match["kind"]
    if rtt == 0 and loss == 0:
        if kind != "noqueue" or match["delay"] or match["loss"]:
            raise ValueError(f"{device}: expected an unshaped veth (noqueue), got {line}")
        return {"qdisc": kind, "delay_ms": 0.0, "loss_pct": 0.0}
    if kind != "netem":
        raise ValueError(f"{device}: expected NetEm, found {kind}")
    actual_delay = float(match["delay"] or 0) * _MS[match["unit"] or "ms"]
    actual_loss = float(match["loss"] or 0)
    # Allow display rounding by tc. Zero must always match exactly.
    for name, actual, expected, tolerance in (
        ("one-way delay (ms)", actual_delay, rtt / 2, 0.00051),
        ("per-direction loss (%)", actual_loss, loss, 0.000051),
    ):
        if (actual == 0) != (expected == 0) or not math.isclose(
            actual, expected, rel_tol=0, abs_tol=tolerance
        ):
            raise ValueError(f"{device}: expected {name} {expected:g}, got {actual:g}")
    return {"qdisc": kind, "delay_ms": actual_delay, "loss_pct": actual_loss}


def verify_path(profile: dict) -> dict:
    """Host snapshot comes from the launcher. Read edns-ns inside edns-client."""
    rtt = profile["added_rtt_ms"]
    loss = profile["configured_per_direction_loss_pct"]
    host = os.environ.get("EDNS_HOST_QDISC", "").strip()
    if not host:
        raise ValueError("Missing host qdisc. Launch via scripts/run_network_suite.sh.")
    host_record = check_direction(host, "edns-host", rtt, loss)
    try:
        result = subprocess.run(
            ["tc", "qdisc", "show", "dev", "edns-ns"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"edns-ns: could not inspect qdisc: {exc}") from exc
    if result.returncode:
        raise ValueError(f"edns-ns: tc failed: {result.stderr.strip()[:240]}")
    client = result.stdout.strip()
    client_record = check_direction(client, "edns-ns", rtt, loss)
    return {
        "host": host_record,
        "client": client_record,
        "netem_host": host,
        "netem_client": client,
    }
