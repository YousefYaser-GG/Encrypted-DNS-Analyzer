# Experiment 04 — DoH under concurrent load

**Question.** Does the benefit of enabling TCP_NODELAY on the DoH client persist as the worker count increases?

**Finding.** Across the four tested worker counts, enabling TCP_NODELAY reduced the average of the round medians for both connection policies. The effect narrowed under load. With 20 workers, the reduction was **43.25% with connection reuse** and **6.34% with fresh connections**. The fresh P95 was essentially unchanged at this level.

## Test design

The local WSL test used AdGuard Home, HTTP/2 and the lab DNS fixture. Four rounds each covered four worker counts, two TCP settings and two connection policies. The script varied the order across rounds. Each batch contained 100 queries in total, shared across workers. A separate warm-up was excluded.

All 6,400 measured queries succeeded. All 64 batches passed the script's checks for successful responses, HTTP/2, the socket option and the expected TCP open count. A fresh batch opened 100 TCP connections. A reused batch expected one connection per worker.

## Four-round results

The table reproduces the displayed console summary for run `20261226T204456Z_14c87c6d`. All latency columns are in milliseconds. QPS denotes completed queries per second measured by the client.

| Workers | Mode | Median off | P95 off | QPS off | Median on | P95 on | QPS on | Median drop (%) | QPS ratio |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Fresh | 49.083 | 57.797 | 19.773 | 4.585 | 5.138 | 211.165 | 90.659 | 10.679 |
| 1 | Reused | 44.497 | 47.337 | 22.289 | 1.032 | 1.367 | 843.315 | 97.681 | 37.835 |
| 5 | Fresh | 48.528 | 59.292 | 99.585 | 17.198 | 21.504 | 283.518 | 64.560 | 2.847 |
| 5 | Reused | 44.213 | 52.963 | 106.462 | 6.773 | 11.755 | 631.776 | 84.682 | 5.934 |
| 10 | Fresh | 54.224 | 68.449 | 176.009 | 35.480 | 50.422 | 264.898 | 34.569 | 1.505 |
| 10 | Reused | 44.974 | 61.402 | 199.386 | 13.672 | 32.508 | 574.595 | 69.600 | 2.882 |
| 20 | Fresh | 72.087 | 89.271 | 244.644 | 67.514 | 89.355 | 271.264 | 6.343 | 1.109 |
| 20 | Reused | 47.055 | 82.066 | 323.079 | 26.704 | 70.842 | 511.644 | 43.249 | 1.584 |

The latency and throughput columns are arithmetic means of four batch statistics. The median drop equals 100 × (1 − median on / median off) and the QPS ratio equals QPS on / QPS off. The script computes both before rounding the displayed means. An average of round percentiles can differ from the percentile of all individual requests.

## How to interpret the results

- **Low concurrency.** At one worker with reuse, the mean median decreased from 44.497 to 1.032 ms. This closely reproduced the earlier [single-worker result](experiment-04-results.md) of 44.015 to 1.044 ms.
- **High concurrency.** At 20 workers with reuse, the mean median fell by 20.351 ms and the mean P95 fell by 11.224 ms (13.68%). Observed throughput increased from 323.079 to 511.644 QPS (58.36%).
- **Tail latency.** At 20 workers with fresh connections, the mean P95 changed from 89.271 to 89.355 ms, a difference of 0.084 ms. The rounded summary gives no basis for concluding a meaningful deterioration.
- **Throughput scaling.** With reuse and TCP_NODELAY enabled, the highest observed throughput occurred at one worker. It decreased from 843.315 to 511.644 QPS across the tested endpoints. This comparison changes the worker count while holding the TCP option fixed.

## Limits and next check

The workload was fixed at 100 requests per batch. With reuse, each worker handled 100 queries at one worker and only five at 20 workers. This changed how many queries shared each connection. A complementary experiment could keep queries per worker constant, record per-round variation and monitor CPU use on the client and server. The present data cannot isolate the cause of the scaling pattern or identify an exact ACK sequence.

Cache hits were unverified. Results describe this client, server and local environment. For cross-protocol comparisons, retain the original baseline, label the TCP policy explicitly and present optimized DoH measurements separately.

## Reproduction

With the local fixture and AdGuard Home running, use the project virtual environment.

```bash
python scripts/check_doh_load.py --count 100
```

The original run directory is `results/doh_load/20261226T204456Z_14c87c6d/`. Preserve `metadata.json`, `raw.csv`, `summary.csv` and `comparison.csv` locally. This summary uses the supplied terminal output. Independent verification of individual observations requires the original CSV files.
