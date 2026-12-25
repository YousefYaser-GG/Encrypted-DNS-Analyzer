#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .venv/bin/activate ]]; then
  echo 'ERROR: Missing .venv; create environment with python3 -m venv .venv' >&2
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate
if ! python -m streamlit --version >/dev/null 2>&1; then
  echo "Missing Streamlit. Install: python -m pip install -e '.[all]'" >&2
  exit 1
fi
exec python -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501
