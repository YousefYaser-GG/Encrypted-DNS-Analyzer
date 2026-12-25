# Research basis and experimental mapping

The testbed brings together three **adapted** methodological threads from a wider encrypted-DNS literature review. The full original studies used environments and resolver populations that may not be reproducible on a single workstation. These experiments should not be described as faithful replicas.

## Experiment 01 — Network and transport conditions

**Source:** L. Kadiyala and J. Sengupta, “QUIC Meets Reality: Deployment and Performance of Encrypted DNS in Indian Access Networks,” *ACM/IRTF Applied Networking Research Workshop (ANRW 2026)*, 2026, pp. 47–49. DOI: [10.1145/3822163.3827921](https://doi.org/10.1145/3822163.3827921).

**Source approach:** Observational measurements of encrypted DNS on real Indian access networks, with transport- and connection-start performance comparisons.

**Our adaptation:** Rather than comparing access operators and independently deployed public resolvers, impose reproducible, labeled RTT and packet-loss conditions on an isolated veth path. Keep the local server, TLS trust policy, workload and measurement procedure fixed.

**Strength:** More controlled factor isolation and ability to rerun the same measurements.

**Limitation:** Linux netem on WSL and a localhost relay do not reproduce mobile carrier behavior, radio scheduling, network routing, or geographically distributed resolver populations.

## Experiment 02 — Resolver software implementation

**Source:** D. M. Moulya, M. N. Chethan, G. N. Yashas, and S. Hegde, “A Comparative Study of BIND, CoreDNS, and Technitium Performance With Respect to DoT and DoH Protocols,” *IEEE Access*, vol. 14, pp. 100581–100599, 2026. DOI: [10.1109/ACCESS.2026.3707650](https://doi.org/10.1109/ACCESS.2026.3707650).

**Source approach:** Compares the performance of distinct DNS server software implementations using encrypted transports.

**Our adaptation:** Compare **AdGuard Home** with **AdGuard dnsproxy**, not the paper's original BIND/CoreDNS/Technitium trio. Use a common deterministic local DNS fixture to reduce upstream and external-network variance.

**Strength:** Tests a different but related hypothesis: software implementation and configuration matter alongside transport choice.

**Limitation:** Different software stacks, configurations and caching behavior can still confound outcomes. Only report a software comparison when both endpoints are operational and their settings documented.

## Experiment 03 — Concurrent DNS workload

**Source:** S. Sunahara, S. Shiomi, and S. Hagihara, “An Examination of Performance in Handling Multiple DNS Protocols Concurrently,” *Workshop on Computation: Theory and Practice (WCTP 2025)*, Atlantis Highlights in Computer Sciences, vol. 24, pp. 579–593, published 2026. DOI: [10.2991/978-94-6239-638-8_30](https://doi.org/10.2991/978-94-6239-638-8_30).

**Source approach:** Examines DNS protocols under sequential versus simultaneous workloads, with effects including certificate validation and handshake overhead.

**Our adaptation:** Fixed-query-count, per-transport runs at concurrency levels 1, 5, 10, 20. Record per-transaction latency, failures and client-observed completion rate with TLS validation kept **on**.

**Strength:** Repeatable response-time distribution and throughput measurements under increasing load.

**Limitation:** Python thread scheduling and per-query new connections influence measured QPS; this setup does not isolate maximum resolver-core performance or reproduce the exact original VM configuration.

## Related studies for interpretation

- J. Sengupta et al., “A Long-term View of DNS over QUIC Adoption and its Performance Impact on YouTube Streaming,” *IEEE TNSM*, 2026, DOI: [10.1109/TNSM.2026.3688441](https://doi.org/10.1109/TNSM.2026.3688441).
- V. Ververis et al., “Path to Encrypted DNS with DDR: Adoption, Configuration Patterns, and Privacy Implications,” *PoPETs*, 2025, DOI: [10.56553/popets-2025-0140](https://doi.org/10.56553/popets-2025-0140).
- P. Bielefeld et al., “The Future of DNS Privacy: A Comparison of DNS over QUIC and DNS over HTTP/3,” *PAM 2026*, DOI: [10.1007/978-3-032-18268-5_10](https://doi.org/10.1007/978-3-032-18268-5_10).

**Critical distinction:** A controlled WSL benchmark supports inference about the **specific laboratory configuration**. It does not establish that a transport is globally fastest in all networks.
