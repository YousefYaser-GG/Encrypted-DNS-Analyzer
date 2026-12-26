#!/usr/bin/env bash
# Safe, isolated Linux NetEm research suite. AdGuard Home and host DNS untouched.
# Never shape the host lo, eth0 or any Windows interface.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
CACHE=${EDNS_CACHE_MODE:-existing}
CONNECTION=${EDNS_CONNECTION_MODE:-fresh}
case "$CACHE" in existing|cold|warm|both) ;; *) echo 'Invalid cache policy' >&2; exit 2 ;; esac
case "$CONNECTION" in fresh|reused|both) ;; *) echo 'Invalid connection policy' >&2; exit 2 ;; esac
if [[ "$CACHE" == existing && "$CONNECTION" == both ]]; then
  echo 'Select cold, warm or both for paired connections' >&2; exit 2
fi
if [[ "$CACHE" != existing && "${EDNS_LAB_CONFIG:-config/lab-controlled.yaml}" != config/lab-controlled.yaml ]]; then
  echo 'Cache measurement requires the controlled fixture' >&2; exit 2
fi
echo "Cache policy: $CACHE | Connection policy: $CONNECTION"
if [[ "$CACHE" != existing && ! "${EDNS_COUNT:-10}" =~ ^(5|10|20|30)$ ]]; then
  echo 'Controlled cache count must be 5, 10, 20 or 30' >&2; exit 2
fi
PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || { echo 'ERROR: missing .venv/bin/python'; exit 2; }
CONFIG=${EDNS_LAB_CONFIG:-config/lab-controlled.yaml}
COUNT=${EDNS_COUNT:-10}
MODE=${EDNS_MODE:-full}
SCENARIO=${EDNS_SCENARIO:-}
RTT=${EDNS_RTT_MS:-}
LOSS=${EDNS_LOSS_PCT:-}
[[ "$CONFIG" == 'config/lab-controlled.yaml' || "$CONFIG" == 'config/lab.yaml' ]] || {
  echo 'ERROR: only approved local lab configs may be used' >&2; exit 2;
}
[[ "$COUNT" =~ ^[0-9]+$ ]] && (( COUNT >= 1 && COUNT <= 100 )) || {
  echo 'ERROR: EDNS_COUNT must be between 1 and 100' >&2; exit 2;
}

PLAN_ARGS=(--mode "$MODE")

case "$MODE" in
  full)
    ;;
  preset)
    PLAN_ARGS+=(--scenario "$SCENARIO")
    ;;
  custom)
    PLAN_ARGS+=(--rtt "$RTT" --loss "$LOSS")
    ;;
  *)
    echo 'ERROR: invalid network mode' >&2
    exit 2
    ;;
esac

if ! PLAN=$("$PY" -m edns_analyzer.network_plan "${PLAN_ARGS[@]}"); then
  echo 'ERROR: network execution plan rejected' >&2
  exit 2
fi

if [[ -z "$PLAN" ]]; then
  echo 'ERROR: empty network execution plan' >&2
  exit 2
fi

echo "Network mode: $MODE"
echo 'Validated execution plan:'
printf '%s\n' "$PLAN"

if [[ "${EDNS_PLAN_ONLY:-0}" == "1" ]]; then
  exit 0
fi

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
  local module=edns_analyzer.cli
  if [[ "$1" == network && "${EDNS_CACHE_MODE:-existing}" != existing ]]; then
    module=edns_analyzer.cache_lab
  fi
  # Forward the lab settings after sudo and runuser reset the environment.
  sudo ip netns exec edns-client runuser -u "$USER_NAME" -- \
    env "EDNS_SUITE_ID=${SUITE_ID:-}" "EDNS_NETWORK_MODE=${EDNS_MODE:-full}" \
        "EDNS_HOST_QDISC=${HOST_QDISC:-}" "EDNS_JOB_ID=${EDNS_JOB_ID:-}" \
        "EDNS_DOH_TCP=${EDNS_DOH_TCP:-default}" \
        "$PY" -m "$module" "$@"
}

check_dns() {
  local addr="$1"
  local where="$2"
  local port="$3"
  local result
  if [[ "$where" == 'namespace' ]]; then
    result=$(sudo ip netns exec edns-client dig +time=4 +tries=1 +short @"$addr" -p "$port" alpha.lab.test A 2>&1) || true
  else
    result=$(dig +time=4 +tries=1 +short @"$addr" -p "$port" alpha.lab.test A 2>&1) || true
  fi
  echo "DNS preflight [$where -> $addr:$port]: ${result:-NO RESPONSE}"
  [[ "$result" == *'198.51.100.42'* ]]
}

if [[ "$CONFIG" == 'config/lab-controlled.yaml' ]]; then
  echo 'Preflight A / local deterministic DNS source:'
  check_dns 127.0.0.1 host 1053 || {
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
  check_dns 10.77.0.1 host 11053 || {
    echo 'ERROR: UDP relay cannot reach local AdGuard from host. Check relay startup and WSL firewall; no scenario measured.' >&2
    exit 5
  }
  echo 'Preflight C / client namespace -> lab relay:'
  check_dns 10.77.0.1 namespace 11053 || {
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
echo "Measured suite: $SUITE_ID"
# Keep stdin available to terminal prompts. Children must not read the rest of the plan.
while IFS=' ' read -r name rtt loss <&3; do
  if [[ "$rtt" =~ ^-?0([.]0+)?$ && "$loss" =~ ^-?0([.]0+)?$ ]]; then
    bash scripts/lab.sh off
  else
    bash scripts/lab.sh shape "$rtt" "$loss"
  fi
  printf '\n========== %s (added RTT=%sms, loss=%s%% each direction) ==========\n' "$name" "$rtt" "$loss"
  # The client namespace cannot see the host veth. Read this side on the host.
  HOST_QDISC=$(LC_ALL=C tc qdisc show dev edns-host) || {
    echo 'ERROR: unable to inspect edns-host' >&2
    exit 8
  }
  flags=(--scenario "$name" --added-rtt-ms "$rtt" --loss-pct "$loss" --count "$COUNT"
         --connection-mode "${EDNS_CONNECTION_MODE:-fresh}")
  if [[ "${EDNS_CACHE_MODE:-existing}" == existing ]]; then
    run_ns network --config "$CONFIG" "${flags[@]}" --workers 1 --output results
  else
    run_ns network "${flags[@]}" --cache-mode "$EDNS_CACHE_MODE"
  fi
  bash scripts/lab.sh off
done 3<<< "$PLAN"
echo 'Real network scenarios completed. Explore saved results from the GUI.'
