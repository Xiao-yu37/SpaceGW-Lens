# 运行环境与模板兼容性检查报告

- 检查日期：2026-12-27
- 检查方式：本地只读检查；仅生成短时测试波形，未下载或安装任何内容
- 检查环境：Windows 11 + WSL2，Ubuntu 22.04.5，WSL 发行版 `Ubuntu-PyCBC-Test2`
- 参考材料：用户提供的《空间引力波科研环境配置说明》（2026-12-27）

## 1. 结论摘要

1. WSL 科研环境可用，`/root/pycbc-env` 中 PyCBC、LALSuite、Bilby、Dynesty 和主要 LISA 工具包均可导入，`pip check` 无损坏依赖。
2. 初始缺失的 Python 包：`streamlit`、`plotly`、`pytest`。
3. WSL 中有可参考的旧科研脚本，但没有名为 SpaceGW-Lens 的完整六页面平台。
4. 在初始快速兼容性测试中，八种模板有 7 种能生成测试波形；`SEOBNRv4_ROM` 当时因缺少 LAL 官方数据文件 `SEOBNRv4ROM_v3.0.hdf5` 失败。该文件现已补齐并验证，见第 9 节。
5. `TaylorT4` 是 LAL 的非自旋模板：非零自旋会报错，零自旋可以生成。
6. 初始检查时 Docker、GitHub CLI、Git 全局身份和 GitHub 认证不存在；阶段 8 已补齐 Docker、GitHub CLI 与 GitHub 授权，见第 9 节。

## 2. Python 与依赖

### 2.1 解释器与虚拟环境

| 项目 | 实测值 |
|---|---|
| 系统 Python | `/usr/bin/python3`，3.10.12 |
| 科研虚拟环境 | `/usr/bin/python3.11 -m venv /root/pycbc-env` |
| 科研 Python | 3.11.18 |
| 虚拟环境基解释器 | `/usr/bin/python3.11` |
| 基线 Python | `/root/pycbc-env/bin/python` |
| GPU/CUDA | 用户文档说明未配置；本次未测试 GPU |

### 2.2 主要软件版本

| 软件 | 版本 | 用途 |
|---|---:|---|
| PyCBC | 2.12.1 | 双黑洞波形与数据分析 |
| LALSuite | 8.0.2（pip 元数据） | 底层波形和物理计算；`lal.__version__` 报告 8.0.1.1 |
| Bilby | 2.8.2 | 贝叶斯推断 |
| Dynesty | 3.1.0 | 嵌套采样 |
| NumPy | 2.4.6 | 数值计算 |
| SciPy | 1.17.1 | 数值积分和信号处理 |
| Matplotlib | 3.11.2 | 科研绘图 |
| h5py | 3.14.0 | HDF5 数据读写 |
| pandas | 3.1.2 | 表格与数据整理 |
| lisainstrument | 1.9.0 | LISA 仪器/噪声模拟 |
| lisaorbits | 2.4.2 | LISA 轨道 |
| lisagwresponse | 2.5.0 | LISA 引力波响应 |
| pytdi | 2.2.1 | TDI 处理 |
| lisaanalysistools | 1.2.8 | LISA 分析工具集合 |
| fastlisaresponse | 1.1.17 | LISA 响应加速；第一版不依赖 |
| Streamlit | 检查时缺失 | 六页面 UI |
| Plotly | 检查时缺失 | 交互图表 |
| pytest | 检查时缺失 | 测试 |

其他已验证存在或由用户环境说明记录的工具包括 Astropy 8.0.3、Healpy 1.20.1、Corner 2.3.0、Joblib 1.6.0、mpmath 1.4.1、Numba 0.68.1、GCC/G++、CMake、Ninja、pybind11。

说明：`FastLISAResponse` 的 CPU 后端曾出现过 SIGILL；用户环境说明记录了重新编译并验证通过的过程。本项目第一版仍按原需求不依赖该后端，以免把环境特定编译结果变成强制前置条件。

### 2.3 计算资源

- WSL 中可见 16 个逻辑 CPU，内存约 7.5 GiB；AMD Ryzen 7 5800H（用户环境说明）。
- 当前使用 CPU 计算，不能假定 GPU 可用。
- WSL 根文件系统可用约 234 GiB，Windows C 盘可用约 77 GiB（检查时）。

