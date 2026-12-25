#!/usr/bin/env bash
# Download official Linux amd64 AdGuard Home; no system installation, service,
# resolver changes or automatic admin account creation are performed.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -m)" == x86_64 ]] || { echo 'This script supports x86_64 only'; exit 2; }
mkdir -p tools
if [[ -e tools/AdGuardHome/AdGuardHome ]]; then
  echo 'Existing AdGuard Home binary preserved (not overwriting)'; exit 0
fi
curl -fL --retry 3 -o tools/adguardhome.tar.gz \
  'https://static.adguard.com/adguardhome/release/AdGuardHome_linux_amd64.tar.gz'
tar -xzf tools/adguardhome.tar.gz -C tools/
echo 'Downloaded: tools/AdGuardHome/AdGuardHome'
echo 'Run first time with: cd tools/AdGuardHome && sudo ./AdGuardHome'
echo 'Follow docs/fresh-install.md for local-only port configuration.'
