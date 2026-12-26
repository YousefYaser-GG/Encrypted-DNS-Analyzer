"""Offline checks. All fixture measurements and qdisc state stay under tmp_path."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import pytest
from edns_analyzer.config import load_config
from edns_analyzer.network_scenarios import PRESETS, create_custom
from gui.data import load_measurements

from edns_analyzer import cli, lab_worker, runner
from edns_analyzer.netem_check import check_direction, verify_path
from gui.network_lab import group_key, network_stats

ROOT = Path(__file__).resolve().parents[1]
OFF = "qdisc noqueue 0: root refcnt 2"
NET = "qdisc netem 8001: root refcnt 2 limit 1000"
CUSTOM = NET + " delay 37.5ms loss 2.5%"


@pytest.mark.parametrize(
    "line,rtt,loss",
    [
        (
            "qdisc netem 800a: root refcnt 21 limit 1000 delay 50ms loss 3% seed 654479452402108406",
            100,
            3,
        ),
        (NET + " loss 1% seed 2546094650569656221", 0, 1),
        (NET + " delay 25ms seed 8147659125571740791", 50, 0),
        (OFF, 0, 0),
        (CUSTOM, 75, 2.5),
        (NET + " delay 25ms", 50, 0),
        (NET + " loss 1%", 0, 1),
        (NET + " delay 50.0ms loss random 3%", 100, 3),
        (NET + " delay 500us", 1, 0),
        (NET + " delay 0.15s loss 10%", 300, 10),
    ],
)
def test_profile_readback(line, rtt, loss):
    record = check_direction(line, "edns-host", rtt, loss)
    assert record["delay_ms"] == pytest.approx(rtt / 2)
    assert record["loss_pct"] == pytest.approx(loss)


@pytest.mark.parametrize(
    "line,rtt,loss",
    [
        ("", 0, 0),
        ("unavailable", 0, 0),
        (NET, 0, 0),
        (OFF, 1, 0),
        (CUSTOM, 75, 2),
        (CUSTOM, 75, 0),
        (CUSTOM, 70, 2.5),
        (CUSTOM + " duplicate 10%", 75, 2.5),
        (OFF + "\n" + CUSTOM, 0, 0),
        (NET + " delay 25ms 2ms", 50, 0),
        (NET + " loss 1%", 0.0001, 1),
    ],
)
def test_reject_ambiguous_or_wrong_profile(line, rtt, loss):
    with pytest.raises(ValueError, match="edns-ns"):
        check_direction(line, "edns-ns", rtt, loss)


def fake_tc(tmp_path, monkeypatch, host, client, code=0):
    monkeypatch.setenv("EDNS_HOST_QDISC", host)
    monkeypatch.setenv("TEST_CLIENT", client)
    cmd = tmp_path / "tc"
    cmd.write_text(
        '#!/bin/sh\n[ "$*" = "qdisc show dev edns-ns" ] || exit 2\n'
        'echo "$TEST_CLIENT"\n' + f"exit {code}\n"
    )
    cmd.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])


@pytest.mark.parametrize(
    "host,client,code",
    [
        ("", CUSTOM, 0),
        (CUSTOM, CUSTOM, 1),
        (OFF, CUSTOM, 0),
        (CUSTOM, OFF, 0),
        (NET + " delay 75ms loss 2.5%", CUSTOM, 0),
    ],
)
def test_either_direction_can_block_save(tmp_path, monkeypatch, host, client, code):
    fake_tc(tmp_path, monkeypatch, host, client, code)
    out = tmp_path / "runs"
    settings = load_config(ROOT / "config/lab-controlled.yaml")
    with pytest.raises(ValueError):
        runner.run_suite(
            settings,
            "network",
            scenario="custom",
            added_rtt_ms=75,
            loss_pct=2.5,
            count=1,
            output_root=out,
        )
    assert not out.exists()


def test_zero_custom_needs_two_unshaped_interfaces(tmp_path, monkeypatch):
    fake_tc(tmp_path, monkeypatch, OFF, OFF)
    assert verify_path(create_custom(0, 0).to_metadata())["host"]["delay_ms"] == 0
    monkeypatch.setenv("TEST_CLIENT", CUSTOM)
    with pytest.raises(ValueError, match="edns-ns"):
        verify_path(PRESETS["normal"].to_metadata())


@pytest.mark.parametrize(
    "options,mode,fields",
    [
        ({}, "full", {}),
        ({"mode": "preset", "scenario": "delay_100"}, "preset", {"EDNS_SCENARIO": "delay_100"}),
        (
            {"mode": "custom", "added_rtt_ms": 75, "loss_pct": 2.5},
            "custom",
            {"EDNS_RTT_MS": "75", "EDNS_LOSS_PCT": "2.5"},
        ),
        (
            {"mode": "custom", "added_rtt_ms": 0, "loss_pct": 0},
            "custom",
            {"EDNS_RTT_MS": "0", "EDNS_LOSS_PCT": "0"},
        ),
    ],
)
def test_queue_to_worker(tmp_path, monkeypatch, options, mode, fields):
    for key in ("STATE", "HEARTBEAT", "STATUS", "REQUEST"):
        monkeypatch.setattr(lab_worker, key, tmp_path if key == "STATE" else tmp_path / key)
    lab_worker.atomic_json(lab_worker.HEARTBEAT, {"timestamp": time.time()})
    for var in (
        "EDNS_PLAN_ONLY",
        "EDNS_SCENARIO",
        "EDNS_RTT_MS",
        "EDNS_LOSS_PCT",
        "EDNS_SUITE_ID",
        "EDNS_HOST_QDISC",
    ):
        monkeypatch.setenv(var, "stale")
    job_id = lab_worker.enqueue_network(10, **options)
    payload = lab_worker.read_json(lab_worker.REQUEST)
    env = lab_worker.network_environment(payload)
    assert env["EDNS_JOB_ID"] == job_id
    assert env["EDNS_MODE"] == mode and env["EDNS_PLAN_ONLY"] == "0"
    assert env["EDNS_LAB_CONFIG"] == "config/lab-controlled.yaml"
    assert "EDNS_SUITE_ID" not in env and "EDNS_HOST_QDISC" not in env
    for name in ("EDNS_RTT_MS", "EDNS_LOSS_PCT", "EDNS_SCENARIO"):
        if name not in fields:
            assert name not in env
        elif name == "EDNS_SCENARIO":
            assert env[name] == fields[name]
        else:
            assert float(env[name]) == float(fields[name])
    with pytest.raises(RuntimeError):
        lab_worker.enqueue_network(10)


def test_custom_cli_metadata_and_gui(tmp_path, monkeypatch):
    fake_tc(tmp_path, monkeypatch, CUSTOM, CUSTOM)
    monkeypatch.setenv("EDNS_SUITE_ID", "network_demo")
    monkeypatch.setenv("EDNS_JOB_ID", "job123")
    monkeypatch.setenv("EDNS_NETWORK_MODE", "custom")

    def batch(settings, **kwargs):
        return [
            {
                "experiment": "network",
                "scenario": "custom",
                "server": "adguard",
                "protocol": "do53",
                "workers": 1,
                "connection_mode": "connectionless",
                "success": ok,
                "latency_ms": ms,
                "scenario_elapsed_seconds": 0.5,
                "response_dns_wire_bytes": 48,
            }
            for ok, ms in [(True, 10), (True, 30), (False, 5000)]
        ]

    monkeypatch.setattr(runner, "batch", batch)
    monkeypatch.setattr(cli, "build_report", lambda folder: folder / "report.html")
    out = tmp_path / "runs"
    code = cli.main(
        [
            "network",
            "--config",
            str(ROOT / "config/lab-controlled.yaml"),
            "--scenario",
            "custom",
            "--added-rtt-ms",
            "75",
            "--loss-pct",
            "2.5",
            "--protocols",
            "do53",
            "--count",
            "3",
            "--output",
            str(out),
        ]
    )
    assert code == 0
    meta = json.loads(next(out.glob("*/metadata.json")).read_text())
    assert meta["network_verification"]["client"]["delay_ms"] == 37.5
    assert meta["environment"]["netem_host"] == CUSTOM
    frame, _ = load_measurements(out)
    assert set(frame["network_job_id"]) == {"job123"}
    assert set(frame["added_rtt_ms"]) == {75} and set(frame["loss_pct"]) == {2.5}
    assert set(group_key(frame)) == {"suite/network_demo"}
    stats = network_stats(frame).iloc[0]
    assert stats.median_ms == 20 and stats.p95_ms == 30
    assert stats.success_pct == pytest.approx(66.667, abs=0.001)
    assert stats.observed_qps == 4


def test_no_legacy_grouping_or_custom_pooling():
    frame = pd.DataFrame({"run": ["a", "b", "c", "d", "e"], "suite_id": ["", "", "x", "x", "y"]})
    assert list(group_key(frame)) == ["run/a", "run/b", "suite/x", "suite/x", "suite/y"]
    frame["scenario"] = "custom"
    frame["protocol"] = "dot"
    frame["success"] = False
    frame["latency_ms"] = 100
    stats = network_stats(frame)
    assert len(stats) == 5 and stats["median_ms"].isna().all()
    assert stats["observed_qps"].isna().all() and not stats["success_pct"].any()


@pytest.mark.parametrize(
    "mode,options,expected",
    [
        ("full", {}, [f"{p.name} {p.added_rtt_ms:g} {p.loss_pct:g}" for p in PRESETS.values()]),
        ("preset", {"EDNS_SCENARIO": "delay_100"}, ["delay_100 100 0"]),
        ("custom", {"EDNS_RTT_MS": "75", "EDNS_LOSS_PCT": "2.5"}, ["custom 75 2.5"]),
        ("custom", {"EDNS_RTT_MS": "500", "EDNS_LOSS_PCT": "2"}, []),
    ],
)
def test_shell_plan_only(tmp_path, mode, options, expected):
    # Make a disposable launcher. No lab, relay or network script exists here.
    (tmp_path / "scripts").mkdir()
    script = tmp_path / "scripts/run_network_suite.sh"
    script.write_bytes((ROOT / "scripts/run_network_suite.sh").read_bytes())
    (tmp_path / ".venv/bin").mkdir(parents=True)
    (tmp_path / ".venv/bin/python").symlink_to(sys.executable)
    env = {k: v for k, v in os.environ.items() if not k.startswith("EDNS_")}
    env.update(PYTHONPATH=str(ROOT), EDNS_MODE=mode, EDNS_PLAN_ONLY="1", **options)
    result = subprocess.run(
        ["bash", str(script)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
        stdin=subprocess.DEVNULL,
    )
    assert result.returncode == (0 if expected else 2), result.stderr
    if expected:
        assert result.stdout.strip().splitlines()[-len(expected) :] == expected
    assert not (tmp_path / "results").exists()


@pytest.mark.parametrize(
    "opts,expected",
    [
        ({"EDNS_MODE": "full"}, list(PRESETS.values())),
        ({"EDNS_MODE": "preset", "EDNS_SCENARIO": "loss_3"}, [PRESETS["loss_3"]]),
        (
            {"EDNS_MODE": "custom", "EDNS_RTT_MS": "75", "EDNS_LOSS_PCT": "2.5"},
            [create_custom(75, 2.5)],
        ),
        ({"EDNS_MODE": "custom", "EDNS_RTT_MS": "0", "EDNS_LOSS_PCT": "0"}, [create_custom(0, 0)]),
    ],
)
def test_launcher_passes_settings_after_environment_reset(tmp_path, opts, expected):
    """Exercise the real loop and arguments with local files in place of the lab."""
    text = (ROOT / "scripts/run_network_suite.sh").read_text()
    function = text[text.index("run_ns() {") :].split("\n}", 1)[0] + "\n}\n"
    # Model a clean child environment. No privilege commands or netns are run.
    function = function.replace(
        'sudo ip netns exec edns-client runuser -u "$USER_NAME" --', "env -i"
    )
    assert "sudo " not in "\n".join(
        x for x in function.splitlines() if not x.strip().startswith("#")
    )
    loop = text[text.index('SUITE_ID="network_') :]
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/lab.sh").write_text('echo "$*" >> operations\n')
    recorder = tmp_path / "record.py"
    recorder.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open('calls', 'a') as f:\n"
        "    print(json.dumps([sys.argv[1:], dict(os.environ)]), file=f)\n"
    )
    recorder.chmod(0o700)
    harness = f"""set -euo pipefail