## 3. 工具链状态

| 工具 | 实测结果 |
|---|---|
| Git | `/usr/bin/git`，2.34.1 |
| Git 全局 `user.name` | 未设置 |
| Git 全局 `user.email` | 未设置 |
| Git 凭据文件 | 未发现 `~/.git-credentials` |
| SSH 密钥 | 未发现 `~/.ssh/id_ed25519` 或 `id_rsa` |
| GitHub CLI (`gh`) | 初始未安装；阶段 8 安装 2.108.0 |
| GitHub 配置目录 | 未发现 `~/.config/gh/hosts.yml` |
| Docker | 初始检查时未安装；阶段 8 已在 WSL 安装 29.1.3，见第 9 节 |
| Windows Git | 未安装 |
| Windows Docker Desktop | 未发现 |

因此当前只能建立本地 Git 仓库；远程仓库地址、提交身份和认证需要用户补充。

## 4. 已有科研代码盘点

### 4.1 WSL `/root/Gravitational_Waves`

包含多个科研练习和原型脚本，另有两个结果目录。与本项目直接相关的文件包括：

- `IMRPhenomD_PointMass_Lensing.py`、`TaylorF2_PointMass_Lensing_Simple.py`：点质量透镜和 PyCBC 波形。
- `生成点质量透镜化引力波/衍射积分/TaylorF2_LISA_PointMass_Lensing_Final.py`：面向 LISA 波段和高品质因数透镜的 TaylorF2/点质量积分脚本，使用 mpmath/quad。
- `师哥2论文复现/IMRPhenomD_SIS.py`：SIS 几何光学双像公式，使用流量比和时间延迟。
- `PSO_best_match.py`：多探测器网络 PSO 脚本，包含外参数求解和局部网络拓扑；其问题定义不等于本项目要求的透镜参数 PSO。
- `Lensing_Results/`、`IMRPhenomD_Lensing_Results/`：已有图像。
- 还包括 PyCBC 学习、LIGO 数据、波形模板对比等脚本和教材手册。

### 4.2 WSL `/root/GW_Lensing`

仅有：

- `data/01_unlensed_waveform.csv`
- `figures/01_unlensed_waveform.png`

不是完整平台。

### 4.3 Windows 工作区已有相关原型

- `lensed-gw/`：点质量透镜波动光学、PyCBC 频域波形、端到端 IFFT、自检和说明文档；包含解析解/几何光学对照和第二像延迟测试。
- `lens-proto/`：点质量透镜 1F1 级数的小型验证脚本。
- `pycbc-course/`、`lisa-learning/`：学习手册和练习脚本。
- 这些目录均未发现 Streamlit 六页面平台或完整参数估计/贝叶斯整合。

结论：不存在可直接继承的 SpaceGW-Lens 完整原型。上述脚本可作为阶段 2–6 的参考与审查对象，但不能未经验证就作为本项目物理实现的正确性依据。

## 5. 八种波形模板快速兼容性测试

### 5.1 测试条件

- `m1 = 30 M_sun`，`m2 = 25 M_sun`
- `distance = 1000 Mpc`，`inclination = pi/3`，`coa_phase = 0`
- `f_lower = 20 Hz`，`f_final = 512 Hz`
- 频域模板：`delta_f = 0.25 Hz`
- 时域模板：`delta_t = 1/2048 s`（必须显式提供）
- 初始共同条件：`spin1z = 0.1`，`spin2z = 0.0`，x/y 自旋分量为 0
- 每个模板在独立子进程中运行，超时 180 s
- 目的：确认 PyCBC/LALSuite 的调用兼容性，不是波形精度验收或参数估计结果

### 5.2 实测结果

