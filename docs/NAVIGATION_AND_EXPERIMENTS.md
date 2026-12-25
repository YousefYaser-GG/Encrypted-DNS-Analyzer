# Experiment navigation and execution

The **three cards on Overview are clickable**. They open **Experiments**, selecting the corresponding experiment directly. Click a card to view its own runs, plots, and recorded-query replay.

| Card | Selected experiment | Where the actual experiment is started |
|---|---|---|
| 01 — Network conditions | Experiment 01: network | Ubuntu Terminal (isolated network namespace + NetEm) |
| 02 — Server comparison | Experiment 02: servers | Ubuntu Terminal (requires a second working resolver + controlled fixture) |
| 03 — Concurrent queries | Experiment 03: concurrency | Live Lab → Run measured concurrency experiment |

**A clicked card opens an experiment view; it never claims to launch a Linux root-level test automatically.** The result panels show only observed runs saved under `results/`.

## Experiment 03 — run now (AdGuard Home already operational)

1. Open **Overview → 03 Concurrent queries**.
2. Use **Open Live Lab to run Experiment 03**.
3. Run **four-protocol smoke test** and confirm four PASS results.
4. Select 10 queries per protocol per level, then **Run measured concurrency experiment**.
5. Go back to **Experiments → 03**. Select saved run to see **1 / 5 / 10 / 20 worker** plots and replay.

10 queries per protocol at each worker level produce `4 protocols × 4 worker levels × 10 queries = 160 attempts`, unless a run fails before logging all attempts. A failed batch remains a failed batch. Repeat measurements; do not generalize from one 20-worker run.

## Experiment 01 — delay / packet-loss (controlled Ubuntu lab)

1. Start the local DNS fixture in a separate Ubuntu terminal:

   ```bash
   cd ~/Encrypted-DNS-Analyzer
   source .venv/bin/activate
   python -m edns_analyzer.fixture_server --bind 127.0.0.1 --port 15353
   ```
2. In the **test** AdGuard Home's **Settings → DNS**, set the **upstream** to `127.0.0.1:15353`. Hold cache and filtering settings consistent for the test. Do **not** change Windows/Ubuntu system DNS.
3. Confirm `dig @127.0.0.1 -p 15353 alpha.lab.test A` returns `198.51.100.42` and `python -m edns_analyzer.cli smoke --config config/fixture-single.yaml` reports four passes.
4. In another terminal:

   ```bash
   cd ~/Encrypted-DNS-Analyzer
   source .venv/bin/activate
   EDNS_LAB_CONFIG=config/lab-controlled.yaml EDNS_COUNT=12 bash scripts/run_network_suite.sh
   ```

   The script tests `normal`, `delay_50`, `delay_100`, `loss_1`, `loss_3`, `combined_100ms_3pct` inside a dedicated veth / namespace path, cleans shaping on exit, and stores real observations in `results/`.
5. Open **Overview → 01 Network conditions** to see results and replay.

**WSL2 limitation:** NetEm requires Linux kernel support. If namespace or `tc netem` fails, that scenario did **not** run. Use a suitable native Ubuntu/VM environment. Do not apply qdiscs to WSL `eth0`, `lo`, or your Windows network.

## Experiment 02 — DNS server implementations

1. Keep the same local fixture upstream running as for Experiment 01. Configure AdGuard Home to use it. Match TLS identity, filtering and caching policy between the two servers.
2. Download the second official resolver implementation:

   ```bash
   cd ~/Encrypted-DNS-Analyzer
   bash scripts/install_dnsproxy.sh
   ```
3. In a separate terminal, keep it running:

   ```bash
   cd ~/Encrypted-DNS-Analyzer
   bash scripts/start_dnsproxy.sh
   ```
4. Validate both servers and start the measured comparison in another terminal:

   ```bash
   source .venv/bin/activate
   python -m edns_analyzer.cli smoke --config config/controlled.yaml --server adguard
   python -m edns_analyzer.cli smoke --config config/controlled.yaml --server dnsproxy
   python -m edns_analyzer.cli servers --config config/controlled.yaml --count 30
   ```
5. Open **Overview → 02 Server comparison** to view the two-server results and replay.

**Research integrity:** This compares **AdGuard Home and dnsproxy**, which is an adaptation of the reviewed server-implementation paper, not a replication of BIND/CoreDNS/Technitium. If the second server fails to start or its CLI flags change, follow `docs/experiments.md` and investigate; do not record failed setup as a completed comparison.

## Saved measurements

Each completed run gets a timestamped subdirectory under `results/`, with `raw.csv`, `summary.csv`, `metadata.json`, `report.html` and generated charts. **Results Explorer** allows review and downloads. All replay paths are illustrative animations of these recorded queries, not packet-by-packet captures.
