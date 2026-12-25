"""Regression tests for clickable overview experiment navigation."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types


def _load():
    shim = types.ModuleType("streamlit")
    shim.session_state = {}
    old = sys.modules.get("streamlit")
    sys.modules["streamlit"] = shim
    try:
        path = Path(__file__).resolve().parents[1] / "gui" / "navigation.py"
        spec = importlib.util.spec_from_file_location("edns_nav_isolated", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        return module, shim
    finally:
        if old is None:
            del sys.modules["streamlit"]
        else:
            sys.modules["streamlit"] = old


def test_all_experiment_cards_route_to_exact_experiment():
    module, shim = _load()
    for kind in ("network", "servers", "concurrency"):
        module.open_experiment(kind)
        assert shim.session_state["nav_page"] == "Experiments"
        assert shim.session_state["experiment_family"] == kind


def test_live_lab_route_and_invalid_experiment():
    module, shim = _load()
    module.open_live_lab()
    assert shim.session_state["nav_page"] == "Live Lab"
    try:
        module.open_experiment("not_a_real_experiment")
        assert False, "expected ValueError"
    except ValueError:
        pass
