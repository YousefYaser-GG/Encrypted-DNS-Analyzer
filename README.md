# Encrypted DNS Performance & Reliability Analyzer

<!-- dns-easy-start -->
## Open the results

Choose **Code → Download ZIP** on the branch containing this guide. Extract the ZIP before opening files.

| Goal | How to start |
|---|---|
| Explore four recorded experiments | Double-click **Open_DNS_Analyzer.html**. Works offline in English and Arabic without Python, WSL or DNS services. |
| Run the Streamlit dashboard on Windows | Install Python 3.12 and double-click **Start_Dashboard.cmd**. First launch needs internet. |
| Run Streamlit on macOS, Linux or WSL | With Python 3.12 installed, run `python3 start_dashboard.py`. |
| Run new measurements | Follow the lab setup below on Ubuntu or WSL2 with local DNS services. |

[Setup and troubleshooting in English and Arabic](EASY_START.md)

<!-- /dns-easy-start -->


**A reproducible Linux benchmarking toolkit for DNS over UDP (Do53), DNS over TLS (DoT), DNS over HTTPS/2 (DoH), and DNS over QUIC (DoQ).**

Measure DNS transport behavior across changing network conditions, resolver implementations, and concurrent request loads. All result plots and summaries are generated from observed queries; no benchmark results are hard-coded or simulated.

> **Stage:** Implemented measurement framework and experiment automation. The end-to-end results depend on your live DNS servers and Linux network support. No unrun experiment is represented as completed.

## Live dashboard: run each experiment separately

**Overview** has three clickable experiment cards. In **Experiments**, each suite has a working **Run** button, results view and saved-query Replay. Server Comparison and Concurrency run as the normal Python user. The **Network Conditions** run requires a local-only terminal worker for isolated NetEm/sudo access; see [GUI execution guide](docs/GUI_EXECUTION.md). Streamlit is **never run as root**. The GUI reports actual measurements only and does not synthesize DNS responses or packet traces.

**Quick start:** `bash scripts/start_dashboard.sh` (after activating `.venv` / installing dependencies). The app is bound to localhost (`127.0.0.1:8501`) so benchmarking controls are not exposed over the LAN. For a controlled study, start the DNS fixture and both resolvers as described in [experiment methodology](docs/experiments.md).

## What is inside?

| Experiment | Research question | Implementation |
| :--- | :--- | :--- |
| **01 · Network conditions** | How do RTT and packet loss affect DNS completion and latency? | Dedicated Linux network namespace + veth + NetEm + QUIC-capable TCP/UDP relay |
| **02 · Resolver implementations** | How much do different resolver programs change DNS performance? | AdGuard Home versus dnsproxy, same local fixture upstream and TLS identity |
| **03 · Concurrent load** | What happens to latency, completion, and client-observed throughput as workers increase? | Threaded per-transport batch runner with recorded individual requests |

These experiments are **inspired by**, not identical replications of, three peer-reviewed studies. See [research basis](docs/research_basis.md) and [experiment protocol](docs/experiments.md).

### Features

- Real DNS transactions over **Do53, DoT, DoH/2, DoQ** using `dnspython`.
- TLS verification with a local trust certificate. **No `verify=False` shortcuts**.
- Correct response validation: response question, DNS RCODE, answers, optional expected test IP.
- Per-request timing, error classification, success/failure, answer count and DNS payload size.
- Per-batch **median**, **nearest-rank P95**, **success percentage**, and **client-observed QPS**.
- Repeatable, configurable workloads and randomized order with a recorded seed.
- Result bundles with `raw.csv`, `summary.csv`, `metadata.json`, `report.html`, `charts/*.png`.
- Modular four-page Streamlit GUI (`gui/`): overview, experimental comparisons, live lab, and raw-data explorer.
- Safe in-app buttons for four-protocol smoke tests and controlled-count concurrency measurements.
- Separate local DNS fixture upstream to avoid external-recursive and cache interference.
- Unit and integration tests; GitHub Actions CI; safe defaults for credentials and generated data.

## Architecture

![Encrypted DNS system architecture](docs/assets/system_architecture.png)

*Editable vector source: [system_architecture.svg](docs/assets/system_architecture.svg).*

For Experiment 02, a second DNS server (`dnsproxy`) runs on different loopback ports and uses the **same local fixture upstream**.

## Quick start — existing Ubuntu installation

