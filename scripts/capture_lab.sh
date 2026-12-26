#!/usr/bin/env bash
# Optional wire overhead packet capture on the dedicated virtual lab link.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v tcpdump >/dev/null || { echo 'Install tcpdump: sudo apt install tcpdump'; exit 2; }
ip link show edns-host >/dev/null || { echo 'Lab interface missing. Run bash scripts/lab.sh up'; exit 2; }
mkdir -p results/captures
OUTPUT="results/captures/edns_$(date -u +%Y%m%dT%H%M%SZ).pcap"
echo "Capturing ONLY lab veth traffic: $OUTPUT"
echo 'Stop with Ctrl+C after running your experiment in another terminal.'
exec sudo tcpdump -i edns-host -s 0 -U -w "$OUTPUT" \
  '(udp port 11053 or udp port 18853 or tcp port 18853 or tcp port 18443)'
