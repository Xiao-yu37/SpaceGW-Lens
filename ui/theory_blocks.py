"""Compact, citation-backed theory panels for the calculation pages."""
from __future__ import annotations

import streamlit as st


def waveform_theory() -> None:
    with st.expander("理论基础与计算公式（波形与频域网格）", expanded=False):
        st.markdown(
            r"""
**源与探测器帧。** 页面输入的质量是源帧质量；对红移 \(z\) 的源，探测器帧质量为
\(M_{\rm det}=(1+z)M_{\rm src}\)。当前版本默认 \(z=0\)，因此页面中的质量与频率直接使用源帧/探测器帧同一数值。

**啁啾质量。** 对分量质量 \(m_1,m_2\)，\(M_c=(m_1m_2)^{3/5}/(m_1+m_2)^{1/5}\)，
总质量 \(M=m_1+m_2\)，对称质量比 \(\eta=m_1m_2/M^2\le 1/4\)。

**频域波形。** PyCBC/LALSuite 给出 \(\tilde h_+(f)=\mathcal A(f)e^{i\Psi(f)}\)，
\(\tilde h_\times(f)=\mathcal A_\times(f)e^{i\Psi_\times(f)}\)，本项目按
\(\tilde h(f)={\rm conj}\{\tilde h_{\rm PyCBC}(f)\}\) 进入透镜响应，与
\(\tilde h_L(f)=F(f)\tilde h(f)\) 的约定保持一致（Takahashi & Nakamura 2003, Eq. 1–2）。

**频域离散化。** 给定 \(\Delta f\)，\(T_{\rm FFT}=1/\Delta f\)；
\(f_{\rm Nyq}=1/(2\Delta t)\)；有效频点是同时满足
\(f_{\rm lower}\le f\le f_{\rm final}\)、\(f\le f_{\rm Nyq}\)、PSD 有限且频率落在 FFT 内的点。
时域图由同一频域数组的逆 FFT 得到，因此其时间长度为 \(2T_{\rm FFT}\) 的周期化表示。

**ISCO 参考频率。** 非自旋 Schwarzschild 近似
\(f_{\rm ISCO}=c^3/(6^{3/2}2\pi GM)\)；这是尺度提示，不是各进动/偏心模板的截断条件。

**主要文献。** Buonanno et al. 2009（TaylorF2/TaylorT4）；Husa et al. 2016 与 Khan et al. 2016（IMRPhenomD）；
Pratten et al. 2020（IMRPhenomXAS）；Hannam et al. 2014（IMRPhenomPv2）；
Bohé et al. 2017（SEOBNRv4）；Pürrer 2016（SEOBNRv4_ROM）。
完整 DOI/arXiv 对照见 **07 理论基础与参考文献**。
"""
        )


def analysis_theory() -> None:
    with st.expander("理论基础与计算公式（PSD、SNR 与噪声）", expanded=False):
        st.markdown(
            r"""
**单边 PSD 与内积。** 页面使用天空/偏振平均的有效单边功率谱 \(S_n(f)\)（单位 \(\mathrm{Hz}^{-1}\)）。
对两段频域复信号 \(a,b\)，匹配滤波内积定义为
\[
(a|b)=4\,\mathrm{Re}\int_{f_{\rm low}}^{f_{\rm high}}\frac{a(f)b^*(f)}{S_n(f)}\,df,
\qquad \rho=\sqrt{(h|h)}.
\]
离散求和对应 \(\rho^2=4\Delta f\sum_k |h(f_k)|^2/S_n(f_k)\)；`both` 模式把
\(|h_+|^2+|h_\times|^2\) 相加，`plus` 模式只使用 \(h_+\)。累计 SNR 用前缀和表示同一频带的贡献。

**方差/χ²。** 若实、虚部噪声方差为 \(S_n/(4\Delta f)\)，则
\(\chi^2=4\Delta f\sum_k |r_k|^2/S_n(f_k)\)，每个频点贡献两个自由度。
`mode=both` 时每频点四自由度。高斯对数似然的方差必须与噪声生成一致：
\(\ln\mathcal L=-\frac12\chi^2-\sum\ln(2\pi\sigma^2)+C_0\)。

**适用范围。** 这是单通道有效 PSD 加权分析；不含逐源天线方向图、完整 TDI 通道响应或探测器位置/时间调制。
因此 SNR 用于项目内部比较和噪声模型检查，不直接当作真实探测率。

**主要文献。** Finn 1992；Cutler & Flanagan 1994；PyCBC 的 Gaussian noise 与 analytical_space 实现；
LISA/Taiji/TianQin 有效 PSD 的探测器来源见 **07 理论基础与参考文献**。
"""
        )


