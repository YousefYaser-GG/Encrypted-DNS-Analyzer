"""Minimal monochrome design system for the research dashboard.

Visual changes are intentionally separate from experiment / measurement code.
"""
from __future__ import annotations

import html

import streamlit as st

# The protocol series remain distinguishable on black-and-white screens and print.
PALETTE = {
    "do53": "#131313",    # solid black
    "dot": "#444444",     # graphite
    "doh": "#818181",     # medium grey
    "doq": "#B7B7B7",     # silver
}
DASHES = {"do53": "solid", "dot": "dash", "doh": "dot", "doq": "dashdot"}
PROTO_LABELS = {"do53": "Do53 · UDP", "dot": "DoT · TLS", "doh": "DoH · HTTPS", "doq": "DoQ · QUIC"}


def set_theme() -> None:
    st.markdown('''
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root {--black:#111111;--ink:#1c1c1c;--muted:#777;--line:#e4e4e4;--paper:#fafafa;--white:#fff;}
html,body,[class*="css"],[data-testid="stApp"] {font-family:'DM Sans',Inter,Arial,sans-serif;}
[data-testid="stAppViewContainer"],[data-testid="stApp"] {background:#f8f8f7;color:var(--ink);}
[data-testid="stHeader"] {background:transparent;}
[data-testid="stMainBlockContainer"] {padding-top:2rem;max-width:1550px;}
[data-testid="stSidebar"] {background:#111!important;border-right:1px solid #292929!important;}
[data-testid="stSidebar"] * {color:#eaeaea;}
[data-testid="stSidebar"] [data-testid="stRadio"] label {font-size:15px;}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] {border-radius:10px;}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {padding:7px 5px;}
[data-testid="stSidebar"] [data-testid="stRadio"] [aria-checked="true"] {accent-color:#fff;}
[data-testid="stSidebar"] hr {border-color:#333;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {color:#aaa!important;}
[data-testid="stMetric"] {background:#fff;border:1px solid #e5e5e5;border-radius:14px;padding:18px 19px;box-shadow:0 5px 16px rgba(0,0,0,.025);}
[data-testid="stMetricValue"] {color:#151515;font-family:'Space Grotesk',Arial,sans-serif;font-weight:700;font-size:1.75rem;}
[data-testid="stMetricLabel"] {color:#747474;font-size:.82rem;}
[data-testid="stDataFrame"] {background:#fff;border:1px solid #e8e8e8;border-radius:14px;overflow:hidden;}
.stButton button, .stDownloadButton button {border-radius:10px;padding:.62rem 1.1rem;min-height:43px;border:1px solid #d6d6d6;color:#111;background:#fff;font-weight:700;}
.stButton button:hover, .stDownloadButton button:hover {border-color:#151515;color:#111;background:#f0f0f0;}
.stButton button[kind="primary"] {background:#111;color:#fff;border:1px solid #111;}
.stButton button[kind="primary"]:hover {background:#303030;color:#fff;border-color:#303030;}
/* Home experiment navigation: large native clickable cards with clear hover/focus. */
.st-key-open_exp_network button,
.st-key-open_exp_servers button,
.st-key-open_exp_concurrency button {
    background: #fff !important;
    color: #171e1a !important;
    border: 1px solid #dce5df !important;
    border-top: 4px solid #171e1a !important;
    box-shadow: 0 6px 21px rgba(20, 40, 26, .04) !important;
    min-height: 165px !important;
    width: 100% !important;
    text-align: left !important;
    justify-content: flex-start !important;
    align-items: center !important;
    white-space: normal !important;
    line-height: 1.8 !important;
    padding: 20px 23px !important;
    border-radius: 14px !important;
}
.st-key-open_exp_network button:hover,
.st-key-open_exp_servers button:hover,
.st-key-open_exp_concurrency button:hover {
    border-color: #53ae86 !important;
    border-top-color: #208b63 !important;
    color: #113c2b !important;
    background: #effbf5 !important;
    box-shadow: 0 10px 26px rgba(20, 92, 56, .12) !important;
}
.st-key-open_exp_network button:focus-visible,
.st-key-open_exp_servers button:focus-visible,
.st-key-open_exp_concurrency button:focus-visible {
    outline: 3px solid #248f68 !important;
    outline-offset: 2px !important;
}
.st-key-open_exp_network button p,
.st-key-open_exp_servers button p,
.st-key-open_exp_concurrency button p {
    white-space: pre-wrap !important;
    font-size: 15px !important;
    line-height: 1.65 !important;
    margin: 0 !important;
}
[data-baseweb="tab-list"] {background:white;padding:5px;border-radius:10px;border:1px solid #e9e9e9;gap:6px;}
[data-baseweb="tab"] {color:#666!important;font-weight:700!important;border-radius:8px!important;}
[data-baseweb="tab"][aria-selected="true"] {background:#181818!important;color:white!important;}
[data-testid="stSelectbox"] > label,[data-testid="stSlider"] > label {font-weight:700;}
[data-testid="stExpander"] {border:1px solid #e4e4e4;background:white;border-radius:12px;}
h1,h2,h3 {font-family:'Space Grotesk','DM Sans',Arial,sans-serif;letter-spacing:-.035em;color:#151515;}
h2 {margin-top:1.4rem!important;}
a {color:#171717;}
.hero {position:relative;isolation:isolate;overflow:hidden;padding:31px 37px 34px;border-radius:19px;margin:0 0 24px;background:#141414;border:1px solid #141414;box-shadow:0 12px 27px rgba(0,0,0,.08);}
.hero:before {content:'';position:absolute;right:-100px;top:-155px;width:480px;height:480px;border:1px solid #3e3e3e;border-radius:50%;z-index:-1;}
.hero:after {content:'';position:absolute;right:42px;top:-80px;width:300px;height:300px;border:1px solid #3a3a3a;border-radius:50%;z-index:-1;}
.hero h1 {margin:11px 0 10px;line-height:1.11;font-size:clamp(1.85rem,3vw,2.65rem);color:#fff;max-width:1000px;}
.hero p {color:#c1c1c1;font-size:15px;line-height:1.7;margin:0;max-width:900px;}
.eyebrow {color:#c3c3c3;font-weight:800;font-size:11px;letter-spacing:.18em;text-transform:uppercase;}
.kicker {color:#777;font-size:13px;}
.mini-card {background:#fff;border:1px solid #e4e4e4;border-radius:14px;padding:21px 23px 23px;min-height:180px;box-shadow:0 6px 20px rgba(0,0,0,.025);position:relative;}
.mini-card:before {content:'';position:absolute;left:23px;right:23px;top:0;border-top:3px solid #222;}
.mini-card h3 {margin:15px 0 10px;font-size:21px;color:#181818;line-height:1.2;}
.mini-card p {margin:0;color:#737373;font-size:13px;line-height:1.7;}
.card-label {display:inline-block;color:#777;font-size:11px;font-weight:800;letter-spacing:.13em;text-transform:uppercase;}
.divider {border-top:1px solid #e0e0e0;margin:28px 0;}
.small-note {color:#777;font-size:12px;}
.section-title {font-family:'Space Grotesk',Arial,sans-serif;font-weight:700;font-size:25px;letter-spacing:-.04em;margin:14px 0 5px;}
.section-description {color:#777;font-size:14px;line-height:1.5;margin:0 0 18px;}
.status-banner {padding:15px 20px;background:#fff;border:1px solid #dedede;border-left:4px solid #191919;border-radius:10px;color:#414141;font-size:14px;}
.protocol-chip-row {display:flex;flex-wrap:wrap;gap:10px;padding:6px 0 2px;}
.protocol-chip {display:inline-flex;align-items:center;gap:10px;font-size:12px;font-weight:800;letter-spacing:.025em;color:#242424;background:white;border:1px solid #e1e1e1;border-radius:25px;padding:9px 14px;}
.protocol-chip:before {content:'';height:8px;width:8px;border-radius:50%;background:#202020;}
</style>
''', unsafe_allow_html=True)


def hero(title: str, subtitle: str, eyebrow: str = "RESEARCH WORKSPACE  /  DNS TRANSPORTS") -> None:
    st.markdown(
        f'<div class="hero"><div class="eyebrow">{html.escape(eyebrow)}</div>'
        f'<h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def card(index: str, title: str, detail: str) -> None:
    st.markdown(
        f'<div class="mini-card"><div class="card-label">{html.escape(index)}</div>'
        f'<h3>{html.escape(title)}</h3><p>{html.escape(detail)}</p></div>',
        unsafe_allow_html=True,
    )
