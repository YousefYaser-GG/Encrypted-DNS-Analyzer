"""GUI presentation: never confuse motion or unverified states with real measurements."""
import importlib.util
import sys
import types

if importlib.util.find_spec("streamlit") is None:
    sys.modules.setdefault("streamlit", types.ModuleType("streamlit"))

from gui.animation import flow_html
from gui.pages.live_lab import BENCH_RE, SMOKE_RE


def test_render_only_labels_explicit_pass_fail():
    html = flow_html({"do53": "pass", "dot": "fail", "doh": "pending"},
                     job=True, running=False)
    assert 'class="edns-lane pass"' in html
    assert 'class="edns-lane fail"' in html
    assert 'class="edns-lane pending"' in html
    assert "Statuses come from actual DNS test output" in html
    assert 'class="edns-flow job isdone"' in html


def test_running_flow_uses_css_motion_without_external_media():
    html = flow_html(running=True, job=True)
    assert 'class="edns-flow job play"' in html
    assert "@keyframes edns-packet" in html
    assert "prefers-reduced-motion" in html
    assert "http://" not in html and "https://" not in html


def test_smoke_output_parses_exact_transport_result():
    assert SMOKE_RE.match("[FAIL] do53    5005.84 ms rcode=- answers=0 Timeout: operation timed out").groups() == ("FAIL", "do53")
    assert SMOKE_RE.match("[PASS] doq      33.10 ms rcode=NOERROR answers=2 ").groups() == ("PASS", "doq")
    assert SMOKE_RE.match("random unrelated text") is None


def test_benchmark_progress_derived_from_actual_batch_line():
    line = "  concurrency adguard   doh  workers=5   6/10 successful"
    match = BENCH_RE.match(line)
    assert match and match.groups() == ("doh", "5", "6", "10")
