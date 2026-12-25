# Clickable experiment cards — GUI navigation update

Replace only the files shipped in this ZIP (GUI + navigation tests and docs). **Do not delete or overwrite** `edns_analyzer/`, `certs/`, `.venv/`, `tools/`, `config/`, `results/`, or your own settings.

1. Copy `Encrypted_DNS_Overview_Clickable_Experiments_v5.zip` to `~/Encrypted-DNS-Analyzer` using Windows Explorer.
2. Inside Ubuntu:

   ```bash
   cd ~/Encrypted-DNS-Analyzer
   python3 -m zipfile -e Encrypted_DNS_Overview_Clickable_Experiments_v5.zip .
   source .venv/bin/activate
   python -m pytest -q
   ```
3. In the terminal running Streamlit, press `Ctrl+C`, then restart:

   ```bash
   python -m streamlit run dashboard.py
   ```
4. Visit `http://localhost:8501`; click an Overview experiment card. It will open the corresponding experiment directly. Experiment 03 has a button to **Live Lab**; Experiments 01/02 show terminal commands with safety precautions.

For setup and reproducible experiments, see `docs/NAVIGATION_AND_EXPERIMENTS.md` and `docs/experiments.md`.
