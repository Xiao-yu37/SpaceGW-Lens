"""Small shared Plotly helpers for dark research figures."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

# Okabe-Ito-derived high-contrast palette for dark and white paper modes.
UNLENSED_COLOR = "#56B4E9"
LENSED_COLOR = "#E69F00"
PLUS_COLOR = "#56B4E9"
CROSS_COLOR = "#E69F00"
SERIES_COLORS = (
    "#56B4E9",
    "#E69F00",
    "#009E73",
    "#D55E00",
    "#CC79A7",
    "#F0E442",
    "#0072B2",
    "#7F7F7F",
)


def base_layout(fig: go.Figure, x_title: str, y_title: str, *, x_log: bool = False, y_log: bool = False) -> None:
    paper = bool(st.session_state.get("chart_theme_paper", False))
    fig.update_layout(
        template="plotly_white" if paper else "plotly_dark",
        height=410,
        margin=dict(l=72, r=18, t=26, b=58),
        paper_bgcolor="#ffffff" if paper else "rgba(0,0,0,0)",
        plot_bgcolor="#ffffff" if paper else "rgba(0,0,0,0)",
        font=dict(color="#1c2733" if paper else "#d9e6f2", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hovermode="x unified",
    )
    grid_color = "rgba(40,65,90,0.16)" if paper else "rgba(139,189,225,0.12)"
    fig.update_xaxes(
        title_text=x_title,
        showgrid=True,
        gridcolor=grid_color,
        zeroline=False,
    )
    fig.update_yaxes(
        title_text=y_title,
        showgrid=True,
        gridcolor=grid_color,
        zeroline=False,
    )
    if x_log:
        fig.update_xaxes(type="log")
    if y_log:
        fig.update_yaxes(type="log")
