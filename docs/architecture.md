# SpaceGW-Lens 架构设计

- 文档版本：1.0
- 日期：2026-12-27
- 状态：阶段 2–7 真实计算已接入（v0.7.0）；阶段 8 部署与发布收尾中
- 定位：面向空间引力波探测的透镜化信号模拟、分析与参数估计科研平台

## 1. 目标、边界与验收原则

SpaceGW-Lens 的计算主线是：

```text
源端未透镜化波形 h_0(f)
        -> 透镜模型给出复数放大因子 F(f)
        -> 透镜化波形 h_L(f) = F(f) h_0(f)
        -> 时域/频域分析与 PSD 加权 SNR
        -> PSO / RT-PSO-BR / Bilby+Dynesty 参数估计
        -> 可复现实验记录
```

第一版范围：

1. 八种 PyCBC/LALSuite 波形模板，按 PN、IMR、EOB 分类。
2. 点质量透镜与 SIS 透镜的波动光学放大因子。
3. 源端透镜化波形、频域/时域分析、单边 PSD 加权 SNR。
4. PSO、RT-PSO-BR、Bilby+Dynesty。
5. LISA、太极、天琴及自定义探测器的噪声/灵敏度配置。
6. 六个 Streamlit 页面与统一实验记录。

第一版明确不做：

- 完整探测器响应、天线方向图、TDI 通道生成和轨道运动。
- 真实观测数据的完整数据分析流程。
- 引力波偏振模以外的复杂波形系统。
- 大语言模型或聊天助手。

重要边界：第一版 SNR 是“源端波形在给定单边 PSD 下的噪声加权内积 SNR”，不是包含 LISA/Taiji/TianQin 响应和 TDI 处理后的实际探测 SNR。界面和文档必须始终显示这一限定。

验收原则：

- 没有真实运行的功能不得显示为已完成，不得伪造曲线、后验或测试结果。
- 物理公式、数值方法和噪声约定必须有来源、单位和适用条件记录。
- 页面只做展示和交互，物理计算放在 `core/`，便于独立测试和复用。
- 所有可复现实验都写入带配置、随机种子和环境快照的记录。

## 2. 分层结构

```text
pages/                七页面表现层
   |  render(AppContext)
   v
ui/                  可复用的 Streamlit 视觉组件
   |
   v
core/                 领域模型与计算服务
   |-- config.py       路径、版本、环境覆盖
   |-- context.py      页面依赖装配
   |-- environment.py  运行环境快照
   |-- experiments.py  实验记录/清单
   |-- navigation.py   页面注册表
   |-- waveform/       波形模板目录与生成
   |-- lens/           公共基类、点质量、SIS
   |-- analysis/       频谱、时域与 SNR
   |-- estimation/     PSO、RT-PSO-BR、Bilby 适配
   |-- detector/       噪声模型与 PSD
   |-- utils/          通用数值、傅里叶、单位
   v
data/  results/       用户数据与运行产物（Git 忽略生成内容）
```

分层规则：

- `pages/` 不得直接实现物理公式、积分或优化循环。
- `core/` 不得依赖 Streamlit；核心模块应可在测试、脚本和批处理中独立运行。
- `ui/` 只负责主题和 HTML 组件，不持有实验状态。
- 共享路径、版本、环境变量只在 `core/config.py` 中解析，禁止在页面或脚本中写死个人目录。
- 页面之间通过 `AppContext` 共享配置与 `RunStore`，需要跨刷新保留的计算对象放入 `st.session_state` 或持久化产物。

## 3. 页面与模块映射

| 页面键 | 页面 | 主要职责 | 计划实现阶段 |
|---|---|---|---|
| `home` | 01 系统首页 | 项目概览、研究流程、运行环境、实验记录 | 阶段 1（持续更新） |
| `waveform` | 02 波形生成 | 模板分类、参数适配、生成与多模板比较 | 阶段 2 |
| `lens` | 03 透镜模型模拟 | 点质量/SIS 参数、F(f)、透镜化波形 | 阶段 3、4 |
| `analysis` | 04 透镜化信号分析 | 时域/频域、放大因子、SNR、参数扫描 | 阶段 5 |
| `estimation` | 05 参数估计 | PSO、RT-PSO-BR、Bilby+Dynesty | 阶段 6 |
| `detector` | 06 探测器分析 | 探测器选择、噪声模型、频率范围、比较 | 阶段 7 |

