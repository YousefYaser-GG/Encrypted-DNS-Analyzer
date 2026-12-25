# Interactive Replay Upgrade (English)

Adds a Cisco-inspired, looping, query-level replay to the existing Streamlit
interface. **Does not modify DNS server configurations, TLS certificates,
Python benchmarking engine or saved measurements.**

## Update an existing installation

1. Copy `Encrypted_DNS_Experiment_Replay_GUI_v4.zip` to the root of your existing
   `~/Encrypted-DNS-Analyzer` folder. **Do not delete your current project.**
2. Extract the ZIP **into that existing root**, allowing the GUI files to
   overwrite their previous versions.
3. Run:

```bash
cd ~/Encrypted-DNS-Analyzer
source .venv/bin/activate
python -m pytest -q
python -m streamlit run dashboard.py
```

If Streamlit was already running, stop only the Streamlit process with Ctrl+C
and restart it. Open `http://localhost:8501`.

## New usage

- Overview: select a saved measurement run and press **Play** to loop the replay.
- Experiments: three distinct sections: Network conditions, Server
  implementations and Concurrent queries. Each has its own recorded-run replay.
- Live Lab: replay the most recent saved concurrency run after executing it.
- Controls: Play, Pause, Stop, Restart, Step, speed, per-transport filter and
  Loop ON/OFF.

No recorded results? The Play control is disabled until you run an experiment.
This deliberately avoids fake data.

The motion is a logical DNS query and outcome illustration, **not** individual
packet tracking. Pressing Stop only stops playback, not an ongoing live
benchmark or the DNS server. See `docs/replay.md` for methodological notes.

## Files added or replaced

- NEW `gui/replay.py`
- UPDATED `gui/pages/overview.py`
- UPDATED `gui/pages/experiments.py`
- UPDATED `gui/pages/live_lab.py`
- UPDATED `gui/pages/data_explorer.py` (more readable metrics on small screens)
- NEW `tests/test_replay.py`
- NEW `docs/replay.md`

All other files are left alone.
