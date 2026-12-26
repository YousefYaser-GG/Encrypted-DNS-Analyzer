# Experiment 04 — TCP_NODELAY and DoH connection reuse

**Research question.** How much do the client TCP setting and the connection policy each change DNS over HTTPS latency in a single-worker local test?

With one reused connection, enabling TCP_NODELAY reduced the mean of the four round medians from **44.015 ms to 1.044 ms**. All **1,600 measured queries** succeeded. The highest throughput in this run came from reusing a connection with TCP_NODELAY enabled.

## Controlled comparison

The client queried AdGuard Home over HTTP/2 on the local WSL host using the fixture configuration. Each round covered four conditions with 100 queries per condition. Rounds 2 and 4 reversed the order used in rounds 1 and 3. The initial warm-up was excluded. Each fresh query used a new client. Each reused batch shared a client across 100 sequential queries.

| TCP_NODELAY | Connection | TCP opens per batch | Successes | Mean median (ms) | Mean P95 (ms) | Mean observed QPS |
|---|---|---:|---:|---:|---:|---:|
| off | Fresh | 100 | 400/400 | 47.988 | 53.618 | 20.40 |
| off | Reused | 1 | 400/400 | 44.015 | 47.426 | 22.37 |
| on | Fresh | 100 | 400/400 | 4.591 | 5.382 | 209.15 |
| on | Reused | 1 | 400/400 | 1.044 | 1.371 | 840.78 |

Each metric is the arithmetic mean of four rounded values from the terminal. Each round contributes equally. Pooled percentiles would require the individual observations in `raw.csv`. Observed QPS includes client work and the full batch duration.

## Separating the two effects

| Change | Held constant | Time saved (ms) | Reduction | Range across rounds |
|---|---|---:|---:|---:|
| Enable TCP_NODELAY | Fresh | 43.398 | 90.43% | 90.38–90.52% |
| Enable TCP_NODELAY | Reused | 42.970 | 97.63% | 97.58–97.70% |
| Reuse the connection | TCP_NODELAY off | 3.974 | 8.28% | 8.13–8.43% |
| Reuse the connection | TCP_NODELAY on | 3.546 | 77.25% | 76.58–77.95% |

The reduction equals 100 × (1 − new mean median / original mean median). The range reports the smallest and largest paired reduction across rounds. All calculations use the displayed batch values before rounding the averages.

Reusing a connection saved roughly 3.5–4.0 ms under either setting. That change represented 8.28% of a 47.988 ms baseline and 77.25% of a 4.591 ms baseline. The smaller starting value explains why the relative improvement became much larger. Fresh timing includes client setup and close, so the difference also includes client lifecycle costs.

## Reproduction and scope

Run from the project root with the local fixture and AdGuard Home active. See [DoH test setup](doh-tcp.md).

```bash
python -m edns_analyzer.compare_doh --count 100 --rounds 4
```

Source run on 26 December 2026 · `results/doh_check/20261226T201416Z_29465f17`. The figures below come from the supplied console output. Keep the original raw measurements, summary and metadata with the experiment records.

The TCP option was varied on the DoH client. Cache hits were unverified. The timings alone cannot identify the exact packet or ACK sequence. The scope is one local implementation with one worker. A follow-up should vary the worker count while retaining the same endpoint, client and workload.

## Recorded batches in execution order

| Round | TCP_NODELAY | Connection | TCP opens | Successes | Median (ms) | P95 (ms) | QPS |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | off | Fresh | 100 | 100/100 | 48.031 | 56.345 | 20.18 |
| 1 | off | Reused | 1 | 100/100 | 43.992 | 47.097 | 22.46 |
| 1 | on | Fresh | 100 | 100/100 | 4.601 | 5.342 | 209.39 |
| 1 | on | Reused | 1 | 100/100 | 1.046 | 1.332 | 840.15 |
| 2 | on | Reused | 1 | 100/100 | 1.052 | 1.402 | 840.48 |
| 2 | on | Fresh | 100 | 100/100 | 4.614 | 5.505 | 206.31 |
| 2 | off | Reused | 1 | 100/100 | 43.921 | 46.998 | 22.51 |
| 2 | off | Fresh | 100 | 100/100 | 47.962 | 51.941 | 20.62 |
| 3 | off | Fresh | 100 | 100/100 | 47.985 | 52.299 | 20.30 |
| 3 | off | Reused | 1 | 100/100 | 44.072 | 47.592 | 22.27 |
| 3 | on | Fresh | 100 | 100/100 | 4.548 | 5.194 | 211.87 |
| 3 | on | Reused | 1 | 100/100 | 1.065 | 1.531 | 818.51 |
| 4 | on | Reused | 1 | 100/100 | 1.014 | 1.217 | 863.98 |
| 4 | on | Fresh | 100 | 100/100 | 4.599 | 5.487 | 209.03 |
| 4 | off | Reused | 1 | 100/100 | 44.073 | 48.016 | 22.25 |
| 4 | off | Fresh | 100 | 100/100 | 47.974 | 53.885 | 20.48 |
