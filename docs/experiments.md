# Experimental protocol — run the three experiment families

These commands assume the project lives at `~/Encrypted-DNS-Analyzer`, with an existing working AdGuard Home at `127.0.0.1` (ports 1053/8443/8853) and local certificate `certs/server.crt`.

## First: verify all four transports

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m pip install -e '.[all]'
edns smoke --config config/default.yaml
```

Expected: four `PASS` lines. If any fail, do not run benchmarks yet. Check [troubleshooting](troubleshooting.md).

## Recommended local DNS fixture — control the upstream

Stop interpreting public `example.com` results as fully controlled benchmarks. Instead start a **real UDP DNS service** that returns fixed A records for `alpha.lab.test`, `beta.lab.test`, `gamma.lab.test`.

In a **second Ubuntu terminal**:

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m edns_analyzer.fixture_server --bind 127.0.0.1 --port 15353
```

Verify that the fixture itself works:

```bash
dig @127.0.0.1 -p 15353 alpha.lab.test A
# ANSWER should include 198.51.100.42 (RFC 5737 TEST-NET-2)
```

Then in AdGuard Home (web UI): **Settings → DNS → Upstream DNS servers**: use only `127.0.0.1:15353` for the controlled workload. Disable filtering, DNS cache (or document equivalent fixed controls), and upstream fallback / optimistic caching for this experiment. **Do not change the system-level DNS configuration**. Take screenshots of configuration.

> This is a manual step by design: server configuration should never be silently rewritten by the benchmark runner. Your original general-public upstream configuration can be restored after experiments.

Use `config/controlled.yaml` only when the second server is also up; for a one-server fixture test change `query_names` and `expected_ipv4` in a local copy of `config/default.yaml` (or use the provided `config/fixture-single.yaml`).

```bash
edns smoke --config config/fixture-single.yaml
```

## Experiment 03 — Concurrent DNS workloads (fastest to run)

```bash
edns concurrency --config config/fixture-single.yaml --count 30
```

For each protocol and worker count (`1, 5, 10, 20`), the runner performs **30 individual DNS queries** and records responses, per-request E2E latency, error types and batch wall duration. `--count` is fixed across worker levels to isolate changes in concurrency.

Generated artifacts:

```text
results/concurrency_<timestamp>/
  raw.csv
  summary.csv
  metadata.json
  report.html
  charts/latency.png
  charts/p95.png
  charts/success_rate.png
  charts/qps.png
```

**Interpretation:** Observed queries/second includes client-side TLS and QUIC connection setup; do not call this the resolver's theoretical maximum QPS. Every query is intentionally a new transaction. No connection reuse is claimed.

## Experiment 01 — Network delay and packet loss

This uses **Linux namespaces + a dedicated virtual Ethernet pair** so that you do not shape the host loopback or Windows network. It includes a TCP/UDP relay because the existing AdGuard Home is bound only to `127.0.0.1`.

Test prerequisites:

```bash
sudo apt install -y iproute2 util-linux
ip -V
tc -V
sudo ip netns list
```

Run an automated suite:

```bash
# Existing general-public DNS upstream mode (less controlled):
bash scripts/run_network_suite.sh

# Stronger lab result after pointing AdGuard to local fixture upstream:
EDNS_LAB_CONFIG=config/lab-controlled.yaml EDNS_COUNT=30 bash scripts/run_network_suite.sh
```

What the script does:

1. Creates `edns-client` namespace and `edns-ns` ↔ `edns-host` virtual pair.
2. Starts a local TCP/UDP relay at `10.77.0.1`; existing AdGuard stays bound to loopback.
3. Runs all four transport smoke checks **from inside the namespace**. If one fails, aborts: no misleading results.
4. Runs the actual query measurements under:
   - `normal`: no added RTT or packet loss.
   - `delay_50`: ~50 ms added round-trip delay on the veth pair.
   - `delay_100`: ~100 ms added round-trip delay.
   - `loss_1`: 1% independent configured loss on *each direction*.
   - `loss_3`: 3% per direction.
   - `combined_100ms_3pct`: both settings together.
