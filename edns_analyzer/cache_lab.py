"""Measured cache experiments for the two local resolvers and the shaped client."""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import uuid

import pandas as pd

from . import doh_tcp
from .cache_observer import workload, TTL
from .config import load_config
from .metrics import summarize
from .netem_check import verify_path
from .network_scenarios import PRESETS, create_custom
from .runner import batch
from .transport import SUPPORTED, perform_query

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results" / "cache"
COUNTS = (5, 10, 20, 30)
POLICIES = ("fresh", "reused", "both")
CACHES = ("cold", "warm", "both")


def combinations(mode):
    if mode not in POLICIES:
        raise ValueError("Invalid connection mode")
    for proto in SUPPORTED:
        if proto == "do53":
            yield proto, "connectionless"
        else:
            for policy in (("fresh", "reused") if mode == "both" else (mode,)):
                yield proto, policy


def preflight(settings, server):
    endpoint = settings.endpoint(server)
    if settings.expected_ipv4 != "198.51.100.42" or settings.query_type != "A":
        raise ValueError("Cache controls require the local IPv4 fixture")
    for proto in SUPPORTED:
        result = perform_query(endpoint, proto, "alpha.lab.test", timeout=settings.timeout_seconds,
                               expected_ipv4=settings.expected_ipv4)
        if not result.success:
            raise ValueError(f"Preflight failed for {server}/{proto}: {result.error}")


def measure(settings, server, proto, policy, count, cache, kind, scenario):
    """A cold batch primes the identical workload for the second pass."""
    if count not in COUNTS or cache not in CACHES or (proto, policy) not in combinations("both"):
        raise ValueError("Unsupported cache measurement")
    with workload(count) as (names, snapshot):
        return _passes(settings, server, proto, policy, cache, kind, scenario, names, snapshot)


def _passes(settings, server, proto, policy, cache, kind, scenario, names, snapshot):
    count = len(names)
    before = snapshot()
    if any(before.values()):
        raise ValueError("Fixture saw a new name before this run")
    local = replace(settings, query_names=names,
                    connection_mode="fresh" if proto == "do53" else policy)
    output = []
    primed = set()
    for phase in ("cold", "warm"):
        if phase == "warm" and cache == "cold":
            break
        # Warm-only runs still perform the first pass, saved as excluded evidence.
        requested = "prime" if phase == "cold" and cache == "warm" else phase
        start = datetime.now(timezone.utc).isoformat()
        rows = batch(local, experiment=kind, scenario=scenario, servers=[server],
                     protocols=[proto], count=count, workers=1)
        finish = datetime.now(timezone.utc).isoformat()
        after = snapshot()
        if any(after[n] < before[n] for n in names):
            raise ValueError("Counter restart or eviction. Repeat this run.")
        if len(rows) != count or {r["query"].rstrip(".").lower() for r in rows} != set(names):
            raise ValueError("Incomplete batch or mismatched names")
        for row in rows:
            if proto == "do53":
                row["connection_mode"] = "connectionless"
            name = row["query"].rstrip(".").lower()
            delta = after[name] - before[name]
            observed = "unknown"
            if row["success"]:
                if delta > 0:
                    observed = "miss"
                    if phase == "cold":
                        primed.add(name)
                elif name in primed:
                    observed = "hit"
            row.update(cache_request=requested, cache_observed=observed,
                       fixture_before=before[name], fixture_after=after[name],
                       connection_policy=policy,
                       batch_started_utc=start, batch_finished_utc=finish)
            output.append(row)
        before = after
        print(f"{scenario} {server} {proto} {policy} {requested} "
              f"{sum(bool(r['success']) for r in rows)}/{count} successful", flush=True)
    return output


def aggregates(frame):
    """Keep diagnostic batches, but never publish them as verified cache comparisons."""
    keys = ["scenario", "server", "protocol", "connection_policy", "cache_request"]
    summaries = []
    for key, part in frame.loc[frame.cache_request != "prime"].groupby(keys, sort=False):
        target = "miss" if key[-1] == "cold" else "hit"
        matched = int((part.cache_observed == target).sum())
        passed = int(part.success.sum())
        if part.connection_mode.nunique() != 1:
            raise ValueError("Inconsistent transport metadata in one measured batch")
        stats = summarize(part).iloc[0].to_dict()
        stats.update(dict(zip(keys, key)))
        stats.update(verified=passed > 0 and matched == passed, confirmed=matched,
                     fixture_queries=int((part.fixture_after - part.fixture_before).sum()))
        summaries.append(stats)
    return pd.DataFrame(summaries)


def differences(stats):
    """Second minus first. Only vary one factor per comparison."""
    keys = ["scenario", "server", "protocol", "connection_policy", "cache_request"]
    metrics = ["median_latency_ms", "p95_latency_ms", "success_rate_pct", "observed_qps"]
    valid = stats.loc[stats["verified"]].copy()
    result = []
    for dim, a, b in [("cache_request", "cold", "warm"),
                      ("connection_policy", "fresh", "reused"),
                      ("server", "adguard", "dnsproxy")]:
        index = [k for k in keys if k != dim]
        for key, block in valid.groupby(index, sort=False):
            if set(block[dim]) != {a, b} or len(block) != 2:
                continue
            first, second = (block.loc[block[dim] == label].iloc[0] for label in (a, b))
            if first.attempts != second.attempts:
                continue
            item = dict(zip(index, key))
            item[dim] = f"{b} - {a}"
            for m in metrics:
                col = "completion_pp" if m == "success_rate_pct" else m
                item["delta_" + col] = round(float(second[m] - first[m]), 3)
            result.append(item)
    return pd.DataFrame(result, columns=keys + ["delta_median_latency_ms", "delta_p95_latency_ms",
                                                "delta_completion_pp", "delta_observed_qps"])


