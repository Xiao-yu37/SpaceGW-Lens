# SpaceGW-Lens

**Space-based Gravitational Wave Lensing Simulation, Analysis and Parameter Estimation Platform**

Current version: **v0.7.0 (stages 2–7 real calculations integrated; stage-8 packaging in progress)**

[![tests](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/workflows/ci.yml/badge.svg)](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/workflows/ci.yml)

**GitHub repository:** <https://github.com/Xiao-yu37/SpaceGW-Lens>

**Complete system guide (plain-language, step-by-step with real run images):** [docs/system-guide.md](docs/system-guide.md)

**Public online system (full Streamlit, real computation):** <https://spacegw-lens.streamlit.app/>

> The public instance runs the same Streamlit code from this repository but does not include the 333 MB `SEOBNRv4ROM_v3.0.hdf5` file that is not distributed through Git. The `SEOBNRv4_ROM` template therefore reports missing LAL data on the public instance. The local Docker setup mounts `data/lal/` and can use it. The free public instance has CPU and limited memory; it is intended for course/research demonstrations, not long production-scale sampling.

**Free public showcase (GitHub Pages):** <https://xiao-yu37.github.io/SpaceGW-Lens/>

![Free public showcase](docs/images/current_public_site.png)

> The seven working pages cover PyCBC/LALSuite waveform generation and template
> comparison, point-mass and SIS wave optics, PSD-weighted SNR and parameter
> scans, lens-parameter inference with PSO / RT-PSO-BR / Bilby+Dynesty,
> LISA / Taiji / TianQin / custom effective PSDs, and a curated theory and
> literature page. Missing data or deployment features are marked explicitly;
> no fabricated curves are shown.

![SpaceGW-Lens home page, captured from the running app](docs/images/current_home.png)

> Captured on 2026-12-28 from the real Streamlit application in Chrome. The page
> content comes from live environment checks, template metadata and run records.

<table>
  <tr>
    <td width="50%"><img src="docs/images/current_waveform.png" alt="Waveform page"></td>
    <td width="50%"><img src="docs/images/current_analysis.png" alt="Analysis page after the one-click demo"></td>
  </tr>
  <tr>
    <td align="center">Waveform generation: modes, parameters, grid and the real-result entry point</td>
    <td align="center">Signal analysis: LISA SNR after the one-click demo</td>
  </tr>
</table>

The interface now uses a light content area, dark navy sidebar, and an original deep-space lensing background image. [Theory page screenshot](docs/images/current_theory.png).

![White-background paper chart mode for the same analysis result](docs/images/current_analysis_white.png)

> Screenshots were recaptured from the running Streamlit app and Chrome for round two. White chart mode changes only Plotly figure styling, not the page theme or any numerical result.

![Theory and references page](docs/images/current_theory.png)

![Waveform-page theory panel with KaTeX-rendered formulas](docs/images/current_waveform_theory.png)

> Waveform/lensing comparisons now use a high-contrast blue/orange pair (unlensed dashed blue, lensed solid orange) that remains readable on both light and dark surfaces.

## 1. Purpose

SpaceGW-Lens aims to connect the following into a verifiable and reproducible research workflow:

1. Binary-black-hole waveform generation (PN, IMR and EOB templates);
2. Wave-optics amplification factors for point-mass and SIS lenses;
3. Lensed time/frequency-domain signals and PSD-weighted SNR;
4. PSO, RT-PSO-BR and Bilby+Dynesty parameter estimation;
5. Noise models for LISA, Taiji, TianQin and custom detectors;
6. Persistent configuration, random seeds, environment snapshots, figures and results.

The project is a scientific computing workbench, not a generic admin dashboard. Physics and UI are separated, and missing features are not disguised as completed ones.

## 2. Current status (stages 2–7 integrated)

Implemented and verified:

