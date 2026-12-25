#!/usr/bin/env bash
# Safe, isolated Linux NetEm research suite. AdGuard Home and host DNS untouched.
# Never shape the host lo, eth0 or any Windows interface.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || { echo 'ERROR: missing .venv/bin/python'; exit 2; }
CONFIG=${EDNS_LAB_CONFIG:-config/lab-controlled.yaml}
COUNT=${EDNS_COUNT:-10}
[[ "$CONFIG" == 'config/lab-controlled.yaml' || "$CONFIG" == 'config/lab.yaml' ]] || {
  echo 'ERROR: only approved local lab configs may be used' >&2; exit 2;
}
[[ "$COUNT" =~ ^[0-9]+$ ]] && (( COUNT >= 1 && COUNT <= 100 )) || {
  echo 'ERROR: EDNS_COUNT must be between 1 and 100' >&2; exit 2;
}
USER_NAME=${SUDO_USER:-${USER}}
RELAY_PID=''
cleanup() {
  bash scripts/lab.sh off || true
  if [[ -n "$RELAY_PID" ]]; then kill "$RELAY_PID" 2>/dev/null || true; wait "$RELAY_PID" 2>/dev/null || true; fi
  # Individual result files are deliberately written by the unprivileged user.
  echo 'Network cleanup finished; no host DNS configuration was changed.'
}
trap cleanup EXIT

run_ns() {
  sudo ip netns exec edns-client runuser -u "$USER_NAME" -- \
    "$PY" -m edns_analyzer.cli "$@"
}

check_dns() {
  local addr="$1"
  local where="$2"
  local result
  if [[ "$where" == 'namespace' ]]; then
    result=$(sudo ip netns exec edns-client dig +time=4 +tries=1 +short @"$addr" -p 1053 alpha.lab.test A 2>&1) || true
  else
    result=$(dig +time=4 +tries=1 +short @"$addr" -p 1053 alpha.lab.test A 2>&1) || true
  fi
  echo "DNS preflight [$where -> $addr:1053]: ${result:-NO RESPONSE}"
  [[ "$result" == *'198.51.100.42'* ]]
}

if [[ "$CONFIG" == 'config/lab-controlled.yaml' ]]; then
  echo 'Preflight A / local deterministic DNS source:'
  check_dns 127.0.0.1 host || {
    echo 'ERROR: Host AdGuard does not answer alpha.lab.test. Keep fixture running on 15353 and configure AdGuard lab.test upstream.' >&2
    exit 3
  }
fi

bash scripts/lab.sh up
bash scripts/lab.sh off  # clear any stale impairment before the initial baseline
"$PY" -u -m edns_analyzer.relay --listen 10.77.0.1 --upstream 127.0.0.1 &
RELAY_PID=$!
sleep 1
kill -0 "$RELAY_PID" 2>/dev/null || { echo 'ERROR: relay process died; inspect its startup log' >&2; exit 4; }
if [[ "$CONFIG" == 'config/lab-controlled.yaml' ]]; then
  echo 'Preflight B / direct host -> lab relay:'
  check_dns 10.77.0.1 host || {
    echo 'ERROR: UDP relay cannot reach local AdGuard from host. Check relay startup and WSL firewall; no scenario measured.' >&2
    exit 5
  }
  echo 'Preflight C / client namespace -> lab relay:'
  check_dns 10.77.0.1 namespace || {
    echo 'ERROR: namespace packets cannot reach DNS relay. Check veth route/WSL kernel. No scenario measured.' >&2
    echo 'Diagnostics: bash scripts/lab.sh status; sudo ip netns exec edns-client ip route' >&2
    exit 6
  }
fi

echo 'Preflight D / verified TLS and four DNS transport answers THROUGH namespace:'
if ! run_ns smoke --config "$CONFIG"; then
  echo 'ERROR: isolated-path protocol preflight failed. No network results collected.' >&2
  echo 'The local four-protocol smoke may still pass; this points to relay/namespace, not the core DNS server.' >&2
  exit 7
fi

SUITE_ID="network_$(date -u +%Y%m%dT%H%M%SZ)_$$"
export EDNS_SUITE_ID="$SUITE_ID"
echo "Measured suite: $SUITE_ID"
for record in 'normal 0 0' 'delay_50 50 0' 'delay_100 100 0' 'loss_1 0 1' 'loss_3 0 3' 'combined_100ms_3pct 100 3'; do
  read -r name rtt loss <<< "$record"
  if [[ "$rtt" == '0' && "$loss" == '0' ]]; then
    bash scripts/lab.sh off
  else
    bash scripts/lab.sh shape "$rtt" "$loss"
  fi
  printf '\n========== %s (added RTT=%sms, loss=%s%% each direction) ==========\n' "$name" "$rtt" "$loss"
  # Avoid writing a run directory with an unmeasured impairment.
  run_ns network --config "$CONFIG" --scenario "$name" --count "$COUNT" --workers 1 --output results
  bash scripts/lab.sh off
 done
 echo 'Real network scenarios completed. Explore saved results from the GUI.'
