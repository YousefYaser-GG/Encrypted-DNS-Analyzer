"""Local deterministic DNS fixture upstream: no upstream internet or fake benchmarks.

This component RETURNS real DNS answers for controlled test hostnames. It does
NOT fabricate client latency observations. 198.51.100.42 is TEST-NET-2.
"""
from __future__ import annotations

import argparse
import socketserver

import dns.flags
import dns.message
import dns.rcode
import dns.rdatatype
import dns.rrset

from .cache_observer import CACHE_NAME, TTL, record

RECORDS = {
    "alpha.lab.test.": "198.51.100.42",
    "beta.lab.test.": "198.51.100.42",
    "gamma.lab.test.": "198.51.100.42",
}


def answer_wire(packet: bytes) -> bytes:
    query = dns.message.from_wire(packet)
    response = dns.message.make_response(query)
    response.flags |= dns.flags.RA
    if len(query.question) != 1:
        response.set_rcode(dns.rcode.FORMERR)
    else:
        q = query.question[0]
        name = q.name.to_text().lower()
        probe = CACHE_NAME.fullmatch(name)
        if q.rdtype == dns.rdatatype.A and probe and record(probe):
            response.answer.append(dns.rrset.from_text(q.name, TTL, "IN", "A", "198.51.100.42"))
        elif q.rdtype == dns.rdatatype.A and name in RECORDS:
            response.answer.append(dns.rrset.from_text(q.name, 60, "IN", "A", RECORDS[name]))
        elif name not in RECORDS:
            response.set_rcode(dns.rcode.NXDOMAIN)
    return response.to_wire()


class DNSHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        packet, sock = self.request
        try:
            sock.sendto(answer_wire(packet), self.client_address)
        except Exception:
            pass


class Server(socketserver.ThreadingUDPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    ap = argparse.ArgumentParser(description="Deterministic local DNS upstream")
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=15353)
    args = ap.parse_args()
    print(f"Fixture DNS listening at {args.bind}:{args.port} (UDP)", flush=True)
    with Server((args.bind, args.port), DNSHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
