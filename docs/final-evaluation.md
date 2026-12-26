# Final DNS evaluation

## 04 · DoH optimization

Open **Experiments → 04 · DoH optimization**. Select **Single worker** to compare
fresh and reused connections with TCP_NODELAY explicitly off and on. Select
**Under load** for the same comparison with 1, 5, 10 and 20 workers. Both use
the instrumented HTTP/2 client. With 100 queries per batch and four rounds,
these runs contain 1,600 and 6,400 measured attempts respectively.

Existing console runs in `results/doh_check` and `results/doh_load` can be
opened without running the DNS services again. Select the original run ID under
**Saved runs**, or select its collection in **Results Explorer**. The charts
use one selected run. The controls for new runs do not change saved results.
A flagged or incomplete run is available for inspection without a comparison chart.

## 03 · Concurrent queries → Matched protocols

This comparison holds the resolver, fixture names, expected answer, time limit,
query count and worker levels fixed. Each level of each round contains nine
independently timed batches.

| Client | Fresh | Reused | Connectionless |
|---|---|---|---|
| Do53 over UDP | | | Once |
| DoT | Yes | Yes | |
| DoH default | Yes | Yes | |
| DoH NODELAY | Yes | Yes | |
| DoQ | Yes | Yes | |

The same UDP observation appears in both views. It contributes once to the
attempt count. The default DoH client follows the original project code.
Its socket setting is unspecified. Explicit NODELAY uses the instrumented client.
Use Experiment 04 to isolate the effect of changing the socket option within
the same implementation. The matched run chooses both paths explicitly even
if EDNS_DOH_TCP was set in the parent shell.

For a new run start the existing local fixture on UDP 15353 and AdGuard Home
with lab.test forwarding and the trusted localhost certificate. Leave other
benchmarks idle. Use the dashboard or execute one of the following commands
from the repository root in the project virtual environment.

```bash
# Quick integration check, 1,440 attempts
python -m edns_analyzer.matched --count 20 --rounds 2

# Full evaluation, 14,400 attempts
python -m edns_analyzer.matched --count 100 --rounds 4
```

The preflight uses three local requests per case, 27 in total, excluded from
the measured counts. The runner shuffles a schedule using the configured seed
and reverses it in each paired round. It writes raw.csv, summary.csv and
metadata.json to a new directory under `results/matched/`. The GUI can export
the comparison by connection policy. Standard, cache and DoH histories stay separate.

## Interpretation

- Each reported latency is the mean of the corresponding round statistics.
  A positive drop is 100 × (1 − on / off). QPS × equals on / off.
- Completion uses all attempts. Per-query latency statistics use successful
  requests. Measured QPS includes connection setup and client work.
- With 20 queries and 20 workers each worker has one request. This is a
  functional check. Use 100 queries for five requests per worker at that level.
- The suite uses a fixed total per batch. More workers reduce requests per
  worker. Record this limitation when discussing throughput.
- These local runs do not independently verify resolver cache hits. For cold
  and warm claims use the verified cache experiments in 01 or 02.
- Compare the local results with the [single-worker notes](experiment-04-results.md)
  and [load notes](experiment-04-load.md) only when settings and environment match.
