# SpaceGW-Lens 微信小程序

这是 SpaceGW-Lens 的微信小程序前端。它不是静态作品集：页面把参数发给 `server/` 的真实 Python API，API 再调用项目核心的 PyCBC/LALSuite、点质量/SIS 波光学、PSD 加权 SNR 和 PSO。

```text
微信小程序 (WXML/WXSS/JS)
        │  wx.request  JSON
        ▼
server/ Starlette API (uvicorn, 8720)
        │  import core.*
        ▼
PyCBC / LALSuite / NumPy / SciPy / mpmath
```

## 已包含的页面

- **首页**：项目状态、真实示例、快速入口、后端连通性。
- **计算**：波形、透镜 + SNR、探测器 SNR、PSO 预览。
- **理论**：Eq. (17)、SIS、SNR、PSO/Bilby 的边界说明。
- **关于**：API 地址设置、连通性测试、完整系统入口和发布说明。

## 本地运行

### 1. 启动真实 API

在 WSL 中：

```bash
cd /mnt/c/Users/ASUS/Documents/deepseek-harness/default-workspace/SpaceGW-Lens
bash scripts/run_api.sh
```

默认监听 `http://127.0.0.1:8720`。也可以使用 Docker：

```bash
docker run -d --name spacegw-api --restart unless-stopped \
  -p 8720:8720 spacegw-lens:0.7.0 \
  uvicorn server.app:app --host 0.0.0.0 --port 8720
```

Windows 一键启动脚本 `启动SpaceGW-Lens.cmd` 会同时启动 Web（8502）和小程序 API（8720）。

### 2. 导入微信开发者工具

1. 打开微信开发者工具，选择“导入项目”。
2. 目录选择本仓库的 `miniprogram/`。
3. 当前微信开发者工具会拒绝 `touristappid`（游客 AppID），并提示“游客 AppID 无法使用此功能”。请在导入面板点击 **“使用测试号”** 获取一个 `wx...` 测试 AppID，或填写自己已注册小程序的正式 AppID；然后把 `project.config.json` 的 `appid` 改成同一个值。
4. 在“详情 → 本地设置”勾选 **“不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书”**。
5. 编译预览。首页“后端服务”应显示“API 在线”。

如果后台没有启动，小程序会明确显示“API 未连接”，计算按钮不会显示任何假的曲线或数值。

## 修改 API 地址

- 小程序首页显示当前 API 根地址。
- 在“关于”页可以填写并保存新的根地址，例如 `https://api.your-domain.com`。
- 开发者工具调用本机 API 时默认是 `http://127.0.0.1:8720`。
- 真机/体验版/正式版必须使用 HTTPS 合法域名，具体是在微信公众平台：
  - 开发管理 → 开发设置 → 服务器域名
  - 把 API 域名加入 **request 合法域名**

## 正式发布清单

1. 在微信公众平台注册小程序，取得自己的 AppID。
2. 把 `project.config.json` 的 `appid` 替换为真实 AppID。
3. 把 `server/` 部署到有公网 HTTPS 的服务器，确认 `https://你的域名/health` 返回 200。
4. 在公众平台配置 request 合法域名。
5. 在小程序“关于”页把 API 地址设置为公网 HTTPS 地址。
6. 在微信开发者工具中上传代码并提交审核。

## 为什么不能用 Netlify 直接发布

`https://song-2003.netlify.app` 这类 Netlify 站点是静态 HTML，可以随时打开，但不能在静态托管上安装 PyCBC/LALSuite，也不能运行 Python PSO/Bilby。微信小程序前端与真实计算后端的边界必须保留：

- Netlify / GitHub Pages：静态展示页；
- 微信小程序：交互界面，连接独立 Python API；
- Streamlit / Docker：完整科研工作台，包含 Bilby/Dynesty、理论页、报告和实验记录。

## 能力边界

- 小程序 **不运行** Bilby/Dynesty 完整后验；`PSO` 页面是真实似然下的移动端低预算预览。
- 小程序默认以 `8×10`、`stride=8` 做 PSO 预览；正式结果请回到完整系统的 `32×80`、`stride=1` 路径。
- SNR 是源端单通道、天空/偏振平均有效 PSD 加权 SNR，不含逐源天线方向图或完整 TDI 波形响应。
- 所有数值均来自 Python 后端；API 不可用时页面不会伪造结果。

## 目录

```text
miniprogram/
├── app.js / app.json / app.wxss
├── project.config.json       touristappid，开发预览
├── project.private.config.json（本地生成，不入 Git）
├── utils/                    API 客户端、API 地址、格式化
├── pages/index/              首页
├── pages/compute/            真实计算
├── pages/theory/             理论摘要
├── pages/about/              API 设置与发布说明
└── images/                   原创背景、tabBar 图标、真实示例截图
```

当前本机环境未安装微信开发者工具，因此本仓库完成了 API 真实运行、JSON/JavaScript 语法校验和小程序工程结构校验；最终模拟器/真机预览需要在微信开发者工具里打开。
