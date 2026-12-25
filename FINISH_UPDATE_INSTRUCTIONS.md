# Finish Update — GUI Run Buttons + Real NetEm Preflight

This is an **overlay patch** for the existing `Encrypted-DNS-Analyzer` v5 project, not a clean installation. It preserves `certs/`, `.venv/`, `tools/AdGuardHome/`, `tools/dnsproxy/` and `results/`.

## Install on Ubuntu (WSL 2)

1. Copy `Encrypted_DNS_Final_Lab_GUI_Update_v6.zip` into `~/Encrypted-DNS-Analyzer/` using Windows Explorer (`explorer.exe .`).
2. From Ubuntu:

```bash
cd ~/Encrypted-DNS-Analyzer
python3 -m zipfile -e Encrypted_DNS_Final_Lab_GUI_Update_v6.zip .
source .venv/bin/activate
python -m pip install -e '.[all]'
python -m pytest -q
```

3. Stop the old Streamlit process (`Ctrl+C` in its terminal). Restart:

```bash
bash scripts/start_dashboard.sh
```

4. For Experiment 01 only, also start the local terminal worker (without `sudo`):

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m edns_analyzer.lab_worker
```

See `docs/GUI_EXECUTION.md` for detailed preflight and GUI instructions.

## What changed

- Added **Run** buttons for all three independent experiments (01 uses the worker for isolated Linux `sudo` operations; 02/03 run directly as the GUI user).
- Added eight-server/protocol preflight for Experiment 02 and four-protocol preflight for Experiment 03.
- Fixed per-group completion percent in the Server Comparison chart; 10/10 always displays as 100%, not 25%.
- Selects the newest saved run automatically for 02/03; adds per-run results and replay in their own experiment pages.
- Network lab now checks host fixture, host relay, namespace relay, then TLS smoke **before** recording any impairment scenario. A failed preflight stops immediately rather than creating bogus measurements.
- Added `suite_id` for grouping six independent NetEm scenarios without mixing old runs.
- Added unit tests for real result math and privileged-worker input restriction.

**This update does not promise that the old WSL network relay issue is fixed on every machine.** It tells you which precise network stage fails, so the issue can be repaired instead of repeating an all-failure run. If NetEm or veth networking is unavailable in your WSL kernel, use a native Ubuntu VM for Experiment 01.
