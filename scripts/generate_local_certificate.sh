#!/usr/bin/env bash
# Local testing ONLY. Create an explicitly trusted self-signed localhost cert.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p certs
if [[ -e certs/server.crt || -e certs/server.key ]]; then
  echo 'Refusing to overwrite existing TLS identity.'
  echo 'Use the files already present or back them up manually first.'
  exit 2
fi
openssl req -x509 -newkey rsa:2048 -sha256 -nodes -days 90 \
  -keyout certs/server.key -out certs/server.crt \
  -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' \
  -addext 'basicConstraints=critical,CA:FALSE'
chmod 600 certs/server.key
printf 'Local test cert generated: %s\n' "$(pwd)/certs/server.crt"
echo 'Never upload the private key. Never disable certificate verification in tests.'