| 模板 | 类别/域 | 结果 | 观测 |
|---|---|---|---|
| TaylorF2 | PN / 频域 | 成功 | 2049 点，有效带 20–512 Hz |
| TaylorT4 | PN / 时域 | 零自旋成功；非零自旋失败 | 非零自旋报 `Non-zero spins were given, but this is a non-spinning approximant`；零自旋生成 2021 点 |
| SpinTaylorT4 | PN / 时域 | 成功 | 初始对齐自旋 2074 点；后续三维自旋进动组合也已成功 |
| IMRPhenomD | IMR / 频域 | 成功 | 2049 点，有效带 20–511.75 Hz |
| IMRPhenomXAS | IMR / 频域 | 成功 | 2049 点，有效带 20–512 Hz |
| IMRPhenomPv2 | IMR / 频域 | 成功 | 初始对齐自旋 2049 点；后续三维自旋进动组合也已成功 |
| SEOBNRv4 | EOB / 时域 | 成功 | 2307 点，时长约 1.126 s，生成约 0.265 s |
| SEOBNRv4_ROM | EOB / 频域 | 失败（环境数据缺失） | PyCBC/LAL 报缺少 `SEOBNRv4ROM_v3.0.hdf5`；模板本身在可用列表中 |

`SEOBNRv4_ROM` 的原始错误要点：

```text
Unable to resolve data file 'SEOBNRv4ROM_v3.0.hdf5' in $LAL_DATA_PATH.
LALSuite versions >= 7.25 require data files from the LALSuite waveform data distribution.
```

没有在本地任何搜索路径中找到该文件。启用它需要下载官方 LALSuite waveform data，下载前必须说明来源、大小和存放位置并取得用户确认。

### 5.3 对开发的影响

1. 模板适配层不能假设所有模板接受相同参数。`TaylorT4` 需要单独处理零自旋约束。
2. 时域模板必须显式处理采样步长；PyCBC 对 `TaylorT4` 在不提供 `delta_t` 时会要求补全。
3. `SEOBNRv4_ROM` 要作为“模板可用但数据缺失”的状态显示，不能标记为 Python 包缺失，也不能伪造结果。
4. PyCBC 2.12.1 中顶层没有 `pycbc.waveform.get_available_waveform_approximants`；可用接口是 `pycbc.waveform.waveform.fd_approximants()`、`td_approximants()` 等。适配层应使用当前版本实际存在的接口。
5. 初检本身不能证明模板在空间引力波波段都适用；阶段 2 开始后已补充 LISA 大质量低频工况和进动自旋实测，见 5.4 节。

### 5.4 阶段 2 的补充实测

统一波形模块实现前后，补充了以下真实探测（2026-12-27；均为零噪声源端波形，不是探测器数据）：

- **恒星级统一网格**：`m1=30 M_sun`、`m2=25 M_sun`、`f=20–512 Hz`、`delta_f=0.25 Hz`、`nyquist_factor=2`。七个可用模板逐项生成成功；统一有效频点 1969 个，频域数组长度 4097，时间样点 8192，时间步长 `1/2048 s`。TaylorF2、TaylorT4、SpinTaylorT4 产生 ISCO 适用性警告，因为 512 Hz 超过 55 M_sun 系统的非自旋转 ISCO 估计（约 80 Hz）。
- **LISA 大质量窄带**：`m1=m2=1e6 M_sun`、`D_L=6608 Mpc`、`f=4e-4–2.2e-3 Hz`、`delta_f=1/2^18 Hz`、`nyquist_factor=2`。TaylorF2、TaylorT4、SpinTaylorT4、IMRPhenomD、IMRPhenomXAS、IMRPhenomPv2 直接生成成功；有效频点 472 个。SEOBNRv4 在 `nyquist_factor=2` 和 4 时因 `Ringdown frequency > Nyquist frequency` 失败，自动重试到 8 后成功，时间样点由 2304 增加到 9216，活动频带与分析频率网格不变。
- **三维自旋/进动**：`m1=30 M_sun`、`m2=25 M_sun`、`spin1=(0.2,0.1,0.1)`、`spin2=(-0.1,0.05,0)`；SpinTaylorT4 和 IMRPhenomPv2 均成功生成。TaylorT4 在零自旋下成功，非零自旋失败。
- **频域/时域约定**：IMRPhenomD 的原生时域波形与 PyCBC 频域逆变换的峰值时间一致（约 `t=-0.004883 s`），瞬时频率均随时间升高；旧脚本中的手工 `np.fft.fft` 约定得到镜像的时间序列（瞬时频率随时间降低），因此阶段 2 采用 PyCBC 的 `to_timeseries`/`to_frequencyseries` 约定，没有复用旧脚本的时域转换函数。
- **自动测试**：上述路径已进入 `tests/test_waveform.py` 和 `tests/test_app.py`；当前整套测试 113 passed。
- **界面实跑**：真实 Chrome 中打开 `?page=waveform`，提交默认 LISA 参数，页面显示真实时域/频域/相位图；切换标签页并点击“保存到实验记录”后，创建包含 `manifest.json`、`waveform.json` 和 `waveform.npz` 的真实运行记录。

