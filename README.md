# SpaceGW-Lens

**空间引力波透镜化信号模拟、数据分析与参数估计平台**  
*Space-based Gravitational Wave Lensing Simulation, Analysis and Parameter Estimation Platform*

当前版本：**v0.7.0（阶段 2–7 真实计算已接入，阶段 8 部署与交付收尾）**

[![tests](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/workflows/ci.yml/badge.svg)](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/workflows/ci.yml)

**GitHub 仓库：** <https://github.com/Xiao-yu37/SpaceGW-Lens>

**完整系统介绍（零基础版，逐步配真实运行图）：** [docs/system-guide.md](docs/system-guide.md)

**公开在线系统（完整 Streamlit，真实计算）：** <https://spacegw-lens.streamlit.app/>

> 公网实例运行仓库中的同一套 Streamlit 代码，但不包含不随 Git 分发的 `SEOBNRv4ROM_v3.0.hdf5`（333 MB）；因此 `SEOBNRv4_ROM` 在公网实例上会显示“待 LAL 数据”。本地 Docker 已挂载 `data/lal/` 数据，可使用该模板。公网免费实例只有 CPU 和有限内存，定位为课程/科研演示，不适合长时间生产级采样。

**免费公网展示页（GitHub Pages）：** <https://xiao-yu37.github.io/SpaceGW-Lens/>

![免费公网展示页](docs/images/current_public_site.png)

> 当前版本已完成七个真实科研页面：PyCBC/LALSuite 波形生成与多模板比较、点质量与 SIS
> 波动光学放大因子、PSD 加权 SNR 与参数扫描、PSO / RT-PSO-BR / Bilby+Dynesty 透镜参数估计，
> 以及 LISA / 太极 / 天琴 / 自定义有效 PSD。未实现或受数据限制的部分会明确标注，
> 不展示伪造曲线或虚构结果。

![SpaceGW-Lens 首页实跑截图](docs/images/current_home.png)

> 上图为 2026-12-31 当前源码在本地 8501 实例上的真实首页。公开 Streamlit Community Cloud 使用同一仓库提交；本地挂载了 333 MB 的 ROM 数据并有 5 条实验记录，所以显示 0 个待 LAL 数据；公开实例未挂 ROM 时会显示 1 个待 LAL 数据、记录为空。若公开页面仍显示旧版，需在 Streamlit Cloud 管理页重启应用使其重新部署。

<table>
  <tr>
    <td width="50%"><img src="docs/images/current_waveform.png" alt="波形生成页"></td>
    <td width="50%"><img src="docs/images/current_analysis.png" alt="一键示例后的透镜化信号分析页"></td>
  </tr>
  <tr>
    <td align="center">波形生成：模式、参数、频率网格与真实结果入口</td>
    <td align="center">透镜化信号分析：一键示例后的 LISA SNR 结果</td>
  </tr>
</table>

界面采用浅色内容区、深色侧栏与原创深空引力透镜背景图：左侧带状态卡的导航、白底内容卡片、深色图片页头和基于 KaTeX 的理论公式；所有控件仍绑定真实计算。[理论页截图](docs/images/current_theory.png)。

![白底论文图表：同一分析结果](docs/images/current_analysis_white.png)

> 以上为 2026-12-28 在真实 Streamlit 服务与 Chrome 中重新截图。图表默认使用白底论文配色，数值和交互不受主题影响。

> 第 7 页“理论基础与参考文献”与波形页公式面板均已改为 KaTeX 排版；深空背景图为本项目用 Python 生成的原创图。

![理论基础与参考文献页](docs/images/current_theory.png)

![波形页理论面板：公式已由 KaTeX 排版](docs/images/current_waveform_theory.png)

> 波形对比与透镜前后对比统一使用高对比蓝/橙配色（未透镜为蓝色虚线、透镜化为橙色实线），在浅色和深色界面中都容易辨认。

## 1. 项目定位

SpaceGW-Lens 面向空间引力波探测中的透镜化引力波研究，目标是把以下环节连接为一条可验证、可复现的科研计算流程：

