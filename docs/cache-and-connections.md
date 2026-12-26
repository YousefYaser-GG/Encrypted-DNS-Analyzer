# Controlled DNS cache and transport comparisons

## Restart the local programs

Use the same WSL project directory and Linux user in each terminal. Keep AdGuard Home
running as configured. It must forward the entire lab.test zone to 127.0.0.1:15353.
Enable its DNS cache for warm comparisons. The fixture and worker need the same local
checkout. Restart both and the dashboard after updating. Wait for running jobs to finish
before stopping a terminal process with Ctrl+C.

In each project terminal run

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
```

Run each of these in a separate terminal

```bash
python -m edns_analyzer.fixture_server --bind 127.0.0.1 --port 15353
EDNS_DNSPROXY_CACHE=1 bash scripts/start_dnsproxy.sh
python -m edns_analyzer.lab_worker
bash scripts/start_dashboard.sh
```

A normal launch without EDNS_DNSPROXY_CACHE=1 restores the previous dnsproxy behavior.
No AdGuard settings or credentials are modified. The second resolver is needed for
comparisons involving dnsproxy. The network worker is only needed for experiment 01.

## Check the UI before larger runs

1. In 02 → Cold vs Warm cache, choose Both servers, Fresh and 5. Expect 80 measured
   attempts across 16 batches. Check the evidence column, even when all queries succeed.
2. Repeat with Both connection modes. Expect 140 attempts across 28 batches.
   Compare cache, connection or server while keeping the other choices fixed.
3. In 01 choose One preset → Normal, Cold vs Warm, Both and 5. Expect 70 attempts.
   Try the 50 ms delay next. The full suite at 20 uses 1,680 attempts, plus preflight.
   As configured retains the original experiment, with no cache evidence.
4. For an independent negative control, stop dnsproxy and restart without the cache flag.
   The second passes should now reach the fixture. They remain visible as diagnostic
   batches and are excluded from matched warm differences. Re-enable caching afterward.

Optional terminal checks

```bash
python -m pytest
python -m edns_analyzer.cache_lab servers --server both --count 5 --connection-mode both
EDNS_PLAN_ONLY=1 EDNS_CACHE_MODE=both EDNS_CONNECTION_MODE=both EDNS_COUNT=5 bash scripts/run_network_suite.sh
```

## What is measured

The controlled path uses single-worker batches. Each resolver, protocol, network
scenario and connection policy receives distinct fixed-length A names. Every name
has the same expected IP and a 600-second TTL on the fixture. Standard fixture names
retain their existing TTL. The unique names avoid flushing the whole resolver.
The local fixture increments a per-name counter in .tmp/cache-counts before answering.
This adds a small local file operation to the miss path. The counters are read outside
the timed batches. No additional network service or external DNS provider is used
by the counter. An upstream configuration that does not forward lab.test to the
local fixture cannot confirm cold records.

- Cold requires a successful first response and a new upstream observation.
- Warm requires a successful first miss and a successful repeat without an extra
  upstream observation. This is evidence of a hit along the configured resolution
  path. It does not identify which internal cache layer supplied the answer.
- Warm only performs an excluded priming pass. Cold vs Warm uses the measured cold
  pass for priming. Priming and the measured repeat use separate client batches.
- Fresh creates a new encrypted transport transaction for each query. Reused uses the
  project's per-worker connection or HTTP client. It can include initial setup and
  reconnections. The policy alone cannot establish the exact number of handshakes.
  UDP is measured once per cache state and has no transport reuse comparison.
- A batch qualifies if at least one query succeeded and every successful query has
  evidence for the requested state. Failures remain in completion and throughput.
  Read confirmed, successes, attempts and fixture_queries together. Retries may
  produce more than one upstream observation. Expiry, loss or a disabled cache may
  prevent a warm comparison. Missing comparisons stay missing.
- Median and nearest-rank P95 use successes. Observed QPS divides successful
  transactions by the batch wall time including connection setup. The first pass
  always precedes the second. Repeat larger runs before making general claims.
  These comparisons measure a local path. They do not isolate the cost of a
  global recursive lookup or prove that one protocol is universally faster.

## Saved measurements

Controlled runs are under results/cache/<suite>/<scenario>/. The dedicated views
keep earlier unverified runs out of controlled comparisons. Old results remain
available via As configured and Server comparison. Each folder contains raw.csv,
summary.csv, differences.csv and metadata.json. Warm-only jobs also save priming.csv.
The original chart export and replay remain available for the original experiments.

Matched differences use warm minus cold, reused minus fresh, or dnsproxy minus
adguard within a suite. A negative latency value means the first term was faster.
Completion is in percentage points. Protocol, scenario, attempt count and the other
two comparison dimensions stay fixed. The values compare group statistics,
not individual paired-query latency changes.