- Seven Streamlit pages with custom navigation, including a curated theory/reference page;
- Unified `AppConfig` paths and `SPACEGWLENS_*` environment overrides;
- Real runtime environment reporting, a file-backed experiment store, atomic artifacts, run states and path safety;
- A catalogue of the eight required waveform templates with measured environment compatibility;
- Unified waveform models, real PyCBC/LALSuite generation, band-limited frequency/time/phase plots, NPZ/JSON export, run records and common-grid multi-template comparison with explicit skip/failure reasons; IMR/EOB default to `f_final=8.8e-3 Hz` and use a frequency-extension policy of at least `4×f_ISCO` (a band policy, not a guarantee that every template physically covers the full ringdown); the time tab centers the periodic FFT series on merger and displays a −5000–1000 s merger/ringdown window by default, with signal-window and full-period options; stored arrays keep the native PyCBC time convention; stale pre-fix session waveforms are invalidated automatically;
- Point-mass lens defined by Takahashi & Nakamura (2003), ApJ 595, 1039, §2.1, Eq. (17), retaining the Gamma/Kummer series and y=0 axial solution; an 80-digit mpmath Eq. (17) is the verification baseline and numerical fallback; the Eq. (18) geometric limit is used only when the Kummer series is unreliable and the engineering guards `w>300` and `w y²>1000` hold; the lens page includes a collapsible theory panel, and time delay, second-image direction and conjugation are numerically tested;
- PSD-weighted and cumulative SNR, parameter scans, PSO / RT-PSO-BR lens-parameter searches with local refinement (1/5/10/20 repeated runs, statistics, box plots and CSV), and real Bilby+Dynesty posterior sampling with auto/full/custom budgets; the pipeline mode inherits the previous source, lens truth, redshift/SIS distances, grid and detector;
- A real home lensing demo (IMRPhenomD 3e4+3e4 M☉, 0.4–2.2 mHz low-frequency inspiral segment; explicitly not the source's merger/ringdown), session-Markdown report artifacts, paper-ready white charts, and per-page theory panels; use the waveform page for the 1e6+1e6 M☉, 0.4–8.8 mHz IMR demonstration; the workbench now uses a light premium layout with a dark sidebar and an original deep-space lensing background image;
- LISA SciRD, Taiji and TianQin sky/polarization-averaged effective PSDs plus a custom LISA-like noise model;
- 119 automated tests covering the core, pages, point-mass Eq. (17) high-precision and high-w/small-y regressions, SIS numerical and timing-alias checks, Gaussian-noise/likelihood statistics, custom-detector propagation, PSO/Bilby, seven-page, three home presets, pipeline inheritance, report paths and the real Mini Program API;
- The Streamlit app was started and exercised in a real browser.
- The public GitHub repository [Xiao-yu37/SpaceGW-Lens](https://github.com/Xiao-yu37/SpaceGW-Lens) has been created and `main` has been pushed; the latest main test workflow passed in Linux/Python 3.11.

Remaining:

- A second-machine run and the final course report/presentation;
- The official SEOBNRv4_ROM LALSuite data file is not distributed with Git and must be placed under `data/lal/` in a clean checkout.

## 3. Verified environment

| Component | Version |
|---|---:|
| Python | 3.11.18 |
| PyCBC | 2.12.1 |
| LALSuite | 8.0.2 (pip metadata) |
| Bilby | 2.8.2 |
| Dynesty | 3.1.0 |
| NumPy | 2.4.6 |
| SciPy | 1.17.1 |
| Streamlit | 1.69.0 |
| Plotly | 7.3.0 |
| pytest | 9.2.0 |

Platform: Windows 11 + WSL2, Ubuntu 22.04.5 (distro `Ubuntu-PyCBC-Test2`), AMD Ryzen 7 5800H, CPU-only. The existing LISA toolchain is documented in [docs/environment.md](docs/environment.md). FastLISAResponse is not required by v1.

### Template compatibility summary

- Basic calls succeeded: TaylorF2, SpinTaylorT4, IMRPhenomD, IMRPhenomXAS, IMRPhenomPv2, SEOBNRv4 and SEOBNRv4_ROM.
- Conditional success: TaylorT4 (LAL non-spinning template; zero spin succeeds, non-zero spin is rejected).
- SEOBNRv4_ROM official data `SEOBNRv4ROM_v3.0.hdf5` (333 MB, MD5 `bb0eab9ae721af6abd06c4872b13e477`) is present under `data/lal/` and was validated for both a stellar-mass and a LISA-like configuration. The file is ignored by Git and mounted into Docker at runtime.

The ROM data file itself documents a valid total-mass range of 2–500 M☉ for f_lower ≥ 20 Hz and aligned spins.

This only records call compatibility in the current environment, not validity for every mass, spin or space-detector band.

## 4. Quick start (verified WSL environment)

### One-click local start on Windows

Double-click **`启动SpaceGW-Lens.cmd`** in the project root (or run `powershell -ExecutionPolicy Bypass -File .\start_spacegw.ps1`). It starts the local Docker containers inside WSL, applies an `unless-stopped` restart policy, starts the Mini Program API on 8720, and opens `http://127.0.0.1:8502`. It also keeps a hidden WSL client alive so Windows idle shutdown cannot silently kill the containers. Port `8501` is the source `.venv` development service; port `8502` is the same application in Docker. The public static showcase does not depend on the local service.

A project-local `.venv` already exists in this WSL workspace. It reuses the scientific packages of `/root/pycbc-env` through a `.pth` file and adds Streamlit, Plotly and pytest; the original scientific environment was not modified.

```bash
cd /mnt/c/Users/ASUS/Documents/deepseek-harness/default-workspace/SpaceGW-Lens
bash scripts/run_app.sh
```

Open the URL printed by Streamlit (default `http://localhost:8501`).

Check the environment:

```bash
.venv/bin/python scripts/check_env.py
```

Run tests:

```bash
.venv/bin/python -m pytest -q
```

Notes:

- `.venv` is not committed. On another machine, create a Python 3.11 environment and install `requirements-dev.txt`, or use the Docker entry point.
- The Docker image build and container health check have passed; clean-Linux and second-machine runs are still recommended.
- Installing dependencies downloads packages from PyPI. The dependency lists are `requirements.txt`, `requirements-dev.txt` and `requirements-lisa.txt`.

## 4.1 WeChat Mini Program

`miniprogram/` is an importable WeChat DevTools project; `server/` is its real Starlette API backend reusing the project core, PyCBC/LALSuite and PSO.

For local development:

```bash
bash scripts/run_api.sh
# Open miniprogram/ in WeChat DevTools.
# Current DevTools rejects touristappid (visitor AppID). Use "使用测试号" to obtain
# a wx... test AppID or enter a registered Mini Program AppID.
# Enable "Do not verify valid domain names" in Local Settings.
```

The Mini Program covers real waveform generation, point-mass/SIS lensing, LISA/Taiji/TianQin SNR and a low-budget PSO preview. It does **not** run the full Bilby/Dynesty posterior; the complete research workflow remains in Streamlit/Docker.

Production requires a registered AppID, a public HTTPS API domain configured in the Mini Program console, and submission through WeChat DevTools. Netlify/GitHub Pages cannot host the compute API. See [miniprogram/README.md](miniprogram/README.md) and [server/README.md](server/README.md).

## 5. Pages

| Page | Current state | Target stage |
|---|---|---|
| 01 Home | Available; live environment and run-record status | Stage 1 |
| 02 Waveform generation | Eight templates real (ROM data present); comparison/plots/export/records | Stage 2 |
| 03 Lens models | Point-mass and SIS wave-optics F(f), collapsible theory formulas, lensed waveforms, diagnostics, records | Stages 3–4 |
| 04 Lensed-signal analysis | PSD-weighted/cumulative SNR, parameter scans and lensed/unlensed comparison | Stage 5 |
| 05 Parameter estimation | PSO / RT-PSO-BR equal-budget search with refinement, Bilby+Dynesty posterior | Stage 6 |
| 06 Detector analysis | LISA / Taiji / TianQin / custom effective PSDs, ASD and characteristic strain | Stage 7 |

See [docs/architecture.md](docs/architecture.md) and [docs/development_plan.md](docs/development_plan.md).

## 6. Repository layout

```text
SpaceGW-Lens/
├── app.py
├── core/                       domain services, config, environment, experiments
├── ui/                         theme and HTML components
├── pages/                      seven pages
├── tests/                      automated tests
├── scripts/                    environment and launch scripts
├── docs/                       architecture, development plan, environment report
├── data/                       user data (ignored by Git by default)
├── results/                    run records and artifacts (ignored by default)
├── docker/                     Dockerfile, compose file and deployment notes
├── .github/workflows/          Linux CI workflow
├── .streamlit/config.toml
├── requirements*.txt
├── pyproject.toml
└── LICENSE
```

## 7. Experiment records

Each run uses its own directory:

```text
results/runs/<run_id>/
  manifest.json
  artifacts/
```

The manifest stores run ID, module, name, status, tags, JSON configuration and artifact records. Artifacts are written atomically. Run IDs and artifact paths are validated to prevent path traversal. Generated data under `data/` and `results/` is ignored by Git.

Paths can be overridden:

```bash
SPACEGWLENS_DATA_DIR=/some/data \
SPACEGWLENS_RESULTS_DIR=/some/results \
bash scripts/run_app.sh
```

## 8. Tests

Current result: **119 passed** (2026-12-31, `.venv/bin/python -m pytest -q`).

Coverage: configuration/storage/environment; navigation and seven-page AppTest rendering; waveform grid/spin/parameter validation; all eight real templates including SEOBNRv4_ROM; adaptive SEOBNRv4; NPZ/JSON and run records; multi-template comparison and phase alignment; point-mass Eq. (17) mpmath baseline, high-w/small-y branch regressions, axial solution, geometric limit and image-arrival direction; SIS time scale and series accuracy; LISA/Taiji/TianQin PSDs and SNR; PSO/RT-PSO-BR convergence, reflection and 2D lens recovery; Bilby+Dynesty posterior samples; UI regressions for waveform, lens, analysis and estimation.

## 9. License

GPL-3.0-or-later.

Core dependency licenses were checked: PyCBC is GPLv3, LALSuite is GPL-2.0-or-later, Bilby is MIT, and NumPy/SciPy/pandas/h5py use BSD-style licenses. Optional LISA dependencies and any later third-party code will be reviewed before release.

## 10. Current limitations and next steps

This repository is a course/research prototype and must not be used directly for published detection claims. Docker, the GitHub repository and the Actions workflow are in place; remaining stage-8 work:

- A clean Linux second environment and a second-machine run;
- A GitHub release tag and release notes;
- Course report/presentation and final theory/experiment notes.

Bilby+Dynesty on a high-SNR injection can take minutes; the page exposes `nlive`, `dlogz` and a frequency-subsampling stride and defaults to a moderate-SNR source. Version 1 searches only the lens scale and y; source, lens redshift and SIS distances are fixed.

### Current blockers

- **External second environment**: no second physical machine is available for cross-machine verification. The Docker container on this host provides a separate runtime and passed the health check.
- **Docker Hub**: `registry-1.docker.io` may still reset connections; the image was built from a locally cached official `python:3.11-slim-bookworm` base and the current image/container are usable.
