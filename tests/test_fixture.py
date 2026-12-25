from __future__ import annotations

import threading

import dns.message
import dns.query
import dns.rcode
import dns.rdatatype

from edns_analyzer.fixture_server import Server, DNSHandler, answer_wire
from edns_analyzer.transport import perform_query
from edns_analyzer.config import Endpoint


def test_dns_fixture_known_record():
    wire = dns.message.make_query("alpha.lab.test", "A").to_wire()
    response = dns.message.from_wire(answer_wire(wire))
    assert response.rcode() == dns.rcode.NOERROR
    assert response.answer[0][0].address == "198.51.100.42"


def test_fixture_unknown_domain_nxdomain():
    wire = dns.message.make_query("does-not-exist.lab.test", "A").to_wire()
    response = dns.message.from_wire(answer_wire(wire))
    assert response.rcode() == dns.rcode.NXDOMAIN


def test_fixture_aaaa_known_name_empty_answer():
    wire = dns.message.make_query("alpha.lab.test", "AAAA").to_wire()
    response = dns.message.from_wire(answer_wire(wire))
    assert response.rcode() == dns.rcode.NOERROR
    assert not response.answer


def test_real_udp_integration(fake_endpoint):
    with Server(("127.0.0.1", 0), DNSHandler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        endpoint = Endpoint(**{**fake_endpoint.__dict__, "udp_port": server.server_address[1]})
        result = perform_query(
            endpoint, "do53", "alpha.lab.test", expected_ipv4="198.51.100.42"
        )
        server.shutdown()
        worker.join(timeout=2)
    assert result.success
    assert result.answer_ipv4 == "198.51.100.42"
    assert result.response_dns_wire_bytes > 20
    assert result.latency_ms >= 0


def test_wrong_answer_is_recorded_failure(fake_endpoint):
    with Server(("127.0.0.1", 0), DNSHandler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        endpoint = Endpoint(**{**fake_endpoint.__dict__, "udp_port": server.server_address[1]})
        result = perform_query(
            endpoint, "do53", "alpha.lab.test", expected_ipv4="198.51.100.99"
        )
        server.shutdown()
        worker.join(timeout=2)
    assert not result.success
    assert "expected=False" in result.error
