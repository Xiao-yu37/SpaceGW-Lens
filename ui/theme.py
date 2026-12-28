"""Visual theme for the scientific workbench.

The CSS is intentionally limited to presentation.  It does not perform any
scientific computation or hide incomplete features.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

_POLISH_CSS_PATH = Path(__file__).with_name("design_polish.css")
_PREMIUM_CSS_PATH = Path(__file__).with_name("premium.css")

THEME_CSS = """
<style>
:root {
  --sgw-bg: #06111f;
  --sgw-panel: rgba(12, 29, 48, 0.78);
  --sgw-panel-strong: rgba(14, 34, 56, 0.94);
  --sgw-border: rgba(139, 189, 225, 0.16);
  --sgw-border-strong: rgba(139, 189, 225, 0.30);
  --sgw-text: #e7f0fa;
  --sgw-muted: #9bb1c6;
  --sgw-accent: #6dd3ce;
  --sgw-accent-warm: #f2c14e;
  --sgw-info: #82baf2;
  --sgw-ok: #83e6c2;
  --sgw-warn: #f2c14e;
  --sgw-blocked: #ff9a86;
}

.stApp {
  background:
    radial-gradient(1100px 700px at 12% -10%, rgba(40, 128, 190, 0.18), transparent 58%),
    radial-gradient(900px 600px at 95% 0%, rgba(24, 124, 113, 0.10), transparent 60%),
    linear-gradient(180deg, #071322 0%, #050d18 56%, #040a12 100%);
  color: var(--sgw-text);
}

[data-testid="stAppViewContainer"] {
  background: transparent;
}

[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(7, 19, 33, 0.98), rgba(4, 11, 20, 0.99));
  border-right: 1px solid var(--sgw-border);
}

[data-testid="stSidebar"] > div:first-child {
  padding-top: 1.35rem;
}

[data-testid="stSidebar"] .stRadio [role="radiogroup"] {
  gap: 0.32rem;
}

[data-testid="stSidebar"] .stRadio label {
  display: flex;
  align-items: center;
  padding: 0.50rem 0.64rem;
  border: 1px solid transparent;
  border-radius: 10px;
  transition: background 140ms ease, border-color 140ms ease, color 140ms ease;
}

[data-testid="stSidebar"] .stRadio label:hover {
  background: rgba(109, 211, 206, 0.07);
  border-color: rgba(109, 211, 206, 0.18);
}

[data-testid="stSidebar"] .stRadio label p {
  font-size: 0.87rem;
  letter-spacing: 0.01em;
}

.block-container {
  max-width: 1480px;
  padding-top: 2.0rem;
  padding-bottom: 3.0rem;
}

h1, h2, h3 {
  color: var(--sgw-text);
  letter-spacing: -0.012em;
}

h2 {
  margin-top: 1.5rem;
}

p, li {
  color: var(--sgw-text);
}

a {
  color: var(--sgw-accent);
}

#MainMenu, footer {
  visibility: hidden;
}

header[data-testid="stHeader"] {
  background: transparent;
}

.sgw-brand {
  display: flex;
  align-items: center;
  gap: 0.72rem;
  padding: 0.25rem 0.15rem 1.0rem;
}

