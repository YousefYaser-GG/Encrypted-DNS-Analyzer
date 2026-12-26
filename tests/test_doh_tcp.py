import json
import socket
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest

from edns_analyzer import compare_doh, doh_tcp, runner
from edns_analyzer.config import load_config
from edns_analyzer.lab_worker import network_environment

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("mode, value", [("on", 1), ("off", 0)])
def test_tcp_setting_read_back_on_each_connection(mode, value):
    backend = Mock()
    wrapped = doh_tcp._MeasuredBackend(backend, mode)
    for _ in range(2):
        with socket.socket() as sock:
            backend.connect_tcp.return_value.get_extra_info.return_value = sock
            wrapped.connect_tcp("localhost", 8443)
            assert sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY) == value
    assert wrapped.opens == 2


def test_fail_closed_on_unverified_option():
    backend = Mock()
    stream = backend.connect_tcp.return_value
    stream.get_extra_info.return_value.getsockopt.return_value = 0
    tracked = doh_tcp._MeasuredBackend(backend, "on")
    with pytest.raises(RuntimeError):
        tracked.connect_tcp("localhost", 8443)
    stream.close.assert_called_once()
    assert not tracked.opens


def test_reject_http1():
    with pytest.raises(ValueError):
        doh_tcp._MeasuredBackend(Mock(), "off").record_response(
            SimpleNamespace(http_version="HTTP/1.1")
        )


def test_worker_policy(monkeypatch):
    job = dict(id="abc", experiment="network", count=10)
    monkeypatch.delenv("EDNS_DOH_TCP", raising=False)
    assert network_environment(job)["EDNS_DOH_TCP"] == "default"
    monkeypatch.setenv("EDNS_DOH_TCP", "on")
    assert network_environment(job)["EDNS_DOH_TCP"] == "on"
    monkeypatch.setenv("EDNS_DOH_TCP", "invalid")
    with pytest.raises(ValueError):
        network_environment(job)


@pytest.fixture
def measured(monkeypatch):
    @contextmanager
    def fake_client(endpoint, timeout, mode):
        tracker = doh_tcp._MeasuredBackend(Mock(), mode)
        yield tracker, tracker

    def fake_query(endpoint, proto, name, connection, connection_mode, **kwargs):
        connection.opens = 1
        connection.responses += 1
        data = dict(protocol=proto, query=name, server=endpoint.label, success=True,
                    connection_mode=connection_mode, latency_ms=1, response_dns_wire_bytes=50,
                    **kwargs)
        return SimpleNamespace(to_dict=lambda: data)

    monkeypatch.setattr(doh_tcp, "_client", fake_client)
    monkeypatch.setattr(runner, "perform_query", fake_query)
    return load_config(ROOT / "config/fixture-single.yaml")


@pytest.mark.parametrize("mode, expected", [("fresh", 12), ("reused", 3)])
def test_client_lifetime_and_metadata(measured, mode, expected, tmp_path, monkeypatch):
    monkeypatch.setenv("EDNS_DOH_TCP", "on")
    folder = runner.run_suite(replace(measured, connection_mode=mode), "network",
                              protocols=["doh"], workers=3, count=12, output_root=tmp_path)
    frame = pd.read_csv(folder / "raw.csv")
    assert frame.doh_tcp_opens.sum() == expected
    assert frame.doh_http2_responses.sum() == 12
    assert frame.doh_tcp_nodelay.eq(1).all()
    assert json.loads((folder / "metadata.json").read_text())["doh_tcp_policy"] == "on"


def test_paired_results_are_separate_and_counterbalanced(measured, tmp_path):
    folder = compare_doh.run(measured, 10, 2, tmp_path)
    summary = pd.read_csv(folder / "summary.csv")
    assert len(pd.read_csv(folder / "raw.csv")) == 80
    assert list(summary.tcp_opens) == [10, 1, 10, 1, 1, 10, 1, 10]
    assert list(summary.doh_tcp_policy) == ["off", "off", "on", "on"] + ["on", "on", "off", "off"]
    assert json.loads((folder / "metadata.json").read_text())["state"] == "complete"


def test_diagnostic_is_local_only(measured, tmp_path):
    ep = replace(measured.endpoint("adguard"), address="192.0.2.1")
    with pytest.raises(ValueError, match="local fixture"):
        compare_doh.run(replace(measured, endpoints={"adguard": ep}), 10, 2, tmp_path)
    assert not list(tmp_path.iterdir())


