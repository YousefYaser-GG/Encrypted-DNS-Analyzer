# Encrypted DNS Performance & Reliability Analyzer — Technical Report Template

**Status:** Outline only. Insert genuine measured values from `results/` after runs finish.

## Abstract

State the measurement question, compared transports, experimental design, actual completed sample counts, most important observed effect and limitations. Do not insert expected trends as observed findings.

## 1. Introduction and motivation

Explain DNS lookup, transport security, first-connection setup cost, reliability in high-latency/loss links and practical tradeoffs.

## 2. Research problem and objectives

**Problem:** The effect of transport choice cannot be understood without controlling resolver implementation, upstream response, network conditions, query workload, TLS verification and client connection state.

**Objectives:** (i) compare Do53/DoT/DoH2/DoQ, (ii) quantify delay/loss effects, (iii) compare software, (iv) measure concurrency trends, (v) release a reproducible benchmark harness.

## 3. Literature review and research gap

Use the full verified review and short synthesis from `docs/research_basis.md`. Explain why the three selected methods were adapted rather than exactly replicated.

## 4. System design and implementation

Architecture: Ubuntu/WSL, AdGuard Home, dnsproxy, dns fixture, dnspython, veth/NetEm, secure client verification, raw CSV, analysis and dashboard. Include **only systems actually configured and used**.

## 5. Experimental methodology

For each protocol and run, report:

- Server software and build version, OS/kernel/WSL state, CPU and memory environment.
- Source workbench and verified TLS identity.
- DNS question list, type, expected answers and cache policy.
- Worker count and per-transport query count, randomized order/seed.
- Condition names with actual `tc` qdisc evidence and propagation-direction semantics.
- Timeout definition, success validation, P95 method and failed-query handling.
- Limits of new-connection-per-query method and external upstream variation.

## 6. Results and figures

Insert the actual `charts/*.png`, `summary.csv` excerpts and run IDs. Include failure counts and denominators. Use a table containing protocol, scenario, N, completion percentage, median/P95 ms and observed QPS.

## 7. Comparative analysis and critical interpretation

Distinguish transport differences from server/cache/relay effects. Quantify effect size with run-to-run variation. Compare trends to the literature only where experimental conditions are comparable. Discuss unexpected timeouts, certificate validation overhead and WSL scheduler noise.

## 8. Limitations and future work

Discuss single workstation, relay, uncontrolled background CPU, small samples, lack of persistent-connection reuse, TLS session resumption, and limited workloads. Propose additional server implementations and native Linux/mobile-client replication where appropriate.

## 9. Conclusion

Report only what the actual measurements justify, never a universal protocol winner claim.

## 10. References

Use peer-reviewed references in `docs/research_basis.md` alongside official documentation for NetEm, dnspython and the tested resolver implementations.

## Reproducibility appendix

Attach commands, versions, timestamped run metadata, raw CSV, charts and source revision. Exclude secrets and private machine configuration.
