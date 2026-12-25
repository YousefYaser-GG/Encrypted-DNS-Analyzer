"""Streamlit entry point for the modular DNS research dashboard."""
from __future__ import annotations

import streamlit as st

from .data import load_measurements
from .pages import data_explorer, experiments, live_lab, overview
from .theme import set_theme


def main() -> None:
    st.set_page_config(page_title="Encrypted DNS Analyzer", page_icon="🌐",
                       layout="wide", initial_sidebar_state="expanded")
    set_theme()
    with st.sidebar:
        st.markdown("## ◈  EDNS ANALYZER")
        st.caption("PERFORMANCE & RELIABILITY  /  v1.0")
        st.divider()
        selection = st.radio("Navigation", ["Overview", "Experiments", "Live Lab", "Results Explorer"],
                             label_visibility="collapsed", key="nav_page")
        st.divider()
        st.markdown("**AVAILABLE TRANSPORTS**")
        st.caption("Do53 / UDP\n\nDoT / TLS\n\nDoH / HTTP/2\n\nDoQ / QUIC")
        st.divider()
        st.caption("Real measurements only. Every run retains its provenance and reproducibility settings.")
    frame, provenance = load_measurements()
    if selection == "Overview":
        overview.render(frame, provenance)
    elif selection == "Experiments":
        experiments.render(frame)
    elif selection == "Live Lab":
        live_lab.render()
    else:
        data_explorer.render(frame, provenance)


if __name__ == "__main__":
    main()
