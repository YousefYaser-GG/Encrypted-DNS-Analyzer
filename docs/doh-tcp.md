# DoH client TCP experiment

Run from the project root with the local DNS fixture and AdGuard Home running.
Use the existing localhost trust certificate and the lab.test forwarding rule.
The paired test uses one worker and fixed local fixture names. Keep other
benchmarks idle. Run this in the activated virtual environment.

```bash
python -m edns_analyzer.compare_doh --count 100 --rounds 4
```

Each round runs all four combinations of TCP_NODELAY off/on and fresh/reused
connections. Alternate rounds reverse the order. Four rounds produce 1,600
measured queries. The initial warm-up is excluded. This test does not verify
cache hits. Use the separate cache experiment for that question.

Results are isolated under `results/doh_check/<run>/`. See raw.csv, summary.csv
and metadata.json. Keep incomplete or flagged runs for diagnosis. A clean
one-worker batch should show one TCP open per fresh query, one TCP open per
reused batch and one HTTP/2 response per successful query. A reconnect or a
failure triggers review. Latency percentiles cover successful requests.
Completion includes failures. QPS uses the complete batch duration.

For each round and connection mode, calculate the TCP option effect as
100 × (1 − median_on / median_off). Separately, at each fixed TCP option,
calculate the reuse effect as 100 × (1 − median_reused / median_fresh).
Report variation across rounds. A timing difference alone cannot establish
the exact packet or ACK sequence.

## Applying a policy to regular measurements

With EDNS_DOH_TCP unset or set to default, measured requests use the original
project code. Set it to off or on for the controlled client implementation.
Both explicit settings use the same client code and verify the option on each
new socket. Client TLS verification, the localhost hostname, explicit bootstrap
address and HTTP/2 remain enabled. Each fresh timer includes client creation
and close. A reused client is created per worker and initiates its connection
on demand. Records include the policy for DoH in the raw data, summary and
metadata. Preflight and smoke requests retain the standard client.

```bash
EDNS_DOH_TCP=on python -m edns_analyzer.cli concurrency --config config/fixture-single.yaml --protocols doh --connection-mode reused --count 100
```

For GUI runs, prefix the worker in its own terminal with the same choice
as the dashboard in its terminal. Stop previous instances before restarting.
These are process-local settings. No global TCP setting changes.

```bash
EDNS_DOH_TCP=on python -m edns_analyzer.lab_worker
EDNS_DOH_TCP=on bash scripts/start_dashboard.sh
```

Keep results from different policies separate when using dashboard filters.
The GUI has no new controls. The controlled client uses private transport
interfaces verified with dnspython 2.9.2 and httpx2 2.18.1. Retest after
dependency upgrades. The TCP option applies only to the DoH client leg.
