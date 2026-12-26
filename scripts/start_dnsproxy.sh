#!/usr/bin/env bash
# Second independent resolver implementation, same fixture backend, separate ports.
set -euo pipefail
cd "$(dirname "$0")/.."
BINARY=$(find tools/dnsproxy -type f -name dnsproxy -print -quit)
[[ -n "$BINARY" ]] || { echo 'Run bash scripts/install_dnsproxy.sh first'; exit 2; }
[[ -s certs/server.crt && -s certs/server.key ]] || { echo 'Missing existing TLS files in certs/'; exit 2; }
cache_args=()
case "${EDNS_DNSPROXY_CACHE:-0}" in
  0) echo 'dnsproxy cache disabled' ;;
  1) cache_args=(--cache); echo 'dnsproxy cache enabled for this process' ;;
  *) echo 'EDNS_DNSPROXY_CACHE must be 0 or 1' >&2; exit 2 ;;
esac
echo 'Starting dnsproxy: Do53=1153, DoH=9443, DoT/DoQ=9853; upstream=local fixture 15353'
exec "$BINARY" "${cache_args[@]}" \
  --listen=127.0.0.1 --port=1153 \
  --https-port=9443 --tls-port=9853 --quic-port=9853 \
  --tls-crt="$(pwd)/certs/server.crt" \
  --tls-key="$(pwd)/certs/server.key" \
  --upstream=127.0.0.1:15353