def estimation_theory() -> None:
    with st.expander("理论基础与计算公式（PSO、RT-PSO-BR 与 Bilby）", expanded=False):
        st.markdown(
            r"""
**注入恢复。** 当前源参数固定，搜索两个透镜参数
\(\theta=(\log_{10}M_L,\ y)\) 或 \((\log_{10}\sigma_v,\ y)\)。
观测频域数据 \(d(f)=h(θ_{\rm true};f)+n(f)\)，噪声按单边 PSD 生成。
频率抽样步长 \(s\) 只保留每 \(s\) 个有效频点；这会改变有效频点数量、有效 SNR 和似然，
因此步长 1 与 4/8/16 的结果不能直接当作同一观测条件比较。

**χ² 与似然。** \(\chi^2(θ)=4\Delta f\sum_{k\in{\rm selected}}|d_k-h_k(θ)|^2/S_n(f_k)\)，
\(\ln\mathcal L(θ)=-\frac12\chi^2(θ)-\sum\ln(2\pi\sigma_k^2)+C_0\)。
页面同时报告真值处噪声 χ² 和恢复结果，避免只看“最优值”而忽略归一化。

**PSO。** 粒子位置 \(x_i\)、速度 \(v_i\) 更新为
\(v_i\leftarrow wv_i+c_1r_1(p_i-x_i)+c_2r_2(g-x_i)\)，
\(x_i\leftarrow x_i+v_i\)；每个粒子在给定边界内反射/截断。
**RT-PSO-BR** 是项目自定义变体：环形邻域、反射边界、同样的粒子/迭代预算。它不是文献中的标准算法名称。
两者使用同一初始粒子、边界和预算，便于公平比较收敛曲线与最终 χ²。

**Bilby + Dynesty。** 使用独立的 Bilby 先验和 Dynesty 嵌套采样；
页面报告 nlive、dlogz、种子、变量数、样本数、终止原因和最大迭代，并明确低预算结果不是充分收敛证明。
当前任务为固定源二维透镜参数，不代表完整 15 维 CBC 参数估计。

**主要文献。** Kennedy & Eberhart 1995；Clerc & Kennedy 2002；Skilling 2004；
Ashton et al. 2019（Bilby）；Speagle 2020（Dynesty）。详见 **07 理论基础与参考文献**。
"""
        )


def detector_theory() -> None:
    with st.expander("理论基础与计算公式（有效 PSD、ASD 与自定义探测器）", expanded=False):
        st.markdown(
            r"""
**单侧有效噪声。** 探测器页显示 \(S_n(f)\)、ASD \(\sqrt{S_n(f)}\) 与特征应变
\(\sqrt{fS_n(f)}\)。目前是天空与偏振平均的有效 TDI-1.5/2.0 灵敏度，
不包含逐源天线响应、完整 TDI 波形、轨道调制或方向依赖。

**自定义探测器。** 自定义模式把臂长 \(L\)、加速度噪声 \(S_a^{1/2}\) 与光学读出噪声
\(S_{\rm OMS}^{1/2}\) 传入 PyCBC 的 6-link 有效解析响应（与 Taiji 相同形式）。
页面元数据记录实际数值；这些参数会复用到 SNR、累计 SNR、参数估计的 PSD 与噪声生成。

**噪声与采样。** 若频域噪声每个实/虚部方差取 \(S_n(f)/(4\Delta f)\)，则
\(\chi^2\) 由 \(4\Delta f|r|^2/S_n\) 构成；这就是 `core/estimation/problem.py` 的噪声生成约定。
所有页面的噪声实现必须与该 PSD 约定一致，否则 SNR 和似然会自相矛盾。

**主要文献。** LISA 科学与技术要求；Taiji（Luo et al.）、TianQin（Luo et al. 2016）；
PyCBC `analytical_space` 的实际实现。完整 DOI/arXiv 与代码对应见 **07 理论基础与参考文献**。
"""
        )