def run(settings, servers, count, cache, policy, *, network=None, output=OUTPUT):
    if count not in COUNTS or policy not in POLICIES or cache not in CACHES:
        raise ValueError("Unsupported cache job")
    tcp = doh_tcp.policy()
    scenario, kind = ("baseline", "servers") if network is None else (network.name, "network")
    suite = "servers_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_") + uuid.uuid4().hex[:8]
    verification = None
    if network is not None:
        suite = os.environ.get("EDNS_SUITE_ID", "")
        if not re.fullmatch(r"network_[0-9]{8}T[0-9]{6}Z_[0-9]+", suite):
            raise ValueError("Start network cache jobs via the network suite launcher")
        ep = settings.endpoint("adguard")
        if settings.expected_ipv4 != "198.51.100.42" or settings.query_type != "A":
            raise ValueError("Network cache jobs require the controlled IPv4 fixture")
        if (servers != ["adguard"] or ep.address != "10.77.0.1"
                or ep.doh_bootstrap != ep.address or scenario not in (*PRESETS, "custom")):
            raise ValueError("The controlled network lab requires its dedicated relay")
        verification = verify_path(network.to_metadata())
    else:
        for label in servers:
            ep = settings.endpoint(label)
            if ep.address != "127.0.0.1" or ep.doh_bootstrap not in (None, "127.0.0.1"):
                raise ValueError("Cache measurements require loopback endpoints")
            preflight(settings, label)
    root = output / suite / scenario
    root.mkdir(parents=True, exist_ok=False)
    rows = []
    for proto, connection in combinations(policy):
        for label in servers:
            rows.extend(measure(settings, label, proto, connection, count, cache, kind, scenario))
    data = pd.DataFrame(rows)
    raw = data.loc[data.cache_request != "prime"]
    stats = aggregates(raw)
    stats.loc[stats["protocol"] == "doh", "doh_tcp_policy"] = tcp
    if not stats.verified.any() and not raw.success.any():
        print("WARNING: no successful answers. Restart the updated fixture and check lab.test.")
    info = dict(kind=kind, scenario=scenario, suite_id=suite, count=count, workers=1,
                cache_mode=cache, connection_mode=policy, servers=servers,
                doh_tcp_policy=tcp,
                fixture_ttl_seconds=TTL, network_verification=verification,
                network_impairment=network.to_metadata() if network else None,
                job_id=os.environ.get("EDNS_JOB_ID", "") if network else "",
                network_mode=os.environ.get("EDNS_NETWORK_MODE", "") if network else "",
                measured_attempts=len(raw), excluded_primes=len(data)-len(raw),
                verified_batches=int(stats.verified.sum()), total_batches=len(stats),
                limits=["Cold and warm describe individual A records in the controlled path.",
                        "A hit is inferred from a successful repeat with no new fixture A request.",
                        "Failures count toward completion. Only successes have assigned cache evidence.",
                        "Fresh and reused describe requested client policy. Reconnects are possible.",
                        "First pass always precedes repeat. Wall time includes setup and excludes probes.",
                        "Counting a fixture request adds a small local file operation to misses."])
    (root / "metadata.json").write_text(json.dumps(info, indent=2) + "\n")
    if cache == "warm":
        data.loc[data.cache_request == "prime"].to_csv(root / "priming.csv", index=False)
    raw.to_csv(root / "raw.csv", index=False)
    differences(stats).to_csv(root / "differences.csv", index=False)
    stats.to_csv(root / "summary.tmp", index=False)
    (root / "summary.tmp").replace(root / "summary.csv")
    print(f"Raw measurements: {root / 'raw.csv'}")
    print(f"Verified cache batches: {info['verified_batches']}/{len(stats)}")
    if not stats.verified.all():
        print("WARNING: unverified batches excluded from comparisons. Check cache and forwarding.")
    if not raw.success.any():
        raise ValueError("No successful cache responses. Diagnostics saved.")
    return root


def main(argv=None):
    p = argparse.ArgumentParser(description="Local controlled cache benchmark")
    p.add_argument("kind", choices=("network", "servers"))
    p.add_argument("--server", choices=("adguard", "dnsproxy", "both"), default="adguard")
    p.add_argument("--count", type=int, choices=COUNTS, default=10)
    p.add_argument("--connection-mode", choices=POLICIES, default="fresh")
    p.add_argument("--cache-mode", choices=CACHES, default="both")
    p.add_argument("--scenario", choices=[*PRESETS, "custom"])
    p.add_argument("--added-rtt-ms", type=float)
    p.add_argument("--loss-pct", type=float)
    args = p.parse_args(argv)
    try:
        profile = None
        if args.kind == "network":
            if (args.server != "adguard" or not args.scenario or args.added_rtt_ms is None
                    or args.loss_pct is None):
                raise ValueError("Incomplete network profile")
            requested = create_custom(args.added_rtt_ms, args.loss_pct)
            profile = PRESETS.get(args.scenario, requested)
            if profile.to_metadata() != requested.to_metadata():
                raise ValueError("Network profile mismatch")
        elif any(x is not None for x in (args.scenario, args.added_rtt_ms, args.loss_pct)):
            raise ValueError("Network settings only apply to the network lab")
        cfg = "lab-controlled.yaml" if profile else "controlled.yaml"
        servers = ["adguard", "dnsproxy"] if args.server == "both" else [args.server]
        run(load_config(ROOT / "config" / cfg), servers, args.count, args.cache_mode,
            args.connection_mode, network=profile)
    except (ValueError, OSError, RuntimeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
