"""Minimal black-and-white data-path visualization with mint-green motion for Streamlit.

The motion visualizes the configured route, NOT observed packets or throughput.
Only statuses explicitly reported by actual tests are labelled PASS / FAIL.
No third-party JavaScript or external assets are required.
"""
from __future__ import annotations

from html import escape

import streamlit as st

PROTOCOLS = (
    ("do53", "Do53", "UDP / 1053"),
    ("dot", "DoT", "TLS / 8853"),
    ("doh", "DoH", "HTTPS/2 / 8443"),
    ("doq", "DoQ", "QUIC / 8853"),
)
_ALLOWED_STATES = {"ready", "running", "pass", "fail", "pending"}

# All icons are original lightweight inline SVG markup, not static screenshots.
_CLIENT = '<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="5" y="7" width="38" height="26" rx="4"/><path d="M18 40h12M24 33v7M13 15h16M13 21h10"/></svg>'
_SERVER = '<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="8" y="6" width="32" height="14" rx="3"/><rect x="8" y="27" width="32" height="14" rx="3"/><path d="M14 13h10M14 34h10"/><circle cx="34" cy="13" r="1.5"/><circle cx="34" cy="34" r="1.5"/></svg>'
_REPORT = '<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M8 41V7M8 41h32M14 33l8-10 7 4 11-16"/><path d="M33 11h7v7"/></svg>'

_CSS = r"""
<style>
@keyframes edns-packet { 0% {left:-12px;opacity:0;transform:scaleX(.8);} 9%{opacity:1;} 86%{opacity:1;} 100%{left:calc(100% - 19px);opacity:0;transform:scaleX(1.3);} }
@keyframes edns-pulse { 0%,100% {box-shadow:0 0 0 0 rgba(19,194,151,.24);} 55% {box-shadow:0 0 0 8px rgba(19,194,151,0);} }
@keyframes edns-shimmer { 0%{background-position:190% 0;}100%{background-position:-130% 0;} }
.edns-flow {color:#202020;border:1px solid #d7e8e2;border-radius:20px;background:radial-gradient(circle at 100% 0, #e7faf4 0,transparent 28%),#fff;padding:24px 24px 19px;box-shadow:0 14px 45px rgba(0,0,0,.045);overflow:hidden;}
.edns-flow-head {display:flex;align-items:center;gap:12px;justify-content:space-between;margin-bottom:20px;flex-wrap:wrap;}
.edns-flow-head h3 {font-family:'Space Grotesk',sans-serif;font-size:20px;line-height:1.3;margin:0!important;letter-spacing:-.035em;}
.edns-flow-badge {border:1px solid #b6e4d6;border-radius:999px;padding:7px 12px;font-size:10px;font-weight:850;letter-spacing:.1em;color:#08735d;background:#eafaf5;box-shadow:0 0 0 3px rgba(22,189,146,.035);}
.edns-flow-grid {display:grid;grid-template-columns:minmax(125px,1fr) minmax(210px,2.35fr) minmax(125px,1fr) minmax(110px,.95fr);align-items:stretch;gap:13px;}
.edns-flow-node {position:relative;border:1px solid #dfdfdf;border-radius:15px;background:#fafafa;padding:15px 12px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;min-height:204px;}
.edns-flow-node svg {width:47px;height:47px;fill:none;stroke:#1c1c1c;stroke-width:2.3;stroke-linecap:round;stroke-linejoin:round;margin-bottom:13px;}
.edns-flow-node .edns-overline {font-size:10px;color:#737373;font-weight:800;letter-spacing:.13em;}
.edns-flow-node strong {font-size:15px;line-height:1.3;margin:5px 0 3px;}
.edns-flow-node small {font-size:11px;color:#727272;line-height:1.5;}
.edns-flow-lanes {position:relative;display:flex;flex-direction:column;gap:10px;padding:13px 15px;background:linear-gradient(140deg,#10251f,#071c1a);border:1px solid #1b5245;border-radius:15px;min-height:204px;box-shadow:inset 0 0 45px rgba(33,205,158,.04),0 10px 25px rgba(16,62,49,.13);}
.edns-flow-lanes .lane-label {font-size:10px;letter-spacing:.14em;font-weight:800;color:#7addbd;margin:0 0 1px;}
.edns-lane {background:#17312c;border:1px solid #2c5148;border-radius:9px;min-height:35px;display:grid;grid-template-columns:46px 1fr 62px;gap:6px;align-items:center;padding:5px 8px;color:white;}
.edns-lane-name {font-size:12px;font-weight:800;color:#fff;}
.edns-lane-track {width:100%;height:12px;position:relative;border-top:1px solid #36695c;border-bottom:1px solid #254d42;overflow:hidden;}
.edns-lane-track:before {content:'';position:absolute;width:100%;top:5px;border-top:1px dashed rgba(105,233,191,.28);}
.edns-packet {position:absolute;left:-12px;top:2px;height:7px;width:19px;background:linear-gradient(90deg,#21b990,#a4ffe0);border-radius:3px;opacity:0;box-shadow:0 0 11px 3px rgba(68,241,188,.56);}
.edns-flow.play .edns-packet {animation:edns-packet 2.3s linear infinite;}
.edns-flow .edns-lane.pass .edns-packet {background:#b4ffdd;}
.edns-flow.isdone .edns-packet {animation:none;display:none;}
.edns-flow.play .edns-lane:nth-of-type(2) .edns-packet {animation-delay:.45s;animation-duration:2.7s;}
.edns-flow.play .edns-lane:nth-of-type(3) .edns-packet {animation-delay:.8s;animation-duration:2.45s;}
.edns-flow.play .edns-lane:nth-of-type(4) .edns-packet {animation-delay:1.1s;animation-duration:2.6s;}
.edns-lane-state {font-size:10px;font-weight:800;text-align:right;letter-spacing:.02em;color:#bcbcbc;}
.edns-lane.pass {border-color:#5ae0ae;background:#14513e;}
.edns-lane.pass .edns-lane-state {color:#8fffd2;}
.edns-lane.fail {border-color:#e09b9b;background:#432b2b;}
.edns-lane.fail .edns-lane-state {color:#ffcccc;}
.edns-lane.running .edns-lane-state {color:#69f7c6;}
.edns-flow-node.router{border-color:#b8e4d5;background:#f1fcf7;}
.edns-flow-node.router svg{stroke:#0d9477;}
.edns-flow.play .edns-flow-node.router {animation:edns-pulse 2.4s ease-in-out infinite;}
.edns-flow-bottom {display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-top:16px;margin-top:15px;border-top:1px solid #ececec;}
.edns-flow-bottom span {font-size:11px;color:#737373;line-height:1.5;}
.edns-flow-bottom strong {color:#146d58;font-size:11px;}
.edns-flow.job .edns-flow-grid {grid-template-columns:minmax(105px,1fr) minmax(195px,2.5fr) minmax(110px,1fr) minmax(105px,1fr);}
.edns-flow.job {margin:12px 0;}
.edns-flow.job .edns-flow-head h3 {font-size:18px;}
.edns-flow.job .edns-flow-node,.edns-flow.job .edns-flow-lanes {min-height:188px;}
.edns-flow.isdone .edns-flow-node.router {animation:none;}
@media (max-width:1050px){.edns-flow-grid,.edns-flow.job .edns-flow-grid {grid-template-columns:1fr 2fr;}.edns-flow-node{min-height:120px!important;}.edns-flow-lanes {min-height:210px!important;}}
@media (max-width:650px){.edns-flow{padding:17px 13px;}.edns-flow-grid,.edns-flow.job .edns-flow-grid{grid-template-columns:1fr;}.edns-flow-lanes{order:0;}.edns-flow-node{min-height:100px!important;}.edns-flow-node svg{height:32px;width:32px;margin-bottom:5px;}}
@media (prefers-reduced-motion: reduce){.edns-flow.play .edns-packet,.edns-flow.play .edns-flow-node.router{animation:none!important;}.edns-packet{display:none!important;}}
</style>
"""


