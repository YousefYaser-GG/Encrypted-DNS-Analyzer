# Visual Update v3 — Encrypted DNS Performance & Reliability Analyzer

This update adds a professional vector architecture diagram and improves the
real-data comparison charts. It does NOT change DNS server configuration,
certificates, raw measurements, or the experiment implementations.

## Which existing files change?

- REPLACE `README.md` — illustrated architecture, updated project tree / docs.
- REPLACE `pyproject.toml` — GUI package included; a single dependency source.
- REPLACE `.gitignore` — Windows Zone.Identifier cleanup patterns.
- REPLACE `docs/architecture.md` — technical illustration instead of ASCII art.
- REPLACE `gui/charts.py` — polished grouped bars and continuous real-data lines
  (no dot-only plots or invented values).
- REPLACE `gui/pages/overview.py` — optional architecture illustration in GUI.
- REPLACE `gui/README.md` — matching GUI documentation.
- ADD `docs/assets/system_architecture.png` — image shown in GitHub README.
- ADD `docs/assets/system_architecture.svg` — editable vector illustration.

## Files you wanted to remove

- `requirements.txt` was redundant (contained only `-e .[all]`), since
  `pyproject.toml` defines all dependencies. It is omitted from full release.
- `LICENSE` is optional for running code. It is omitted from this release at
  your request; without it, GitHub viewers do NOT automatically receive
  permission to redistribute or modify the project. Add a license later if
  you plan to accept community contributions.

## Apply to an existing WSL project

1. Copy `Encrypted_DNS_Visual_Upgrade_v3.zip` into your existing
   `~/Encrypted-DNS-Analyzer/` directory (use `explorer.exe .`).
2. In Ubuntu, run:

   cd ~/Encrypted-DNS-Analyzer
   python3 -m zipfile -e Encrypted_DNS_Visual_Upgrade_v3.zip .
   rm -f requirements.txt LICENSE
   source .venv/bin/activate
   python -m pytest -q
   bash scripts/start_dashboard.sh

3. Open http://localhost:8501 in Windows.

The existing `.venv`, `tools/AdGuardHome`, `certs/`, `config/`, `results/`,
and measurement data must be preserved. The update never removes them.

For first-time installations, use `Encrypted_DNS_Analyzer_Complete_v3.zip`
and follow README.md. No data or benchmark findings are pre-generated.
