"""SpaceGW-Lens Streamlit entry point."""
from __future__ import annotations

import importlib

import streamlit as st

from core.context import build_context
from core.navigation import (
    LABEL_TO_ITEM,
    NAV_STATE_KEY,
    NAVIGATION,
    first_label,
    query_value_to_label,
)
from ui.theme import inject_theme

_QUERY_TRACK_KEY = "spacegw_last_page_param"

st.set_page_config(
    page_title="SpaceGW-Lens · 空间引力波透镜平台",
    page_icon="🌌",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_theme()

try:
    context = build_context()
except Exception as exc:  # configuration failures should be readable in the UI
    st.error(f"应用初始化失败：{type(exc).__name__}: {exc}")
    st.stop()


def _handle_navigation_change() -> None:
    """Keep the URL query parameter in step with the sidebar selection."""
    label = st.session_state.get(NAV_STATE_KEY)
    item = LABEL_TO_ITEM.get(label)
    if item is not None and st.query_params.get("page") != item.key:
        st.query_params["page"] = item.key


def resolve_initial_label() -> str:
    """Resolve a query-param deep link before the navigation widget is created."""
    raw_page = st.query_params.get("page")
    if isinstance(raw_page, list):
        raw_page = raw_page[0] if raw_page else None
    requested_label = query_value_to_label(raw_page)
    previous_raw = st.session_state.get(_QUERY_TRACK_KEY)
    if requested_label is not None and raw_page != previous_raw:
        st.session_state[NAV_STATE_KEY] = requested_label
    if NAV_STATE_KEY not in st.session_state:
        st.session_state[NAV_STATE_KEY] = requested_label or first_label()
    st.session_state[_QUERY_TRACK_KEY] = raw_page
    return st.session_state[NAV_STATE_KEY]


labels = [item.label for item in NAVIGATION]
selected_label = resolve_initial_label()

with st.sidebar:
    st.markdown(
        """
        <div class="sgw-brand">
          <div class="sgw-brand-mark">SGW</div>
          <div>
            <div class="sgw-brand-name">SpaceGW·Lens</div>
            <div class="sgw-brand-sub">空间引力波透镜化平台</div>
          </div>
        </div>
        <div class="sgw-sidebar-label">模块导航</div>
        """,
        unsafe_allow_html=True,
    )
    selected_label = st.radio(
        "模块导航",
        options=labels,
        key=NAV_STATE_KEY,
        label_visibility="collapsed",
        on_change=_handle_navigation_change,
    )
    st.toggle(
        "白底论文图表",
        key="chart_theme_paper",
        help="将 Plotly 图表切换为白底深色字，便于 PNG 截图和论文/课程报告排版；页面主题保持不变。",
    )
    env = context.environment
    ready = not env.missing_required
    status_label = "环境就绪" if ready else f"缺少 {len(env.missing_required)} 项依赖"
    status_class = "sgw-status-dot" if ready else "sgw-status-dot sgw-status-dot--warn"
    commit = f" · {env.git_commit[:7]}" if env.git_commit else ""
    st.markdown(
        f"""
        <div class="sgw-sidebar-footer">
          <div class="sgw-sidebar-status"><span class="{status_class}"></span>{status_label}</div>
          <div><strong>v{context.config.version}</strong> · Python {env.python_version}</div>
          <div>CPU 计算{commit}</div>
          <div class="sgw-sidebar-footer-note">真实检查 · 可复现实验记录</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

item = LABEL_TO_ITEM[selected_label]
page_module = importlib.import_module(f"pages.{item.module}")
page_module.render(context)
