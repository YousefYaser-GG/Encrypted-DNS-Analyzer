"""No live socket or previously recorded data is required by these tests."""
from dataclasses import replace
import json
from pathlib import Path

import pandas as pd
import pytest

from edns_analyzer import compare_doh, matched
from edns_analyzer.config import load_config
from gui.evaluation_data import averages, effects, folders, validated
from gui.experiment_controls import run_cli

ROOT = Path(__file__).resolve().parents[1]


def fake_batch(settings, *, experiment, scenario, servers, protocols, count, workers, doh_tcp_mode):
    proto = protocols[0]
    fresh = settings.connection_mode == "fresh"
    latency = 10 if doh_tcp_mode == "on" else 40
    return [dict(experiment=experiment, scenario=scenario, server=servers[0],
                 protocol=proto, workers=workers, iteration=i+1, success=True,
                 connection_mode="connectionless" if proto == "do53" else settings.connection_mode,
                 doh_tcp_policy=doh_tcp_mode, doh_http2_responses=1,
                 doh_tcp_opens=int(fresh or i < workers),
                 doh_tcp_nodelay=int(doh_tcp_mode == "on"), latency_ms=latency,
                 response_dns_wire_bytes=50, scenario_elapsed_seconds=latency/1000*count)
            for i in range(count)]


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setattr(matched, "batch", fake_batch)
    monkeypatch.setattr(compare_doh, "batch", fake_batch)
    return load_config(ROOT / "config/fixture-single.yaml")


def test_balanced_protocol_order():
    rows = list(matched.plan(4, 2026))
    assert len(rows) == 144
    assert len(set(t[2:] for t in rows[:36])) == 36
    for i in [0, 72]:
        assert [t[2:] for t in rows[i:i+36]] == [t[2:] for t in reversed(rows[i+36:i+72])]


def test_matched_keeps_udp_and_default_separate(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("EDNS_DOH_TCP", "on")
    folder = matched.run(cfg, 20, 2, tmp_path / "matched")
    meta, stats = validated(folder)
    assert meta["attempts"] == 1440 and meta["warmup_excluded"] == 27
    assert stats.attempts.sum() == 1440
    udp = stats[stats.protocol == "do53"]
    assert len(udp) == 8 and udp.requested_mode.eq("connectionless").all()
    assert set(stats[stats.protocol == "doh"].policy) == {"default", "on"}
    assert len(averages(stats)) == 36
    assert folders("matched", tmp_path) == [folder]


def test_refuse_mismatched_config(cfg, tmp_path):
    ep = replace(cfg.endpoint("adguard"), address="192.0.2.1")
    with pytest.raises(ValueError, match="fixture-single"):
        matched.run(replace(cfg, endpoints={"adguard": ep}), 20, 2, tmp_path)
    assert not list(tmp_path.iterdir())


def test_failed_warmup_creates_no_run(cfg, tmp_path, monkeypatch):
    def failed(*args, **kwargs):
        rows = fake_batch(*args, **kwargs)
        rows[0].update(success=False, error="timeout")
        return rows
    monkeypatch.setattr(matched, "batch", failed)
    with pytest.raises(ValueError, match="warm-up"):
        matched.run(cfg, 20, 2, tmp_path)
    assert not list(tmp_path.iterdir())


def test_single_worker_uses_verified_pairs(cfg, tmp_path):
    folder = compare_doh.run(cfg, 10, 2, tmp_path / "doh_check")
    meta, stats = validated(folder)
    assert meta["warmup_excluded"] == 3 and len(stats) == 8
    result = effects(averages(stats))
    assert len(result) == 2 and result["Median drop (%)"].eq(75).all()
    assert result["QPS ×"].eq(4).all()


@pytest.mark.parametrize("problem", ["unfinished", "flag", "reconnect", "duplicate",
                                     "short", "policy", "http1", "infinite"])
def test_no_comparison_for_bad_runs(cfg, tmp_path, problem):
    folder = compare_doh.run(cfg, 10, 2, tmp_path / "doh_check")
    summary = folder / "summary.csv"
    raw = folder / "raw.csv"
    df = pd.read_csv(raw)
    stats = pd.read_csv(summary)
    if problem == "unfinished":
        path = folder / "metadata.json"
        meta = json.loads(path.read_text())
        path.write_text(json.dumps(dict(meta, state="incomplete")))
    elif problem == "flag":
        stats.loc[0, "complete_pair_input"] = False
    elif problem == "reconnect":
        df.loc[11, "doh_tcp_opens"] = 1
    elif problem == "duplicate":
        stats.iloc[0] = stats.iloc[1]
    elif problem == "short":
        df = df.iloc[:-1]
    elif problem == "policy":
        df.loc[0, "doh_tcp_nodelay"] = 1
    elif problem == "http1":
        df.loc[0, "doh_http2_responses"] = 0
    elif problem == "infinite":
        stats["median_latency_ms"] = float("inf")
    stats.to_csv(summary, index=False)
    df.to_csv(raw, index=False)
    with pytest.raises(ValueError):
        validated(folder)


@pytest.mark.parametrize("cmd", [
    ["doh_check", "--count", "1000", "--rounds", "4"],
    ["doh_load", "--count", "20", "--rounds", "2"],
    ["matched", "--count", "20", "--rounds", "4", "--config", "other"],
    ["matched", "--count", "20", "--rounds", "0"],
    ["doh_check", "--server", "adguard", "--rounds", "2"],
])
def test_gui_allows_only_fixed_experiments(cmd):
    with pytest.raises(ValueError):
        run_cli(cmd)


def test_navigation_in_dashboard(monkeypatch, tmp_path):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    import gui.evaluation as page
    monkeypatch.setattr(page, "folders", lambda family: [])
    app = AppTest.from_string(
        "from gui.app import main\nmain()",
        default_timeout=30,
    )
    # Avoid reading or executing any experiments in the developer's lab.
    from gui import app as dashboard
    from gui.pages import experiments
    empty = lambda: (pd.DataFrame(), pd.DataFrame())
    monkeypatch.setattr(dashboard, "load_measurements", empty)
    monkeypatch.setattr(experiments, "load_measurements", empty)
    app.run()
    app.button(key="open_exp_doh").click().run()
    assert not app.exception and app.button(key="run_doh_check")
    app.radio(key="doh_view").set_value("Under load").run()
    assert not app.exception and app.button(key="run_doh_load")
    app.radio(key="experiment_family").set_value("concurrency").run()
    app.radio(key="load_view").set_value("Matched protocols").run()
    assert not app.exception and app.button(key="run_matched")