## 6. 许可检查

| 依赖 | 许可信息 |
|---|---|
| PyCBC 2.12.1 | GPLv3（元数据 classifier） |
| LALSuite 8.0.2 | GPL-2.0-or-later（元数据 License-Expression） |
| Bilby 2.8.2 | MIT |
| NumPy | BSD-3-Clause 等组合 |
| SciPy | BSD 类 |
| Matplotlib | PSF 类 |
| pandas / h5py | BSD-3-Clause |

建议项目采用 `GPL-3.0-or-later`，与 PyCBC/LALSuite 的 GPL 许可兼容。可选的 LISA 工具包和任何后续复用的第三方代码需在发布前继续核对。

## 7. 阶段 1 与阶段 2 实现后的环境更新

2026-12-27 在用户确认后，从 PyPI 向项目独立环境安装了以下顶层包（及自动解析的传递依赖）：

- Streamlit 1.69.0
- Plotly 7.3.0
- pytest 9.2.0

项目虚拟环境位于 `SpaceGW-Lens/.venv`，没有修改 `/root/pycbc-env`。该环境创建时使用了 `--system-site-packages`，并通过 `.pth` 引用 `/root/pycbc-env/lib/python3.11/site-packages`。这样做复用了已验证的 PyCBC/LALSuite/Bilby/Dynesty，也避免重复安装所有科学包；代价是它同时能看到 Ubuntu 的系统站点包。

已知非项目问题：在这个开发用环境运行 `pip check` 会报告系统包 `pygobject` 缺少 `pycairo`。这两个都不是本项目的依赖，也不影响六页面运行或测试。干净环境安装和 Docker 应在阶段 8 另行验证；本项目不会把这个系统警告当作项目依赖缺失。

安装后运行状态：

- 当前全量测试：`113 passed`，命令：`.venv/bin/python -m pytest -q`（2026-12-27，第二轮波形派生量/工作流继承/Bilby 模式/三个示例后）。
- 七页面 AppTest 逐页通过；首页环境体检按钮能创建真实运行记录和产物；波形页面可通过表单真实生成并保存运行记录。
- `scripts/check_env.py` 与 `scripts/run_app.sh` 已提供。
- 实际 Streamlit 服务于 2026-12-27 启动在 `http://127.0.0.1:8501`，`/_stcore/health` 返回 `ok`，根路径 HTTP 200。
- 使用本机 Chrome 无头模式和 DevTools 协议等待前端渲染后，读取到首页、波形页的真实 DOM 内容；`?page=waveform` 深链接、模板表单、标签页和真实运行记录保存均已验证。
- 在真实 Chrome 页面点击“保存当前环境体检记录”后，界面显示成功消息，并生成运行 `20261227T041147Z-run-4ca723`（`results/runs/`，结果目录被 Git 忽略）。

## 8. 检查后的待办

- 索取或补齐 GitHub 仓库信息、提交身份和认证，建立首次提交并推送。
- 在阶段 2 解决或明确标注 `SEOBNRv4_ROM` 数据依赖。
- 在阶段 8 之前准备 Docker 并实际构建；任何安装/镜像下载前先告知用户。
- 将初始快速兼容性测试进一步整理为可复现的 `scripts/probe_waveforms.py`；当前阶段 2 测试已覆盖主要路径，但初始生成条件的原始日志尚未全部脚本化。
- 补齐多模板比较与详细的模板适用范围记录。
- 设计并验证干净的 Linux 安装（不复用 Ubuntu 系统站点包）。

## 9. 阶段 3–8 实施更新（2026-12-27 晚间）

