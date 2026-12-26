"""Explicit, per-client TCP policy for measured DoH requests only."""
from __future__ import annotations

from contextlib import contextmanager
import os
import socket
import ssl
from time import perf_counter

import dns.query
import httpx2


def policy(value=None):
    value = os.environ.get("EDNS_DOH_TCP", "default") if value is None else value
    if value not in ("default", "off", "on"):
        raise ValueError("EDNS_DOH_TCP must be default, off or on")
    return value


class _MeasuredBackend:
    """Wrap just this transport's DNS-aware backend, including any reconnects."""

    def __init__(self, backend, mode):
        self.backend = backend
        self.flag = {"off": 0, "on": 1}[mode]
        self.opens = 0
        self.responses = 0

    def __getattr__(self, name):
        return getattr(self.backend, name)

    def connect_tcp(self, *args, **kwargs):
        stream = self.backend.connect_tcp(*args, **kwargs)
        try:
            sock = stream.get_extra_info("socket")
            if sock is None:
                raise RuntimeError("DoH backend did not expose a TCP socket")
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, self.flag)
            if sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY) != self.flag:
                raise RuntimeError("TCP_NODELAY verification failed")
            self.opens += 1
            return stream
        except Exception:
            stream.close()
            raise

    def record_response(self, response):
        if response.http_version != "HTTP/2":
            raise ValueError("Expected HTTP/2 for measured DoH")
        self.responses += 1


@contextmanager
def _client(endpoint, timeout, mode):
    context = ssl.create_default_context(cafile=str(endpoint.cert_path))
    transport = dns.query._HTTPTransport(
        local_address=None, http1=False, http2=True, verify=context, local_port=0,
        bootstrap_address=endpoint.doh_bootstrap or endpoint.address,
        resolver=None, family=socket.AF_UNSPEC,
    )
    # dnspython 2.9.2's bootstrap backend ignores socket_options. Keep the
    # original resolver, TLS hostname and connection pool local to this client.
    pool = getattr(transport, "_pool", None)
    original = getattr(pool, "_network_backend", None)
    if not callable(getattr(original, "connect_tcp", None)):
        transport.close()
        raise RuntimeError("Incompatible DoH backend. Check dnspython/httpx2 versions.")
    tracker = _MeasuredBackend(original, mode)
    pool._network_backend = tracker
    with httpx2.Client(
        http1=False, http2=True, verify=context, transport=transport, timeout=timeout,
        trust_env=False, event_hooks={"response": [tracker.record_response]},
    ) as client:
        yield client, tracker


def _request(job, query, client, tracker, connection_mode):
    endpoint, proto, domain, kwargs = job
    before = tracker.opens
    previous = tracker.responses
    # The transport adapter can reserve "reused" for a caller-supplied
    # session. We own the actual lifetime: fresh() creates and closes a
    # separate client for EVERY query, reused() shares one per worker.
    result = query(endpoint, proto, domain, **kwargs, connection=client,
                   connection_mode="reused")
    row = result.to_dict()
    opens = tracker.opens - before
    responses = tracker.responses - previous
    if row["success"] and (tracker.opens == 0 or responses != 1):
        raise RuntimeError(
            f"DoH HTTP/2 tracking failed: mode={connection_mode}, "
            f"opens={opens}, client_total={tracker.opens}, responses={responses}"
        )
    if connection_mode == "fresh":
        if row["success"] and (before != 0 or previous != 0 or opens != 1):
            raise RuntimeError(f"Fresh DoH requires one new TCP connection, got {opens}")
        row["connection_mode"] = "new_connection_per_query"
    row["doh_tcp_opens"] = opens
    row["doh_http2_responses"] = responses
    row["doh_tcp_nodelay"] = tracker.flag if tracker.opens else None
    return row


def fresh(job, query, mode):
    # Time client creation, TLS negotiation, the transaction and client close.
    start = perf_counter()
    with _client(job[0], job[3]["timeout"], mode) as (client, tracker):
        row = _request(job, query, client, tracker, "fresh")
    row["latency_ms"] = round(1000 * (perf_counter() - start), 3)
    return row


def reused(jobs, query, mode):
    # One pool per worker. Count actual opens instead of assuming one.
    with _client(jobs[0][0], jobs[0][3]["timeout"], mode) as (client, tracker):
        return [_request(job, query, client, tracker, "reused") for job in jobs]
