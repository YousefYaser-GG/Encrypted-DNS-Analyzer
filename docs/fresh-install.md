# Fresh installation — Ubuntu / Linux

These instructions apply to a clean Linux clone and deliberately **do not** install Docker or override system DNS.

## Requirements

- Linux x86_64 / WSL2 with Python 3.11+, `openssl`, `git`, `curl`, `iproute2`, `dnsutils`.
- Admin/root permission is needed once during AdGuard Home's first-run setup, and for isolated network namespaces / NetEm.
- The WSL kernel must support namespaces, veth and NetEm to execute controlled network-delay/loss experiments. If not, a native Linux VM is recommended.

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv git curl dnsutils iproute2 openssl jq
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[all]'
bash scripts/generate_local_certificate.sh
bash scripts/download_adguard.sh
```

**Never run the certificate generator if you already have working private keys; the script will refuse to overwrite them.**

## AdGuard Home initial setup

```bash
cd tools/AdGuardHome
sudo ./AdGuardHome
```

From Windows on WSL2 or from a local Linux browser, open `http://localhost:3000`, then complete the setup wizard:

- Admin UI listening address: `127.0.0.1`, port **3001**.
- Plain DNS listening address: `127.0.0.1`, port **1053**.
- Keep system DNS unchanged and do not bind an unauthenticated public resolver to `0.0.0.0`.
- Create a unique admin password; never save it in repository files.
- In **Settings → Protocols → Encrypted DNS**, specify the certificate and key at `certs/server.crt` and `certs/server.key` using their absolute Linux paths. Use TLS hostname `localhost`.
- Set HTTPS **8443/TCP**, DoT **8853/TCP**, DoQ **8853/UDP**. Preserve Plain DNS.
- A self-signed trust warning is normal in a local-only lab. The clients are explicitly configured to trust the local certificate. Do not disable certificate validation for benchmarks.

Then run (from the repository root):

```bash
source .venv/bin/activate
edns smoke --config config/default.yaml
```

Expect four passes. Do not proceed to timing experiments until all four transports work.

## On subsequent launches

Start AdGuard Home from the project tools directory again if no service is installed. The CLI and dashboard can run in separate Ubuntu terminal windows.

## Fully controlled upstream / second server / netem

Continue to [the three experiment procedures](experiments.md).
