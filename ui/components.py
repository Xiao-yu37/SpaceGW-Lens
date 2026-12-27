"""Small HTML components used by the Streamlit pages."""
from __future__ import annotations

from html import escape
from urllib.parse import quote

import streamlit as st

from core.navigation import NavItem

TONE_CLASSES: dict[str, str] = {
    "info": "sgw-pill",
    "ok": "sgw-pill sgw-pill--ok",
    "warn": "sgw-pill sgw-pill--warn",
    "blocked": "sgw-pill sgw-pill--blocked",
    "muted": "sgw-pill sgw-pill--muted",
}

CALLOUT_CLASSES: dict[str, str] = {
    "info": "",
    "ok": "sgw-callout--ok",
    "warn": "sgw-callout--warn",
    "blocked": "sgw-callout--blocked",
}


def safe(value: object) -> str:
    return escape(str(value), quote=True)


def pill(text: str, tone: str = "info") -> str:
    css = TONE_CLASSES.get(tone, TONE_CLASSES["info"])
    return f'<span class="{css}">{safe(text)}</span>'


def page_header(
    kicker: str,
    title: str,
    description: str,
    *,
    badge_text: str | None = None,
    badge_tone: str = "info",
) -> None:
    badge = (
        f'<div>{pill(badge_text, badge_tone)}</div>' if badge_text is not None else ""
    )
    st.markdown(
        f"""
        <div class="sgw-page-header">
          <div class="sgw-page-header-row">
            <div>
              <div class="sgw-kicker">{safe(kicker)}</div>
              <h1>{safe(title)}</h1>
              <p class="sgw-lead">{safe(description)}</p>
            </div>
            {badge}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, hint: str | None = None) -> None:
    hint_html = f'<span class="sgw-section-hint">{safe(hint)}</span>' if hint else ""
    st.markdown(
        f'<div class="sgw-section-header"><h2>{safe(title)}</h2>{hint_html}</div>',
        unsafe_allow_html=True,
    )


def callout(title: str, body: str, tone: str = "info") -> None:
    css = CALLOUT_CLASSES.get(tone, "")
    st.markdown(
        f"""
        <div class="sgw-callout {css}">
          <div class="sgw-callout-title">{safe(title)}</div>
          <div class="sgw-callout-body">{safe(body)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def stat_card(label: str, value: str, note: str) -> None:
    st.markdown(
        f"""
        <div class="sgw-stat">
          <div class="sgw-stat-label">{safe(label)}</div>
          <div class="sgw-stat-value">{safe(value)}</div>
          <div class="sgw-stat-note">{safe(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def flow_step(index: int, title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="sgw-flow-step">
          <div class="sgw-flow-index">{index:02d}</div>
          <div class="sgw-flow-title">{safe(title)}</div>
          <div class="sgw-flow-body">{safe(body)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def module_card(
    item: NavItem,
    *,
    status_text: str,
    tone: str,
    description: str | None = None,
) -> str:
    href = f"?page={quote(item.key)}"
    return f"""
    <a class="sgw-module-card" href="{href}" target="_self">
      <div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:.5rem;">
          <span class="sgw-kicker" style="margin:0;">{safe(item.label.split(" ", 1)[0])}</span>
          {pill(status_text, tone)}
        </div>
        <div class="sgw-module-title">{safe(item.title)}</div>
        <div class="sgw-module-summary">{safe(description or item.summary)}</div>
      </div>
      <div class="sgw-module-bottom">
        <span class="sgw-kbd">{safe(item.phase)}</span>
        <span class="sgw-module-enter">进入 →</span>
      </div>
    </a>
    """


def stage_banner(phase: str, body: str) -> None:
    callout(
        f"{phase} 尚未接入真实计算",
        body,
        tone="warn",
    )