def test_unexpected_reconnect_requires_review(monkeypatch, measured, tmp_path):
    original = compare_doh.batch

    def with_reconnect(*args, **kwargs):
        rows = original(*args, **kwargs)
        if args[0].connection_mode == "reused":
            rows[-1]["doh_tcp_opens"] += 1
        return rows

    monkeypatch.setattr(compare_doh, "batch", with_reconnect)
    with pytest.raises(ValueError, match="unexpected connections"):
        compare_doh.run(measured, 10, 2, tmp_path)
    folder = next(tmp_path.iterdir())
    meta = json.loads((folder / "metadata.json").read_text())
    assert meta["state"] == "review" and meta["batches_to_review"] == 4
    assert len(pd.read_csv(folder / "raw.csv")) == 80


def test_failed_request_retained(monkeypatch, measured, tmp_path):
    original = compare_doh.batch

    def with_timeout(*args, **kwargs):
        rows = original(*args, **kwargs)
        if kwargs["count"] == 10:
            rows[-1].update(success=False, error="Timeout", latency_ms=6000)
        return rows

    monkeypatch.setattr(compare_doh, "batch", with_timeout)
    with pytest.raises(ValueError, match="failed requests"):
        compare_doh.run(measured, 10, 2, tmp_path)
    stats = pd.read_csv(next(tmp_path.iterdir()) / "summary.csv")
    assert stats.success_rate_pct.eq(90).all()
    assert stats.p95_latency_ms.lt(6000).all()


@pytest.mark.parametrize("mode, expected_opens", [("fresh", 3), ("reused", 1)])
def test_adapter_uses_owned_http2_session(mode, expected_opens, fake_endpoint, monkeypatch):
    """Exercise the real transport adapter and HTTP/2 hook with no external sockets."""
    import dns.message
    import dns.query
    import dns.rrset
    import httpx2

    sessions = []
    original_https = dns.query.https

    @contextmanager
    def controlled_client(endpoint, timeout, policy):
        tracker = doh_tcp._MeasuredBackend(Mock(), policy)

        def respond(request):
            # A mock transport models one TCP connection per client.
            if tracker.opens == 0:
                tracker.opens = 1
            question = dns.message.from_wire(request.content)
            response = dns.message.make_response(question)
            response.answer.append(dns.rrset.from_text(
                question.question[0].name, 60, "IN", "A", "198.51.100.42"
            ))
            return httpx2.Response(200, content=response.to_wire(),
                                   extensions={"http_version": b"HTTP/2"})

        with httpx2.Client(transport=httpx2.MockTransport(respond), trust_env=False,
                           event_hooks={"response": [tracker.record_response]}) as client:
            sessions.append(client)
            yield client, tracker

    def checked_https(*args, **kwargs):
        # Never issue a network request if the adapter discarded our client.
        assert kwargs.get("session") is sessions[-1]
        return original_https(*args, **kwargs)

    monkeypatch.setattr(doh_tcp, "_client", controlled_client)
    monkeypatch.setattr(dns.query, "https", checked_https)
    jobs = [(fake_endpoint, "doh", "alpha.lab.test",
             dict(timeout=2, expected_ipv4="198.51.100.42", iteration=i + 1))
            for i in range(3)]
    if mode == "fresh":
        rows = [doh_tcp.fresh(j, runner.perform_query, "off") for j in jobs]
        assert all(r["connection_mode"] == "new_connection_per_query" for r in rows)
    else:
        rows = doh_tcp.reused(jobs, runner.perform_query, "off")
    assert all(r["success"] for r in rows), [r["error"] for r in rows]
    assert len(sessions) == expected_opens
    assert all(client.is_closed for client in sessions)
    assert sum(r["doh_tcp_opens"] for r in rows) == expected_opens
    assert all(r["doh_http2_responses"] == 1 for r in rows)


@pytest.mark.parametrize("opens, responses", [(0, 0), (1, 0), (1, 2), (2, 1)])
def test_never_accept_unobserved_or_extra_fresh_connections(opens, responses):
    tracker = doh_tcp._MeasuredBackend(Mock(), "off")

    def query(*args, **kwargs):
        tracker.opens = opens
        tracker.responses = responses
        return SimpleNamespace(to_dict=lambda: {"success": True})

    with pytest.raises(RuntimeError):
        doh_tcp._request((None, "doh", "alpha.lab.test", {}), query, None, tracker, "fresh")
