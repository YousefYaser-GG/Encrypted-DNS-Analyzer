"""Recorded-only replay with exact failure status; no fabricated DNS data."""
from __future__ import annotations

import pandas as pd
import pytest

from gui.replay import build_replay_events, build_replay_html


def test_empty_run_has_disabled_controls():
    assert build_replay_events(pd.DataFrame()) == ([], 0)
    page = build_replay_html(pd.DataFrame(), kind="network")
    assert "NO SAVED MEASUREMENTS" in page
    assert 'id="btn-play" class="primary" disabled' in page
    assert 'const allEvents=[];' in page


def test_replay_uses_actual_rows_and_sorts_timestamps():
    f = pd.DataFrame([
        dict(protocol="doq", success="false", latency_ms=5005.0, timestamp_utc="2026-12-23T13:01:02Z", query="example.com", error="Timeout", workers=20),
        dict(protocol="doh", success=True, latency_ms=36.21, timestamp_utc="2026-12-23T13:01:00Z", query="example.com", rcode="NOERROR", workers=5),
        dict(protocol="invalid", success=True, latency_ms=1.0),
    ])
    events, total = build_replay_events(f)
    assert total == 2
    assert [e["protocol"] for e in events] == ["doh", "doq"]
    assert events[0]["ok"] is True
    assert events[1]["ok"] is False and events[1]["latency"] == 5005.0
    page = build_replay_html(f, kind="concurrency")
    assert '"ok":false' in page and '"ok":true' in page
    assert "Timeout" in page
    for button in ("btn-play", "btn-pause", "btn-stop", "btn-restart", "btn-step", "btn-loop", "r-speed", "r-filter"):
        assert f'id="{button}"' in page
    assert "requestAnimationFrame(tick)" in page
    assert "not a packet capture" in page


def test_bad_float_is_not_serialized_nan():
    frame = pd.DataFrame([{"protocol": "dot", "success": 0, "latency_ms": float("nan"), "error": "Timeout"}])
    page = build_replay_html(frame, kind="servers")
    assert '"latency":null' in page
    assert "NaN" not in page


def test_unrecognized_experiment_rejected():
    with pytest.raises(ValueError):
        build_replay_html(pd.DataFrame(), kind="random")


def test_html_query_is_escaped_for_script_injection():
    frame = pd.DataFrame([{"protocol": "do53", "success": True, "latency_ms": 1.1, "query": "</script><script>alert(1)</script>"}])
    page = build_replay_html(frame, kind="network")
    assert "</script><script>alert(1)</script>" not in page
    assert "\\u003c/script>" in page


def test_cap_is_explicit_and_keeps_data_unchanged():
    frame = pd.DataFrame([{"protocol": "do53", "success": True, "latency_ms": x} for x in range(500)])
    events, total = build_replay_events(frame, limit=320)
    assert len(events) == 320 and total == 500
    assert len(frame) == 500