导航由 `core/navigation.py` 的注册表驱动。`.streamlit/config.toml` 关闭 Streamlit 自带的多页面导航，统一使用自定义左侧导航。

## 4. 统一物理量与数据契约

### 4.1 单位

- 质量输入使用太阳质量 `M_sun`，内部时间尺度和透镜公式使用秒。
- 距离使用 Mpc，频率使用 Hz，时间使用 s，应变无量纲。
- 引力波时间换算使用 `GM_sun/c^3 = 4.925490947e-6 s`，必须来自统一常量模块。
- 角度输入使用弧度，界面可以显示角度制，进入核心前统一转换。
- 所有波形、PSD、SNR 与参数对象都在元数据中携带单位，禁止从变量名猜测单位。

### 4.2 频率与时间表示

波形统一使用以下两种规范表示：

```text
FrequencyGrid
  f_min_hz, f_max_hz, delta_f_hz
  单边频率网格，支持掩码

FrequencyDomainStrain
  grid: FrequencyGrid
  frequencies_hz: complex/float array
  hp, hc: complex arrays，单边谱
  active_mask
  metadata

TimeDomainStrain
  delta_t_s
  epoch (相对时间原点)
  hp, hc
  metadata
```

约定：

- 频域波形来自 PyCBC/LAL 约定时，保持其单边谱和相位约定；不得在页面里再用 `np.fft.ifft` 直接解释。
- 频域到时域、时域到频域统一经过后续的 `FourierTransform` 服务，记录采样长度、频率间隔、时间步长、补零、窗口、单边对称和时间原点。
- 透镜化在频域定义为 `h_L(f) = F(f) * h_0(f)`，加号和叉号两种偏振都乘以同一个复放大因子。
- 时域原生模板做透镜化时，必须先按统一 FFT 服务转为带窗口和填充策略的频域表示，再执行透镜乘法，再逆变换；禁止把裸 FFT 结果当成物理时域波形。
- 傅里叶约定的正确性由“点质量第二像出现在正确的时间延迟方向”和“啁啾频率方向正确”的数值测试验收。

### 4.3 波形接口（阶段 2 实现）

模板目录（已完成实测记录，见 `docs/environment.md`）：

- PN：TaylorF2、TaylorT4、SpinTaylorT4
- IMR：IMRPhenomD、IMRPhenomXAS、IMRPhenomPv2
- EOB：SEOBNRv4、SEOBNRv4_ROM

计划接口：

```text
WaveformRequest
  approximant, class/domain
  m1_msun, m2_msun, distance_mpc, inclination_rad, coa_phase_rad
  spin1 (x,y,z), spin2 (x,y,z)
  f_lower_hz, f_final_hz
  frequency_grid 或 time_step_s
  template_options

WaveformResult
  frequencies_hz, hp_fd, hc_fd（可选）
  times_s, hp_td, hc_td（可选）
  domain, epoch, generation_seconds, metadata, warnings
```

参数适配层的职责：

- 对每种模板只传递其真实支持的参数，显式检测不支持的组合并给出错误。
- TaylorT4 是 LAL 的非自旋模板；非零自旋必须拒绝或提示用户将自旋置零。其他模板自旋支持情况按实测登记。
- 模板所属时域/频域、是否含并合/铃宕、频率有效范围、生成耗时写入结果和比较表。
- 同一比较实验必须统一质量、距离、频率网格、自旋条件和 FFT 设置；不能统一时必须标注限制。
- PyCBC/LALSuite 是运行时依赖，环境缺少时必须提示安装方式或 Docker 入口，不能静默回退到伪造波形。

### 4.4 透镜接口（阶段 3、4 实现）

```text
LensModel (ABC)
  name, parameter_schema
  validate(parameters)
  amplification(frequencies_hz, parameters) -> LensResponse
  apply(waveform, parameters) -> WaveformResult

LensResponse
  frequencies_hz
  amplification: complex array
  amplitude, phase
  diagnostics: 积分误差、方法、截断、缓存命中
  metadata: 模型公式/文献、单位、参数
```

