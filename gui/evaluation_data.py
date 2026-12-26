"""Read one complete comparison at a time, keeping run families separate."""
from __future__ import annotations

import json
from pathlib import Path
import re

import pandas as pd

from .data import RESULTS_DIR

# Family => valid batch sizes, valid round counts, worker levels, batches per level.
SPECS = {
    "doh_check": ((10, 20, 30, 50, 100), (2, 4, 6), (1,), 4),
    "doh_load": ((20, 100), (4,), (1, 5, 10, 20), 4),
    "matched": ((20, 100), (2, 4), (1, 5, 10, 20), 9),
}
METRICS = {
    "median_latency_ms": "Median latency (ms)",
    "p95_latency_ms": "P95 latency (ms)",
    "observed_qps": "Completed queries per second",
    "success_rate_pct": "Completion (%)",
}
KEYS = ["round", "workers", "protocol", "requested_mode", "policy"]


def folders(family, root=RESULTS_DIR):
    if family not in SPECS:
        raise ValueError("Unknown measurement family")
    parent = root / family
    if parent.is_symlink() or not parent.is_dir():
        return []
    return sorted((d for d in parent.iterdir()
                   if not d.is_symlink() and d.is_dir()
                   and re.fullmatch(r"[0-9]{8}T[0-9]{6}Z_[a-f0-9]{8}", d.name)), reverse=True)


def _read(folder, name):
    path = folder / name
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or invalid {name}")
    return path


def metadata(folder):
    value = json.loads(_read(folder, "metadata.json").read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Invalid run metadata")
    return value


def validated(folder: Path):
    family = folder.parent.name
    counts, rounds, levels, size = SPECS[family]
    meta = metadata(folder)
    n = meta.get("count" if family == "doh_check" else "count_per_batch")
    r = meta.get("rounds")
    if meta.get("state") != "complete" or meta.get("batches_to_review") != 0:
        raise ValueError("This run is incomplete or flagged for review")
    if (type(n) is not int or n not in counts or type(r) is not int or r not in rounds
            or meta.get("workers") != (1 if family == "doh_check" else list(levels))):
        raise ValueError("Unexpected run settings")
    matched = family == "matched"
    if matched:
        from edns_analyzer.matched import CASES
        cases = CASES
    else:
        cases = [("doh", mode, policy)
                 for mode in ("fresh", "reused") for policy in ("off", "on")]
    batches = r * size * len(levels)
    for key in ("attempts", "successes", "planned_attempts"):
        if key in meta and meta[key] != batches*n:
            raise ValueError("Recorded totals do not match the planned run")
    expected = {(i, w, *case) for i in range(1, r + 1) for w in levels for case in cases}
    stats = pd.read_csv(_read(folder, "summary.csv"), keep_default_na=False)
    raw = pd.read_csv(_read(folder, "raw.csv"), keep_default_na=False)
    if len(stats) != batches or len(raw) != n * batches:
        raise ValueError("Missing or duplicated batches or observations")
    for df in (stats, raw):
        if not matched:
            df["policy"] = df["doh_tcp_policy"]
        if not df.server.eq("adguard").all():
            raise ValueError("Unexpected resolver")
    flag = "complete_pair_input" if family == "doh_check" else "verified"
    if (set(stats[KEYS].itertuples(index=False, name=None)) != expected
            or not stats[flag].eq(True).all() or not stats.attempts.eq(n).all()
            or not stats.successes.eq(n).all() or not raw.success.eq(True).all()):
        raise ValueError("Batch checks failed")
    groups = raw.groupby(KEYS)
    sizes = groups.size()
    if (set(sizes.index) != expected or not sizes.eq(n).all()
            or not groups.iteration.nunique().eq(n).all()
            or not raw.iteration.isin(range(1, n + 1)).all()):
        raise ValueError("Raw rows do not match the planned batches")
    explicit = raw[raw.policy.isin(("off", "on"))]
    opens = pd.to_numeric(explicit.doh_tcp_opens)
    if (not pd.to_numeric(explicit.doh_http2_responses).eq(1).all()
            or not pd.to_numeric(explicit.doh_tcp_nodelay).eq(explicit.policy.eq("on").astype(int)).all()
            or not opens.isin([0, 1]).all()):
        raise ValueError("Unexpected DoH socket or HTTP/2 observations")
    if not matched:
        expected_opens = stats.workers.where(stats.requested_mode.eq("reused"), n)
        if not stats.tcp_opens.eq(expected_opens).all():
            raise ValueError("Unexpected TCP opens in the summary")
    totals = explicit.assign(opens=opens).groupby(KEYS).opens.sum()
    for (_, w, _, mode, _), total in totals.items():
        if total != (n if mode == "fresh" else w):
            raise ValueError("Unexpected number of TCP opens")
    for column in METRICS:
        stats[column] = pd.to_numeric(stats[column])
        if not stats[column].between(0, float("inf"), inclusive="left").all():
            raise ValueError("Invalid metric")
    if not stats.success_rate_pct.eq(100).all():
        raise ValueError("Inconsistent completion rates")
    # Recompute exactly the quantities shown by the comparison charts.
    # A positive but stale statistic must not pass on count checks alone.
    times = pd.to_numeric(raw.scenario_elapsed_seconds, errors="coerce")
    latencies = pd.to_numeric(raw.latency_ms, errors="coerce")
    if not (times.gt(0) & times.lt(float("inf")) & latencies.ge(0)
            & latencies.lt(float("inf"))).all():
        raise ValueError("Invalid timing observations")
    by_batch = raw.assign(t=times, ms=latencies).groupby(KEYS)
    if not by_batch.t.nunique().eq(1).all():
        raise ValueError("Ambiguous batch duration")
    observed = stats.set_index(KEYS).sort_index()
    reference = pd.DataFrame({
        "median_latency_ms": by_batch.ms.median(),
        "p95_latency_ms": by_batch.ms.apply(
            lambda x: x.sort_values().iloc[(95 * len(x) + 99) // 100 - 1]),
        "observed_qps": n / by_batch.t.first(),
    }).reindex(observed.index)
    for field in reference:
        if not (reference[field] - observed[field]).abs().le(0.000501).all():
            raise ValueError(f"{field} is inconsistent with raw measurements")
    return meta, stats


def averages(stats):
    """Average round metrics. Reuse one UDP reference in each view, never in totals."""
    return stats.groupby(KEYS[1:], as_index=False)[list(METRICS)].mean()


def effects(avg):
    """Compare explicit on/off pairs at fixed worker count and connection policy."""
    pivot = avg.pivot(index=["workers", "requested_mode"], columns="policy",
                      values=["median_latency_ms", "p95_latency_ms", "observed_qps"])
    out = pd.DataFrame(index=pivot.index)
    for field, label in (("median_latency_ms", "Median"), ("p95_latency_ms", "P95"),
                         ("observed_qps", "QPS")):
        before, after = pivot[field]["off"], pivot[field]["on"]
        out[label + " off"] = before
        out[label + " on"] = after
        ratio = after / before.where(before > 0)
        if label == "QPS":
            out["QPS ×"] = ratio
        else:
            out[label + " drop (%)"] = 100 * (1 - ratio)
    return out.reset_index().rename(columns={"workers": "Workers", "requested_mode": "Connection"})