1. 双黑洞引力波模板生成（PN、IMR、EOB）；
2. 点质量透镜与 SIS 透镜的波动光学放大因子；
3. 透镜化时域/频域信号与 PSD 加权 SNR；
4. PSO、RT-PSO-BR 以及 Bilby+Dynesty 参数估计；
5. LISA、太极、天琴与自定义探测器的噪声模型；
6. 配置、随机种子、环境快照、图表和实验结果的持久化。

项目面向科研计算，不是普通后台管理系统。物理计算与页面分离，未实现的功能不会用静态页面冒充完成。

## 2. 当前进度（阶段 2–7 已接入）

已实际完成并验证：

- 七个页面与自定义左侧导航：首页、波形生成、透镜模型模拟、透镜化信号分析、参数估计、探测器分析、理论基础与参考文献；
- `AppConfig` 统一路径与 `SPACEGWLENS_*` 环境变量覆盖；基于文件的 `RunStore` 记录配置、状态、随机种子和产物；
- 八种模板分类目录、自旋/频率相容性检查和当前环境实测记录；
- 统一 `WaveformGrid`/`WaveformRequest`/`WaveformResult`，真实 PyCBC/LALSuite 单模板生成、频域/时域/相位图、NPZ/JSON 导出和波形记录；多模板比较按共同参数/网格生成，失败或跳过的模板会列出原因；IMR/EOB 默认 `f_final=8.8e-3 Hz` 并采用至少 `4×f_ISCO` 的**频率扩展策略**（这不是所有模板完整覆盖铃宕的物理保证）；时域显示会把周期性 FFT 结果循环平移到并合附近，默认显示约 −5000–1000 s 的并合/铃宕窗口，可切换信号窗口或完整时间轴；存储数组仍保留 PyCBC 原生时间约定；旧会话中生成的旧频带结果会被自动清除，避免继续显示过期波形；
- 点质量透镜：以 Takahashi & Nakamura (2003), ApJ 595, 1039, §2.1 Eq. (17) 为解析定义，保留 Gamma/Kummer 级数与 y=0 轴上解；80 位 mpmath Eq. (17) 作为验证基准和数值困难点回退；Eq. (18) 高频几何极限仅在 Kummer 级数不可靠且满足 `w>300`、`w y²>1000` 工程判据时使用；透镜页提供可折叠的理论与公式说明，时间延迟、第二像方向和复共轭均有数值测试；
- SIS：由 σ_v、D_L、D_S、D_LS 推导 θ_E/t_E/w，使用 Matsunaga-Yamamoto 级数计算 F(f)，高 w 使用 SIS 自身的几何极限并记录分支；
- PSD 加权 SNR：单侧、天空/偏振平均有效灵敏度；支持 LISA SciRD、太极、天琴及可调 LISA-like 自定义有效 PSD；
- 参数扫描、累计 SNR 分析和参数估计：PSO / RT-PSO-BR 的同预算二维透镜搜索与有界局部精修，以及真实的 Bilby+Dynesty 后验采样（自动/完整/自定义预算模式）；PSO 支持 1/5/10/20 次重复实验、统计表、箱线图与 CSV；上一步模式继承 03/04 的源、透镜真值、红移/SIS 距离、网格和探测器配置；
- 首页“开始一次透镜化模拟示例”真实运行 IMRPhenomD 3e4+3e4 M☉、0.4–2.2 mHz 低频旋近段→点质量透镜→LISA SNR 并跳转分析页；该示例不包含该源的并合/铃宕，界面会明确标注。可从当前会话生成 Markdown 实验报告并保存为 RunStore artifact；
- 浅色高级工作台界面 + 原创深空引力透镜背景图；图表默认白底论文配色，便于课程报告截图；各计算页提供可折叠的理论公式与文献入口；
- 119 项自动化测试（配置、存储、环境、导航、波形、真实八模板路径、多模板比较、点质量 Eq. (17) 高精度基准与高 w 小 y 回归、SIS 数值与时间混叠检查、高斯噪声/似然统计、自定义探测器联动、PSD/SNR、PSO/RT-PSO-BR、Bilby+Dynesty、七页、三个示例预设、报告与工作流继承、微信小程序真实 API 回归）；
- Streamlit 实跑与浏览器渲染验证。
- GitHub 公共仓库 [Xiao-yu37/SpaceGW-Lens](https://github.com/Xiao-yu37/SpaceGW-Lens) 已创建，`main` 分支已推送；`main` 上最近一次测试工作流通过。

尚未完成/受限：

- 跨机器第二台设备实跑和完整课程报告/PPT 仍需外部环境或后续工作；
- LALSuite 的 SEOBNRv4_ROM 官方数据文件不随 Git 分发，干净环境需要按上方说明单独放入 `data/lal/`。

## 3. 已验证环境

| 组件 | 版本 |
|---|---:|
| Python | 3.11.18 |
| PyCBC | 2.12.1 |
| LALSuite | 8.0.2（pip 元数据） |
| Bilby | 2.8.2 |
| Dynesty | 3.1.0 |
| NumPy | 2.4.6 |
| SciPy | 1.17.1 |
| Streamlit | 1.69.0 |
| Plotly | 7.3.0 |
| pytest | 9.2.0 |

运行平台：Windows 11 + WSL2，Ubuntu 22.04.5（发行版 `Ubuntu-PyCBC-Test2`），AMD Ryzen 7 5800H，CPU 计算。已有 LISA 工具链（lisainstrument、lisaorbits、lisagwresponse、pytdi、lisaanalysistools、fastlisaresponse）见环境报告；第一版不依赖 FastLISAResponse 的 CPU 后端。

详细记录与模板实测结果见 [docs/environment.md](docs/environment.md)。

### 模板兼容性摘要

- 基础调用成功：TaylorF2、SpinTaylorT4、IMRPhenomD、IMRPhenomXAS、IMRPhenomPv2、SEOBNRv4、SEOBNRv4_ROM。
- 有条件成功：TaylorT4（LAL 非自旋模板，零自旋可生成，非零自旋会报错）。
- SEOBNRv4_ROM 官方数据文件 `SEOBNRv4ROM_v3.0.hdf5`（333 MB，MD5 `bb0eab9ae721af6abd06c4872b13e477`）已放入 `data/lal/` 并通过恒星级与 LISA 工况的真实生成验证。该独立文件不提交到 Git，Docker 运行时挂载 `data/`。

以上只说明当前环境中的调用兼容性，不代表任意质量、自旋或空间探测器波段都适用。ROM 官方数据自身的有效质量范围标注为 2–500 M☉（f_lower≥20 Hz）。

## 4. 快速开始（已验证的 WSL 环境）

### Windows 一键启动（推荐给日常使用）

双击项目根目录的 **`启动SpaceGW-Lens.cmd`**。它会启动 WSL 中的 Docker 容器、设置 `unless-stopped` 重启策略、等待健康检查通过，并打开 `http://127.0.0.1:8502`。脚本还会保留一个隐藏的 WSL 保活进程，避免 Windows 因空闲直接关闭 WSL、连容器一起停掉。如果 WSL 或 Docker 在电脑休眠后停止，这个入口会重新拉起服务；命令行也可以：

```powershell
powershell -ExecutionPolicy Bypass -File .\start_spacegw.ps1
```

`8501` 是直接运行 `.venv` 源码的开发服务；`8502` 是同一个应用镜像的 Docker 服务。两者都停止时，优先用上面的 Docker 入口；公网静态展示页和 Streamlit Community Cloud 完整系统都不依赖本机服务。

项目已经在该 WSL 工作区中建立了独立的 `.venv`。它通过 `.pth` 复用原 `/root/pycbc-env` 的科学计算包，并额外安装 Streamlit、Plotly 和 pytest；未修改原科研环境。

```bash
cd /mnt/c/Users/ASUS/Documents/deepseek-harness/default-workspace/SpaceGW-Lens
bash scripts/run_app.sh
```

打开终端输出的地址（默认 `http://localhost:8501`）。

检查环境：

```bash
.venv/bin/python scripts/check_env.py
```

运行测试：

```bash
.venv/bin/python -m pytest -q
```

说明：

- `.venv` 不提交到 Git。换到另一台电脑时，需要在 Python 3.11 环境中安装 `requirements-dev.txt`，或使用 Docker 入口。
- Docker 镜像构建与容器健康检查已实际通过；干净 Linux 环境和第二台机器仍建议复核。
- 安装依赖会产生 PyPI 下载；本项目的依赖清单见 `requirements.txt`、`requirements-dev.txt` 和 `requirements-lisa.txt`。

## 4.1 微信小程序（WeChat Mini Program）

`miniprogram/` 是一个可导入微信开发者工具的小程序工程；`server/` 是它调用的真实 Python API 后端（Starlette + Uvicorn，复用 `core/` 与 PyCBC/LALSuite）。

本地联调：

```bash
# 1. 启动 API（WSL）
bash scripts/run_api.sh
# 2. 微信开发者工具打开 miniprogram/ 目录
#    当前版本不允许用 touristappid（游客 AppID）导入：请在导入面板点“使用测试号”
#    取得 wx... 测试 AppID，或填写已注册小程序的正式 AppID
# 3. 详情 → 本地设置 → 勾选“不校验合法域名”
```

小程序默认 API 地址为 `http://127.0.0.1:8720`，可在“关于”页修改。它支持真实波形、点质量/SIS 透镜、LISA/太极/天琴 SNR 和低预算 PSO 预览。**它不包含 Bilby 完整后验**；完整科研流程仍在 Streamlit/Docker 系统中。

正式发布必须完成：

1. 在微信公众平台注册小程序，取得 AppID，替换 `miniprogram/project.config.json` 中的 `touristappid`；
2. 把 `server/` 部署到公网 HTTPS 服务器，并在小程序后台配置 `request` 合法域名；
3. 在“关于”页把 API 根地址改成公网 HTTPS 地址；
4. 微信开发者工具上传代码并提交审核。

Netlify 和 GitHub Pages 只能托管静态页面，**不能**运行这里的 PyCBC/PSO API。小程序完整说明见 [miniprogram/README.md](miniprogram/README.md)，后端说明见 [server/README.md](server/README.md)。

## 5. 页面与模块

| 页面 | 当前状态 | 目标阶段 |
|---|---|---|
| 01 系统首页 | 可用；模块状态与真实环境/记录联动 | 阶段 1 |
| 02 波形生成 | 八种模板真实生成（ROM 官方数据已就绪）；多模板比较、图表、导出和记录可用 | 阶段 2 |
| 03 透镜模型模拟 | 点质量与 SIS 波光学 F(f)、可折叠理论公式、透镜化频域/时域、诊断和记录 | 阶段 3–4 |
| 04 透镜化信号分析 | PSD 加权/累计 SNR、参数扫描与透镜前后对比 | 阶段 5 |
| 05 参数估计 | PSO / RT-PSO-BR 同预算搜索与精修、Bilby+Dynesty 后验 | 阶段 6 |
| 06 探测器分析 | LISA / 太极 / 天琴 / 自定义有效 PSD、ASD 与特征应变 | 阶段 7 |

架构和接口设计见 [docs/architecture.md](docs/architecture.md)，分阶段任务和验收见 [docs/development_plan.md](docs/development_plan.md)。

## 6. 目录结构

```text
SpaceGW-Lens/
├── app.py                     Streamlit 入口
├── core/                      领域服务、配置、环境、实验记录
│   ├── config.py
│   ├── environment.py
│   ├── experiments.py
│   ├── navigation.py
│   ├── context.py
│   ├── waveform/catalog.py    八种模板目录与兼容性
│   └── lens/ analysis/ estimation/ detector/ utils/
├── ui/                        主题与 HTML 组件
├── pages/                     七个页面
├── tests/                     自动化测试
├── scripts/                   环境检查和启动脚本
├── docs/                      架构、开发计划、环境报告
├── data/                      用户数据（默认不纳入 Git）
├── results/                   运行记录与产物（默认不纳入 Git）
├── docker/                    阶段 8 容器部署
├── .github/workflows/         Linux CI 工作流
├── .streamlit/config.toml     主题与客户端配置
├── requirements*.txt
├── pyproject.toml
└── LICENSE
```

## 7. 实验记录与数据管理

每次运行使用独立目录：

```text
results/runs/<run_id>/
  manifest.json
  artifacts/
```

`manifest.json` 记录运行 ID、模块、名称、状态、标签、JSON 配置和产物索引；产物保存在 `artifacts/` 下，写入采用临时文件加原子替换。运行 ID 和产物路径均做路径安全检查。

数据目录和结果目录可通过环境变量覆盖：

```bash
SPACEGWLENS_DATA_DIR=/some/data \
SPACEGWLENS_RESULTS_DIR=/some/results \
bash scripts/run_app.sh
```

默认路径都相对项目根目录解析，不依赖开发者个人目录。`data/` 与 `results/` 中的生成内容默认不提交到 Git。

## 8. 测试

当前测试结果：**119 passed**（2027-01-02，`.venv/bin/python -m pytest -q`）。

覆盖范围：

- 配置默认值、环境变量覆盖、目录创建；
- 实验记录创建/更新/排序、JSON/二进制产物、损坏清单跳过与路径遍历拒绝；
- 环境快照与必需包检查；
- 七页面注册、页面模块导入和 AppTest 逐页渲染；
- 八种模板目录、自旋模式、LISA 网格、参数边界、八种模板逐项真实生成、SEOBNRv4 自适应采样；
- 波形 NPZ/JSON、运行记录、多模板比较、相位对齐与差异指标；
- 点质量 T&N Eq. (17) mpmath 基准、高 w 小 y 分支、轴上解、几何极限和第二像时间方向；SIS 时间尺度与级数精度；
- LISA/Taiji/TianQin 有效 PSD、PSD 加权 SNR、累计 SNR 页面、参数扫描；
- PSO/RT-PSO-BR 边界与收敛、2D 透镜参数恢复、Bilby+Dynesty 后验样本；
- 首页环境体检按钮、波形表单、透镜表单与保存、分析页 SNR、参数估计 PSO 表单回归。

运行时测试会真实调用 PyCBC/LALSuite、PSD 解析函数和 Dynesty 小预算采样；更长时间的 Bilby 采样可在页面中调整预算后独立运行。系统介绍 7.6 的高 SNR 聚焦斜脊后验由 `scripts/guide_bilby_posterior.py` 生成，并在 `docs/data/` 保存等权后验样本、注入真值、变换坐标样本与收敛元数据。

## 9. 许可

本项目采用 **GPL-3.0-or-later**。

实测核心依赖许可：PyCBC 为 GPLv3，LALSuite 为 GPL-2.0-or-later，Bilby 为 MIT，NumPy/SciPy/pandas/h5py 为 BSD 类许可。可选 LISA 依赖及后续引入的第三方代码将在发布前继续复核。

## 10. 当前阶段限制与下一步

本仓库当前定位为课程/科研原型，不应直接用于真实探测结论的发布。已完成的阶段 8 交付包括 Docker 镜像、GitHub 仓库与 CI 工作流；剩余事项：

- 干净 Linux 第二环境与第二台机器实跑；
- GitHub Release 标签与发布说明；
- 课程报告/PPT 与最终理论/实验说明。

单个 Bilby+Dynesty 高 SNR 后验可能需要数分钟到更久；高 SNR 下 (log10 M_L, y) 似然面是一条很长的斜脊，原始宽先验上的嵌套采样可能难以在合理时间内收敛。页面提供可调 `nlive`、`dlogz`、频率抽样步长，默认源为 6608 Mpc 的 LISA 注入源（SNR≈115）。系统介绍 7.6 用同一波形、472 个有效频点、同 PSD 和同噪声种子，在 PSO 定位的斜脊局部坐标里加了聚焦先验，得到 478 个等权样本和证据元数据；这是高 SNR 局部后验，不是原始宽先验的直接全局后验，ln Z 的 full-corrected 值依赖局部先验带包含主模态的假设。第一版估计只搜索透镜尺度参数与 y，源参数、透镜红移和 SIS 距离固定。

### 当前阻塞

- **外部第二环境**：没有第二台物理机器可做交叉验收；Docker 容器作为同一宿主机上的独立运行环境已通过健康检查。
- **Docker Hub**：`registry-1.docker.io` 连接仍可能被重置；镜像使用本地缓存的官方 `python:3.11-slim-bookworm` 基础层构建，当前镜像和容器已可用。

