"""Ensure plot denominators reflect each transport + server, not global share."""
import pandas as pd
from gui.experiment_metrics import summarize_groups


def test_all_eight_categories_show_one_hundred_percent():
    rows = []
    for server in ("adguard", "dnsproxy"):
        for proto in ("do53", "dot", "doh", "doq"):
            rows += [{"server": server, "protocol": proto, "success": True,
                      "latency_ms": 20.0 + n} for n in range(10)]
    out = summarize_groups(pd.DataFrame(rows), ["server", "protocol"])
    assert len(out) == 8
    assert set(out["success_pct"]) == {100.0}
    assert set(out["attempts"]) == {10}


def test_failures_are_counted_in_denominator_not_successful_latency():
    data = pd.DataFrame([
        {"server": "adguard", "protocol": "do53", "success": True, "latency_ms": 10.0},
        {"server": "adguard", "protocol": "do53", "success": False, "latency_ms": 5000.0},
        {"server": "adguard", "protocol": "do53", "success": True, "latency_ms": 12.0},
    ])
    out = summarize_groups(data, ["server", "protocol"]).iloc[0]
    assert out["attempts"] == 3
    assert out["completed"] == 2
    assert out["success_pct"] == 66.67
    assert out["median_ms"] == 11
