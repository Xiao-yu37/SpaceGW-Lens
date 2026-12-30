# SpaceGW-Lens Mini Program API

这个 Starlette 服务是微信小程序的数据后端。所有计算都直接调用项目的 `core/`，没有假数据、占位曲线或预录数值。

## 本地启动

在 WSL 中：

```bash
cd /mnt/c/Users/ASUS/Documents/deepseek-harness/default-workspace/SpaceGW-Lens
bash scripts/run_api.sh
```

或者直接：

```bash
.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port 8720
```

微信开发者工具里打开 `miniprogram/`，在“详情 → 本地设置”勾选“不校验合法域名”。API 根地址默认是 `http://127.0.0.1:8720`，可在小程序的“关于”页修改。

Docker 也可以同时启动 Web 和 API：

```bash
docker run -d --name spacegw-api --restart unless-stopped \
  -p 8720:8720 spacegw-lens:0.7.0 \
  uvicorn server.app:app --host 0.0.0.0 --port 8720
```

## 端点

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 服务状态 |
| GET | `/api/overview` | 模板、页面、探测器数量 |
| GET | `/api/theory` | 同源理论摘要 |
| POST | `/api/waveform` | 真实 PyCBC/LALSuite 波形 + PNG |
| POST | `/api/lens` | 点质量 / SIS 透镜 + 透镜前后 SNR + PNG |
| POST | `/api/snr` | 探测器与偏振模式下的 PSD 加权 SNR + 累计曲线 |
| POST | `/api/estimate` | 真实 PSO 预览 + 收敛图 |

请求和响应都是 JSON；图片字段是 `data:image/png;base64,...`。返回的对象包含 `disclaimer`，明确说明 SNR 是源端单通道、PSO 是移动端低预算预览，不含 Bilby 完整后验。

## 公网部署

小程序正式版要求 HTTPS 合法域名。把本服务部署到有公网 HTTPS 的服务器后：

1. 在小程序后台“开发管理 → 开发设置 → 服务器域名”配置 `request` 合法域名；
2. 在小程序“关于”页把 API 根地址改为 `https://你的域名`；
3. 真机和体验版必须通过这一步，`127.0.0.1` 只适用于开发者工具。

Netlify/GitHub Pages 只能托管静态展示页，不能运行本 API、PyCBC、PSO 或 Bilby。