PY="$PWD/record.py"
CONFIG=config/lab-controlled.yaml
COUNT=10
USER_NAME=local
tc() {{ echo "host snapshot"; }}
{function}
{loop}"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("EDNS_")}
    plan = "\n".join(f"{p.name} {p.added_rtt_ms:g} {p.loss_pct:g}" for p in expected)
    env.update(opts, EDNS_JOB_ID="job123")
    plan_key = loop.split('3<<< "$', 1)[1].split('"', 1)[0]
    env[plan_key] = plan
    subprocess.run(
        ["bash", "-c", harness],
        env=env,
        cwd=tmp_path,
        check=True,
        stdin=subprocess.DEVNULL,
        timeout=15,
        capture_output=True,
    )
    calls = [json.loads(line) for line in (tmp_path / "calls").read_text().splitlines()]
    assert len(calls) == len(expected)
    ids = {e["EDNS_SUITE_ID"] for _, e in calls}
    assert len(ids) == 1 and next(iter(ids)).startswith("network_")
    for (args, child), profile in zip(calls, expected):
        assert child["EDNS_JOB_ID"] == "job123"
        assert child["EDNS_NETWORK_MODE"] == opts["EDNS_MODE"]
        assert child["EDNS_HOST_QDISC"] == "host snapshot"
        assert args[args.index("--scenario") + 1] == profile.name
        assert float(args[args.index("--added-rtt-ms") + 1]) == profile.added_rtt_ms
        assert float(args[args.index("--loss-pct") + 1]) == profile.loss_pct
    operations = (tmp_path / "operations").read_text().splitlines()
    assert operations[-1] == "off"
    shapes = [x for x in operations if x.startswith("shape")]
    assert shapes == [
        f"shape {p.added_rtt_ms:g} {p.loss_pct:g}" for p in expected if p.added_rtt_ms or p.loss_pct
    ]


