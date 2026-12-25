from __future__ import annotations
import pytest

from edns_analyzer.config import Endpoint


@pytest.fixture
def fake_endpoint(tmp_path):
    crt = tmp_path / "cert.crt"
    crt.write_text("test-only-marker; not a real TLS certificate", encoding="utf-8")
    return Endpoint(
        label="test", address="127.0.0.1", tls_hostname="localhost",
        cert_path=crt, doh_port=8443, dot_port=8853,
        doq_port=8853, udp_port=1053
    )
