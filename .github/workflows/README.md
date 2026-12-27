# GitHub Actions

`ci.yml` 是 SpaceGW-Lens 的 Linux CI 工作流，在 `push`、`pull_request` 和手动 `workflow_dispatch` 时触发。

流程：

1. `actions/checkout@v4` 检出仓库；
2. `actions/setup-python@v5` 安装 Python 3.11；
3. 安装 `requirements-dev.txt`（运行时依赖与 pytest）；
4. 运行 `python -m pytest -q`；
5. 运行 `python -m compileall -q app.py core pages ui tests`。

说明：

- 官方的 SEOBNRv4_ROM 数据文件 `SEOBNRv4ROM_v3.0.hdf5`（约 333 MB）不进入 Git；CI 的干净检出中没有该文件。模板目录会因此把 ROM 标为缺少数据，依赖 ROM 的测试分支按缺数据路径执行，而不是伪造 ROM 结果。
- CI 使用与本地相近的 Python 3.11；本地 WSL 环境的结果仍保留在 `results/` 和同一天的原子实验记录中。
- 首次实际运行（2026-12-27，commit `933b864`）通过：`87 passed, 1 warning in 9.20s`（安装依赖约 30 s），见 <https://github.com/Xiao-yu37/SpaceGW-Lens/actions/runs/52084463326>。
- 运行历史见：<https://github.com/Xiao-yu37/SpaceGW-Lens/actions/workflows/ci.yml>。
