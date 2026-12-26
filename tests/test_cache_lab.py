"""Offline validation for the controlled cache and connection comparisons."""
import json
import time

import dns.message
import dns.rcode
import pandas as pd
import pytest

from edns_analyzer import cache_lab as lab, cache_observer as observer, lab_worker
from edns_analyzer.fixture_server import answer_wire
from gui.experiment_controls import run_cli


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setattr(observer, "DIRECTORY", tmp_path / "counts")
    return lab.load_config(lab.ROOT / "config/controlled.yaml")


def ask(name):
    return dns.message.from_wire(answer_wire(dns.message.make_query(name, "A").to_wire()))


def test_only_registered_names_are_served_and_counted(config):
    with observer.workload(5) as (names, snapshot):
        assert not any(snapshot().values())
        assert ask(names[0].upper()).answer[0][0].address == "198.51.100.42"
        ask(names[0])
        assert snapshot()[names[0]] == 2 and snapshot()[names[1]] == 0
        assert ask(names[0][:-3] + "xyz").rcode() == dns.rcode.NXDOMAIN
    assert ask(names[0]).rcode() == dns.rcode.NXDOMAIN
    assert not list(observer.DIRECTORY.iterdir())


def test_legacy_modes_and_explicit_policies():
    old = dict(experiment="network", count=5, id="abc")
    assert lab_worker.normalize_job(old) == old
    env = lab_worker.network_environment(dict(old, cache_mode="both", connection_mode="both"))
    assert env["EDNS_CONNECTION_MODE"] == env["EDNS_CACHE_MODE"] == "both"
    assert len(list(lab.combinations("both"))) == 7
    assert list(lab.combinations("both")).count(("do53", "connectionless")) == 1


@pytest.mark.parametrize("cache,mode", [("other", "fresh"), ("cold", "bad"),
                                         ("existing", "both"), (False, "fresh")])
def test_bad_jobs(cache, mode):
    with pytest.raises(ValueError):
        lab_worker.normalize_job(dict(experiment="network", count=10, id="abc",
                                      cache_mode=cache, connection_mode=mode))


def test_reject_arbitrary_cache_command():
    with pytest.raises(ValueError):
        run_cli(["cache", "--server", "adguard", "--count", "5", "--output", "anything"])


def fake_batches(monkeypatch, caching=True, one_failure=False):
    seen = set()

    def fake(cfg, *, experiment, scenario, servers, protocols, count, workers):
        out = []
        for i, name in enumerate(cfg.query_names):
            first = name not in seen
            if not caching or first:
                assert ask(name).answer
            seen.add(name)
            out.append(dict(experiment=experiment, scenario=scenario, workers=workers,
                            connection_mode=cfg.connection_mode, protocol=protocols[0],
                            query=name, server=servers[0], response_dns_wire_bytes=80,
                            success=not (one_failure and not first and i == 0),
                            latency_ms=10 if first else 2, scenario_elapsed_seconds=1))
        return out

    monkeypatch.setattr(lab, "batch", fake)
    monkeypatch.setattr(lab, "preflight", lambda *args: None)


def test_cache_off_excludes_repeat_and_keeps_failures(config, monkeypatch):
    fake_batches(monkeypatch, caching=False, one_failure=True)
    data = lab.measure(config, "adguard", "dot", "fresh", 5, "both", "servers", "baseline")
    frame = lab.aggregates(pd.DataFrame(data))
    assert list(frame.verified) == [True, False]
    assert frame.iloc[1].success_rate_pct == 80
    assert lab.differences(frame).empty


def test_matched_differences_no_cross_protocol_pooling(config, monkeypatch, tmp_path):
    fake_batches(monkeypatch)
    saved = lab.run(config, ["adguard", "dnsproxy"], 5, "both", "both", output=tmp_path)
    raw = pd.read_csv(saved / "raw.csv")
    assert len(raw) == 140
    assert raw["query"].nunique() == 70
    delta = pd.read_csv(saved / "differences.csv")
    assert len(delta) == 40
    assert (delta.loc[delta.cache_request == "warm - cold", "delta_median_latency_ms"] == -8).all()
    assert len(delta.loc[delta.connection_policy == "reused - fresh"]) == 12
    assert len(delta.loc[delta.server == "dnsproxy - adguard"]) == 14


