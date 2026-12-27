# Encrypted DNS Analyzer

How much time does encryption add to a DNS lookup? The answer depends on which connection the client uses, whether the resolver already knows the answer, and how much traffic is competing for resources. This project measures those effects for **Do53 (UDP), DoT (TLS), DoH (HTTP/2) and DoQ (QUIC)**.

[Explore the results online](https://yousefyaser-gg.github.io/Encrypted-DNS-Analyzer/) · [Download the offline viewer](https://github.com/YousefYaser-GG/Encrypted-DNS-Analyzer/releases/download/v2.0.0/Open_DNS_Analyzer.html) · [Get the source ZIP](https://github.com/YousefYaser-GG/Encrypted-DNS-Analyzer/archive/refs/tags/v2.0.0.zip) · [Release notes](docs/releases/v2.0.0.md)

**بالعربي** افتح [النتائج التفاعلية](https://yousefyaser-gg.github.io/Encrypted-DNS-Analyzer/) واختر العربية. تقدر تستعرض التجارب الأربع وتنزّل الجداول من غير تثبيت. [دليل التشغيل](EASY_START.md)

![Streamlit dashboard with the four experiment choices and a 40-query sample run](docs/images/dashboard.png)

## Choose how to use the project

| Goal | First step | Requirements |
|---|---|---|
| Inspect recorded results | Open the online viewer or double-click `Open_DNS_Analyzer.html` after downloading it. Choose a tab, adjust the filters, and download the displayed CSV. | Browser with JavaScript. The downloaded file works offline. |
| Open the dashboard on Windows | Extract the source ZIP into a writable folder and double-click `Start_Dashboard.cmd`. | Python 3.12 recommended. The first setup downloads packages. |
| Open the dashboard on Linux, WSL or macOS | Extract the source ZIP, open a terminal in the project folder and run `python3 start_dashboard.py`. | Python with venv support and internet for the first setup. |
| Collect new measurements | Set up the [local lab](#run-the-local-lab) and verify the resolver. | Ubuntu or WSL2, local DNS services and a test certificate. |

The launcher prints a local address starting at `http://127.0.0.1:8501`. Leave that terminal open. Use **Ctrl+C** to stop it. If you already activated the project environment, run `python start_dashboard.py --current-env`. Add `--no-browser` to open the printed address yourself.

The launcher imports missing run folders from `sample_results/` and preserves existing folders. Use `--no-samples` to skip that step. The nine original samples cover the first three experiment families. The bilingual HTML viewer includes a separate, fixed selection from all four studies. New measurements stay on your machine.

## Four experiments

| Study | Question | What to hold fixed |
|---|---|---|
| 01 · Network conditions | How do delay and packet loss affect completion and latency? | Resolver, cache policy, transport and connection mode. NetEm adds half the requested RTT each way and applies loss independently in each direction. |
| 02 · Server comparison | How do AdGuard Home and dnsproxy respond to the same workload? | Fixture, query count, verified cache state and connection mode. |
| 03 · Concurrent queries | How do response times and completed queries per second change at 1, 5, 10 and 20 workers? | Resolver, workload, timeout, number of attempts and round. Count the connectionless UDP reference once. |
| 04 · DoH optimization | What changes when the same HTTP/2 client switches TCP_NODELAY off and on? | Worker count, connection policy, HTTP/2 implementation and workload. Inspect TCP opens alongside responses. |

### A measured example

In the local DoH load study, the effect of TCP_NODELAY varied with concurrency. The table reports the **mean of four batch medians**, in milliseconds, with 100 measured queries per batch. It covers three of the eight comparisons in the viewer.

| Workers | Connection | Off (ms) | On (ms) | Median reduction |
|---:|---|---:|---:|---:|
| 1 | Reused | 44.497 | 1.032 | 97.68% |
| 20 | Reused | 47.055 | 26.704 | 43.25% |
| 20 | Fresh | 72.087 | 67.514 | 6.34% |

At 20 workers with fresh connections, average P95 stayed close to 89 ms in both settings. A lower median alone would miss that result. All 6,400 measured requests in this run succeeded. The measurements describe this local client and resolver. They do not establish the cause of every delay or predict performance on other networks.

![Offline viewer showing 20 workers and reused DoH connections, with latency, P95 and throughput](docs/images/recorded-doh.png)

### Reading the evidence

- **Cache and connection state are independent.** A warm resolver can answer a lookup sent over a new connection. Check the cache verification counts before comparing batches.
- **Success and latency use different denominators.** Completion includes all attempts. Latency percentiles use successful queries. A timed-out query still counts as a failure.
- **Fresh** includes transport setup. **Reused** can move that cost outside the timing of a single query. Check batch elapsed time and observed throughput. Client processing contributes to both.
- **DoH default** in the matched study has an unspecified socket setting. Use Experiment 04 for an explicit off/on comparison. The matched view selects complete, validated runs and cannot estimate failure rates from discarded runs.
- **Reproducibility** depends on resolver configuration, package versions, host scheduling and network conditions. Record these with the run ID. Repeat measurements before generalizing.

## Run the local lab

Follow the [fresh installation guide](docs/fresh-install.md) for the server binaries, forwarding and local TLS setup. Work from the project root in Ubuntu or WSL2. The network suite expects the environment at `.venv`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[all]'
python -m pytest
bash scripts/healthcheck.sh
```

**1. Start the fixture.** Keep this process running in its own terminal.

```bash
python -m edns_analyzer.fixture_server --bind 127.0.0.1 --port 15353
```

**2. Start the configured AdGuard Home instance.** Forward the `lab.test` zone to `127.0.0.1:15353`. The controlled profile expects DNS on 1053, DoT and DoQ on 8853, and DoH on 8443. Use the local localhost certificate and keep verification enabled. In a second terminal, activate the environment and check all four responses.

```bash
source .venv/bin/activate
dig +short @127.0.0.1 -p 1053 alpha.lab.test A
python -m edns_analyzer.cli smoke --config config/fixture-single.yaml
```

Expect `198.51.100.42` and four PASS lines. Resolve any failures before benchmarking.

**3. Start only the services your experiment needs.** Activate `.venv` in each terminal. Leave each required process running separately.

| Purpose | Command |
|---|---|
| Resolver comparisons with caching enabled | `EDNS_DNSPROXY_CACHE=1 bash scripts/start_dnsproxy.sh` |
| Network conditions on the isolated lab interfaces | `python -m edns_analyzer.lab_worker` |
| Dashboard using this environment | `python start_dashboard.py --current-env` |

Run the worker and dashboard as your normal user. Enter any required sudo password only in the worker terminal. The lab uses a dedicated pair of virtual interfaces. Inspect them with `bash scripts/lab.sh status`.

**4. Collect measurements.** Choose one experiment in the dashboard, or run these commands one at a time with other benchmarks idle.

```bash
python -m edns_analyzer.matched --count 100 --rounds 4
python -m edns_analyzer.compare_doh --count 100 --rounds 4
python scripts/check_doh_load.py --count 100
```

Use **Results Explorer** to inspect saved runs. The standard run directory contains `raw.csv`, `summary.csv`, `metadata.json` and an offline report. Cache and DoH studies use their own subdirectories under `results/`. Keep raw results, local server configurations, private keys and packet captures out of the public site.

## Guides

[Dashboard](docs/dashboard-guide.md) · [Network setup](docs/dynamic-network.md) · [Cache and connections](docs/cache-and-connections.md) · [Matched evaluation](docs/final-evaluation.md) · [DoH measurement](docs/doh-tcp.md) · [Research basis](docs/research_basis.md) · [Startup troubleshooting](EASY_START.md)

This is an academic benchmarking project. No open-source license is included in this release.