- `PointMassLens`：透镜质量、源位置 `y`、红移约定；以 Takahashi & Nakamura (2003), ApJ 595, 1039, §2.1 Eq. (17) 为解析定义，保留 Gamma/Kummer 级数与 y=0 轴上解，不进行衍射积分数值积分。Kummer 级数不可靠时使用 mpmath 80 位 Eq. (17) 回退；Eq. (18) 几何极限仅在 `w>300` 且 `w y²>1000` 的工程判据下使用。必须在无量纲频率、高 w 小 y、轴上和几何极限下做数值验证。
- `SISLens`：速度弥散、源位置、定义时间尺度所需的透镜/源距离；使用 SIS 自己的透镜势和时间延迟函数，不能把点质量公式只替换质量参数。
- 放大因子缓存键至少包括模型、参数、频率网格和数值配置；避免重复计算相同频率。
- 数值积分必须报告收敛信息和误差；对于高振荡/高无量纲频率采用经过测试的稳定分支。
- 点质量/SIS 的解析或渐近公式必须记录实际分支；mpmath 用于高精度验证或数值困难点回退，回退结果不得伪装成双精度级数结果。工程阈值不能写成 T&N 的物理判据。

### 4.5 探测器与噪声接口（阶段 7 实现）

```text
DetectorModel (ABC)
  key, label, psd_kind = "one_sided"
  valid_frequency_range
  psd(frequencies_hz) -> array
  metadata: 数据来源、适用条件、版本、是否包含响应
```

- LISA、太极、天琴和自定义曲线必须有独立的噪声配置与数据来源，不允许只修改名称。
- 当前阶段接收单边 PSD `S_n(f)`，单位 `1/Hz`。如果输入为 ASD 或特征应变，必须显式转换并记录来源，不能混用。
- 平台第一版不使用探测器响应和 TDI；后续接入时新增独立 `ResponseModel`/TDI 服务，不改变已有源端内积的定义。
- 探测器有效频带与信号有效频带取交集；积分上下限必须写入 SNR 结果。

### 4.6 SNR 与似然

使用单边 PSD 时，定义内积：

```text
(a | b) = 4 Re ∫_{f_min}^{f_max} a*(f) b(f) / S_n(f) df
```

- 零噪声最优 SNR：`rho_opt = sqrt((h | h))`。
- 含噪数据的匹配滤波 SNR 按后续分析页面中明确的方法计算，不能把 `sqrt((d|d))` 当作匹配滤波结果。
- 透镜化前后 SNR 比较必须使用同一 PSD、同一积分频带和同一波形单位；不能简单用 `|F(f)|` 的比值代替 SNR 比。
- SNR 结果对象记录：所用信号、PSD 标识、单边/双边、`f_min`、`f_max`、内部使用的 `delta_f`、积分方法。
- 参数估计的残差目标：`chi2(theta) = ((d - h(theta)) | (d - h(theta)))`。似然、相位/时间干扰参数的处理必须与 PSO 和贝叶斯共用同一份定义，并在页面显示。

### 4.7 参数估计接口（阶段 6 实现）

共同对象：

```text
ParameterSpec
  name, unit, bounds, prior, transform

SearchProblem
  parameter_specs
  target_data
  model_forward(theta) -> lensed frequency-domain template
  objective(theta) -> chi2

Optimizer
  optimize(problem, config) -> OptimizationResult

OptimizationResult
  best_parameters, best_objective
  history, evaluations, runtime_s
  config, seed, diagnostics

BayesianResult
  samples, posterior_summary, log_evidence, runtime_s
  config, sampler_settings, corner_plot_path
```

算法边界：

- 标准 PSO：全局最优拓扑，速度/位置更新使用惯性权重和学习因子。
- RT-PSO-BR：环形邻域（每个粒子使用自身和邻居局部最优）与边界反射策略必须真实实现；保留标准 PSO 作为对照。
- 算法比较必须使用相同目标函数、搜索边界、PSD、预算（适应度评价次数而不是只写“迭代次数”）、随机种子集合与初始数据。结果表记录评价次数、运行时间和成功率。
- 第一版先做点质量透镜 `(M_L, y)` 的固定源参数条件恢复；固定条件必须明确包括质量、距离、倾角、相位、时间原点以及是否使用同一噪声实现。SIS 使用独立参数向量 `(sigma_v, y)`。后续再加入源参数、相位、时间、振幅等干扰参数或联合估计。
- PSO 最优解和贝叶斯后验是两类不同量：PSO 给出最优化点估计与收敛历史；Bilby+Dynesty 给出后验样本、中位数、可信区间和证据。页面必须分开显示，不能互相替代。
- 贝叶斯估计通过 Bilby 调用 Dynesty；先验、似然、采样设置与诊断必须独立保存。

