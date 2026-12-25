from gui.experiment_controls import smoke_ok, run_cli
import pytest


def test_smoke_parser_requires_all_four():
    assert smoke_ok("\n".join(f"[PASS] {p}   20.3 ms" for p in ("do53", "dot", "doh", "doq")))
    assert not smoke_ok("[PASS] do53 20 ms\n[FAIL] doq 5000 ms")


def test_gui_runner_rejects_unapproved_network_shell_command():
    with pytest.raises(ValueError):
        run_cli(["network", "--config", "config/lab.yaml"])
    with pytest.raises(ValueError):
        run_cli(["bash", "-c", "echo unsafe"])
