"""UI navigation helpers for the four independent research experiments.

Called as native Streamlit button callbacks, before the next script rerun.
"""
from __future__ import annotations

import streamlit as st

EXPERIMENTS = {"network", "servers", "concurrency", "doh"}


def open_experiment(kind: str) -> None:
    """Open the Experiments page with the requested experiment selected."""
    if kind not in EXPERIMENTS:
        raise ValueError(f"Unknown experiment: {kind}")
    st.session_state["nav_page"] = "Experiments"
    st.session_state["experiment_family"] = kind


def open_live_lab() -> None:
    """Navigate to additional live transport checks and concurrency controls."""
    st.session_state["nav_page"] = "Live Lab"
