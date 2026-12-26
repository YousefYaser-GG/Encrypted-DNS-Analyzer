"""Dashboard regressions. No lab traffic, sudo or local results required."""
import pandas as pd
import pytest

from gui.experiment_metrics import batch_summary, ordered_runs


def measured():
    return pd.DataFrame({
        "run": ["one"] * 4, "workers": [1] * 4, "server": ["adguard"] * 4,
        "protocol": ["dot", "dot", "dot", "doq"], "success": [True, True, False, True],
        "latency_ms": [2., 5., 999., .5], "scenario_elapsed_seconds": [.25, .25, .25, .1],
    })


@pytest.mark.parametrize("dimension", ["server", "workers"])
def test_per_batch_metrics(dimension):
    frame = measured()
    out = batch_summary(frame, dimension).set_index("protocol")
    assert out.loc["dot", "median_ms"] == pytest.approx(3.5)
    assert out.loc["dot", "p95_ms"] == 5.
    assert out.loc["dot", "success_pct"] == pytest.approx(200/3)
    assert out.loc["dot", "observed_qps"] == 8.
    assert out.loc["doq", "observed_qps"] == 10.


@pytest.mark.parametrize("time", [0, None, float("inf"), .1, -1])
def test_missing_or_shared_time(time):
    frame = measured()
    frame.loc[frame.protocol == "dot", "scenario_elapsed_seconds"] = time
    out = batch_summary(frame, "workers").set_index("protocol")
    assert pd.isna(out.loc["dot", "observed_qps"])


def test_one_run():
    frame = measured()
    frame.loc[0, "run"] = "other"
    with pytest.raises(ValueError, match="one recorded run"):
        batch_summary(frame, "workers")


def test_all_failed():
    frame = measured().assign(success=False)
    out = batch_summary(frame, "server")
    assert out["p95_ms"].isna().all() and out["median_ms"].isna().all()
    assert (out["success_pct"] == 0).all() and (out["observed_qps"] == 0).all()


def test_across_families():
    frame = pd.DataFrame({"run": ["servers_20260301T010000Z_a", "network_20260302T010000Z_b",
                                  "concurrency_20260104T010000Z_c"],
                          "timestamp_utc": [None, None, "2026-03-03T12:00:00Z"]})
    assert ordered_runs(frame) == list(frame.run)[::-1]


def test_cache_access_and_navigation(monkeypatch):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from gui import app, cache_lab
    from gui.pages import overview

    monkeypatch.setattr(app, "load_measurements", lambda: (pd.DataFrame(), pd.DataFrame()))
    monkeypatch.setattr(overview, "folders", lambda _: [])
    monkeypatch.setattr(cache_lab, "available", lambda kind, base: {})
    at = AppTest.from_string("from gui.app import main\nmain()", default_timeout=30).run()
    assert len([b for b in at.button if (b.key or "").startswith("open_exp_")]) == 4
    at.radio(key="nav_page").set_value("Results Explorer").run()
    for choice in ["Network cache", "Server cache"]:
        at.radio(key="explorer_collection").set_value(choice).run()
        assert not at.exception and "No cache runs" in at.info[0].value


@pytest.mark.parametrize("field", ["median_latency_ms", "p95_latency_ms", "observed_qps"])
def test_plausible_but_stale_summaries_are_flagged(tmp_path, monkeypatch, field):
    from edns_analyzer import compare_doh
    from edns_analyzer.config import load_config
    from gui.evaluation_data import validated
    from pathlib import Path

    def batch(settings, *, experiment, scenario, servers, protocols, count, workers, doh_tcp_mode):
        return [dict(experiment=experiment, scenario=scenario, server=servers[0],
                     protocol=protocols[0], workers=workers, iteration=i+1, success=True,
                     connection_mode=settings.connection_mode, doh_tcp_policy=doh_tcp_mode,
                     doh_http2_responses=1, doh_tcp_nodelay=int(doh_tcp_mode == "on"),
                     doh_tcp_opens=int(i == 0 or settings.connection_mode == "fresh"),
                     latency_ms=4+i, scenario_elapsed_seconds=1, response_dns_wire_bytes=51)
                for i in range(count)]
    monkeypatch.setattr(compare_doh, "batch", batch)
    cfg = load_config(Path(__file__).resolve().parents[1] / "config/fixture-single.yaml")
    path = compare_doh.run(cfg, 10, 2, tmp_path / "doh_check")
    validated(path)
    table = pd.read_csv(path/"summary.csv")
    table.loc[0, field] += 2
    table.to_csv(path/"summary.csv", index=False)
    with pytest.raises(ValueError, match="inconsistent"):
        validated(path)


@pytest.mark.parametrize("policy, message", [
    ("off", "TCP_NODELAY off"), ("on", "TCP_NODELAY on"),
    ("default", "default client (socket setting unspecified)"), (None, "not recorded"),
])
def test_label_preserves_socket_evidence(policy, message):
    from gui.experiment_metrics import doh_setting
    data = pd.DataFrame({"protocol": ["doh", "dot"], "doh_tcp_policy": [policy, "on"]})
    assert doh_setting(data) == message
