"""Local styling and transport identifiers for the DNS lab."""
from __future__ import annotations

import html
from inspect import signature

import streamlit as st

PALETTE = {"do53": "#008879", "dot": "#2865C5", "doh": "#7949C0", "doq": "#C55C1D"}
DASHES = {"do53": "solid", "dot": "dash", "doh": "dot", "doq": "dashdot"}
PROTO_LABELS = {"do53": "Do53 · UDP", "dot": "DoT · TLS", "doh": "DoH · HTTPS", "doq": "DoQ · QUIC"}

# The original project supports Streamlit releases before the width migration.
WIDE = {"width": "stretch"} if "width" in signature(st.button).parameters else {"use_container_width": True}


def set_theme() -> None:
    st.markdown("""
<style>
:root {--ink:#122942;--muted:#52677a;--line:#dbe4eb;--mint:#007d70;}
[data-testid="stAppViewContainer"],[data-testid="stApp"]{background:#f4f7fa;color:var(--ink)}
[data-testid="stHeader"]{background:transparent}
[data-testid="stMainBlockContainer"]{max-width:1520px;padding:3.7rem clamp(20px,3.4vw,60px) 5rem}
[data-testid="stSidebar"]{background:#10243b!important;border:none!important}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding:1rem 1.3rem}
[data-testid="stSidebar"] hr{border-color:#304359;margin:.65rem 0}
[data-testid="stSidebar"] button,[data-testid="stSidebar"] [data-testid="stIconMaterial"]{color:#fff}
.ed-brand{display:flex;align-items:center;gap:12px;color:white;font-size:20px;font-weight:750;letter-spacing:-.55px}
.ed-brand span{display:grid;place-items:center;background:#59dfc5;color:#10243b;height:38px;width:38px;border-radius:12px}
.ed-eyebrow,.ed-side-label{font:700 11px/1.4 ui-monospace,Consolas,monospace;text-transform:uppercase;letter-spacing:1.4px;color:#8fa9bf}
.ed-side-label{margin:12px 0}
.ed-legend{display:grid;grid-template-columns:12px 1fr 1fr;align-items:center;gap:12px 10px;color:#edf4fc;font-size:14px;margin-top:18px}
.ed-legend i{width:9px;height:9px;border-radius:3px}
.ed-legend span{text-align:right;font-size:12px;color:#adc3d5}
.ed-side-note{font-size:13px;line-height:1.65;color:#a9c0d3}
.st-key-nav_page [role=radiogroup]{gap:4px;width:100%}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption]){margin:0;width:100%;padding:11px;border-radius:9px;color:#c7d7e6}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption]) p{font-size:15px!important;color:inherit;font-weight:550}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption]):hover{background:#1a334c;color:white}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption]):has(input:checked){background:#21425a;color:#70efd5}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption])>div:first-child{background:#567086;width:9px;height:9px;margin:6px 8px 0 4px}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption]):has(input:checked)>div:first-child{background:#70efd5}
.st-key-nav_page label:is([data-baseweb=radio],[data-testid=stRadioOption])>div:first-child>div{background:transparent}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) [role=radiogroup]{gap:5px;background:white;padding:5px;border:1px solid var(--line);border-radius:13px}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) [role=radiogroup] label{flex:1;justify-content:center;white-space:nowrap;min-width:max-content;margin:0;padding:9px 13px;border-radius:8px;color:#415871}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) label:is([data-baseweb=radio],[data-testid=stRadioOption])>div:first-child{width:0;height:0;margin:0;opacity:0}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) label:is([data-baseweb=radio],[data-testid=stRadioOption]) p{font-size:14px;font-weight:600;color:inherit}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) label:is([data-baseweb=radio],[data-testid=stRadioOption]):hover{background:#ecf5f7}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) label:is([data-baseweb=radio],[data-testid=stRadioOption]):has(input:checked){background:#183852;color:white}
label:is([data-baseweb=radio],[data-testid=stRadioOption]):has(input:focus-visible),.stButton button:focus-visible{outline:3px solid #11b7a5!important;outline-offset:2px}
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:14px;padding:15px 18px;box-shadow:0 2px 4px #0c254604}
[data-testid="stMetricValue"]{color:var(--ink);font-weight:700;font-size:clamp(1.35rem,1.9vw,1.85rem);letter-spacing:-.9px;font-variant-numeric:tabular-nums}
[data-testid="stMetricLabel"]{color:var(--muted)}
[data-testid="stCaptionContainer"] p,[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] span,[data-testid="stCaptionContainer"] *:not(a){color:#50667b!important;line-height:1.55}
[data-testid="stDataFrame"],[data-testid="stExpander"],[data-testid="stPlotlyChart"]{border:1px solid var(--line);border-radius:14px;background:#fff;overflow:hidden}
[data-testid="stExpander"] details{border:none}
[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"]{border-color:var(--line)}
.stButton button,.stDownloadButton button{min-height:44px;border-radius:10px;background:white;border:1px solid #cddae5;color:var(--ink);padding:.6rem 1rem}
.stButton button:hover,.stDownloadButton button:hover{background:#edf9f7;color:#01675c;border-color:var(--mint)}
.stButton button[kind="primary"]{background:#00766a;color:white;border-color:#00766a}
.stButton button[kind="primary"]:hover{background:#025e55;border-color:#025e55;color:white}
.stButton button:disabled{opacity:.62}
.st-key-open_exp_network{--accent:#037c70;--soft:#def5f1}
.st-key-open_exp_servers{--accent:#275fae;--soft:#e8f0ff}
.st-key-open_exp_concurrency{--accent:#a74d12;--soft:#fff0de}
.st-key-open_exp_doh{--accent:#7240aa;--soft:#f1eaff}
[class*="st-key-open_exp_"] button{position:relative;align-items:flex-start;justify-content:flex-start;text-align:left;background:white;white-space:normal;border-radius:15px;border:1px solid var(--line);min-height:155px;padding:19px;width:100%;transition:background .18s,border-color .18s}
[class*="st-key-open_exp_"] button:after{content:"↗";position:absolute;top:14px;right:16px;font-size:19px;color:var(--accent)}
[class*="st-key-open_exp_"] button:hover{border-color:var(--accent);background:white;box-shadow:0 4px 15px #0d2c4e0c}
[class*="st-key-open_exp_"] button [data-testid="stMarkdownContainer"]{text-align:left;display:block;white-space:normal}
[class*="st-key-open_exp_"] button p{margin:0!important;white-space:normal!important;font-size:14px!important;color:var(--muted);line-height:1.5}
[class*="st-key-open_exp_"] button strong{display:block;font-size:18px;letter-spacing:-.42px;line-height:1.3;color:var(--ink);margin:15px 0 6px}
[class*="st-key-open_exp_"] button p:first-child strong:first-child{font:700 11px/1.4 ui-monospace,Consolas,monospace;letter-spacing:.4px;border-radius:6px;display:inline-block;padding:4px 8px;margin:0;color:var(--accent);background:var(--soft)}
h1,h2,h3,h4{letter-spacing:-.035em;color:var(--ink)}
[data-testid="stMain"] h3{font-size:1.35rem;padding-top:.45rem;padding-bottom:0}
[data-testid="stMain"] hr{margin:.6rem 0;border-color:var(--line)}
.ed-hero{margin-bottom:18px;position:relative;overflow:hidden;border-radius:20px;padding:27px 34px;background:linear-gradient(105deg,#102841 20%,#123850 76%,#134a54);color:#fff;isolation:isolate}
.ed-hero .ed-eyebrow{color:#78e9d6}
.ed-hero h1{color:white;font-weight:720;font-size:clamp(28px,2.45vw,41px);padding:8px 0 9px;line-height:1.12;margin:0}
.ed-hero p{margin:0;color:#d1e2ee;font-size:15px;line-height:1.6;max-width:660px}
.ed-route{position:absolute;width:35%;height:100%;top:0;right:1.6%;z-index:-1}
.ed-intro{width:65%}
@media(max-width:1220px){.ed-route{display:none}.ed-intro{width:100%}[class*="st-key-open_exp_"] button{padding:13px;min-height:177px}[class*="st-key-open_exp_"] button:after{display:none}}
@media(max-width:760px){.ed-hero{padding:22px}[class*="st-key-open_exp_"] button{padding:16px;min-height:auto}[class*="st-key-open_exp_"] button:after{display:block}[class*="st-key-open_exp_"] button strong{margin:7px 0 4px}}

.st-key-nav_page [role=radiogroup]>div{width:100%}
[data-testid=stSidebar] [data-testid=stRadioOption] p{color:#d0e0ee!important}
[data-testid=stSidebar] [data-testid=stRadioOption][data-selected=true] p{color:#70efd5!important}
.st-key-nav_page [data-testid=stRadioOption]>div>div:first-child{width:8px;height:8px;background:#7996af;border-radius:50%;margin:6px 7px 0 0}
.st-key-nav_page [data-testid=stRadioOption][data-selected=true]>div>div:first-child{background:#70efd5}
.st-key-nav_page [data-testid=stRadioOption]>div>div:first-child>div{display:none}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) [role=radiogroup]{flex-wrap:wrap;width:100%}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) [role=radiogroup]>div{flex-grow:1}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) [data-testid=stRadioOption]>div>div:first-child{display:none}
:is(.st-key-experiment_family,.st-key-explorer_collection,.st-key-home_collection) [data-testid=stRadioOption][data-selected=true] p{color:white!important}
</style>
""", unsafe_allow_html=True)


