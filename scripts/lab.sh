#!/usr/bin/env bash
# Isolated netns + veth path. Does not reshape the host's lo, eth0, or DNS settings.
set -euo pipefail
NS=edns-client
HOST_DEV=edns-host
NS_DEV=edns-ns
HOST_IP=10.77.0.1
CLIENT_IP=10.77.0.2

usage() {
  echo 'Usage: bash scripts/lab.sh up|shape RTT_MS LOSS_PERCENT|off|status|down'
  exit 2
}
exists() { sudo ip netns list | grep -q "^${NS}\b"; }

case "${1:-}" in
  up)
    if exists; then echo 'Lab namespace already exists'; exit 0; fi
    sudo ip netns add "$NS"
    sudo ip link add "$HOST_DEV" type veth peer name "$NS_DEV"
    sudo ip link set "$NS_DEV" netns "$NS"
    sudo ip addr add "$HOST_IP/30" dev "$HOST_DEV"
    sudo ip link set "$HOST_DEV" up
    sudo ip netns exec "$NS" ip addr add "$CLIENT_IP/30" dev "$NS_DEV"
    sudo ip netns exec "$NS" ip link set lo up
    sudo ip netns exec "$NS" ip link set "$NS_DEV" up
    echo "Created isolated DNS path ${CLIENT_IP} <-> ${HOST_IP}"
    ;;
  shape)
    exists || { echo 'Run bash scripts/lab.sh up first'; exit 2; }
    rtt="${2:?Need target RTT in ms}"
    loss="${3:?Need packet loss percentage per direction}"
    [[ "$rtt" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo 'Invalid RTT'; exit 2; }
    [[ "$loss" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo 'Invalid loss'; exit 2; }
    python3 - "$loss" <<'PY'
import sys
n = float(sys.argv[1])
if not 0 <= n <= 100:
    raise SystemExit('Loss must be 0..100')
PY
    # NetEm changes only the dedicated veth devices. Each direction receives
    # half the desired *added* RTT, and the given per-direction loss probability.
    one_way=$(python3 - "$rtt" <<'PY'
import sys
print(float(sys.argv[1])/2)
PY
)
    sudo tc qdisc replace dev "$HOST_DEV" root netem delay "${one_way}ms" loss "${loss}%"
    sudo ip netns exec "$NS" tc qdisc replace dev "$NS_DEV" root netem delay "${one_way}ms" loss "${loss}%"
    echo "Applied added RTT ≈ ${rtt} ms; independent packet loss ${loss}% on EACH direction"
    sudo tc qdisc show dev "$HOST_DEV"
    sudo ip netns exec "$NS" tc qdisc show dev "$NS_DEV"
    ;;
  off)
    if exists; then
      sudo tc qdisc del dev "$HOST_DEV" root 2>/dev/null || true
      sudo ip netns exec "$NS" tc qdisc del dev "$NS_DEV" root 2>/dev/null || true
      # A label 'normal' must never conceal an uncleared NetEm impairment.
      if sudo tc qdisc show dev "$HOST_DEV" | grep -q netem || \
         sudo ip netns exec "$NS" tc qdisc show dev "$NS_DEV" | grep -q netem; then
        echo 'ERROR: NetEm is still active; refusing to report normal conditions.' >&2
        exit 1
      fi
    fi
    echo 'NetEm disabled on both lab interfaces'
    ;;
  status)
    echo '--- namespace ---'; sudo ip netns list
    echo '--- host lab interface ---'; ip addr show "$HOST_DEV" 2>/dev/null || true
    echo '--- host NetEm ---'; tc qdisc show dev "$HOST_DEV" 2>/dev/null || true
    echo '--- client NetEm ---'; sudo ip netns exec "$NS" tc qdisc show dev "$NS_DEV" 2>/dev/null || true
    ;;
  down)
    if exists; then
      sudo tc qdisc del dev "$HOST_DEV" root 2>/dev/null || true
      sudo ip netns exec "$NS" tc qdisc del dev "$NS_DEV" root 2>/dev/null || true
      sudo ip netns del "$NS"
      sudo ip link del "$HOST_DEV" 2>/dev/null || true
    fi
    echo 'Deleted isolated lab namespace and veth. Host DNS was not changed.'
    ;;
  *) usage;;
esac