### 4.8 实验记录与可复现性

每个实验写成独立运行目录：

```text
results/runs/<run_id>/
  manifest.json       # 状态、模块、配置、标签、产物索引
  artifacts/          # 数据、图片、后验样本等
```

`manifest.json` 至少记录：

- 运行 ID、模块、名称、状态、创建/更新时间、标签。
- 用户配置、随机种子、目标对象（真实参数和噪声条件）。
- 运行环境：Python、关键包版本、平台、Git 提交（若可用）。
- 产物相对路径和描述。

`results/` 中只提交目录占位与示例说明，不提交大型数据和运行产物。生成文件由 `.gitignore` 排除。

## 5. 目录设计

```text
SpaceGW-Lens/
├── app.py
├── core/
│   ├── __init__.py
│   ├── config.py
│   ├── context.py
│   ├── environment.py
│   ├── experiments.py
│   ├── navigation.py
│   ├── waveform/
│   │   ├── __init__.py
│   │   └── catalog.py
│   ├── lens/
│   ├── analysis/
│   ├── estimation/
│   ├── detector/
│   └── utils/
├── ui/
│   ├── __init__.py
│   ├── components.py
│   └── theme.py
├── pages/
│   ├── __init__.py
│   ├── home.py
│   ├── waveform.py
│   ├── lens.py
│   ├── analysis.py
│   ├── estimation.py
│   └── detector.py
├── tests/
├── scripts/
├── docs/
├── data/
├── results/
├── docker/
├── .github/workflows/
├── .streamlit/config.toml
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── README.md
├── README_EN.md
└── LICENSE
```

当前阶段只实现目录、框架、目录元数据、运行环境快照、实验记录和六页面骨架；物理模块目录先保留包接口，待后续阶段实现并测试。

## 6. 跨电脑与部署设计

### 6.1 开发机（当前 WSL2）

- 使用项目独立 `.venv`，通过 `.pth` 引用现有 `/root/pycbc-env` 的 PyCBC/LALSuite/Bilby 等，避免复制和修改原科研环境。
- 新安装的仅限 UI/测试依赖（Streamlit、Plotly、pytest）；安装行为必须在执行前向用户说明并得到确认。
- 启动命令只从项目根目录解析相对路径；`SPACEGWLENS_ROOT`、`SPACEGWLENS_DATA_DIR`、`SPACEGWLENS_RESULTS_DIR` 可覆盖目录。

### 6.2 Linux 干净环境

- 提供安装脚本，创建独立 Python 3.11 虚拟环境并安装 `requirements.txt`。
- 干净环境必须实际验证，不能只在 README 中写“支持”。
- 如果 PyCBC/LALSuite 在该发行版上不可用，应明确报错并指向 Docker，不静默降级。

### 6.3 Docker（阶段 8 实现并实际测试）

- 目标入口：`docker compose up --build`。
- Dockerfile 使用 Python 3.11，安装系统运行时依赖和 `requirements.txt`。
- Compose 映射 8501 端口，挂载 `./data`、`./results` 为卷；应用使用非个人绝对路径。
- 容器提供健康检查；启动后验证 HTTP 响应和七个页面。
- 由于当前 WSL 和 Windows 均未发现 Docker，Docker 构建测试在当前阶段处于待办状态；不得声称已经测试。

### 6.4 Windows

- 第一版优先 WSL2 与 Docker。Windows 原生环境不作为 PyCBC/LALSuite 的默认可运行目标，除非后续能在 Windows 原生实际通过全部测试。
- 后续提供 PowerShell 包装脚本，通过 `wslpath` 和可配置发行版名称调用 WSL，不写死用户名或发行版名。

## 7. GitHub 与许可