def brand():
    mark = ('<svg width="27" height="27" viewBox="0 0 28 28" fill="none" stroke="currentColor" '
            'stroke-width="2" stroke-linejoin="round"><path d="M14 2 25 8v12l-11 6-11-6V8Z'
            ' M3 8l11 6 11-6M14 14v12M9 11l11-6"/></svg>')
    st.markdown(f'<div class="ed-brand"><span>{mark}</span>DNS Analyzer</div>',
                unsafe_allow_html=True)


def legend():
    rows = "".join(
        f'<i style="background:{c}"></i><b>{p}</b><span>{label}</span>'
        for p, label, c in (("Do53", "UDP", "#51debf"), ("DoT", "TLS", "#79adff"),
                            ("DoH", "HTTP/2", "#c8a4ff"), ("DoQ", "QUIC", "#ffb172"))
    )
    st.markdown('<div class="ed-side-label">Protocol key</div>'
                f'<div class="ed-legend">{rows}</div>', unsafe_allow_html=True)


def _routes():
    paths = []
    for i, color in enumerate(("#59dfc5", "#80bcff", "#c9a8ff", "#ffb677")):
        y = 26 + 36*i
        start = 68 + 8*i
        paths.append(f'<path d="M38 {start} C90 {start} 80 {y} 142 {y} H231 '
                     f'C288 {y} 280 {start} 331 {start}" stroke="{color}" opacity=".9"/>'
                     f'<circle cx="{148+19*i}" cy="{y}" r="4" fill="{color}"/>')
    return ('<svg class="ed-route" viewBox="0 0 370 160" aria-hidden="true" fill="none">'
            '<defs><pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse">'
            '<circle cx="1" cy="1" r="1" fill="#91d6ed" opacity=".22"/></pattern></defs>'
            '<rect width="370" height="160" fill="url(#dots)"/><g stroke-width="2">'
            + "".join(paths) +
            '</g><g stroke="#b1efec" stroke-width="2" fill="#123950">'
            '<rect x="5" y="62" width="34" height="28" rx="5"/><path d="M22 90v7m-10 0h20"/>'
            '<rect x="331" y="59" width="33" height="42" rx="6"/>'
            '<path d="M336 70h22m-22 10h22m-22 10h22"/></g></svg>')


def hero(title: str, subtitle: str, eyebrow: str = "DNS research lab") -> None:
    st.markdown(f'<div class="ed-hero"><div class="ed-intro">'
                f'<div class="ed-eyebrow">{html.escape(eyebrow)}</div>'
                f'<h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>'
                f'{_routes()}</div>', unsafe_allow_html=True)