def flow_html(
    states: dict[str, str] | None = None,
    *,
    running: bool = False,
    job: bool = False,
    heading: str = "DNS transport pipeline",
    detail: str = "Four transport paths, one local resolver, measured responses",
) -> str:
    """Return HTML for a decorative route, with measured test states when supplied."""
    statuses = states or {}
    lanes = []
    for key, label, port in PROTOCOLS:
        raw = statuses.get(key, "running" if running else "ready")
        state = raw if raw in _ALLOWED_STATES else "ready"
        visible = {"ready": "READY", "pending": "QUEUED", "running": "TESTING", "pass": "PASS", "fail": "FAIL"}[state]
        lanes.append(
            f'<div class="edns-lane {state}" aria-label="{label}: {visible}">'
            f'<span class="edns-lane-name">{label}</span>'
            '<div class="edns-lane-track"><span class="edns-packet"></span></div>'
            f'<span class="edns-lane-state">{visible}</span></div>'
        )
    mode = "job" if job else "overview"
    cls = f"edns-flow {mode} {'play' if running or not job else 'isdone'}"
    right_note = ("Statuses come from actual DNS test output" if job
                  else "Visual path illustration; not a live packet capture")
    badge = "RUNNING EXPERIMENT" if running else ("LIVE TEST STATUS" if job else "SYSTEM ARCHITECTURE")
    return (
        _CSS + f'<div class="{cls}" role="group" aria-label="DNS client to resolver flow">'
        '<div class="edns-flow-head">'
        f'<h3>{escape(heading)}</h3><span class="edns-flow-badge">{badge}</span></div>'
        '<div class="edns-flow-grid">'
        '<div class="edns-flow-node"><span class="edns-overline">SOURCE</span>' + _CLIENT +
        '<strong>DNS client</strong><small>Query generator</small></div>'
        '<div class="edns-flow-lanes"><p class="lane-label">TRANSPORT CHANNELS</p>' + ''.join(lanes) + '</div>'
        '<div class="edns-flow-node router"><span class="edns-overline">DESTINATION</span>' + _SERVER +
        '<strong>AdGuard Home</strong><small>Local DNS resolver</small></div>'
        '<div class="edns-flow-node"><span class="edns-overline">OUTPUT</span>' + _REPORT +
        '<strong>Measurements</strong><small>Latency · result · reliability</small></div>'
        '</div><div class="edns-flow-bottom">'
        f'<strong>{escape(detail)}</strong><span>{right_note}</span></div></div>'
    )


def render_flow(*args, **kwargs) -> None:
    st.markdown(flow_html(*args, **kwargs), unsafe_allow_html=True)
