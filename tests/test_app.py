from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from core.experiments import RunStore  # noqa: E402
from core.navigation import NAVIGATION  # noqa: E402

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"

PAGE_MARKERS = {
    "home": "Space-based gravitational-wave lensing workbench",
    "waveform": "MODULE 02 · WAVEFORMS",
    "lens": "MODULE 03 · GRAVITATIONAL LENSING",
    "analysis": "MODULE 04 · ANALYSIS",
    "estimation": "MODULE 05 · ESTIMATION",
    "detector": "MODULE 06 · DETECTORS",
    "theory": "理论基础与参考文献",
}


@pytest.fixture()
def isolated_app_env(tmp_path, monkeypatch):
    monkeypatch.setenv("SPACEGWLENS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("SPACEGWLENS_RESULTS_DIR", str(tmp_path / "results"))
    return tmp_path


def _markdown_text(at: AppTest) -> str:
    return "\n".join(str(item.value) for item in at.markdown)


def _new_app() -> AppTest:
    return AppTest.from_file(str(APP_PATH), default_timeout=60)


def test_initial_home_and_seven_pages_render(isolated_app_env):
    at = _new_app().run()
    assert not at.exception
    assert PAGE_MARKERS["home"] in _markdown_text(at)
    assert at.sidebar.radio[0].options == [item.label for item in NAVIGATION]

    for item in NAVIGATION:
        at.sidebar.radio[0].set_value(item.label).run()
        assert not at.exception, f"page {item.key} raised: {list(at.exception)}"
        assert PAGE_MARKERS[item.key] in _markdown_text(at)


def test_home_environment_snapshot_button_creates_real_run(isolated_app_env):
    at = _new_app().run()
    assert not at.exception
    buttons = [item for item in at.button if item.label == "保存当前环境体检记录"]
    assert buttons
    buttons[0].click().run()
    assert not at.exception
    assert any("环境体检记录已保存" in str(item.value) for item in at.success)

    runs_dir = isolated_app_env / "results" / "runs"
    records = RunStore(runs_dir).list_runs()
    assert len(records) == 1
    record = records[0]
    assert record.module == "environment-check"
    assert record.status == "completed"
    assert record.artifacts
    assert record.artifacts[0].path == "artifacts/environment.json"


def test_home_session_report_generation_saves_markdown(isolated_app_env):
    at = _new_app().run()
    buttons = [item for item in at.button if item.label == "生成当前实验报告"]
    assert buttons
    buttons[0].click().run()
    assert not at.exception
    assert any("实验报告已保存" in str(item.value) for item in at.success)
    runs = RunStore(isolated_app_env / "results" / "runs").list_runs()
    reports = [run for run in runs if run.module == "session-report"]
    assert reports
    assert any(artifact.path == "artifacts/report.md" for artifact in reports[0].artifacts)


def test_home_one_click_demo_populates_analysis(isolated_app_env):
    at = _new_app().run()
    assert not at.exception
    starters = [item for item in at.button if item.label == "开始一次透镜化模拟示例"]
    assert starters
    starters[0].click().run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "04 透镜化信号分析"
    markdown_text = _markdown_text(at)
    assert "透镜化信号分析" in markdown_text
    assert "透镜化 SNR" in markdown_text
    assert not at.error


def test_home_sis_demo_populates_analysis(isolated_app_env):
    at = _new_app().run()
    buttons = [item for item in at.button if item.label == "SIS 波光学示例"]
    assert buttons
    buttons[0].click().run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "04 透镜化信号分析"
    assert "SIS" in _markdown_text(at)
    assert "透镜化 SNR" in _markdown_text(at)
    assert not at.error


def test_home_pso_preview_prefills_estimation(isolated_app_env):
    at = _new_app().run()
    buttons = [item for item in at.button if item.label == "高速 PSO 预览"]
    assert buttons
    buttons[0].click().run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "05 参数估计"
    algorithm = [item for item in at.selectbox if item.label == "算法"][0]
    assert algorithm.value == "PSO vs RT-PSO-BR"
    assert [item for item in at.number_input if item.label == "PSO 粒子数"][0].value == 8
    assert [item for item in at.number_input if item.label == "PSO 迭代数"][0].value == 10
    assert [item for item in at.selectbox if item.label == "频率抽样步长"][0].value == 8
    assert not at.error


def test_estimation_pipeline_mode_inherits_previous_lens_result(isolated_app_env):
    at = _new_app().run()
    starters = [item for item in at.button if item.label == "开始一次透镜化模拟示例"]
    assert starters
    starters[0].click().run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "04 透镜化信号分析"

    at.sidebar.radio[0].set_value("05 参数估计").run()
    source_radio = [item for item in at.radio if item.label == "注入源"]
    assert source_radio
    source_radio[0].set_value("last_lens").run()
    assert not at.exception
    lens_radio = [item for item in at.radio if item.label == "透镜模型"]
    assert lens_radio and lens_radio[0].value == "point_mass"
    true_mass = [item for item in at.number_input if item.label == "真实 M_L [M☉]"]
    assert true_mass and true_mass[0].value == pytest.approx(1.0e8)
    detector = [item for item in at.selectbox if item.label == "探测器有效 PSD"]
    assert detector and detector[0].value == "lisa"
    assert not at.error


def test_waveform_form_generates_and_saves_a_real_run(isolated_app_env):
    at = _new_app().run()
    at.sidebar.radio[0].set_value("02 波形生成").run()
    assert not at.exception

    generate = [button for button in at.button if button.label == "生成波形"]
    assert generate
    generate[0].click().run()
    assert not at.exception
    markdown_text = _markdown_text(at)
    assert "最近一次生成" in markdown_text
    assert "IMRPhenomD" in markdown_text
    captions = " ".join(str(item.value) for item in at.caption)
    assert "频率扩展策略已启用" in captions
    assert "当前有效频带跨越 f_ISCO" in captions
    assert at.tabs
    assert [tab.label for tab in at.tabs] == ["时域波形", "频域振幅", "频域相位", "运行信息"]
    assert not at.error

    save = [button for button in at.button if button.label == "保存到实验记录"]
    assert save
    save[0].click().run()
    assert not at.exception
    assert any("已保存到实验记录" in str(item.value) for item in at.success)

    runs = RunStore(isolated_app_env / "results" / "runs").list_runs(module="waveform")
    assert len(runs) == 1
    run = runs[0]
    assert run.status == "completed"
    assert run.config["template"] == "IMRPhenomD"
    artifact_paths = {artifact.path for artifact in run.artifacts}
    assert artifact_paths == {"artifacts/waveform.json", "artifacts/waveform.npz"}


def test_lensing_page_generates_and_saves_point_mass_lensing(isolated_app_env):
    at = _new_app().run()
    at.sidebar.radio[0].set_value("03 透镜模型模拟").run()
    assert not at.exception

    generate_source = [button for button in at.button if button.label == "生成默认 LISA IMRPhenomD 源波形"]
    assert generate_source
    generate_source[0].click().run()
    assert not at.exception

    apply_lens = [button for button in at.button if button.label == "计算 F(f) 并生成透镜化波形"]
    assert apply_lens
    apply_lens[0].click().run()
    assert not at.exception
    markdown_text = _markdown_text(at)
    assert "透镜化结果" in markdown_text
    assert "点质量透镜" in markdown_text
    assert [tab.label for tab in at.tabs] == ["F(f) 模长", "F(f) 相位", "频域对比", "时域对比", "诊断"]
    assert not at.error

    save = [button for button in at.button if button.label == "保存到实验记录"]
    assert save
    save[0].click().run()
    assert not at.exception
    assert any("已保存到实验记录" in str(item.value) for item in at.success)

    runs = RunStore(isolated_app_env / "results" / "runs").list_runs(module="lensing")
    assert len(runs) == 1
    run = runs[0]
    assert run.status == "completed"
    assert run.config["lens_name"] == "point_mass"
    artifact_paths = {artifact.path for artifact in run.artifacts}
    assert artifact_paths == {"artifacts/lensing.json", "artifacts/lensing.npz"}

    at.sidebar.radio[0].set_value("04 透镜化信号分析").run()
    assert not at.exception
    calculate = [button for button in at.button if button.label == "计算 SNR"]
    assert calculate
    calculate[0].click().run()
    assert not at.exception
    assert "PSD 加权 SNR" in _markdown_text(at)
    assert "透镜化 SNR" in _markdown_text(at)
    assert not at.error

    detector = [item for item in at.selectbox if item.label == "探测器有效 PSD"][0]
    detector.set_value("taiji").run()
    assert not at.exception
    assert "透镜化 SNR" not in _markdown_text(at)


def test_estimation_page_runs_small_pso_search(isolated_app_env):
    at = _new_app().run()
    at.sidebar.radio[0].set_value("05 参数估计").run()
    assert not at.exception
    stride = [item for item in at.selectbox if item.label == "频率抽样步长"]
    assert stride
    assert stride[0].value == 1

    for item in at.number_input:
        if item.label == "PSO 粒子数":
            item.set_value(8)
        if item.label == "PSO 迭代数":
            item.set_value(10)
    run = [button for button in at.button if button.label == "运行参数估计"]
    assert run
    run[0].click().run()
    assert not at.exception
    assert "参数估计结果" in _markdown_text(at)
    assert not at.error