- 本地初始化 Git 仓库，默认分支 `main`，附 `.gitignore`、`.gitattributes`。
- GitHub 远程已创建为 <https://github.com/Xiao-yu37/SpaceGW-Lens>；通过 GitHub CLI 设备码完成账号授权，`main` 已推送，CI 工作流 [首次运行](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/runs/52084463326) 已通过（`87 passed, 1 warning`）。仓库地址、提交身份和认证均经过实际验证。
- 依赖许可实测结果：PyCBC 为 GPLv3，LALSuite 为 GPL-2.0-or-later，Bilby 为 MIT，NumPy/SciPy/pandas/h5py 为 BSD 类许可。项目采用 `GPL-3.0-or-later`，后续加入的可选 LISA 依赖在发布前逐一复核。
- CI 工作流已加入 `.github/workflows/ci.yml`，在 push、pull_request 和手动触发时运行 Python 3.11 测试；本地 WSL 结果与远程 CI 结果分开记录。

## 8. 测试策略

- 阶段 1：配置、目录覆盖、实验记录、环境快照、页面注册、AppTest 快速启动测试；第二轮新增第七页与理论面板。
- 阶段 2–7（已接入）：八种模板（含官方 ROM 数据）逐项真实生成、统一网格、自旋/参数校验、LISA 工况、多模板比较（共同网格与相位对齐）、点质量/SIS 波光学 F(f) 与透镜化波形、PSD 加权/累计 SNR 与参数扫描、PSO/RT-PSO-BR 二维透镜参数搜索与精修、Bilby+Dynesty 后验、LISA/Taiji/TianQin/自定义有效 PSD；真实 AppTest 覆盖七页与关键表单。GitHub 远程已推送；阶段 8 的跨机器验收仍在收尾。
- 阶段 3–4：点质量 Eq. (17) 解析解、mpmath 基准、几何极限、误差分支和 SIS 自身公式的极限/收敛测试。
- 阶段 5：傅里叶约定（啁啾方向、第二像延迟）、SNR 归一化、单边 PSD 和积分频带。
- 阶段 6：PSO 基础收敛、边界、环形邻域、反射策略、随机种子复现、PSO/RT-PSO-BR 同预算比较、Bilby 后验样本输出。
- 阶段 7：每个探测器的 PSD 来源、单位、有效频带和正值检查。
- 慢速测试单独标记；所有声称的结果必须能由脚本和记录复现。

## 9. 关键技术风险

| 风险 | 影响 | 应对 |
|---|---|---|
| PyCBC/LALSuite 平台差异 | 安装不可复现 | 固定已验证版本；Linux/Docker 实跑；Windows 走 WSL2 |
| SEOBNRv4_ROM 数据文件不随仓库分发 | 干净环境模板不可用 | 在 README 说明下载来源和存放位置；本地存在数据时模板目录动态标记为可用 |
| 自旋/进动参数接口不统一 | 比较实验失真 | 适配层显式校验并记录限制，不支持的参数组合报错 |
| 频域到时域约定错误 | 第二像延迟/相位错误 | 统一 FFT 服务，设置啁啾方向与第二像测试 |
| 点质量/ SIS 数值分支不稳定 | 放大因子失真 | 解析对照、mpmath 基准、极限测试、误差判据和逐点分支记录 |
| 相位/时间干扰未建模 | 参数估计偏差 | 第一版明确固定条件；后续联合估计和边缘化必须同步更新 PSO 与贝叶斯 |
| PSD 单位/单双边混用 | SNR 错误 | PSD 元数据强制记录，接口只接收明确约定 |
| 贝叶斯计算成本高 | 运行超时 | 控制采样预算，支持后台任务/记录，慢速测试分离 |
| 缺少 Docker/远程认证 | 无法完成部署和远程交付 | 已补齐 Docker Engine、GitHub CLI 设备码授权、远程仓库和 CI；不得虚构结果 |

## 10. 当前阶段结论

阶段 1 建立了目录、配置、环境快照、实验记录、页面注册表和可验证的界面运行。阶段 2–7 已把真实计算接入：八模板波形生成/比较、点质量/SIS 波光学、PSD/SNR 与参数扫描、PSO/RT-PSO-BR/Bilby、探测器有效 PSD。第一版 SNR 使用天空/偏振平均有效灵敏度，不包含逐源天线方向图或完整 TDI 波形响应；Bilby 高 SNR 后验可能耗时较长。Docker 镜像已构建并健康运行；公共仓库 `Xiao-yu37/SpaceGW-Lens` 已推送 `main` 并触发 CI；跨机器第二次验证仍待外部环境。
