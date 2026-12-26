"""Transport Plotly charts built exclusively from observed DNS measurements.

The chart layer never fabricates data or interpolates missing conditions.
It chooses bars for single conditions and connected, observed lines for real trends.
"""
from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .theme import WIDE

from .theme import DASHES, PALETTE, PROTO_LABELS

_BACKGROUND = "#FFFFFF"
_INK = "#152D44"
_MUTED = "#51677D"
_GRID = "#E6EDF2"
_ORDER = ["do53", "dot", "doh", "doq"]


def _axis_name(column: str) -> str:
    if column.endswith("pct"):
        return "Successful queries (%)"
    if "ms" in column:
        return "Latency (ms)"
    if column in ("observed_qps", "qps"):
        return "Completed queries / second"
    return column.replace("_", " ").title()


def _category_order(items: list) -> list:
    return sorted(items, key=lambda v: (_ORDER.index(str(v)) if str(v) in _ORDER else 9, str(v)))


def _style(fig: go.Figure, title: str, y_label: str, *, percent: bool = False, show_legend: bool = True) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0.025, xanchor="left", font=dict(size=20, color=_INK, family="Arial")),
        template="plotly_white", paper_bgcolor=_BACKGROUND, plot_bgcolor=_BACKGROUND,
        font=dict(family="Arial, sans-serif", size=13, color=_INK),
        height=395, margin=dict(l=64, r=28, t=77, b=64),
        showlegend=show_legend, bargap=0.30, bargroupgap=0.12,
        legend=dict(orientation="h", x=0, y=-0.25, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=_MUTED, size=11)),
        hovermode="x unified", hoverlabel=dict(bgcolor="#202020", font_color="#FFFFFF"),
        transition=dict(duration=220),
    )
    fig.update_xaxes(showline=True, linewidth=1.2, linecolor="#BDBDBD", showgrid=False,
                     ticks="outside", tickcolor="#BDBDBD", zeroline=False,
                     automargin=True, tickfont=dict(color=_MUTED, size=12))
    fig.update_yaxes(title=dict(text=y_label, font=dict(color=_MUTED, size=12)),
                     showline=False, zeroline=False, gridcolor=_GRID, gridwidth=1,
                     automargin=True, tickfont=dict(color=_MUTED, size=12), rangemode="tozero")
    if percent:
        fig.update_yaxes(range=[0, 105], ticksuffix="%")
    return fig


def _data_present(frame: pd.DataFrame, x: str, y: str) -> bool:
    if frame is None or frame.empty or x not in frame or y not in frame:
        st.info("No measured observations available. Run an experiment in Live Lab first.")
        return False
    return True


def _plot(fig: go.Figure) -> None:
    st.plotly_chart(fig, **WIDE,
                    config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


def plot_bar(frame, x: str, y: str, title: str, *, color: str = "protocol", groups: bool = True):
    """Group measured values by series without inventing intermediate samples."""
    if not _data_present(frame, x, y):
        return
    work = frame.copy()
    work[y] = pd.to_numeric(work[y], errors="coerce")
    work = work.dropna(subset=[x, y])
    if work.empty:
        st.info("This chart has no valid recorded values.")
        return
    fig = go.Figure()
    proto_axis = x == "protocol" and color == "protocol"
    if proto_axis:
        # A single trace avoids large, awkward gaps from 4 separate single-category series.
        work = work.copy()
        work["_order"] = work[x].map({name: i for i, name in enumerate(_ORDER)}).fillna(99)
        work = work.sort_values(["_order", x])
        colors = [PALETTE.get(str(v), "#999999") for v in work[x]]
        labels = [PROTO_LABELS.get(str(v), str(v).upper()) for v in work[x]]
        fig.add_trace(go.Bar(x=labels, y=work[y], marker_color=colors,
                             marker_line=dict(color="#151515", width=.4),
                             width=.60, text=[f"{v:.3f}" if v < 10 else f"{v:.1f}" for v in work[y]],
                             textposition="outside", textfont=dict(size=12, color=_INK),
                             cliponaxis=False,
                             hovertemplate="%{x}<br>%{y:.2f}<extra></extra>"))
    else:
        if color in work:
            categories = _category_order(work[color].dropna().unique().tolist())
        else:
            categories = ["Measured"]
        for i, category in enumerate(categories):
            subset = work[work[color] == category] if color in work else work
            if subset.empty:
                continue
            tint = PALETTE.get(str(category), ["#191919", "#555555", "#969696", "#BDBDBD"][i % 4])
            label = PROTO_LABELS.get(str(category), str(category).title())
            fig.add_trace(go.Bar(name=label, x=subset[x], y=subset[y],
                                 marker=dict(color=tint, line=dict(color="#1a1a1a", width=.35)),
                                 text=[f"{v:.3f}" if v < 10 else f"{v:.1f}" for v in subset[y]] if len(work) <= 12 else None, textposition="outside",
                                 textfont=dict(color=_MUTED, size=10), cliponaxis=False,
                                 hovertemplate="%{x}<br>%{y:.2f}<extra>%{fullData.name}</extra>"))
    fig.update_layout(barmode="group" if groups else "stack")
    _style(fig, title, _axis_name(y), percent=y.endswith("pct"), show_legend=not proto_axis)
    _plot(fig)


def plot_line(frame, x: str, y: str, title: str, *, color: str = "protocol"):
    """Plot observed points connected ONLY when at least two X values exist."""
    if not _data_present(frame, x, y):
        return
    work = frame.copy()
    work[x] = pd.to_numeric(work[x], errors="coerce")
    work[y] = pd.to_numeric(work[y], errors="coerce")
    work = work.dropna(subset=[x, y])
    if work.empty:
        st.info("This chart has no valid recorded values.")
        return
    if work[x].nunique() < 2:
        plot_bar(frame, x, y, title, color=color)
        return
    fig = go.Figure()
    categories = _category_order(work[color].dropna().unique().tolist()) if color in work else ["Measured"]
    for index, cat in enumerate(categories):
        subset = work.loc[work[color] == cat].copy() if color in work else work.copy()
        # Multiple runs at a worker level are aggregated by the median of observed measurements.
        subset = subset.groupby(x, as_index=False)[y].median().sort_values(x)
        if subset.empty:
            continue
        tint = PALETTE.get(str(cat), ["#152D44", "#555555", "#888888", "#B9B9B9"][index % 4])
        label = PROTO_LABELS.get(str(cat), str(cat).title())
        if len(subset) == 1:
            fig.add_trace(go.Bar(x=subset[x], y=subset[y], name=label, marker_color=tint))
        else:
            fig.add_trace(go.Scatter(
                x=subset[x], y=subset[y], name=label,
                mode="lines+markers", connectgaps=False,
                line=dict(color=tint, width=3.6, dash=DASHES.get(str(cat), "solid"), shape="linear"),
                marker=dict(size=9, symbol=["circle", "square", "diamond", "triangle-up"][index % 4],
                            color="#FFFFFF", line=dict(color=tint, width=2.4)),
                hovertemplate="Workers %{x}<br>%{y:.3f}<extra>%{fullData.name}</extra>",
            ))
    if not fig.data:
        st.info("No measured series to display.")
        return
    _style(fig, title, _axis_name(y), percent=y.endswith("pct"))
    fig.update_xaxes(title="Concurrent workers", tickvals=sorted(work[x].unique()))
    _plot(fig)
