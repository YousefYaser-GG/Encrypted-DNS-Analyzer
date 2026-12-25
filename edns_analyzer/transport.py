"""Verified DNS transports. Each invocation is a fresh, per-call transaction.

In the default benchmark, a TLS/QUIC connection is created per query.
This is NOT a warm persistent-connection benchmark and cannot be used to infer
server maximum QPS independently of client-side handshake/CPU costs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import dns.message
import dns.query
import dns.rcode
import dns.rdatatype

from .config import Endpoint

SUPPORTED = ("do53", "dot", "doh", "doq")


@dataclass
class QueryResult:
    timestamp_utc: str
    experiment: str
    scenario: str
    server: str
    protocol: str
    query: str
    qtype: str
    iteration: int
    workers: int
    success: bool
    latency_ms: float
    rcode: str
    answer_count: int
    answer_ipv4: str
    response_dns_wire_bytes: int
    error: str
    connection_mode: str
    tls_verification: str

    def to_dict(self) -> dict:
        return asdict(self)


def perform_query(
    endpoint: Endpoint,
    protocol: str,
    domain: str,
    *,
    qtype: str = "A",
    timeout: float = 5.0,
    expected_ipv4: str | None = None,
    experiment: str = "smoke",
    scenario: str = "baseline",
    iteration: int = 0,
    workers: int = 1,
    connection=None,
    connection_mode: str = "fresh",
) -> QueryResult:
    if protocol not in SUPPORTED:
        raise ValueError(f"Unsupported protocol: {protocol}")
    if connection_mode not in ("fresh", "reused"):
        raise ValueError("Invalid connection mode")

    if protocol != "do53":
        if connection_mode == "reused" and connection is None:
            raise ValueError("Reused mode requires an existing connection")

    if protocol != "do53" and not Path(endpoint.cert_path).is_file():
        raise FileNotFoundError(
            f"TLS trust certificate not found: {endpoint.cert_path}. "
            "Keep the existing Ubuntu certs/server.crt file; it is never bundled."
        )

    started = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    start = perf_counter()
    rcode = ""
    ipv4: list[str] = []
    wire_len = 0
    answer_count = 0
    error = ""
    success = False
    response_received = False
    try:
        q = dns.message.make_query(domain, qtype)
        if protocol == "do53":
            response = dns.query.udp(q, endpoint.address, port=endpoint.udp_port, timeout=timeout)
        elif protocol == "dot":
            response = dns.query.tls(
                q,
                endpoint.address,
                port=endpoint.dot_port,
                timeout=timeout,
                verify=str(endpoint.cert_path),
                server_hostname=endpoint.tls_hostname,
                sock=connection if connection_mode == "reused" else None,
            )
        elif protocol == "doh":
            response = dns.query.https(
            q,
            endpoint.doh_url,
            timeout=timeout,
            bootstrap_address=endpoint.doh_bootstrap or endpoint.address,
            verify=str(endpoint.cert_path),
            http_version=dns.query.HTTPVersion.HTTP_2,
            session=connection if connection_mode == "reused" else None,
        )
        else:
            response = dns.query.quic(
                q,
                endpoint.address,
                port=endpoint.doq_port,
                timeout=timeout,
                verify=str(endpoint.cert_path),
                server_hostname=endpoint.tls_hostname,
                connection=connection if connection_mode == "reused" else None,
            )
        response_received = True
        rcode = dns.rcode.to_text(response.rcode())
        wire_len = len(response.to_wire())
        answer_count = sum(len(group) for group in response.answer)
        for group in response.answer:
            if group.rdtype == dns.rdatatype.A:
                ipv4.extend(r.to_text() for r in group)
        # NOERROR alone is not success: check question and requested answer too.
        name_ok = len(response.question) == 1 and response.question[0].name == q.question[0].name
        type_ok = name_ok and response.question[0].rdtype == q.question[0].rdtype
        answer_ok = (len(ipv4) > 0) if qtype.upper() == "A" else answer_count > 0
        expected_ok = not expected_ipv4 or expected_ipv4 in ipv4
        success = rcode == "NOERROR" and bool(type_ok) and answer_ok and expected_ok
        if not success:
            error = (
                "Unexpected DNS response "
                f"(rcode={rcode}, question_match={type_ok}, answer={answer_ok}, expected={expected_ok})"
            )
    except Exception as exc:  # failures must be recorded, not swallowed or counted as success
        error = f"{type(exc).__name__}: {exc}"

    latency_ms = (perf_counter() - start) * 1000.0
    return QueryResult(
        timestamp_utc=started,
        experiment=experiment,
        scenario=scenario,
        server=endpoint.label,
        protocol=protocol,
        query=domain,
        qtype=qtype,
        iteration=iteration,
        workers=workers,
        success=success,
        latency_ms=round(latency_ms, 3),
        rcode=rcode,
        answer_count=answer_count,
        answer_ipv4="|".join(ipv4),
        response_dns_wire_bytes=wire_len,
        error=error,
        connection_mode=(
            "connectionless" if protocol == "do53"
            else "reused_connection" if connection_mode == "reused"
            else "new_connection_per_query"
        ),
        tls_verification=(
            "not_applicable" if protocol == "do53"
            else "certificate_verified" if response_received
            else "verification_enforced_but_connection_not_completed"
        ),
    )