.sgw-brand-mark {
  width: 2.55rem;
  height: 2.55rem;
  border-radius: 13px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #041019;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.82rem;
  font-weight: 800;
  letter-spacing: 0.03em;
  background: linear-gradient(135deg, #b7f6ec 0%, #6dd3ce 48%, #3fa7bd 100%);
  box-shadow: 0 0 30px rgba(109, 211, 206, 0.22);
}

.sgw-brand-name {
  color: var(--sgw-text);
  font-size: 1.02rem;
  font-weight: 720;
  letter-spacing: 0.01em;
  line-height: 1.2;
}

.sgw-brand-sub {
  color: var(--sgw-muted);
  font-size: 0.69rem;
  line-height: 1.35;
  margin-top: 0.18rem;
}

.sgw-sidebar-label {
  color: var(--sgw-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.64rem;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  margin: 0.65rem 0 -0.2rem;
}

.sgw-sidebar-footer {
  border-top: 1px solid var(--sgw-border);
  margin-top: 1.35rem;
  padding-top: 0.85rem;
  color: var(--sgw-muted);
  font-size: 0.72rem;
  line-height: 1.75;
}

.sgw-sidebar-footer strong {
  color: var(--sgw-text);
  font-weight: 600;
}

.sgw-hero {
  position: relative;
  overflow: hidden;
  padding: 2.0rem 2.1rem 1.85rem;
  margin-bottom: 1.25rem;
  border-radius: 22px;
  border: 1px solid var(--sgw-border);
  background:
    linear-gradient(115deg, rgba(13, 37, 61, 0.93) 0%, rgba(9, 25, 43, 0.88) 58%, rgba(7, 24, 36, 0.80) 100%);
  box-shadow: 0 22px 70px rgba(0, 0, 0, 0.22);
}

.sgw-hero::after {
  content: "";
  position: absolute;
  width: 24rem;
  height: 24rem;
  right: -7rem;
  top: -11rem;
  border-radius: 50%;
  border: 1px solid rgba(109, 211, 206, 0.18);
  box-shadow:
    0 0 0 2.0rem rgba(109, 211, 206, 0.035),
    0 0 0 4.5rem rgba(109, 211, 206, 0.022);
  pointer-events: none;
}

.sgw-hero-kicker, .sgw-kicker {
  color: var(--sgw-accent);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.69rem;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  margin-bottom: 0.65rem;
}

.sgw-hero h1 {
  position: relative;
  z-index: 1;
  color: #f2f8ff;
  font-size: clamp(2.25rem, 4.4vw, 3.65rem);
  line-height: 1.06;
  margin: 0 0 0.8rem;
  font-weight: 700;
  letter-spacing: -0.035em;
}

.sgw-hero p.sgw-lead {
  position: relative;
  z-index: 1;
  color: #b7c9db;
  font-size: 1.03rem;
  line-height: 1.8;
  max-width: 60rem;
  margin: 0;
}

.sgw-hero-meta {
  position: relative;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 1.25rem;
}

.sgw-page-header {
  border-bottom: 1px solid var(--sgw-border);
  padding-bottom: 1.1rem;
  margin-bottom: 1.25rem;
}

.sgw-page-header h1 {
  color: #f1f8ff;
  font-size: clamp(1.85rem, 3.0vw, 2.6rem);
  line-height: 1.15;
  margin: 0.15rem 0 0.55rem;
  font-weight: 680;
}

.sgw-page-header .sgw-lead {
  color: var(--sgw-muted);
  line-height: 1.75;
  max-width: 70rem;
  margin: 0;
}

.sgw-page-header-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
}

.sgw-section-header {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  margin: 1.55rem 0 0.75rem;
}

.sgw-section-header h2 {
  font-size: 1.17rem;
  font-weight: 640;
  margin: 0;
}

.sgw-section-header .sgw-section-hint {
  color: var(--sgw-muted);
  font-size: 0.79rem;
}

.sgw-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35em;
  padding: 0.16rem 0.56rem;
  border-radius: 999px;
  border: 1px solid rgba(130, 186, 242, 0.25);
  background: rgba(130, 186, 242, 0.09);
  color: var(--sgw-info);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.66rem;
  font-weight: 600;
  line-height: 1.45;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.sgw-pill--ok {
  color: var(--sgw-ok);
  border-color: rgba(131, 230, 194, 0.25);
  background: rgba(131, 230, 194, 0.09);
}

.sgw-pill--warn {
  color: var(--sgw-warn);
  border-color: rgba(242, 193, 78, 0.25);
  background: rgba(242, 193, 78, 0.08);
}

.sgw-pill--blocked {
  color: var(--sgw-blocked);
  border-color: rgba(255, 154, 134, 0.25);
  background: rgba(255, 154, 134, 0.08);
}

.sgw-pill--muted {
  color: var(--sgw-muted);
  border-color: var(--sgw-border);
  background: rgba(155, 177, 198, 0.06);
}

.sgw-card {
  height: 100%;
  background: linear-gradient(155deg, rgba(15, 36, 59, 0.82), rgba(8, 22, 38, 0.72));
  border: 1px solid var(--sgw-border);
  border-radius: 16px;
  padding: 1.05rem 1.1rem;
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.12);
}

.sgw-card h3 {
  font-size: 0.98rem;
  margin: 0.28rem 0 0.45rem;
  font-weight: 640;
}

.sgw-card p {
  color: var(--sgw-muted);
  font-size: 0.84rem;
  line-height: 1.7;
  margin: 0;
}

.sgw-card-footer {
  margin-top: 0.85rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.sgw-module-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  height: 100%;
  min-height: 10.8rem;
  padding: 1.12rem 1.15rem;
  margin-bottom: 0.2rem;
  text-decoration: none !important;
  color: inherit !important;
  background: linear-gradient(155deg, rgba(15, 36, 59, 0.86), rgba(7, 20, 35, 0.76));
  border: 1px solid var(--sgw-border);
  border-radius: 16px;
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.10);
  transition: transform 160ms ease, border-color 160ms ease, background 160ms ease, box-shadow 160ms ease;
}

.sgw-module-card:hover {
  transform: translateY(-2px);
  border-color: rgba(109, 211, 206, 0.42);
  background: linear-gradient(155deg, rgba(18, 44, 69, 0.92), rgba(7, 23, 38, 0.82));
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.18);
}

.sgw-module-card .sgw-module-title {
  color: #eef7ff;
  font-size: 1.0rem;
  font-weight: 660;
  margin: 0.25rem 0 0.35rem;
}

