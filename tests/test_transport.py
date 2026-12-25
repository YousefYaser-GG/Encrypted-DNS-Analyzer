from __future__ import annotations

from unittest.mock import patch
import pytest
import dns.message
import dns.rcode
import dns.rrset
import dns.query

from edns_analyzer.transport import perform_query


def good_response(q):
    response = dns.message.make_response(q)
    response.answer.append(dns.rrset.from_text(q.question[0].name, 60, "IN", "A", "198.51.100.42"))
    return response


@pytest.mark.parametrize("protocol,method", [
    ("do53", "udp"), ("dot", "tls"), ("doh", "https"), ("doq", "quic")
])
def test_calls_correct_adapter_with_verification(fake_endpoint, monkeypatch, protocol, method):
    called = []
    def stub(q, *args, **kwargs):
        called.append(kwargs)
        return good_response(q)
    monkeypatch.setattr(dns.query, method, stub)
    r = perform_query(fake_endpoint, protocol, "alpha.lab.test", expected_ipv4="198.51.100.42")
    assert r.success, r.error
    assert called
    if protocol in ("dot", "doh", "doq"):
        assert called[0]["verify"] == str(fake_endpoint.cert_path)
    if protocol == "doh":
        assert called[0]["http_version"] == dns.query.HTTPVersion.HTTP_2
    if protocol == "dot":
        assert called[0]["server_hostname"] == "localhost"
    if protocol == "doq":
        assert called[0]["server_hostname"] == "localhost"


def test_nxdomain_fails(fake_endpoint, monkeypatch):
    def stub(q, *args, **kwargs):
        response = dns.message.make_response(q)
        response.set_rcode(dns.rcode.NXDOMAIN)
        return response
    monkeypatch.setattr(dns.query, "udp", stub)
    result = perform_query(fake_endpoint, "do53", "missing.lab.test")
    assert not result.success
    assert result.rcode == "NXDOMAIN"


def test_connection_error_is_captured(fake_endpoint, monkeypatch):
    def fail(*args, **kwargs):
        raise ConnectionRefusedError("server absent")
    monkeypatch.setattr(dns.query, "quic", fail)
    r = perform_query(fake_endpoint, "doq", "alpha.lab.test")
    assert r.success is False
    assert "ConnectionRefusedError" in r.error
    assert r.latency_ms >= 0


def test_missing_cert_is_configuration_error(fake_endpoint, tmp_path):
    from edns_analyzer.config import Endpoint
    bad = Endpoint(**{**fake_endpoint.__dict__, "cert_path": tmp_path / "missing.crt"})
    with pytest.raises(FileNotFoundError, match="TLS trust"):
        perform_query(bad, "doh", "alpha.lab.test")
