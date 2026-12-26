"""Interactive query-level replay from *saved* DNS experiment measurements.

This is a replay of recorded request outcomes, not packet capture or a live
stream from the resolver. Visual transit time is deliberately normalized.
"""
from __future__ import annotations

import html
import json
import math
from typing import Any

import pandas as pd

PROTOCOLS = ("do53", "dot", "doh", "doq")


def _safe_text(value: Any, max_len: int = 96) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()[:max_len]


def _safe_int(value: Any, fallback: int = 0) -> int:
    try:
        if pd.isna(value):
            return fallback
        return max(0, min(100_000, int(float(value))))
    except (ValueError, TypeError, OverflowError):
        return fallback


def _safe_float(value: Any) -> float | None:
    try:
        v = float(value)
        return round(v, 2) if math.isfinite(v) and v >= 0 else None
    except (ValueError, TypeError):
        return None


def _ok(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def build_replay_events(frame: pd.DataFrame, *, limit: int = 320) -> tuple[list[dict], int]:
    """Sanitize and order recorded attempts. Never synthesize success/failure."""
    if frame is None or frame.empty:
        return [], 0
    required = {"protocol", "success", "latency_ms"}
    if not required.issubset(frame.columns):
        return [], 0
    work = frame.loc[frame["protocol"].isin(PROTOCOLS)].copy()
    if "timestamp_utc" in work.columns:
        work["_sorttime"] = pd.to_datetime(work["timestamp_utc"], errors="coerce", utc=True)
        work = work.sort_values("_sorttime", kind="stable", na_position="last")
    total = len(work)
    work = work.head(max(1, min(500, limit)))
    events = []
    for _, row in work.iterrows():
        events.append({
            "protocol": _safe_text(row.get("protocol"), 8),
            "ok": _ok(row.get("success")),
            "latency": _safe_float(row.get("latency_ms")),
            "query": _safe_text(row.get("query", ""), 90),
            "server": _safe_text(row.get("server", ""), 32),
            "scenario": _safe_text(row.get("scenario", ""), 64),
            "workers": _safe_int(row.get("workers", 1), 1),
            "rcode": _safe_text(row.get("rcode", ""), 32),
            "error": _safe_text(row.get("error", ""), 140),
            "time": _safe_text(row.get("timestamp_utc", ""), 45),
        })
    return events, total


_CSS = r"""
*{box-sizing:border-box}html,body{margin:0;background:transparent;color:#15191b;font-family:Inter,Arial,sans-serif}
.replay{border:1px solid #dbe7e3;border-radius:20px;background:#fff;overflow:hidden;box-shadow:0 12px 34px rgba(16,40,31,.045)}
.hero{background:#0c1615;color:#fff;padding:18px 22px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.eyebrow{font-size:10px;color:#7ff0c7;font-weight:800;letter-spacing:2px;margin:0 0 5px}
.title{font-size:20px;font-weight:850;letter-spacing:-.4px;line-height:1.2}
.live{font-size:11px;font-weight:750;border:1px solid #335d52;padding:8px 12px;border-radius:30px;background:#123329;color:#a8ffe2}
.canvas{padding:12px 15px 2px;background:radial-gradient(ellipse at 50% 60%,#eefbf6,transparent 59%),#f9fbfa}
svg{width:100%;max-height:325px;display:block;overflow:visible}
.label{font-size:12px;font-weight:850;fill:#202b28}.small{font-size:10px;fill:#62736c;font-weight:650}
.lane-name{font-size:13px;fill:#38564c;font-weight:800}.node{fill:#fff;stroke:#b9d3c8;stroke-width:2}
.path{fill:none;stroke:#bfd6ca;stroke-width:3;stroke-dasharray:5 8;stroke-linecap:round}
.path.active{stroke:#0b9f7b;stroke-width:4;stroke-dasharray:none;filter:drop-shadow(0 0 4px #76e5be)}
.packet{fill:#15bc8b;stroke:#fff;stroke-width:2;filter:drop-shadow(0 0 7px #2acda7);display:none}
.packet-return{fill:#151c1a;stroke:#d8fff0;stroke-width:2;filter:drop-shadow(0 0 5px #44c6a4);display:none}
.circle-badge{fill:#effcf5;stroke:#a0dfcb;stroke-width:1.4}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;padding:5px 19px 13px}
.stat{border:1px solid #e4ebe7;border-radius:11px;background:#fafcfa;padding:11px 12px;min-width:0}
.stat b{display:block;font-size:20px;font-variant-numeric:tabular-nums}.stat small{display:block;font-size:10px;color:#63736d;margin-bottom:4px;letter-spacing:.35px}
.summary{display:grid;grid-template-columns:1fr 1.3fr;gap:12px;padding:0 19px 13px}
.datacard{border:1px solid #e0e9e5;border-radius:12px;padding:12px 13px;background:#fff;min-width:0}
.datacard label{display:block;font-size:10px;letter-spacing:1.2px;font-weight:850;color:#528775;margin-bottom:6px;text-transform:uppercase}
.mainline{font-size:14px;font-weight:800;overflow-wrap:anywhere}.subline{font-size:11px;color:#586961;margin-top:5px;overflow-wrap:anywhere;line-height:1.5}
.timeline{height:7px;background:#e5f1eb;border-radius:7px;overflow:hidden;margin:0 19px 13px}.fill{height:100%;width:0;background:#12a47e;transition:width .13s linear}
.controls{display:flex;gap:7px;align-items:center;flex-wrap:wrap;padding:0 19px 15px}
button,select{border:1px solid #ccdcd4;border-radius:9px;background:#fff;color:#14221d;font:750 12px Inter,Arial,sans-serif;padding:10px 12px;min-height:39px;cursor:pointer}
button:hover{border-color:#239f78}button:focus-visible,select:focus-visible{outline:3px solid #9deac9;outline-offset:2px}
button.primary{background:#122c23;color:#aaffd7;border-color:#122c23}
button:disabled{opacity:.45;cursor:not-allowed}.spacer{flex:1}
select{padding-right:26px;max-width:100%}.trail{padding:13px 19px;background:#f7faf8;border-top:1px solid #e2eee8;display:grid;grid-template-columns:1.2fr 1fr;gap:12px}
.log{height:113px;overflow:auto;padding:0;margin:0;list-style:none}.log li{font:11px/1.65 ui-monospace,Consolas,monospace;color:#52635c;border-bottom:1px dotted #dce9e2;padding:2px 0}
.ok{color:#087956;font-weight:800}.fail{color:#b73236;font-weight:850}
.note{font-size:10.5px;line-height:1.6;color:#62756c;padding:12px 19px 14px;border-top:1px solid #e5eee9}
@media(max-width:650px){.hero{padding:16px}.canvas{padding:7px 5px}.title{font-size:17px}.stats{grid-template-columns:repeat(2,1fr);padding:7px 12px}.summary{grid-template-columns:1fr;padding:0 12px 13px}.controls{padding:0 12px 12px}.trail{grid-template-columns:1fr;padding:12px}.note{padding:12px}.spacer{display:none}}
@media(prefers-reduced-motion:reduce){.packet,.packet-return{filter:none}.fill{transition:none}}
"""


def build_replay_html(frame: pd.DataFrame, *, kind: str, heading: str = "Experiment playback") -> str:
    """Build a self-contained in-Streamlit interactive replay component."""
    if kind not in {"network", "servers", "concurrency"}:
        raise ValueError("Unsupported experiment type")
    events, total = build_replay_events(frame)
    event_json = json.dumps(events, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    meta = {
        "network": ("NETEM / NETWORK CONDITIONS", "Client → shaped network → resolver → query outcome", "Impairment gateway"),
        "servers": ("RESOLVER IMPLEMENTATIONS", "Client → selected resolver → upstream → query outcome", "Selected resolver"),
        "concurrency": ("CONCURRENT DNS QUERIES", "Workers → protocol → resolver → query outcome", "AdGuard / DNS"),
    }[kind]
    success = sum(e["ok"] for e in events)
    label = "MEASURED QUERY REPLAY" if events else "NO SAVED MEASUREMENTS"
    template = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>__CSS__</style></head><body>
<div class="replay" id="edns-replay" data-experiment="__KIND__">
<div class="hero"><div><p class="eyebrow">__TAG__</p><div class="title">__HEADING__</div></div><span class="live" id="r-state">__STATUS__</span></div>
<div class="canvas"><svg id="route-svg" viewBox="0 0 980 340" role="img" aria-label="A query-level explanatory replay of saved DNS requests across four protocol paths">
<defs><linearGradient id="halo" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#ecfbf4"/><stop offset="1" stop-color="#fcfffd"/></linearGradient></defs>
<rect x="12" y="21" width="956" height="292" rx="21" fill="url(#halo)" stroke="#e0ece5"/>
<rect x="30" y="133" width="141" height="123" rx="16" class="node"/><text x="100" y="160" text-anchor="middle" class="small">SOURCE</text>
<rect x="65" y="177" width="68" height="46" rx="7" fill="#10221b"/><rect x="71" y="183" width="56" height="30" rx="3" fill="#79dfbd"/><path d="M99 223v11m-15 0h30" stroke="#23372e" stroke-width="3"/><text x="101" y="250" text-anchor="middle" class="label">DNS client</text>
<rect x="808" y="133" width="142" height="123" rx="16" class="node"/><text x="879" y="160" text-anchor="middle" class="small">DESTINATION</text>
<rect x="850" y="177" width="59" height="18" rx="5" fill="#173e31"/><rect x="850" y="199" width="59" height="18" rx="5" fill="#173e31"/>
<circle cx="899" cy="185" r="3" fill="#87e9c5"/><circle cx="899" cy="207" r="3" fill="#87e9c5"/>
<text x="879" y="249" text-anchor="middle" class="label" id="resolver-name">__RESOLVER__</text>
<g id="all-paths">
<path id="route-do53" class="path" d="M 171 191 C 238 191 255 91 350 91 L 632 91 C 735 91 740 191 808 191"/>
<path id="route-dot" class="path" d="M 171 191 C 238 191 255 141 350 141 L 632 141 C 735 141 740 191 808 191"/>
<path id="route-doh" class="path" d="M 171 191 C 238 191 255 241 350 241 L 632 241 C 735 241 740 191 808 191"/>
<path id="route-doq" class="path" d="M 171 191 C 238 191 255 291 350 291 L 632 291 C 735 291 740 191 808 191"/>
</g>
<g><rect x="430" y="70" width="130" height="42" rx="12" fill="#f4f9f6" stroke="#e2efe7"/><text x="494" y="96" text-anchor="middle" class="lane-name">Do53 · UDP</text>
<rect x="430" y="120" width="130" height="42" rx="12" fill="#f4f9f6" stroke="#e2efe7"/><text x="494" y="146" text-anchor="middle" class="lane-name">DoT · TLS</text>
<rect x="430" y="220" width="130" height="42" rx="12" fill="#f4f9f6" stroke="#e2efe7"/><text x="494" y="246" text-anchor="middle" class="lane-name">DoH · HTTP/2</text>
<rect x="430" y="270" width="130" height="42" rx="12" fill="#f4f9f6" stroke="#e2efe7"/><text x="494" y="296" text-anchor="middle" class="lane-name">DoQ · QUIC</text></g>
<circle id="packet" r="10" class="packet"/><circle id="packet-return" r="10" class="packet-return"/>
<rect x="327" y="171" width="310" height="39" rx="14" fill="#101e18"/><text x="482" y="195" id="moving-caption" font-size="13" fill="#9ef0ca" text-anchor="middle" font-weight="750">Awaiting recorded queries</text>
<text x="487" y="332" class="small" text-anchor="middle">Visual route is schematic · timing is NOT to scale · not a packet capture</text>
</svg></div>
<div class="stats">
<div class="stat"><small>Saved attempts</small><b id="s-attempts">__TOTAL__</b></div>
<div class="stat"><small>Replayed successful</small><b id="s-success">__SUCCESS__</b></div>
<div class="stat"><small>Playback progress</small><b id="s-progress">0 / __VISIBLE__</b></div>
<div class="stat"><small>Replay cycle</small><b id="s-cycle">1</b></div>
</div>
<div class="summary"><div class="datacard"><label>Current observation</label><div class="mainline" id="obs-main">Press Play to replay measured queries</div><div class="subline" id="obs-sub">__SUBLINE__</div></div>
<div class="datacard"><label>Recorded experiment context</label><div class="mainline" id="obs-context">__CONTEXT__</div><div class="subline" id="obs-result">Observed query results are never modified by this replay.</div></div></div>
<div class="timeline"><div id="r-bar" class="fill"></div></div>
<div class="controls">
<button type="button" id="btn-play" class="primary" __DISABLED__>▶ Play</button>
<button type="button" id="btn-pause" __DISABLED__>Ⅱ Pause</button>
<button type="button" id="btn-stop" __DISABLED__>■ Stop</button>
<button type="button" id="btn-restart" __DISABLED__>↻ Restart</button>
<button type="button" id="btn-step" __DISABLED__>▸ Step</button>
<label style="font-size:11px;color:#52665d;font-weight:750" for="r-speed">Speed</label><select id="r-speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select>
<button type="button" id="btn-loop" aria-pressed="true">↺ Loop ON</button><div class="spacer"></div>
<label style="font-size:11px;color:#52665d;font-weight:750" for="r-filter">Transport</label><select id="r-filter"><option value="all">All 4</option><option value="do53">Do53</option><option value="dot">DoT</option><option value="doh">DoH</option><option value="doq">DoQ</option></select>
</div>
<div class="trail"><div><div class="eyebrow" style="color:#337f64">PLAYBACK LOG</div><ul id="r-log" class="log" aria-live="polite"><li>Recorded events appear here as they are replayed.</li></ul></div>
<div style="font-size:11.5px;color:#5c6c64;line-height:1.7"><b style="color:#19251e">__EXPLAIN__</b><br>▶ Play continuously replays recorded observations. Pause / Stop / Restart control only the animation; they do <b>not</b> start, stop, or resend real DNS queries. Step moves one saved observation forward.</div></div>
<div class="note">__FOOTER__</div></div>
<script>
'use strict';
const allEvents=__EVENTS__;
const root=document.getElementById('edns-replay');
const el=id=>document.getElementById(id);
const paths=Object.fromEntries(['do53','dot','doh','doq'].map(p=>[p,el('route-'+p)]));
const packet=el('packet'), responsePacket=el('packet-return'), caption=el('moving-caption');
const state={playing:false, index:0, phase:0, last:null, raf:0, speed:1, loop:true, cycle:1, passed:0, failed:0};
let filtered=allEvents.slice();
const reducedMotion=!!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
function clearMotion(){cancelAnimationFrame(state.raf);state.raf=0;state.last=null;packet.style.display='none';responsePacket.style.display='none';}
function setLabel(event){
 if(!event){el('obs-main').textContent='No recorded query selected';el('obs-sub').textContent='No synthetic results are displayed.';return;}
 el('obs-main').textContent=event.protocol.toUpperCase()+'  ·  '+(event.query||'DNS request');
 el('obs-sub').textContent=(event.time||'No timestamp')+'  ·  '+event.server+'  ·  '+(event.latency===null?'Latency unavailable':event.latency.toFixed(2)+' ms');
 const context=[event.scenario, event.workers+' worker'+(event.workers===1?'':'s')].filter(Boolean).join(' · ');
 el('obs-context').textContent=context;
 el('obs-result').textContent=event.ok ? ('PASS · '+(event.rcode||'NOERROR')) : ('FAIL · '+(event.error||'No valid DNS answer'));
 el('obs-result').className='subline '+(event.ok?'ok':'fail');
 if(event.server) el('resolver-name').textContent=event.server.length>15?event.server.slice(0,15):event.server;
}
function setPath(protocol){for(const [name,path] of Object.entries(paths)){path.classList.toggle('active',name===protocol);}}
function paintEvent(event,progress){
 const path=paths[event.protocol];if(!path)return;
 setPath(event.protocol);
 const length=path.getTotalLength();
 if(progress<0.53){
  const pt=path.getPointAtLength(length*(progress/0.53));packet.setAttribute('cx',pt.x);packet.setAttribute('cy',pt.y);packet.style.display='block';responsePacket.style.display='none';
  caption.textContent='REQUEST → '+event.protocol.toUpperCase();
 }else if(event.ok){
  const back=Math.min(1,(progress-0.53)/0.47);
  const pt=path.getPointAtLength(length*(1-back));responsePacket.setAttribute('cx',pt.x);responsePacket.setAttribute('cy',pt.y);responsePacket.style.display='block';packet.style.display='none';
  caption.textContent='RESPONSE ← '+(event.rcode||'NOERROR');
 }else{packet.style.display='none';responsePacket.style.display='none';caption.textContent='NO VALID RESPONSE · '+event.protocol.toUpperCase();}
}
function progressLabel(){el('s-progress').textContent=Math.min(state.index,filtered.length)+' / '+filtered.length;el('s-cycle').textContent=String(state.cycle);el('r-bar').style.width=(filtered.length?100*(state.index+state.phase)/filtered.length:0)+'%';}
function logLine(event){const li=document.createElement('li');li.textContent=(event.ok?'✓ PASS':'× FAIL')+'  '+event.protocol.toUpperCase()+'  '+(event.latency===null?'—':event.latency.toFixed(2)+'ms')+'  '+event.scenario;li.className=event.ok?'ok':'fail';const ul=el('r-log');if(ul.children.length===1&&ul.firstElementChild.textContent.startsWith('Recorded events'))ul.textContent='';ul.prepend(li);while(ul.children.length>9)ul.lastChild.remove();}
function commit(event){setLabel(event);state.index++;if(event.ok)state.passed++;else state.failed++;logLine(event);progressLabel();}
function clearReplay(){clearMotion();state.playing=false;state.index=0;state.phase=0;state.passed=0;state.failed=0;state.cycle=1;el('r-log').innerHTML='<li>Recorded events appear here as they are replayed.</li>';el('obs-main').textContent='Press Play to replay measured queries';el('obs-sub').textContent=filtered.length+' selected recorded attempts';el('obs-context').textContent='Saved experiment observations';el('obs-result').textContent='Animation controls do not alter DNS measurements.';el('obs-result').className='subline';el('resolver-name').textContent='__RESOLVER__';caption.textContent='Awaiting recorded queries';setPath(null);progressLabel();}
function begin(){if(!filtered.length)return;if(reducedMotion){el('r-state').textContent='REDUCED MOTION · USE STEP';return;}if(state.index>=filtered.length){state.index=0;state.phase=0;state.cycle++;}state.playing=true;el('r-state').textContent='REPLAYING SAVED DATA';state.last=null;state.raf=requestAnimationFrame(tick);}
function tick(now){if(!state.playing||!filtered.length)return;
 if(state.index>=filtered.length){if(state.loop){state.index=0;state.phase=0;state.cycle++;state.passed=0;state.failed=0;el('r-log').innerHTML='';}else{state.playing=false;clearMotion();el('r-state').textContent='REPLAY COMPLETE';caption.textContent='Saved query replay complete';progressLabel();return;}}
 const e=filtered[state.index];setLabel(e);if(state.last===null)state.last=now;
 const elapsed=Math.min(80,Math.max(0,now-state.last));state.last=now;state.phase+=elapsed/1450*state.speed;
 paintEvent(e,Math.min(1,state.phase));if(state.phase>=1){commit(e);state.phase=0;}
 progressLabel();state.raf=requestAnimationFrame(tick);
}
el('btn-play').addEventListener('click',()=>{if(state.playing)return;clearMotion();begin();});
el('btn-pause').addEventListener('click',()=>{if(state.playing){state.playing=false;clearMotion();el('r-state').textContent='PAUSED · SAVED REPLAY';caption.textContent='Paused';}else if(state.index<filtered.length){begin();}});
el('btn-stop').addEventListener('click',()=>{clearReplay();el('r-state').textContent='STOPPED';});
el('btn-restart').addEventListener('click',()=>{clearReplay();begin();});
el('btn-step').addEventListener('click',()=>{clearMotion();state.playing=false;if(!filtered.length)return;if(state.index>=filtered.length){state.index=0;state.cycle++;state.phase=0;}const e=filtered[state.index];paintEvent(e,1);commit(e);caption.textContent=e.ok?'OBSERVED SUCCESS':'OBSERVED FAILURE';el('r-state').textContent='STEP '+state.index+'/'+filtered.length;});
el('r-speed').addEventListener('change',e=>{state.speed=Math.max(.5,Math.min(4,Number(e.target.value)||1));});
el('btn-loop').addEventListener('click',e=>{state.loop=!state.loop;e.currentTarget.textContent=state.loop?'↺ Loop ON':'↺ Loop OFF';e.currentTarget.setAttribute('aria-pressed',String(state.loop));});
el('r-filter').addEventListener('change',e=>{filtered=e.target.value==='all'?allEvents.slice():allEvents.filter(v=>v.protocol===e.target.value);clearReplay();el('r-state').textContent=filtered.length?'FILTERED · READY':'NO OBSERVATIONS';});
clearReplay();if(!allEvents.length){el('r-state').textContent='NO RECORDED DATA';caption.textContent='Run this experiment to enable replay';}else if(reducedMotion){el('r-state').textContent='REDUCED MOTION · USE STEP';}
</script></body></html>"""
    replacements = {
        "__CSS__": _CSS,
        "__KIND__": kind,
        "__TAG__": meta[0],
        "__HEADING__": html.escape(heading),
        "__STATUS__": label,
        "__TOTAL__": str(total),
        "__SUCCESS__": str(success),
        "__VISIBLE__": str(len(events)),
        "__SUBLINE__": f"{len(events)} recorded attempts loaded (out of {total})" if events else "No experiment results found yet.",
        "__CONTEXT__": meta[1],
        "__RESOLVER__": meta[2],
        "__DISABLED__": "" if events else "disabled",
        "__EXPLAIN__": "Only results from the selected experiment run are replayed.",
        "__FOOTER__": f"Replay source: {len(events)} saved DNS request records. Real recorded values and failure states are displayed; animation speed is normalized and simultaneous requests are shown sequentially for clarity. Play loops until stopped (unless Loop is switched off).",
        "__EVENTS__": event_json,
    }
    for before, after in replacements.items():
        template = template.replace(before, after)
    return template


def render_replay(frame: pd.DataFrame, *, kind: str, heading: str = "Query replay", height: int = 950) -> None:
    import streamlit.components.v1 as components
    import streamlit as st
    markup = build_replay_html(frame, kind=kind, heading=heading)
    if hasattr(st, "iframe"):
        st.iframe(markup, height=height)
    else:
        components.html(markup, height=height, scrolling=False)
