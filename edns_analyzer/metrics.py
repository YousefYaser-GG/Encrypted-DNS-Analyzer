"""Statistical summaries: failed queries are NOT excluded from success rate."""
from __future__ import annotations

from math import ceil
import pandas as pd


def percentile_nearest_rank(values: list[float], pct: int) -> float:
    """Documented nearest-rank percentile; intentional, reproducible definition."""
    if not values:
        return float("nan")
    if not (0 < pct <= 100):
        raise ValueError("percentile must be in (0, 100]")
    ordered = sorted(values)
    return float(ordered[max(0, ceil(len(ordered) * pct / 100) - 1)])


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    fields = [
        "experiment", "scenario", "server", "protocol", "workers", "connection_mode"
    ]
    output = []
    for keys, frame in df.groupby(fields, dropna=False, sort=True):
        passed = frame.loc[frame["success"].astype(bool)]
        successes = int(len(passed))
        total = int(len(frame))
        # For concurrency, the simple completion-per-sum-of-durations is not QPS;
        # the runner writes wall seconds, used below as a real group-level denominator.
        wall = float(frame["scenario_elapsed_seconds"].iloc[0]) if "scenario_elapsed_seconds" in frame.columns else float("nan")
        valid = passed["latency_ms"].astype(float).tolist()
        row = dict(zip(fields, keys))
        row.update(
            attempts=total,
            successes=successes,
            failures=total - successes,
            success_rate_pct=round(100 * successes / total, 2) if total else 0,
            median_latency_ms=round(float(pd.Series(valid).median()), 3) if valid else float("nan"),
            mean_latency_ms=round(sum(valid) / len(valid), 3) if valid else float("nan"),
            p95_latency_ms=round(percentile_nearest_rank(valid, 95), 3) if valid else float("nan"),
            wall_seconds=round(wall, 3),
            observed_qps=round(successes / wall, 3) if wall > 0 else float("nan"),
            mean_dns_payload_bytes=round(float(passed["response_dns_wire_bytes"].mean()), 2)
            if successes else float("nan"),
        )
        output.append(row)
    return pd.DataFrame(output)
