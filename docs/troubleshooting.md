# Troubleshooting and operating safely

| Symptom | Likely cause | Check / correction |
| --- | --- | --- |
| `CERTIFICATE_VERIFY_FAILED` | Client does not trust the lab cert, wrong TLS hostname | Confirm `certs/server.crt` exists, SAN includes `localhost`, and it matches AdGuard's active key. The runner intentionally does **not** disable verification. |
| Do53 works, encrypted protocols fail | Missing HTTPS/DoT/DoQ listener or cert policy mismatch | `sudo ss -lntup \| grep -E ':(1053\|8443\|8853)'` and AdGuard Protocols settings. |
| `No module named dns` | Wrong Python/virtual environment | `source .venv/bin/activate && python -m pip install -e '.[all]'` |
| DoH error about HTTP/2 | Missing `httpx`/`h2` | Install project dependencies; DoH/2 is deliberately forced. |
| DoQ missing `aioquic` | QUIC extra not installed | `python -m pip install 'dnspython[doq]'` |
| WSL NetEm refuses operation | Kernel/capability lacks network scheduler support | Use native Ubuntu or Ubuntu VM; keep baseline and concurrency results, never mislabel an unshaped run. |
| `Permission denied` on `results/` | Prior execution with root created folders | `sudo chown -R "$USER":"$USER" results` |
| Lab smoke works on host but not in namespace | Relay not running / bootstrap routing | `bash scripts/lab.sh status`; start relay; check HTTPS `bootstrap_address` in lab YAML. |
| Correct DNS server returns NXDOMAIN for `alpha.lab.test` | AdGuard still points to public upstream | Start fixture server on 15353 and set AdGuard test upstream to `127.0.0.1:15353`. |
| Dashboard blank | No measured raw results yet | Run `edns concurrency` and refresh. Chart generation does not create fake data. |
| Port 53 conflict | systemd-resolved already listening in WSL | Keep the existing AdGuard on port 1053. **Do not disable system DNS**. |

## WSL, Docker and Windows

Docker is **not required**. The tool operates with an existing Ubuntu WSL2 environment and native binaries. It never needs to alter the Windows DNS setting or to delete/reinstall WSL.

## Security and reproducibility

- Never commit `certs/server.key`, any `.pem`, credentials or `.env` files.
- Do not expose the local test resolver to the internet by binding to `0.0.0.0` unintentionally.
- Only run NetEm scripts with the dedicated `edns-*` interfaces created by this repository.
- For any presentation, copy **reviewed** real results to a release attachment separately if you want to publish them. The Git repository ignores `results/` by default because raw logs can contain machine identifiers.
- If experiments fail, preserve errors and show limitations rather than producing invented performance claims.
