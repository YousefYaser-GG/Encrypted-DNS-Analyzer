"""Streamlit entry point for the modular DNS research dashboard."""
from __future__ import annotations

import streamlit as st

from .data import load_measurements
from .pages import data_explorer, experiments, live_lab, overview
from .theme import brand, legend, set_theme


def main() -> None:
    st.set_page_config(page_title="Encrypted DNS Analyzer", page_icon="🌐",
                       layout="wide", initial_sidebar_state="expanded")
    set_theme()
    with st.sidebar:
        brand()
        st.markdown('<div class="ed-side-label">Workspace</div>', unsafe_allow_html=True)
        selection = st.radio("Navigation", ["Overview", "Experiments", "Live Lab", "Results Explorer"],
                             label_visibility="collapsed", key="nav_page")
        st.divider()
        legend()
        st.divider()
        st.markdown('<div class="ed-side-note">Review saved measurements offline. '
                    'Use Live Lab to check services before a new run.</div>',
                    unsafe_allow_html=True)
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
