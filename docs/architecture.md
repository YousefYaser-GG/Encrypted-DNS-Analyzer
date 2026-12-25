# Architecture and trust boundaries

## Functional path

1. **CLI / dashboard:** Trigger measured runs and view observed results.
2. **Runner:** Generate deterministic query schedules, enforce protocol-specific batches, measure elapsed wall time.
3. **Transport adapters:** Use `dnspython` with TLS verification enabled; force DoH to HTTP/2.
4. **DNS server:** Existing AdGuard Home, and optionally a second `dnsproxy` implementation.
5. **Controlled upstream:** A local DNS fixture responds with an RFC 5737 documentation address for fixed test names. It is an experimental response generator, **not a real browsing destination**.
6. **Results:** Store complete raw query observations, summary statistics, a provenance JSON and offline report.

## Network impairment path

![System architecture](assets/system_architecture.png)

The lab segment is conceptually represented above. In the active NetEm experiment, the DNS client is placed in an isolated Linux namespace, traversing an impairment-controlled veth pair and a transparent local relay before reaching the resolver.

TLS certificates and key remain on the host and are never transported through the dashboard. The TCP proxy passes encrypted bytes unchanged, and the UDP relay preserves one persistent upstream socket per QUIC client endpoint.

**DoH hostname:** the client connects to `https://localhost:8443/dns-query` but uses a configured `bootstrap_address=10.77.0.1` so that the network packet crosses the veth while the TLS identity remains `localhost`. A failure here must abort the network experiment; it must never fall back silently to loopback.

## Correctness controls

- Protocol tests check a valid DNS response matching the question, correct RCODE and expected answer.
- Each enabled encrypted protocol loads the supplied certificate for hostname validation.
- All raw values are taken from `time.perf_counter()` around actual synchronous requests.
- Errors and timeouts are stored as records with `success=false`.
- The dashboard never generates simulated or preloaded benchmark results.
- The network helper scripts only create/remove `edns-client`, `edns-host` and `edns-ns`; no host DNS edits, global firewall changes, or eth0 shaping.

## Threat and limitations model

This is an experimental measurement platform. It does not prove privacy against traffic analysis, nor implement DNSSEC validation itself. Self-signed local certificates are acceptable only when explicitly trusted by the test client. A general public-facing DNS resolver must use a proper trust chain and safe exposure controls.