- 当前测试：`113 passed`；真实 AppTest 覆盖七页渲染、波形表单/保存、透镜表单/保存、分析页 SNR、探测器切换后的结果失效、三个示例预设、报告生成、上一步工作流继承和参数估计 PSO 表单。
- 点质量透镜：以 Takahashi & Nakamura (2003), ApJ 595, 1039, §2.1 Eq. (17) 为解析定义，保留 Gamma/Kummer 级数、y=0 轴上解和 PyCBC 共轭约定；增加 mpmath 80 位 Eq. (17) 基准。Kummer 级数不可靠时优先使用 mpmath Eq. (17)，Eq. (18) 高频几何极限仅在 `w>300` 且 `w y²>1000` 时使用；高 w、小 y 有专门回归测试；第二像时间方向测试保留。
- SIS：使用 Matsunaga & Yamamoto 级数；F 对 PyCBC 同样取共轭。`w≤50` 尝试精确级数（双精度不足时转 mpmath），高 w 使用 SIS 自身的几何极限并在诊断中列出回退频点。典型 LISA SIS 参数在 σ_v≈200 km/s 时位于高 w，σ_v≈20 km/s 时进入 w≈0.4–2.2 的波光学区。
- PSD/SNR：采用 PyCBC `analytical_space` 的天空/偏振平均有效灵敏度：LISA SciRD 解析曲线、Taiji 解析曲线、TianQin 拟合曲线。曾尝试调用 LISA 半解析曲线，但它内部需要从 Zenodo 获取 `AvFXp2_Raw.npy`，网络失败；未成功下载该文件，随后改用不需要该数据的 SciRD 曲线。项目不将 TDI X 通道 PSD 直接套在未做 TDI 响应的源端波形上。
- 参数估计：PSO 使用全局最优、RT-PSO-BR 使用环形邻域+反射边界，均在同一粒子数/迭代数/种子下运行；之后使用同一有界 Nelder-Mead 局部精修。PSO 全局搜索后直接精修在 LISA 大质量源上可恢复真值；Bilby+Dynesty 在约 118 个有效频点、40 live、dlogz=2 时后验中位数接近注入真值，但单次约 6.5 分钟，因此页面提供频率抽样步长、nlive、dlogz 和默认 LISA 源的控制。当前页面默认源为 6608 Mpc、SNR≈115；高 SNR 下 \((\log_{10}M_L,y)\) 似然是一条长斜脊，原始宽先验会不收敛，`scripts/guide_bilby_posterior.py` 用 PSO 定位的斜脊聚焦坐标给出 478 个等权样本的局部后验（见系统介绍 7.6）。
- Docker：已在 WSL 安装 Docker Engine 29.1.3 并运行。Docker Hub registry 连接被重置；已从 `mirror.gcr.io` 和 `public.ecr.aws` 成功拉取同一官方 `python:3.11-slim-bookworm` 基础镜像并本地 tag，镜像构建使用该本地基础。
- 发现并修复构建期问题：`astropy==8.0.3` 的 PyPI 轮子要求 Python ≥3.12，不能显式写入 Python 3.11 的 requirements；依赖改为由 PyCBC 解析并安装其兼容的 astropy 8.0.3 wheel。
- SEOBNRv4_ROM 数据：从 Zenodo 官方记录（14999310）下载 `SEOBNRv4ROM_v3.0.hdf5` 到 `data/lal/`，大小 333,279,176 字节，MD5 `bb0eab9ae721af6abd06c4872b13e477` 与官方记录一致。宿主 WSL 的一次 Python 3.11.18 解释器临时段错误经 WSL 重启后恢复；重启后用项目生成器在恒星级（55 M☉，20–512 Hz）和 LISA 大质量（2×10⁶ M☉，0.4–2.2 mHz）工况均成功生成 SEOBNRv4_ROM（分别得到 1969 与 472 个活动频点）。官方数据自身标注有效总质量 2–500 M☉（f_lower≥20 Hz）；LISA 大质量结果依赖 LAL 对超出数据标称范围行为的处理。
- GitHub：安装 GitHub CLI 2.108.0；通过设备码授权 `Xiao-yu37`，追加 `workflow` scope 后，已创建公共仓库 <https://github.com/Xiao-yu37/SpaceGW-Lens> 并推送 `main`。CI 工作流 `.github/workflows/ci.yml` 首次运行 [52084463326](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/runs/52084463326) 已通过（Ubuntu 22.04 / Python 3.11，`87 passed, 1 warning`）。
- Docker/跨机器：镜像已构建、容器健康检查通过；第二台物理机器尚未实测。
