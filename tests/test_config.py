import pytest
from edns_analyzer.config import Endpoint, load_config
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_load_default():
    cfg = load_config(ROOT / "config/default.yaml")
    assert list(cfg.endpoints) == ["adguard"]
    assert cfg.endpoint("adguard").doh_url == "https://localhost:8443/dns-query"
    assert cfg.concurrency_levels[0] == 1


def test_load_controlled():
    cfg = load_config(ROOT / "config/controlled.yaml")
    assert set(cfg.endpoints) == {"adguard", "dnsproxy"}
    assert cfg.expected_ipv4 == "198.51.100.42"


def test_load_lab():
    cfg = load_config(ROOT / "config/lab.yaml")
    assert cfg.endpoint("adguard").address == "10.77.0.1"
    assert cfg.endpoint("adguard").doh_bootstrap == "10.77.0.1"
    assert cfg.endpoint("adguard").tls_hostname == "localhost"


def test_invalid_ip(fake_endpoint):
    bad = Endpoint(**{**fake_endpoint.__dict__, "address": "public-dns.example"})
    with pytest.raises(ValueError):
        bad.validate()


def test_unknown_endpoint():
    cfg = load_config(ROOT / "config/default.yaml")
    with pytest.raises(ValueError, match="Unknown server"):
        cfg.endpoint("other")