The following assumes that AdGuard Home already serves DNS on `127.0.0.1`, with
Do53 `1053/UDP`, DoT `8853/TCP`, DoH/2 `8443/TCP`, DoQ `8853/UDP` and that
`certs/server.crt` already exists. Dependencies are defined in `pyproject.toml` (no duplicate `requirements.txt` needed). The project does **not** install Docker or change the DNS configuration of Windows or Ubuntu.

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m pip install -e '.[all]'
python -m edns_analyzer.cli smoke --config config/default.yaml
python -m edns_analyzer.cli concurrency --config config/default.yaml --count 20
streamlit run dashboard.py
```

Open **http://localhost:8501** on Windows. The dashboard reads actual `results/*/raw.csv` files; it will show an empty-state message until experiments have run.

For a fully controlled 3-experiment benchmark, continue to [experiment setup](docs/experiments.md). For a new computer without AdGuard Home, use [fresh Linux installation](docs/fresh-install.md). For the command-based live demo, see [demo playbook](docs/demo.md).

### Before the controlled benchmark

1. Confirm all four transports pass the functional smoke test above.
2. Start the deterministic DNS fixture at `127.0.0.1:15353` and point the **test** DNS server's upstream to it; test against `alpha.lab.test`, not the public internet.
3. Disable DNS filtering and caches or document/control them explicitly.
4. Use a dedicated veth path for network shaping; **never apply `tc netem` to Windows, WSL `eth0`, or the host `lo`**.
5. Start the second DNS implementation and only then enable the two-server test configuration.

## File structure

```text
Encrypted-DNS-Analyzer/
├── README.md
├── pyproject.toml
├── dashboard.py           # GUI launcher
├── gui/
│   ├── app.py             # navigation and page composition
│   ├── theme.py           # dark styling
│   ├── data.py            # observed CSV and run metadata
│   ├── charts.py          # consistent plot formatting
│   └── pages/             # overview, experiments, live lab, results
├── config/
│   ├── default.yaml
│   ├── controlled.yaml
│   ├── lab.yaml
│   ├── lab-controlled.yaml
│   └── fixture-single.yaml
├── edns_analyzer/
│   ├── cli.py
│   ├── config.py
│   ├── transport.py
│   ├── runner.py
│   ├── metrics.py
│   ├── plots.py
│   ├── report.py
│   ├── relay.py
│   ├── fixture_server.py
│   └── pcap_metrics.py
├── scripts/
│   ├── lab.sh
│   ├── run_network_suite.sh
│   ├── install_dnsproxy.sh
│   ├── start_dnsproxy.sh
│   ├── run_all.sh
│   ├── quickstart.sh
│   ├── capture_lab.sh
│   ├── healthcheck.sh
│   ├── start_dashboard.sh
│   └── generate_local_certificate.sh
├── docs/
│   ├── architecture.md
│   ├── assets/system_architecture.png
│   ├── experiments.md
│   ├── research_basis.md
│   ├── demo.md
│   └── troubleshooting.md
├── tests/
├── results/           # Generated: not committed to Git
└── certs/             # Keep YOUR existing TLS files, never commit secrets
```

## Key methodology decisions

- **Configurable connection modes:** The Network, Server Comparison, and Concurrency CLI commands expose `--connection-mode {fresh,reused}`.
  - **Fresh:** Measures DNS transactions including new transport connection setup.
  - **Reused:** Allows persistent transport connections where supported.
  - Connection reuse and DNS cache state are separate experimental variables. Results should be interpreted according to the recorded connection policy.
- **Failures count:** Timeout, certificate error, refused connection, invalid DNS answers are recorded as failures. Latency distribution is computed **only over successful queries**, while success rate includes **all attempts**.
- **P95 definition:** nearest-rank 95th percentile of successful transaction latencies. See tests for reproducible edge cases.
- **QPS meaning:** `successful_queries / measured_batch_wall_seconds`. This is **client-observed, end-to-end throughput**, not an estimate of server's maximum QPS. It includes Python runtime and connection setup overhead.
- **DNS wire bytes ≠ network wire overhead:** We record encoded DNS response size, not QUIC/TLS/TCP packet sizes. For true wire overhead, capture an isolated lab link with `tcpdump` and analyse with Wireshark.
- **Network shaping:** scripts configure half the desired added RTT on each veth direction. Reported loss percentage is configured **independently on each direction**; end-to-end packet loss probability is not equal to that number.
- **Server comparison:** Only scientifically interpretable if both servers use the same upstream, cache policy, certificates and workload. AdGuard versus dnsproxy is a **methodological adaptation**, not an exact replication of BIND/CoreDNS/Technitium.

## Tests, development and publishing

```bash
python -m pytest
python -m compileall -q edns_analyzer dashboard.py
# Optional lint:
ruff check edns_analyzer tests
```

This repository deliberately excludes private keys, certificates, passwords, virtual environments, downloaded server binaries, packet captures, and unreviewed results. See [security and troubleshooting](docs/troubleshooting.md).

## Research and technical references

Read [docs/research_basis.md](docs/research_basis.md). Key technical tools: [dnspython](https://dnspython.readthedocs.io/en/stable/query.html), [NetEm](https://man7.org/linux/man-pages/man8/tc-netem.8.html), [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome), [dnsproxy](https://github.com/AdguardTeam/dnsproxy).

**Distribution note:** No open-source license is included. Add a license before inviting public reuse.

## Included benchmark samples

The repository includes nine selected measured runs in
`sample_results/`, covering all three experiment families.

To load these samples into the dashboard:

```bash
mkdir -p results
cp -rn sample_results/. results/
bash scripts/start_dashboard.sh
```

Original experimental measurements are preserved.
Machine-specific usernames and hostnames have been redacted.
These samples are illustrative and do not represent all runs.
