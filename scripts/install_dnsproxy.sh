#!/usr/bin/env bash
# Download the official dnsproxy Linux amd64 release after inspecting GitHub asset metadata.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v jq >/dev/null || { echo 'Install jq first: sudo apt install jq'; exit 1; }
mkdir -p tools/dnsproxy
metadata=$(curl -fLsS 'https://api.github.com/repos/AdguardTeam/dnsproxy/releases/latest')
url=$(printf '%s' "$metadata" | jq -r '[.assets[].browser_download_url | select(test("linux.*amd64|linux.*x86_64"; "i")) | select(test("\\.tar\\.gz$|\\.tgz$"))][0] // empty')
if [[ -z "$url" ]]; then
  echo 'Release asset pattern changed. Download the linux amd64 tarball manually from:'
  echo 'https://github.com/AdguardTeam/dnsproxy/releases/latest'
  exit 1
fi
printf 'Official release asset: %s\n' "$url"
curl -fLsS "$url" -o tools/dnsproxy/dnsproxy.tar.gz
tar -xzf tools/dnsproxy/dnsproxy.tar.gz -C tools/dnsproxy
binary=$(find tools/dnsproxy -type f -name dnsproxy -print -quit)
[[ -n "$binary" ]] || { echo 'dnsproxy binary not found in official archive'; exit 2; }
chmod +x "$binary"
printf 'dnsproxy binary: %s\n' "$binary"
"$binary" --help | head -15
