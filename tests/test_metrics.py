import math
import pandas as pd
import pytest
from edns_analyzer.metrics import percentile_nearest_rank, summarize


def test_nearest_rank_p95():
    assert percentile_nearest_rank(list(range(1, 21)), 95) == 19
    assert percentile_nearest_rank([1, 5, 50, 100], 95) == 100
    assert math.isnan(percentile_nearest_rank([], 95))


def test_bad_percentile():
    with pytest.raises(ValueError):
        percentile_nearest_rank([1, 2, 3], 101)


def test_summary_includes_failed_attempts():
    rows = []
    for i, (passed, ms) in enumerate([(True, 10), (True, 20), (False, 200)]):
        rows.append(dict(
            experiment="network", scenario="baseline", server="adguard", protocol="do53",
            workers=1, connection_mode="new_connection_per_query", iteration=i,
            success=passed, latency_ms=ms, response_dns_wire_bytes=42 if passed else 0,
            scenario_elapsed_seconds=0.9
        ))
    m = summarize(pd.DataFrame(rows)).iloc[0]
    assert m["attempts"] == 3
    assert m["successes"] == 2
    assert m["success_rate_pct"] == 66.67
    assert m["median_latency_ms"] == 15
    assert m["p95_latency_ms"] == 20
    assert m["observed_qps"] == round(2/0.9, 3)
