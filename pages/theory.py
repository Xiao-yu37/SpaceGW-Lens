"""Page 07: curated theory notes and reproducible literature map."""
from __future__ import annotations

import streamlit as st

from core.context import AppContext
from ui.components import page_header, section_header


def _entry(title: str, citation: str, url: str, code_use: str) -> None:
    st.markdown(
        f"**{title}**  \n{citation}  \n"
        f"[原文/DOI/arXiv]({url})  \n"
        f"*代码对应：{code_use}*"
    )
    st.markdown("---")


def render(ctx: AppContext) -> None:
    page_header(
        "MODULE 07 · THEORY & REFERENCES",
        "理论基础与参考文献",
        "按主题整理本项目实际使用的引力波、透镜、探测器、信号处理和参数估计算法文献，"
        "并标注每篇文献对应的代码模块。工程阈值与项目自定义算法会单独标明，不冒充文献结论。",
        badge_text="课程答辩参考",
        badge_tone="info",
    )
    st.info(
        "本页只列出项目实际采用或用于核对公式/实现的文献。"
        "RT-PSO-BR、工程数值阈值和本项目自定义的报告/缓存机制不是外部文献算法。"
    )

    tabs = st.tabs(
        [
            "01 波形模型",
            "02 透镜波动光学",
            "03 空间探测器",
            "04 信号处理",
            "05 PSO 与 RT-PSO-BR",
            "06 贝叶斯估计",
            "07 软件与工具",
        ]
    )

    with tabs[0]:
        section_header("引力波波形模型", "模板与 PyCBC/LALSuite 入口")
        _entry(
            "Buonanno et al. (2009)",
            "A. Buonanno, B. R. Iyer, E. Ochsner, Y. Pan, B. S. Sathyaprakash, "
            "*Comparison of post-Newtonian templates for compact binary inspiral signals in "
            "gravitational-wave detectors*, Phys. Rev. D 80, 084043. DOI: 10.1103/PhysRevD.80.084043.",
            "https://doi.org/10.1103/PhysRevD.80.084043",
            "TaylorF2 / TaylorT4 的 PN 相位与振幅入口（core/waveform/generator.py）。",
        )
        _entry(
            "Husa et al. (2016); Khan et al. (2016)",
            "S. Husa et al., *Frequency-domain gravitational waves from nonprecessing black-hole "
            "binaries. I.*, Phys. Rev. D 93, 044006, DOI: 10.1103/PhysRevD.93.044006; "
            "S. Khan et al., *II. A phenomenological model for the advanced detector era*, "
            "Phys. Rev. D 93, 044007, DOI: 10.1103/PhysRevD.93.044007.",
            "https://doi.org/10.1103/PhysRevD.93.044006",
            "IMRPhenomD 的非进动 IMR 波形。",
        )
        _entry(
            "Pratten et al. (2020)",
            "G. Pratten et al., *Setting the cornerstone for a family of models for gravitational "
            "waves from compact binaries: The dominant harmonic for nonprecessing quasicircular black "
            "holes*, Phys. Rev. D 102, 064001. DOI: 10.1103/PhysRevD.102.064001.",
            "https://doi.org/10.1103/PhysRevD.102.064001",
            "IMRPhenomXAS 的 IMR 频域模型。",
        )
        _entry(
            "Hannam et al. (2014)",
            "M. Hannam et al., *Simple model of complete precessing black-hole-binary gravitational "
            "waveforms*, Phys. Rev. Lett. 113, 151101. DOI: 10.1103/PhysRevLett.113.151101.",
            "https://doi.org/10.1103/PhysRevLett.113.151101",
            "IMRPhenomPv2 的进动双黑洞近似。",
        )
        _entry(
            "Bohé et al. (2017)",
            "A. Bohé et al., *Improved effective-one-body model of spinning, nonprecessing binary "
            "black holes for the era of gravitational-wave astrophysics with advanced detectors*, "
            "Phys. Rev. D 95, 044028. DOI: 10.1103/PhysRevD.95.044028.",
            "https://doi.org/10.1103/PhysRevD.95.044028",
            "SEOBNRv4 的 EOB 时域波形。",
        )
        _entry(
            "Pürrer (2016)",
            "M. Pürrer, *Frequency domain reduced order model of aligned-spin effective-one-body "
            "waveforms with generic mass ratios and spins*, Phys. Rev. D 93, 064041. "
            "DOI: 10.1103/PhysRevD.93.064041.",
            "https://doi.org/10.1103/PhysRevD.93.064041",
            "SEOBNRv4_ROM 的 reduced-order frequency-domain representation；项目加载官方 "
            "`SEOBNRv4ROM_v3.0.hdf5` 数据文件。",
        )
        _entry(
            "SpinTaylorT4 / TaylorT4",
            "LALSuite 的 spin-precessing PN 实现；TaylorT4 为非自旋时间域模板，"
            "非零自旋由 LALSuite 明确拒绝。",
            "https://lscsoft.docs.ligo.org/lalsuite/",
            "SpinTaylorT4（仅当自旋模式允许）与 TaylorT4；参数校验位于 "
            "core/waveform/generator.py。",
        )

    with tabs[1]:
        section_header("引力透镜波动光学", "点质量、SIS 与时间延迟")
        _entry(
            "Takahashi & Nakamura (2003)",
            "R. Takahashi, T. Nakamura, *Wave Effects in the Gravitational Lensing of Gravitational "
            "Waves from Chirping Binaries*, Astrophys. J. 595, 1039–1051. "
            "DOI: 10.1086/377430; arXiv:astro-ph/0305055.",
            "https://doi.org/10.1086/377430",
            "点质量透镜 Eq. (17) 解析放大因子、Eq. (18) 时间延迟/几何极限，以及 SIS 的波动光学约定。",
        )
        _entry(
            "Matsunaga & Yamamoto (2006)",
            "N. Matsunaga, K. Yamamoto, *The finite source size effect and the wave optics in "
            "gravitational lensing*, JCAP 01 (2006) 023. DOI: 10.1088/1475-7516/2006/01/023; "
            "arXiv:astro-ph/0601701.",
            "https://doi.org/10.1088/1475-7516/2006/01/023",
            "SIS 解析放大因子级数的原始文献；当前实现使用其级数表达。",
        )
        _entry(
            "Wu et al. (2025)",
            "Wu et al. (2025), *Weak Lensing Approximation of Wave-optics Effects from General "
            "Symmetric Lens Profiles*, arXiv:2508.17486.",
            "https://arxiv.org/abs/2508.17486",
            "本项目 SIS 级数在 core/lens/sis.py 中采用的等价表达式形式；"
            "点质量主体仍以 T&N (2003) Eq. (17) 为依据。",
        )

    with tabs[2]:
        section_header("空间引力波探测器", "有效 PSD 与噪声模型")
        _entry(
            "LISA Definition Study Report / SciRD",
            "LISA Definition Study Report (2024), arXiv:2402.07571；LISA Science Requirements "
            "Document LISA-LCST-SGS-TN-001, Eq. (114)（PyCBC LISA SciRD 解析曲线来源）。",
            "https://arxiv.org/abs/2402.07571",
            "LISA 单侧、天空/偏振平均有效 PSD：core/detector/psd.py；不包含逐源天线响应或完整 TDI 波形。",
        )
        _entry(
            "Luo et al. (2020/2021) — Taiji",
            "Z. Luo et al., *The Taiji program: A concise overview*, Progress of Theoretical and "
            "Experimental Physics, ptaa083. DOI: 10.1093/ptep/ptaa083.",
            "https://doi.org/10.1093/ptep/ptaa083",
            "太极探测器背景；PyCBC analytical_space 的 6-link Taiji 有效灵敏度用于本项目有效 PSD。",
        )
        _entry(
            "Luo et al. (2016) — TianQin",
            "J. Luo et al., *TianQin: a space-borne gravitational wave detector*, "
            "Class. Quantum Grav. 33, 035010. DOI: 10.1088/0264-9381/33/3/035010.",
            "https://doi.org/10.1088/0264-9381/33/3/035010",
            "天琴探测器背景；PyCBC analytical_space 的 TianQin 分析有效灵敏度用于本项目有效 PSD。",
        )
        _entry(
            "PyCBC analytical_space",
            "PyCBC 官方源码：sensitivity_curve_lisa_scird, sensitivity_curve_taiji_analytical, "
            "sensitivity_curve_tianqin_analytical。",
            "https://pycbc.org/pycbc/latest/html/_modules/pycbc/psd/analytical_space.html",
            "core/detector/psd.py 的实际数值实现；文件元数据记录臂长、加速度噪声和 OMS 噪声。",
        )

    with tabs[3]:
        section_header("信号处理与匹配滤波", "PSD、噪声、SNR 与频域内积")
        _entry(
            "Finn (1992)",
            "L. S. Finn, *Detection, localization, and characterization of gravitational-wave "
            "bursts*, Phys. Rev. D 46, 5236. DOI: 10.1103/PhysRevD.46.5236.",
            "https://doi.org/10.1103/PhysRevD.46.5236",
            "匹配滤波和频域信噪比概念的经典参考。",
        )
        _entry(
            "Cutler & Flanagan (1994)",
            "C. Cutler, É. É. Flanagan, *Gravitational waves from merging compact binaries: "
            "How accurately can one extract the binary's parameters from the inspiral waveform?*, "
            "Phys. Rev. D 49, 2658. DOI: 10.1103/PhysRevD.49.2658.",
            "https://doi.org/10.1103/PhysRevD.49.2658",
            "匹配滤波似然和参数估计的背景；本项目频域 SNR 使用 4∫|h|²/S_n df 的单边 PSD 约定。",
        )
        _entry(
            "PyCBC Gaussian noise convention",
            "PyCBC 官方高斯噪声生成实现；单边 PSD 下复频域噪声每个实/虚部的方差为 "
            "S_n(f)/(4 Δf)。",
            "https://pycbc.org/pycbc/latest/html/_modules/pycbc/noise/gaussian.html",
            "core/estimation/problem.py 的噪声生成与高斯似然归一化；项目测试验证均值、方差、"
            "随机种子复现和 χ²/dof。",
        )

    with tabs[4]:
        section_header("粒子群优化与图拓扑", "PSO、环形邻域与边界处理")
        _entry(
            "Kennedy & Eberhart (1995)",
            "J. Kennedy, R. Eberhart, *Particle swarm optimization*, Proceedings of ICNN'95, "
            "pp. 1942–1948. DOI: 10.1109/ICNN.1995.488968.",
            "https://doi.org/10.1109/ICNN.1995.488968",
            "PSO 的全局拓扑思想；RT-PSO-BR 的环形拓扑和反射边界是项目自定义变体。",
        )
        _entry(
            "Clerc & Kennedy (2002)",
            "M. Clerc, J. Kennedy, *The particle swarm - explosion, stability, and convergence in "
            "a multidimensional complex space*, IEEE Trans. Evol. Comput. 6, 58–73. "
            "DOI: 10.1109/4235.985692.",
            "https://doi.org/10.1109/4235.985692",
            "粒子群收敛与邻域拓扑背景；环形交互相邻粒子的工程实现见 core/estimation/pso.py。",
        )
        st.warning(
            "RT-PSO-BR 不是文献中的标准算法名称。本项目将其定义为：环形邻域拓扑、"
            "位置截断/速度反射边界、与标准 PSO 相同的粒子数和迭代预算，并保留局部精修结果。"
        )

    with tabs[5]:
        section_header("贝叶斯参数估计与嵌套采样", "Bilby、Dynesty 与先验/后验")
        _entry(
            "Skilling (2004)",
            "J. Skilling, *Nested sampling*, AIP Conference Proceedings 735, 395–405. "
            "DOI: 10.1063/1.1835238.",
            "https://doi.org/10.1063/1.1835238",
            "Dynesty 嵌套采样和证据/后验计算的算法背景。",
        )
        _entry(
            "Ashton et al. (2019) — Bilby",
            "G. Ashton et al., *BILBY: A user-friendly Bayesian inference library for "
            "gravitational-wave astronomy*, ApJS 241, 27. DOI: 10.3847/1538-4365/ab06fc; "
            "arXiv:1811.02042.",
            "https://doi.org/10.3847/1538-4365/ab06fc",
            "core/estimation/sampling.py 的 Bilby 先验、似然和后验接口；本项目似然为 LensBilbyLikelihood。",
        )
        _entry(
            "Speagle (2020) — Dynesty",
            "J. S. Speagle, *dynesty: a dynamic nested sampling package for estimating Bayesian "
            "posteriors and evidences*, MNRAS 493, 3132–3158. DOI: 10.1093/mnras/staa278; "
            "arXiv:1904.02180.",
            "https://doi.org/10.1093/mnras/staa278",
            "嵌套采样器实现；页面暴露 nlive、dlogz、随机种子和最大迭代控制，低预算结果不称为充分收敛。",
        )
        st.caption(
            r"固定源 2D 搜索 $(\log_{10} M_L\ \mathrm{或}\ \log_{10}\sigma_v, y)$ 是本项目第一版设置；"
            "源参数、透镜红移和 SIS 距离当前固定。"
        )

    with tabs[6]:
        section_header("软件与工具", "代码实际依赖与版本")
        _entry(
            "PyCBC",
            "A. H. Nitz et al., *PyCBC: A toolkit for gravitational-wave astronomy*, "
            "Class. Quantum Grav. 33, 215004. DOI: 10.1088/0264-9381/33/21/215004; "
            "arXiv:1508.02357.",
            "https://doi.org/10.1088/0264-9381/33/21/215004",
            "波形生成、PyCBC PSD、FFT 约定、噪声与工程记录入口。",
        )
        _entry(
            "LALSuite",
            "LIGO Scientific Collaboration, *LALSuite: LIGO Algorithm Library Suite*.",
            "https://lscsoft.docs.ligo.org/lalsuite/",
            "PyCBC 底层的 LAL 波形模板、SEOBNRv4_ROM 数据和数值工具。",
        )
        _entry(
            "Streamlit / Plotly / NumPy / SciPy / mpmath",
            "项目页面与交互计算栈；具体版本见 docs/environment.md 和 requirements.txt。",
            "https://streamlit.io/",
            "七页操作界面、交互图表、数值计算和高精度验证。",
        )
        _entry(
            "本项目",
            "SpaceGW-Lens v0.7.0，代码与提交记录：https://github.com/Xiao-yu37/SpaceGW-Lens。",
            "https://github.com/Xiao-yu37/SpaceGW-Lens",
            "页面、模板适配、透镜响应、SNR、PSO/RT-PSO-BR、Bilby 封装、Docker 与实验记录。",
        )
