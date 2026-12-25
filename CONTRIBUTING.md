# Contributing

Contributions and experiment replication reports are welcome.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
ruff check edns_analyzer tests
```

Prefer changes that include executable tests and do not introduce fake benchmark numbers. Never alter the user's system DNS configuration in an install script. Real workload logs should be uploaded only after a privacy review.

## Source control hygiene

- Do not commit TLS private keys, real host certificates, passwords, `.env`, or credentials.
- Do not commit virtual environments, downloaded resolver binaries, or packet captures.
- Preserve original raw measurement data; regenerate plots from CSV whenever possible.
- When comparing protocols, disclose client connection reuse, cache state, DNS upstream and NetEm interface/direction.
