# Running all three experiments from the dashboard

**The GUI never synthesizes DNS measurements.** Every chart is backed by saved `results/*/raw.csv` observations. The flow animation is a query-level replay, not a packet-by-packet Wireshark capture.

## Launch

Keep **AdGuard Home**, **dnsproxy** and the **local DNS fixture** running in their own Ubuntu terminals. Your established local TLS certificates must remain in `certs/`, and private keys must never enter Git.

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m pip install -e '.[all]'
python -m pytest -q
bash scripts/start_dashboard.sh
```

Open `http://127.0.0.1:8501` on Windows. Select **Overview → an experiment card**, or use the **Experiments** sidebar page directly. Each experiment is independent and has a distinct `Run` button, results summary, protocol-level charts and recorded replay.

## Experiment 02 — Server comparison

Requires both servers and the fixture started first. This can be launched directly from **Experiments → 02**.

- Run a measured comparison with the `▶ Run Server Comparison` button.
- The application verifies **four protocols on EACH server** before measuring. If any fails, it does not start the benchmark.
- The eight (2 servers × 4 protocols) result groups use **successes / attempts in that group**. When all 80 requests succeed, each group must display 100% completion, NOT 25%.
- The selected run automatically updates to the new saved run after completion.
- Replay uses the saved `raw.csv` only.

A normal first run may have high variance; repeat on a stable environment and compare medians and P95. Fix or document differences in filtering and cache policies before making a causal comparison.

## Experiment 03 — Concurrent queries

Open **Experiments → 03**, choose the query count and workload, and click **Run Concurrent Queries**. The application verifies all four protocol transactions first. The four worker counts are 1, 5, 10, 20. The query count is the same at every worker level, per protocol.

If Do53 fails at 20 workers, inspect the recorded `error` fields and repeat the exact batch; do not state that UDP is inherently inferior on the basis of one WSL-based run.

## Experiment 01 — Network impairment / six scenarios

Linux NetEm requires privileges that must **not** be granted to the browser or Streamlit process. Therefore we provide a local-only terminal worker. **This is a one-time launch per session**, not a new manual shell command for each scenario.

Open a *separate Ubuntu terminal* and run:

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m edns_analyzer.lab_worker
```

Keep that terminal open. It may prompt for your Ubuntu `sudo` password **in the terminal**, not in the GUI. Back in **Experiments → 01**, click **Run Network Conditions**. The worker uses only the fixed approved `scripts/run_network_suite.sh` with `config/lab-controlled.yaml`; the GUI does not accept arbitrary shell arguments or target hosts.

The script checks in sequence:
1. The host AdGuard returns the correct fixture answer.
2. The host can query the veth relay at `10.77.0.1`.
3. The isolated namespace can query the veth relay.
4. The namespace can complete four DNS transports with verified TLS.

**If any preflight fails, no network-condition benchmark is marked complete.** The worker log in the app shows the failing stage. Use `bash scripts/lab.sh status` for interface checks; if WSL kernel networking prevents relay or NetEm, execute the same lab on a regular Linux VM. Do not claim the packet-loss experiment ran when it did not.

After successful preflight, six isolated network conditions run sequentially: normal, 50/100 ms added RTT, 1%/3% independently configured loss on each direction, and 100 ms RTT + 3% per-direction loss. A saved `suite_id` groups these independent scenario folders for visualization.

To turn off the network lab manually:

```bash
bash scripts/lab.sh off
bash scripts/lab.sh down
```

## Important differences

- **Run**: executes live queries and produces a new result folder.
- **Play**: replays saved observations and has no effect on the network, servers, or measurements.
- **Network worker**: operates under the normal Ubuntu user account and prompts for `sudo` only for the isolated namespace and shaping utilities.
- **DoH/2** and **DoQ** are distinct transports. The project does not measure DoH/3 unless specifically extended.
- **Completion** and **latency** reflect end-to-end client-measured transactions. No result is called a server maximum QPS.
