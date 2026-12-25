# Live demonstration playbook

The live demo should focus on **actual working software**, not the number of tools installed.

## Preparation

- Keep the local AdGuard Home process running and confirm its four ports.
- Open the Streamlit dashboard at `http://localhost:8501`.
- Have one completed recorded run of the experiment that you can show, plus raw CSV and metadata.
- Do a fresh smoke test just before the demo; do not assume yesterday's network configuration is still active.
- Avoid sharing passwords, TLS private keys, public IPs, student accounts, or machine-identifying logs.

## Short live demo

1. **Architecture (30s):** Four DNS transports, same query workload and backend, verified TLS identity.
2. **Transport smoke test (40s):** Run `edns smoke --config config/default.yaml`. Show `PASS` results; interpret RCODE and answer validity.
3. **Concurrency (60s):** Run `edns concurrency --config config/default.yaml --count 10`; show saved output and P95/success plots.
4. **Network experiment (60s):** Open results from a previously completed `run_network_suite.sh`; show NetEm configuration and normal versus delay/loss charts.
5. **Software comparison (45s):** If a second verified resolver is available, demonstrate one pair of identical transport queries and compare the saved runs.
6. **Limitations (30s):** WSL virtualization, fresh connection policy, client-observed throughput, deterministic fixture.

## Interpreting a result properly

Say: “Under this **specific configured** loss and delay condition, the observed **median latency** for protocol X was Y ms. Its **completion rate** was Z%. The result includes client handshake overhead and the local relay. We cannot claim that the same ranking holds on public mobile networks.”

Do not read an old `report.html` as if it came from the current live run. The run ID and environment metadata identify when and how it was produced.
