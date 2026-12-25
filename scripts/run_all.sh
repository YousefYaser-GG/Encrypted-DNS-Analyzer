#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PY="$(pwd)/.venv/bin/python"
[[ -x "$PY" ]] || { echo 'Install dependencies into .venv first'; exit 2; }
CONFIG=${EDNS_CONFIG:-config/default.yaml}
COUNT=${EDNS_COUNT:-20}
echo '=== Functional verification (all four transports) ==='
"$PY" -m edns_analyzer.cli smoke --config "$CONFIG"
echo '=== Experiment 3: concurrent load ==='
"$PY" -m edns_analyzer.cli concurrency --config "$CONFIG" --count "$COUNT"
echo '=== Experiment 2: resolver implementations ==='
if grep -q 'dnsproxy:' "$CONFIG" && "$PY" -c "from edns_analyzer.config import load_config; s=load_config('$CONFIG'); assert len(s.endpoints)>1" 2>/dev/null; then
  "$PY" -m edns_analyzer.cli servers --config "$CONFIG" --count "$COUNT"
else
  echo 'SKIPPED: enable and start a second real resolver; see docs/experiments.md'
fi
echo '=== Experiment 1: controlled network scenarios ==='
echo 'Requires isolated netns; run: bash scripts/run_network_suite.sh'
