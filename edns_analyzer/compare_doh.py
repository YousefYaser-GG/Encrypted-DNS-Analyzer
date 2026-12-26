"""Repeat a paired TCP_NODELAY comparison on a local, verified DoH endpoint."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import uuid

import dns
import httpx2
import pandas as pd

from .config import load_config
from .metrics import summarize
from .runner import batch


ORDER = (("off", "fresh"), ("off", "reused"), ("on", "fresh"), ("on", "reused"))


def run(settings, count, rounds, output):
    ep = settings.endpoint("adguard")
    if not (ep.address == "127.0.0.1" and ep.doh_bootstrap in (None, ep.address)
            and ep.doh_port == 8443 and ep.tls_hostname == "localhost"
            and ep.doh_path == "/dns-query" and settings.query_type == "A"
            and settings.expected_ipv4 == "198.51.100.42"
            and set(settings.query_names) <= {"alpha.lab.test", "beta.lab.test", "gamma.lab.test"}):
        raise ValueError("Use the local fixture-single.yaml configuration")

    def sample(tcp, connection, n):
        return batch(replace(settings, connection_mode=connection),
                     experiment="doh_tcp", scenario="loopback", servers=["adguard"],
                     protocols=["doh"], count=n, workers=1, doh_tcp_mode=tcp)

    warmup = sample("off", "fresh", len(settings.query_names))
    for row in warmup:
        if not row["success"]:
            raise ValueError(f"DoH warm-up failed: {row['error']}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = output / f"{stamp}_{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    print(f"Output: {folder}", flush=True)
    meta = dict(python=platform.python_version(), dnspython=dns.__version__,
                httpx2=httpx2.__version__, workers=1, count=count, rounds=rounds,
                endpoint=ep.doh_url, bootstrap=ep.address, query_names=settings.query_names,
                warmup_excluded=len(warmup), cache="unverified", state="incomplete")
    path = folder / "metadata.json"
    path.write_text(json.dumps(meta, indent=2) + "\n")
    print("Round  NODELAY  Mode    Opens  Success  Median_ms   P95_ms    QPS", flush=True)
    problems = 0
    for i in range(rounds):
        for j, (tcp, mode) in enumerate(ORDER if i % 2 == 0 else ORDER[::-1]):
            frame = pd.DataFrame(sample(tcp, mode, count))
            frame["round"] = i + 1
            frame["position"] = j + 1
            frame["requested_mode"] = mode
            first = i == j == 0
            frame.to_csv(folder / "raw.csv", index=False, mode="a", header=first)
            stats = summarize(frame)
            if len(stats) != 1 or len(frame) != count:
                raise ValueError("Unexpected batch structure. Inspect raw.csv")
            opens = int(frame.doh_tcp_opens.sum())
            ok = int(frame.success.sum())
            matched = (opens == (count if mode == "fresh" else 1)
                       and int(frame.doh_http2_responses.sum()) == count
                       and frame.doh_tcp_nodelay.eq(int(tcp == "on")).all()
                       and ok == count)
            problems += int(not matched)
            stats = stats.assign(round=i+1, position=j+1, requested_mode=mode,
                                 doh_tcp_policy=tcp, tcp_opens=opens, complete_pair_input=matched)
            stats.to_csv(folder / "summary.csv", index=False, mode="a", header=first)
            s = stats.iloc[0]
            print(f"{i+1:5}  {tcp:7}  {mode:6}  {opens:5}  {ok:3}/{count:<3}  "
                  f"{s.median_latency_ms:9.3f}  {s.p95_latency_ms:7.3f}  {s.observed_qps:6.2f}"
                  + ("" if matched else "  CHECK"), flush=True)
    meta.update(state="review" if problems else "complete", batches_to_review=problems)
    path.write_text(json.dumps(meta, indent=2) + "\n")
    if problems:
        raise ValueError("Review failed requests or unexpected connections in raw.csv")
    return folder


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--count", type=int, choices=(10, 20, 30, 50, 100), default=100)
    p.add_argument("--rounds", type=int, choices=(2, 4, 6), default=2)
    args = p.parse_args()
    try:
        run(load_config("config/fixture-single.yaml"), args.count, args.rounds,
            Path("results/doh_check"))
    except (OSError, RuntimeError, ValueError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
