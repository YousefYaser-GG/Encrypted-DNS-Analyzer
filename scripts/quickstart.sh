#!/usr/bin/env bash
# One command to add the new application to an existing Ubuntu project and test it.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .venv/bin/activate ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -e '.[all]'
python -m pytest
python -m edns_analyzer.cli smoke --config config/default.yaml
python -m edns_analyzer.cli concurrency --config config/default.yaml --count 20
cat <<'BANNER'

====================================================
  DNS Analyzer: code tests and live query run complete
  Launch dashboard: source .venv/bin/activate && streamlit run dashboard.py
  Open from Windows: http://localhost:8501
  Other experiment instructions: docs/experiments.md
====================================================
BANNER
