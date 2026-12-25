#!/usr/bin/env bash
# Read-only preflight for the current Ubuntu/WSL environment.
set -uo pipefail
cd "$(dirname "$0")/.."
echo '== Runtime =='
uname -a
python3 --version
if [[ -f .venv/bin/activate ]]; then echo 'OK: local Python venv'; else echo 'MISSING: .venv'; fi
for f in certs/server.crt certs/server.key; do
  if [[ -f "$f" ]]; then echo "OK: $f (local only)"; else echo "MISSING: $f"; fi
done
echo -e '\n== DNS listening ports =='
ss -lntup 2>/dev/null | grep -E ':(1053|8443|8853|3001)\b' || true
echo -e '\n== Linux lab support =='
command -v ip && command -v tc && command -v runuser || true
echo -e '\nNothing was changed by this script.'
