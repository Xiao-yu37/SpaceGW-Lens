"""Single source of truth for the seven-page navigation."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NavItem:
    key: str
    label: str
    title: str
    module: str
    phase: str
    summary: str


NAVIGATION: tuple[NavItem, ...] = (
    NavItem(
        key="home",
        label="01 系统首页",
        title="系统首页",
        module="home",
        phase="阶段 1",
        summary="项目定位、研究流程、环境状态与最近实验记录。",
    ),
    NavItem(
        key="waveform",
        label="02 波形生成",
        title="波形生成",
        module="waveform",
        phase="阶段 2",
        summary="PN、IMR、EOB 八种模板的分类、参数适配与比较。",
    ),
    NavItem(
        key="lens",
        label="03 透镜模型模拟",
        title="透镜模型模拟",
        module="lens",
        phase="阶段 3–4",
        summary="点质量与 SIS 的波动光学放大因子和透镜化波形。",
    ),
    NavItem(
        key="analysis",
        label="04 透镜化信号分析",
        title="透镜化信号分析",
        module="analysis",
        phase="阶段 5",
        summary="时域、频域、放大因子、PSD 加权 SNR 与参数扫描。",
    ),
    NavItem(
        key="estimation",
        label="05 参数估计",
        title="参数估计",
        module="estimation",
        phase="阶段 6",
        summary="PSO、RT-PSO-BR、Bilby+Dynesty 的注入恢复与比较。",
    ),
    NavItem(
        key="detector",
        label="06 探测器分析",
        title="探测器分析",
        module="detector",
        phase="阶段 7",
        summary="LISA、太极、天琴及自定义探测器的噪声与频带比较。",
    ),
    NavItem(
        key="theory",
        label="07 理论基础与参考文献",
        title="理论基础与参考文献",
        module="theory",
        phase="参考",
        summary="按主题整理实际使用的理论、公式来源和代码对应关系。",
    ),
)

DEFAULT_PAGE_KEY = "home"
NAV_STATE_KEY = "spacegw_navigation_label"

KEY_TO_ITEM: dict[str, NavItem] = {item.key: item for item in NAVIGATION}
LABEL_TO_ITEM: dict[str, NavItem] = {item.label: item for item in NAVIGATION}


def query_value_to_label(value: object) -> str | None:
    """Map a ``?page=<key>`` value to a navigation label."""
    if not isinstance(value, str):
        return None
    item = KEY_TO_ITEM.get(value)
    return item.label if item is not None else None


def first_label() -> str:
    return KEY_TO_ITEM[DEFAULT_PAGE_KEY].label
