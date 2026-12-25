from __future__ import annotations
import json
from pathlib import Path

import pandas as pd
import pytest

from edns_analyzer.config import load_config
from edns_analyzer.runner import run_suite
from edns_analyzer.transport import QueryResult
from edns_analyzer.report import build_report

ROOT = Path(__file__).resolve().parents[1]


def dummy_query(endpoint, protocol, domain, *, experiment, scenario, iteration, workers, **kwargs):
    return QueryResult(
        timestamp_utc="2026-12-23T00:00:00+00:00", experiment=experiment,
        scenario=scenario, server=endpoint.label, protocol=protocol,
        query=domain, qtype="A", iteration=iteration, workers=workers,
        success=True, latency_ms=12.0 + iteration, rcode="NOERROR",
        answer_count=1, answer_ipv4="198.51.100.42", response_dns_wire_bytes=62,
        error="", connection_mode="new_connection_per_query", tls_verification="certificate_verified"
    )


def test_concurrency_creates_complete_real_format(tmp_path, monkeypatch):
    import edns_analyzer.runner as runner
    monkeypatch.setattr(runner, "perform_query", dummy_query)
    settings = load_config(ROOT / "config/default.yaml")
    out = run_suite(
        settings, "concurrency", count=20, protocols=["do53", "doq"],
        output_root=tmp_path
    )
    df = pd.read_csv(out / "raw.csv")
    assert len(df) == 20 * 2 * len(settings.concurrency_levels)
    assert (df["success"] == True).all()
    meta = json.loads((out / "metadata.json").read_text())
    assert meta["kind"] == "concurrency"
    assert meta["connection_policy"].startswith("fresh")
    report = build_report(out)
    assert report.is_file()
    assert len(list((out / "charts").glob("*.png"))) >= 3

def test_concurrency_rejects_too_few_queries(tmp_path):

    settings = load_config(
        ROOT / "config/fixture-single.yaml"
    )

    with pytest.raises(ValueError):

        run_suite(
            settings,
            "concurrency",
            count=10,
            output_root=tmp_path
        )

    assert not list(tmp_path.iterdir())

def test_server_comparison_requires_two_servers(tmp_path):
    settings = load_config(ROOT / "config/default.yaml")
    with pytest.raises(ValueError, match="2 enabled"):
        run_suite(settings, "servers", output_root=tmp_path)


def test_invalid_scenario_workload(tmp_path):
    settings = load_config(ROOT / "config/default.yaml")
    with pytest.raises(ValueError, match="positive"):
        run_suite(settings, "network", count=0, output_root=tmp_path)
