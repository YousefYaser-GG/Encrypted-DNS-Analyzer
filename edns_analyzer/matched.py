"""Repeated, matched comparisons using the existing benchmark engine."""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import random
import uuid

import dns
import httpx2
import pandas as pd

from .config import load_config
from .metrics import summarize
from .runner import batch

ROOT = Path(__file__).resolve().parents[1]
LEVELS = (1, 5, 10, 20)
# UDP is connectionless. Reuse the same observed reference in both GUI views.
CASES = (("do53", "connectionless", "na"),) + tuple(
    (proto, mode, policy)
    for mode in ("fresh", "reused")
    for proto, policy in (("dot", "na"), ("doh", "default"), ("doh", "on"), ("doq", "na"))
)


def plan(rounds, seed):
    """Run each shuffled schedule in forward and reverse order."""
    if rounds not in (2, 4):
        raise ValueError("Choose 2 or 4 rounds")
    rng = random.Random(seed)
    for first in range(1, rounds + 1, 2):
        levels = list(LEVELS)
        rng.shuffle(levels)
        tasks = [(w, *case) for w in levels for case in rng.sample(CASES, len(CASES))]
        for round_id, items in ((first, tasks), (first + 1, reversed(tasks))):
            for position, task in enumerate(items, 1):
                yield round_id, position, *task


def validate(settings):
    ep = settings.endpoint("adguard")
    if not (
        ep.address == "127.0.0.1" and ep.doh_bootstrap in (None, ep.address)
        and ep.tls_hostname == "localhost" and ep.doh_path == "/dns-query"
        and (ep.udp_port, ep.dot_port, ep.doh_port, ep.doq_port) == (1053, 8853, 8443, 8853)
        and settings.query_type == "A" and settings.expected_ipv4 == "198.51.100.42"
        and settings.query_names == ("alpha.lab.test", "beta.lab.test", "gamma.lab.test")
        and settings.concurrency_levels == LEVELS and settings.timeout_seconds == 5
    ):
        raise ValueError("Restore the local AdGuard settings in config/fixture-single.yaml")


def measure(settings, n, w, proto, mode, policy):
    rows = batch(
        replace(settings, connection_mode="reused" if mode == "reused" else "fresh"),
        experiment="matched", scenario=f"concurrency_{w}", servers=["adguard"],
        protocols=[proto], count=n, workers=w,
        doh_tcp_mode="on" if policy == "on" else "default",
    )
    frame = pd.DataFrame(rows)
    if len(frame) != n or sorted(frame.iteration) != list(range(1, n + 1)):
        raise ValueError("Unexpected query indices")
    checked = bool(frame.success.eq(True).all())
    if proto == "doh":
        checked = checked and frame.doh_tcp_policy.eq(policy).all()
    if policy == "on":
        checked = (checked and frame.doh_tcp_nodelay.eq(1).all()
                   and frame.doh_http2_responses.eq(1).all()
                   and frame.doh_tcp_opens.isin([0, 1]).all()
                   and frame.doh_tcp_opens.sum() == (n if mode == "fresh" else w))
    return frame, bool(checked)


def run(settings, count, rounds, output):
    validate(settings)
    if count not in (20, 100):
        raise ValueError("Choose 20 or 100 queries per batch")
    tasks = list(plan(rounds, settings.shuffle_seed))
    print("Checking local fixture answers across all nine cases...", flush=True)
    for case in CASES:
        frame, valid = measure(settings, 3, 1, *case)
        if not valid:
            errors = frame.loc[~frame.success, "error"].tolist()
            raise ValueError(f"Failed warm-up for {case}. {errors[:1] or 'Check DoH tracking.'}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = output / f"{stamp}_{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    print(f"Output: {folder}", flush=True)
    meta = dict(state="incomplete", workers=LEVELS, count_per_batch=count, rounds=rounds,
                python=platform.python_version(), dnspython=dns.__version__,
                httpx2=httpx2.__version__, config="config/fixture-single.yaml",
                query_names=settings.query_names, query_type=settings.query_type,
                expected_ipv4=settings.expected_ipv4, shuffle_seed=settings.shuffle_seed,
                timeout_seconds=settings.timeout_seconds, server="adguard",
                cache="unverified", warmup_excluded=3*len(CASES),
                planned_attempts=len(tasks)*count, cases=CASES)
    path = folder / "metadata.json"
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    issues = successes = 0
    for idx, (r, pos, w, proto, mode, policy) in enumerate(tasks, 1):
        frame, verified = measure(settings, count, w, proto, mode, policy)
        group = dict(round=r, position=pos, requested_mode=mode, policy=policy, verified=verified)
        # Keep one stable raw schema even when the first protocol varies by round.
        for field in ("doh_tcp_policy", "doh_tcp_opens", "doh_tcp_nodelay", "doh_http2_responses"):
            if field not in frame:
                frame[field] = None
        raw = frame.assign(**group).sort_index(axis=1)
        raw.to_csv(folder / "raw.csv", index=False, mode="a", header=idx == 1)
        stats = summarize(frame)
        if len(stats) != 1:
            raise ValueError("Unexpected batch groups")
        stats.assign(**group).to_csv(folder / "summary.csv", index=False, mode="a", header=idx == 1)
        ok = int(frame.success.sum())
        successes += ok
        issues += int(not verified)
        print(f"{idx}/{len(tasks)}  round {r}  workers {w}  {proto}  {mode}  {policy}  "
              f"{ok}/{count}  {'OK' if verified else 'CHECK'}", flush=True)
    meta.update(state="review" if issues else "complete", attempts=count*len(tasks),
                successes=successes, batches_to_review=issues)
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Measured {successes}/{len(tasks)*count} successful. Batches to review {issues}.")
    if issues:
        raise ValueError("Review failed queries or unexpected connections in raw.csv")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, choices=(20, 100), default=20)
    parser.add_argument("--rounds", type=int, choices=(2, 4), default=2)
    args = parser.parse_args()
    try:
        run(load_config(ROOT / "config/fixture-single.yaml"), args.count, args.rounds,
            ROOT / "results/matched")
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
