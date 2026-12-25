# Animated Lab GUI — Safe Overlay Update

This update changes **only Streamlit GUI files**. It does not modify the DNS client, AdGuard configuration, TLS certificate, private key, result files, or benchmark engine.

## Changes

- `gui/animation.py` — new responsive black-and-white network-flow visualization with a restrained mint-green animated data path, with accessible reduced-motion support.
- `gui/pages/overview.py` — replaces the static architecture image section with a responsive animated pipeline.
- `gui/pages/live_lab.py` — streams real CLI output to on-screen progress; each protocol becomes PASS/FAIL only when the actual test reports it. Displays explicit timeout diagnostics.
- `tests/test_animation.py` — new tests for flow output and real-output parsing.

## Apply to your EXISTING project

1. Put `Encrypted_DNS_Animated_Lab_GUI_Update.zip` inside `~/Encrypted-DNS-Analyzer` (use `explorer.exe .` to copy from Windows).
2. Stop Streamlit with Ctrl+C in its terminal (leave AdGuard Home running).
3. From Ubuntu run:

```bash
cd ~/Encrypted-DNS-Analyzer
python3 -m zipfile -e Encrypted_DNS_Animated_Lab_GUI_Update.zip .
source .venv/bin/activate
python -m pytest -q
python -m streamlit run dashboard.py
```

Then visit http://localhost:8501, refresh browser, and open **Overview** / **Live Lab**.

## DNS timeouts are NOT fixed by an animation

If every protocol takes about 5 seconds and times out, check the DNS service and upstream **before** launching a costly benchmark:

```bash
sudo ss -lntup | grep -E ':(1053|8443|8853)\b'
dig @127.0.0.1 -p 1053 example.com A +time=3 +tries=1
```

- If nothing is listening, start the existing AdGuard Home service, without reinstalling anything.
- If ports listen but `dig` times out, open AdGuard Home > Settings > DNS and inspect **Upstream DNS servers** and Query Log. If the upstream is `127.0.0.1:15353`, you must start the local fixture server before querying; otherwise use a working upstream for the *functional* smoke test.
- If direct `dig` succeeds but the GUI still fails, run `python -m edns_analyzer.cli smoke --config config/default.yaml` and inspect ports, endpoints and certificate paths in `config/default.yaml`.
- For scientifically valid benchmarks, use the controlled fixture configuration and verify its cache/upstream policy.

The moving green packet marks are illustrative only. The code does not use fake DNS results.

The local DNS service may be listening while its *upstream* is still unreachable: this explains why a transport can establish TLS yet later time out awaiting a DNS response.

The visual motion is illustrative only. Real PASS/FAIL statuses are derived from CLI output. No measurements or packet captures are fabricated by this update.