def test_streamlit_modes_and_submit(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    for key in ("STATE", "HEARTBEAT", "STATUS", "REQUEST", "LOG"):
        monkeypatch.setattr(lab_worker, key, tmp_path if key == "STATE" else tmp_path / key)
    app = AppTest.from_string(
        "from gui.network_lab import network_controls\nnetwork_controls()", default_timeout=20
    ).run()
    assert not app.exception
    assert len(app.selectbox(key="network_preset").options) == 6
    assert app.button(key="run_network").disabled
    app.radio(key="network_mode").set_value("full").run()
    assert not app.exception and len(app.dataframe[0].value) == 6
    lab_worker.atomic_json(lab_worker.HEARTBEAT, {"timestamp": time.time()})
    app.radio(key="network_mode").set_value("custom").run()
    assert not app.exception
    app.slider(key="network_rtt").set_value(75)
    app.slider(key="network_loss").set_value(2.5)
    app.button(key="run_network").click().run()
    assert not app.exception
    env = lab_worker.network_environment(lab_worker.read_json(lab_worker.REQUEST))
    assert env["EDNS_MODE"] == "custom"
    assert float(env["EDNS_RTT_MS"]) == 75 and float(env["EDNS_LOSS_PCT"]) == 2.5


def test_streamlit_scenario_filter_and_legacy_selection():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_string(
        """
import pandas as pd
from gui.network_lab import network_results
from edns_analyzer.network_scenarios import PRESETS
data = pd.DataFrame([
    dict(run=prefix+name, suite_id=group, network_mode=mode, scenario=name,
         protocol=proto, success=True, latency_ms=12, scenario_elapsed_seconds=0.5)
    for prefix,group,mode in [('a','',''),('b','new','full')]
    for name in PRESETS for proto in ['do53','dot','doh','doq']
])
network_results(data)
""",
        default_timeout=20,
    ).run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 24
    app.multiselect[0].set_value(["bnormal", "bdelay_100"]).run()
    assert not app.exception and len(app.dataframe[0].value) == 8
    app.selectbox(key="network_suite_selection").set_value("run/anormal").run()
    assert not app.exception and len(app.dataframe[0].value) == 4
    app.selectbox(key="network_suite_selection").set_value("compare/legacy").run()
    assert not app.exception and len(app.dataframe[0].value) == 24
    assert app.dataframe[0].value["run"].str.startswith("a").all()
