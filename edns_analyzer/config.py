"""Validated runtime configuration for local benchmark servers."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import ipaddress

import yaml


@dataclass(frozen=True)
class Endpoint:
    label: str
    address: str
    tls_hostname: str
    cert_path: Path
    doh_port: int
    dot_port: int
    doq_port: int
    udp_port: int
    doh_bootstrap: str | None = None
    doh_path: str = "/dns-query"

    @property
    def doh_url(self) -> str:
        return f"https://{self.tls_hostname}:{self.doh_port}{self.doh_path}"

    def validate(self) -> None:
        # The benchmark deliberately targets IP literals and never silently resolves a
        # public host or sends traffic to an unspecified external resolver.
        ipaddress.ip_address(self.address)
        if self.doh_bootstrap:
            ipaddress.ip_address(self.doh_bootstrap)
        if not self.tls_hostname or not self.doh_path.startswith("/"):
            raise ValueError("Invalid TLS hostname or DoH path")
        for port in (self.doh_port, self.dot_port, self.doq_port, self.udp_port):
            if not 1 <= port <= 65535:
                raise ValueError(f"Invalid port: {port}")


@dataclass(frozen=True)
class Settings:
    source: Path
    endpoints: dict[str, Endpoint]
    query_names: tuple[str, ...]
    query_type: str
    expected_ipv4: str | None
    timeout_seconds: float
    repetitions: int
    concurrency_levels: tuple[int, ...]
    shuffle_seed: int
    connection_mode: str = "fresh"

    def endpoint(self, label: str) -> Endpoint:
        if label not in self.endpoints:
            raise ValueError(f"Unknown server '{label}'. Available: {', '.join(self.endpoints)}")
        return self.endpoints[label]


def load_config(path: str | Path) -> Settings:
    file_path = Path(path).expanduser().resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"Configuration not found: {file_path}")
    raw: dict[str, Any] = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
    base = file_path.parent.parent  # config/default.yaml -> project root
    endpoints = {}
    for label, cfg in raw.get("servers", {}).items():
        if not cfg.get("enabled", True):
            continue
        crt = Path(str(cfg["certificate"]))
        if not crt.is_absolute():
            crt = (base / crt).resolve()
        ep = Endpoint(
            label=label,
            address=str(cfg["address"]),
            tls_hostname=str(cfg.get("tls_hostname", "localhost")),
            cert_path=crt,
            doh_port=int(cfg.get("doh_port", 8443)),
            dot_port=int(cfg.get("dot_port", 8853)),
            doq_port=int(cfg.get("doq_port", 8853)),
            udp_port=int(cfg.get("udp_port", 1053)),
            doh_bootstrap=cfg.get("doh_bootstrap"),
            doh_path=str(cfg.get("doh_path", "/dns-query")),
        )
        ep.validate()
        endpoints[label] = ep
    if not endpoints:
        raise ValueError("Configuration has no enabled servers")
    names = tuple(str(n).rstrip(".") for n in raw.get("query_names", ["example.com"]))
    if not names:
        raise ValueError("Specify at least one DNS name")
    timeout = float(raw.get("timeout_seconds", 5))
    repetitions = int(raw.get("repetitions", 10))
    levels = tuple(int(n) for n in raw.get("concurrency_levels", [1, 5, 10, 20]))
    if timeout <= 0 or repetitions <= 0 or not levels or any(n <= 0 for n in levels):
        raise ValueError("Timeout/repetitions/concurrency must be positive")
    expected = raw.get("expected_ipv4")
    if expected:
        ipaddress.IPv4Address(str(expected))

    mode = raw.get("connection_mode", "fresh")

    if mode not in ("fresh", "reused"):

        raise ValueError(
            "Invalid connection mode"
        )

    return Settings(
        source=file_path,
        endpoints=endpoints,
        query_names=names,
        query_type=str(raw.get("query_type", "A")).upper(),
        expected_ipv4=str(expected) if expected else None,
        timeout_seconds=timeout,
        repetitions=repetitions,
        concurrency_levels=levels,
        shuffle_seed=int(raw.get("shuffle_seed", 2026)),
        connection_mode=mode,
    )