5. Writes raw data and offline charts to `results/` and clears NetEm on exit.

Verify actual shaping yourself:

```bash
bash scripts/lab.sh status
```

**Restrictions:** WSL2 can lack the required `sch_netem` kernel feature/capability. If `tc qdisc` reports `Operation not supported` or `RTNETLINK answers: Operation not permitted`, the scenario **was not performed**. Use a normal Ubuntu VM/native Linux with NetEm support instead of pretending a scenario label means a real delay.

After running:

```bash
bash scripts/lab.sh down
```

The lab script does not touch `eth0` or `lo`, and does not change `/etc/resolv.conf`.

## Experiment 02 — Second DNS server implementation

This experiment is scientifically meaningful only if both servers point to the same fixture upstream and have the same relevant cache/filter settings.

In terminal A, run the fixture upstream as above.

In terminal B, download the official **dnsproxy** binary. This requires internet access:

```bash
bash scripts/install_dnsproxy.sh
```

In terminal B, start it with local-only addresses and separate ports:

```bash
bash scripts/start_dnsproxy.sh
```

It uses:

| Server | Do53 | DoH/2 | DoT | DoQ |
| --- | --- | --- | --- | --- |
| AdGuard Home | 127.0.0.1:1053 UDP | :8443 TCP | :8853 TCP | :8853 UDP |
| dnsproxy | 127.0.0.1:1153 UDP | :9443 TCP | :9853 TCP | :9853 UDP |

Both use the same `certs/server.crt` / `certs/server.key` files. **Do not upload the key to GitHub.** Test the two profiles:

```bash
edns smoke --config config/controlled.yaml --server adguard
edns smoke --config config/controlled.yaml --server dnsproxy
edns servers --config config/controlled.yaml --count 30
```

> If dnsproxy's latest release changes CLI flags or the expected archive format, check `tools/dnsproxy/... --help` and its official README rather than changing the security policy or making up data.

**Research integrity note:** This is AdGuard Home versus dnsproxy, **not** the BIND/CoreDNS/Technitium combination from the reference paper. Document it as an adaptation, not exact replication. The two implementations may share internal libraries; discuss this limitation.

## View and export results

```bash
streamlit run dashboard.py
```

Open **http://localhost:8501**. Or double-click any generated `report.html`; it works offline with its corresponding `charts/` folder.

## Measurement controls and reporting checklist

- Keep the same query list, A-record type and server upstream in matched comparisons.
- Keep TLS certificate verification enabled; record whether system CA or explicit local cert was used.
- Disable or explicitly fix DNS resolver cache and client caches.
- Re-run benchmarks multiple times if your schedule allows; include times and source metadata.
- Distinguish **per-request latency** from upstream resolver processing time.
- State that failed requests have no *successful* latency, but do contribute to failure rate.
- Distinguish **DNS response payload bytes** from **encrypted on-the-wire overhead**.
- Interpret P95 using the nearest-rank definition documented in `metrics.py`.
- Disclose WSL2 virtualization limitations, relay effects, and uncertainty.
- Compare observed trends to sources, not conclusions cherry-picked from single queries.

## Optional: capture real encrypted transport overhead

The raw benchmark records **DNS message payload length**, not actual encrypted packet overhead. For a link-level measurement, capture the dedicated veth link while a lab run is executing:

```bash
sudo apt install -y tcpdump tshark
bash scripts/lab.sh up
# Terminal A:
bash scripts/capture_lab.sh
# Terminal B: run the namespace benchmark with the relay already running.
# Stop packet capture with Ctrl+C after the run.
python -m edns_analyzer.pcap_metrics results/captures/<actual-file>.pcap
```

The optional parser classifies captured frames by transport port and reports **captured frame bytes** and frame count, not a magically inferred per-query TLS overhead. Divide by a controlled number of completed queries and identify whether both directions, initial handshake, and errors are included.
