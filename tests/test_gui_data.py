"""Validate GUI aggregation and rejection of incomplete files without Streamlit."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from gui.data import load_measurements, protocol_summary


def test_empty_result_directory(tmp_path: Path):
    a,b = load_measurements(tmp_path)
    assert a.empty and b.empty


def test_real_rows_and_no_invalid_files(tmp_path: Path):
    ok = tmp_path / 'concurrency_abc'
    ok.mkdir()
    (ok / 'raw.csv').write_text('success,protocol,experiment,latency_ms,workers\nTrue,doq,concurrency,5,1\nFalse,doq,concurrency,9,1\n', encoding='utf-8')
    invalid = tmp_path / 'not_a_run'
    invalid.mkdir()
    (invalid / 'raw.csv').write_text('protocol,x\ndot,2\n', encoding='utf-8')
    data,meta=load_measurements(tmp_path)
    assert len(data)==2
    assert data['success'].tolist()==[True,False]
    summary=protocol_summary(data)
    assert summary.iloc[0]['success_pct']==50
    assert summary.iloc[0]['median_ms']==5
    assert summary.iloc[0]['p95_ms']==5
