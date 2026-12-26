"""Paired loopback DoH test for the Encrypted DNS Analyzer TCP branch.

Run from the project root with the same local fixture and AdGuard as compare_doh.
Use 100 queries per batch for the comparison. The 20-query option is a smoke test.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from statistics import mean
import sys
import uuid

import dns
import httpx2
import pandas as pd

# Prefer this checkout when this file is placed in .tmp/ or scripts/.
ROOT = Path(__file__).resolve().parent
if ROOT.name in {".tmp", "scripts"}:
    ROOT = ROOT.parent
if not (ROOT / "edns_analyzer" / "compare_doh.py").is_file():
    raise SystemExit("Place the script in .tmp/ under the project with compare_doh installed.")
sys.path.insert(0, str(ROOT))
from edns_analyzer.compare_doh import ORDER  # noqa: E402
from edns_analyzer.config import load_config  # noqa: E402
from edns_analyzer.metrics import summarize  # noqa: E402
from edns_analyzer.runner import batch  # noqa: E402

LEVELS = (1, 5, 10, 20)
# Across four rounds each condition occupies each position once.
ORDERS = ((0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1))


def local_settings():
    settings = load_config(ROOT / "config/fixture-single.yaml")
    ep = settings.endpoint("adguard")
    if not (
        ep.address == "127.0.0.1" and ep.doh_bootstrap in (None, ep.address)
        and ep.tls_hostname == "localhost" and ep.doh_port == 8443
        and ep.doh_path == "/dns-query" and settings.query_type == "A"
        and settings.expected_ipv4 == "198.51.100.42"
        and set(settings.query_names) == {"alpha.lab.test", "beta.lab.test", "gamma.lab.test"}
        and len(settings.query_names) == 3
    ):
        raise ValueError("Expected the local fixture-single.yaml setup for AdGuard Home.")
    return settings


def measure(settings, n, workers, tcp, mode):
    rows = batch(
        replace(settings, connection_mode=mode), experiment="doh_load",
        scenario=f"concurrency_{workers}", servers=["adguard"], protocols=["doh"],
        count=n, workers=workers, doh_tcp_mode=tcp,
    )
    frame = pd.DataFrame(rows)
    if len(frame) != n or sorted(frame.iteration) != list(range(1, n + 1)):
        raise ValueError("Unexpected response count or query indices.")
    return frame


def verify(frame, w, tcp, mode):
    expected = len(frame) if mode == "fresh" else w
    return bool(
        frame.success.eq(True).all() and frame.workers.eq(w).all()
        and frame.doh_tcp_policy.eq(tcp).all()
        and frame.doh_tcp_nodelay.eq(int(tcp == "on")).all()
        and frame.doh_http2_responses.eq(1).all()
        and frame.doh_tcp_opens.isin([0, 1]).all()
        and frame.doh_tcp_opens.sum() == expected
    )


def compare(results):
    paired = []
    for workers in LEVELS:
        for mode in ("fresh", "reused"):
            group = results[(results.workers == workers) & (results.requested_mode == mode)]
            if (len(group) != 8 or not group.verified.all()
                    or group.groupby("round").doh_tcp_policy.nunique().tolist() != [2] * 4):
                raise ValueError("All four pairs must pass validation before comparison.")
            row = {"workers": workers, "mode": mode}
            for tcp in ("off", "on"):
                g = group[group.doh_tcp_policy == tcp].sort_values("round")
                for label, field in (("med", "median_latency_ms"), ("p95", "p95_latency_ms"),
                                     ("qps", "observed_qps")):
                    row[f"{label}_{tcp}"] = mean(g[field].tolist())
            row["med_drop_pct"] = 100 * (1 - row["med_on"] / row["med_off"])
            row["qps_ratio"] = row["qps_on"] / row["qps_off"]
            paired.append(row)
    return pd.DataFrame(paired)


def run(n):
    settings = local_settings()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = ROOT / "results/doh_load" / f"{stamp}_{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True, exist_ok=False)
    print("Output", folder.relative_to(ROOT), flush=True)
    meta = dict(state="incomplete", python=platform.python_version(), dnspython=dns.__version__,
                httpx2=httpx2.__version__, workers=LEVELS, rounds=4, count_per_batch=n,
                endpoint=settings.endpoint("adguard").doh_url, names=settings.query_names,
                shuffle_seed=settings.shuffle_seed, timeout_seconds=settings.timeout_seconds,
                cache="unverified", warmup_excluded=3, planned_attempts=64*n,
                aggregation="Arithmetic means of four batch summaries per condition")
    path = folder / "metadata.json"
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    warm = measure(settings, 3, 1, "off", "fresh")
    if not verify(warm, 1, "off", "fresh"):
        raise ValueError("Local DoH warm-up failed. Check the fixture, AdGuard and certificate.")
    summaries = []
    for i, order in enumerate(ORDERS):
        for k, level in enumerate(ORDERS[(i+1) % 4]):
            w = LEVELS[level]
            for p, idx in enumerate(order):
                tcp, mode = ORDER[idx]
                frame = measure(settings, n, w, tcp, mode)
                checked = verify(frame, w, tcp, mode)
                fields = dict(round=i+1, level_position=k+1, position=p+1,
                              requested_mode=mode, verified=checked)
                raw = frame.assign(**fields)
                raw.to_csv(folder / "raw.csv", index=False, mode="a", header=not summaries)
                stats = summarize(frame).assign(**fields, doh_tcp_policy=tcp,
                                                tcp_opens=int(frame.doh_tcp_opens.sum()))
                if len(stats) != 1:
                    raise ValueError("Unexpected batch grouping. Review raw.csv.")
                stats.to_csv(folder / "summary.csv", index=False, mode="a", header=not summaries)
                summaries.append(stats)
                mark = "OK" if checked else "CHECK"
                print(f"{len(summaries):2}/64  round {i+1}  workers {w:2}  {tcp:3}  {mode:6}  "
                      f"{int(frame.success.sum())}/{n}  {mark}", flush=True)
    results = pd.concat(summaries, ignore_index=True)
    problems = int((~results.verified).sum())
    meta.update(batches_to_review=problems, successes=int(results.successes.sum()),
                attempts=int(results.attempts.sum()))
    if not problems:
        table = compare(results)
        table.to_csv(folder / "comparison.csv", index=False, float_format="%.6f")
    meta["state"] = "review" if problems else "complete"
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Measured {meta['successes']}/{meta['attempts']} successful. Batches to review {problems}.")
    if problems:
        raise ValueError("Inspect summary.csv and raw.csv before comparing the results.")
    print("Four-round means. Median and P95 in ms. Positive drop means lower latency with NODELAY.")
    print(table.to_string(index=False, float_format=lambda value: f"{value:.3f}"))
    print("Saved", (folder / "comparison.csv").relative_to(ROOT))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=100, choices=(20, 100))
    try:
        run(parser.parse_args().count)
    except (ValueError, RuntimeError, OSError) as error:
        raise SystemExit(str(error))