.sgw-module-card .sgw-module-summary {
  color: var(--sgw-muted);
  font-size: 0.82rem;
  line-height: 1.65;
}

.sgw-module-card .sgw-module-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-top: 1rem;
}

.sgw-module-card .sgw-module-enter {
  color: var(--sgw-accent);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.72rem;
  font-weight: 600;
}

.sgw-stat {
  min-height: 7.6rem;
  background: rgba(10, 27, 45, 0.62);
  border: 1px solid var(--sgw-border);
  border-radius: 15px;
  padding: 0.95rem 1.05rem;
}

.sgw-stat-label {
  color: var(--sgw-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.63rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.sgw-stat-value {
  color: #eff8ff;
  font-size: 1.65rem;
  font-weight: 670;
  line-height: 1.25;
  margin: 0.42rem 0 0.25rem;
}

.sgw-stat-note {
  color: var(--sgw-muted);
  font-size: 0.76rem;
  line-height: 1.55;
}

.sgw-flow-step {
  min-height: 6.3rem;
  border-left: 2px solid rgba(109, 211, 206, 0.42);
  padding: 0.1rem 0 0.1rem 0.85rem;
}

.sgw-flow-index {
  color: var(--sgw-accent);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.64rem;
  letter-spacing: 0.1em;
}

.sgw-flow-title {
  color: var(--sgw-text);
  font-size: 0.86rem;
  font-weight: 600;
  margin: 0.25rem 0 0.2rem;
}

.sgw-flow-body {
  color: var(--sgw-muted);
  font-size: 0.76rem;
  line-height: 1.55;
}

.sgw-callout {
  border: 1px solid var(--sgw-border);
  border-left: 3px solid var(--sgw-info);
  background: rgba(12, 31, 51, 0.65);
  border-radius: 0 12px 12px 0;
  padding: 0.82rem 1rem;
  margin: 0.7rem 0 1rem;
}

.sgw-callout--warn {
  border-left-color: var(--sgw-warn);
}

.sgw-callout--blocked {
  border-left-color: var(--sgw-blocked);
}

.sgw-callout--ok {
  border-left-color: var(--sgw-ok);
}

.sgw-callout-title {
  color: var(--sgw-text);
  font-size: 0.85rem;
  font-weight: 640;
  margin-bottom: 0.2rem;
}

.sgw-callout-body {
  color: var(--sgw-muted);
  font-size: 0.82rem;
  line-height: 1.68;
}

.sgw-note {
  color: var(--sgw-muted);
  font-size: 0.78rem;
  line-height: 1.7;
}

.sgw-code-inline {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.79em;
  color: #c6e9ff;
  background: rgba(130, 186, 242, 0.08);
  border: 1px solid rgba(130, 186, 242, 0.12);
  border-radius: 5px;
  padding: 0.08em 0.35em;
}

.sgw-mini-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.82rem;
}

.sgw-mini-table th {
  color: var(--sgw-muted);
  font-weight: 600;
  text-align: left;
  padding: 0.55rem 0.65rem;
  border-bottom: 1px solid var(--sgw-border);
  background: rgba(12, 31, 51, 0.55);
}

.sgw-mini-table td {
  color: var(--sgw-text);
  padding: 0.55rem 0.65rem;
  border-bottom: 1px solid rgba(139, 189, 225, 0.08);
  vertical-align: top;
}

.sgw-mini-table tr:last-child td {
  border-bottom: 0;
}

.sgw-kbd {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.72rem;
  color: var(--sgw-muted);
}

.stButton > button {
  border-radius: 10px;
  border-color: rgba(109, 211, 206, 0.28);
  background: rgba(109, 211, 206, 0.08);
  color: var(--sgw-text);
}

.stButton > button:hover {
  border-color: rgba(109, 211, 206, 0.55);
  background: rgba(109, 211, 206, 0.14);
  color: #f5fbff;
}

[data-testid="stExpander"] {
  border-color: var(--sgw-border);
  background: rgba(9, 25, 42, 0.55);
}

[data-testid="stExpander"] summary {
  color: var(--sgw-text);
}

.stDataFrame {
  border: 1px solid var(--sgw-border);
  border-radius: 12px;
  overflow: hidden;
}

.stAlert {
  border-radius: 12px;
}

@media (max-width: 900px) {
  .sgw-hero {
    padding: 1.45rem 1.25rem;
  }
  .sgw-page-header h1 {
    font-size: 1.8rem;
  }
}
</style>
"""


def inject_theme() -> None:
    """Inject the shared scientific workbench styling and its polish pass."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)
    if _POLISH_CSS_PATH.is_file():
        polish_css = _POLISH_CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{polish_css}</style>", unsafe_allow_html=True)
    if _PREMIUM_CSS_PATH.is_file():
        premium_css = _PREMIUM_CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{premium_css}</style>", unsafe_allow_html=True)