def test_network_verification_and_excluded_priming(config, tmp_path, monkeypatch):
    fake_batches(monkeypatch)
    cfg = lab.load_config(lab.ROOT / "config/lab-controlled.yaml")
    monkeypatch.setenv("EDNS_SUITE_ID", "network_20261226T000000Z_123")
    monkeypatch.setattr(lab, "verify_path", lambda profile: {"checked": profile})
    saved = lab.run(cfg, ["adguard"], 5, "warm", "fresh",
                    network=lab.create_custom(75, 2.5), output=tmp_path)
    meta = json.loads((saved / "metadata.json").read_text())
    assert meta["network_verification"]["checked"]["added_rtt_ms"] == 75
    assert meta["excluded_primes"] == meta["measured_attempts"] == 20
    assert set(pd.read_csv(saved / "raw.csv").cache_request) == {"warm"}
    assert set(pd.read_csv(saved / "priming.csv").cache_request) == {"prime"}
    with pytest.raises(ValueError, match="relay"):
        lab.run(config, ["adguard"], 5, "both", "fresh",
                network=lab.PRESETS["normal"], output=tmp_path)


def test_controls_queue_both_policies(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    for key in ("STATE", "HEARTBEAT", "STATUS", "REQUEST", "LOG"):
        monkeypatch.setattr(lab_worker, key, tmp_path if key == "STATE" else tmp_path / key)
    lab_worker.atomic_json(lab_worker.HEARTBEAT, {"timestamp": time.time()})
    app = AppTest.from_string("from gui.network_lab import network_controls\nnetwork_controls()",
                              default_timeout=20).run()
    app.selectbox(key="net_cache").set_value("both").run()
    app.selectbox(key="net_connection_both").set_value("both").run()
    lab_worker.atomic_json(lab_worker.HEARTBEAT, {"timestamp": time.time()})
    app.button(key="run_network").click().run()
    assert not app.exception
    request = lab_worker.read_json(lab_worker.REQUEST)
    assert request["cache_mode"] == request["connection_mode"] == "both"


def test_cached_view(config, monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest

    fake_batches(monkeypatch)
    lab.run(config, ["adguard"], 5, "both", "fresh", output=tmp_path)
    src = ("from pathlib import Path\nfrom gui.cache_lab import recorded\n"
           f"recorded('servers', Path({str(tmp_path)!r}))")
    page = AppTest.from_string(src, default_timeout=20).run()
    assert not page.exception and len(page.dataframe[-1].value) == 8


def test_shaped_launcher_forwards_controlled_options(tmp_path):
    import os
    import subprocess
    import sys

    text = (lab.ROOT / "scripts/run_network_suite.sh").read_text()
    command = text[text.index("run_ns() {"):].split("\n}", 1)[0] + "\n}\n"
    command = command.replace('sudo ip netns exec edns-client runuser -u "$USER_NAME" --',
                              "env -i")
    assert "sudo " not in "\n".join(x for x in command.splitlines()
                                   if not x.strip().startswith("#"))
    loop = text[text.index('SUITE_ID="network_'):]
    plan = loop.split('3<<< "$', 1)[1].split('"', 1)[0]
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/lab.sh").write_text("exit 0\n")
    recorder = tmp_path / "collect.py"
    recorder.write_text(f"#!{sys.executable}\nimport json,sys\n"
                        "print(json.dumps(sys.argv[1:]), file=open('args', 'w'))\n")
    recorder.chmod(0o700)
    env = {k: v for k, v in os.environ.items() if not k.startswith("EDNS_")}
    env.update(EDNS_CONNECTION_MODE="both", EDNS_CACHE_MODE="both", EDNS_MODE="custom")
    env[plan] = "custom 75 2.5"
    harness = ('set -euo pipefail\nPY="$PWD/collect.py"\nCONFIG=config/lab-controlled.yaml\n'
               'COUNT=5\nUSER_NAME=local\ntc() { echo snapshot; }\n' + command + loop)
    subprocess.run(["bash", "-c", harness], cwd=tmp_path, check=True, env=env, timeout=10)
    args = json.loads((tmp_path / "args").read_text())
    assert args[:3] == ["-m", "edns_analyzer.cache_lab", "network"]
    assert args[args.index("--cache-mode")+1] == args[args.index("--connection-mode")+1] == "both"
    assert args[args.index("--loss-pct")+1] == "2.5"
