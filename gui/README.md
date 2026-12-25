# User Interface · Monochrome Edition

A clean black/white Streamlit dashboard for **Encrypted DNS Performance & Reliability Analyzer**.

## Pages

- **Overview** — Research pipeline diagram, three experiment suites, live measurement summary.
- **Experiments** — Actual result comparisons across network conditions, DNS server implementations, and concurrency.
- **Live Lab** — Four-protocol health check and bounded concurrency benchmarking using the existing CLI.
- **Results Explorer** — Saved raw observations, configuration provenance, CSV and HTML report downloads.

## Design

- White paper-like workspace, near-black navigation, graphite text and pale grey borders.
- Protocol series use separate grayscale values AND distinct line patterns/symbols.
- Charts use **measured data only**. No placeholder values or made-up plots.
- Two or more recorded worker levels produce connected observed lines. A single measured level produces bars instead of a meaningless dot.
- The architecture is a clean vector graphic (SVG source; PNG for broad browser compatibility) under `docs/assets/`.

## Run

From the project root on Ubuntu:

```bash
source .venv/bin/activate
bash scripts/start_dashboard.sh
```

Open `http://localhost:8501`, choose **Live Lab**, run the four-protocol check and then **Run concurrency experiment**. Open **Experiments → Concurrent queries** to see real curves. First ensure the local resolver is running and the certificate exists at `certs/server.crt`.

## Scope of GUI update

This visual patch does not modify `edns_analyzer/`, experiment scripts, server settings, certificates, or saved results. It does not implement network-conditions or resolver-comparison setup automatically; those require the separate testbed setup documented in `docs/experiments.md`.


## Running new measurements

Each experiment has a separate `Run` action in **Experiments**.
The Server Comparison and Concurrency experiments execute directly in the GUI after preflight.
The NetEm Network Conditions experiment uses a local-only terminal worker (sudo is never collected by the browser).
See [`docs/GUI_EXECUTION.md`](../docs/GUI_EXECUTION.md).
