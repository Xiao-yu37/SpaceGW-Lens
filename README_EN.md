# SpaceGW-Lens

**Space-based Gravitational Wave Lensing Simulation, Analysis and Parameter Estimation Platform**

Current version: **v0.7.0 (stages 2–7 real calculations integrated; stage-8 packaging in progress)**

> The six working pages cover PyCBC/LALSuite waveform generation and template
> comparison, point-mass and SIS wave optics, PSD-weighted SNR and parameter
> scans, lens-parameter inference with PSO / RT-PSO-BR / Bilby+Dynesty, and
> LISA / Taiji / TianQin / custom effective PSDs. Missing data or deployment
> features are marked explicitly; no fabricated curves are shown.

![SpaceGW-Lens home page, captured from the running app](docs/images/current_home.png)

> Captured on 2026-12-27 from the real Streamlit application in Chrome. The page
> content comes from live environment checks, template metadata and run records.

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

- Six Streamlit pages with custom navigation;
- Unified `AppConfig` paths and `SPACEGWLENS_*` environment overrides;
- Real runtime environment reporting, a file-backed experiment store, atomic artifacts, run states and path safety;
- A catalogue of the eight required waveform templates with measured environment compatibility;
- Unified waveform models, real PyCBC/LALSuite generation, band-limited frequency/time/phase plots, NPZ/JSON export, run records and common-grid multi-template comparison with explicit skip/failure reasons;
- Point-mass Kummer/axial solutions with high-w geometric branch; SIS Einstein-radius/time-scale derivation and Matsunaga-Yamamoto series with explicit branches;
- PSD-weighted and cumulative SNR, parameter scans, PSO / RT-PSO-BR lens-parameter searches with local refinement, and real Bilby+Dynesty posterior sampling;
- LISA SciRD, Taiji and TianQin sky/polarization-averaged effective PSDs plus a custom LISA-like noise model;
- 87 automated tests covering the core, pages, numerical branch checks, PSO/Bilby and UI paths;
- The Streamlit app was started and exercised in a real browser.

Remaining (stage 8 and data dependencies):

- SEOBNRv4_ROM official LAL data download/validation;
- Docker image build/container run; Docker is installed, but Docker Hub is blocked and a public mirror is used;
- GitHub remote/authentication and a second-machine run; CI workflow is provided;
- Course report/presentation and final release notes.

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

- Basic calls succeeded: TaylorF2, SpinTaylorT4, IMRPhenomD, IMRPhenomXAS, IMRPhenomPv2, SEOBNRv4.
- Conditional success: TaylorT4 (LAL non-spinning template; zero spin succeeds, non-zero spin is rejected).
- Blocked by missing data: SEOBNRv4_ROM (missing official LAL data file `SEOBNRv4ROM_v3.0.hdf5`).

This only records call compatibility in the current environment, not validity for every mass, spin or space-detector band.

## 4. Quick start (verified WSL environment)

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

- `.venv` is not committed. On another machine, create a Python 3.11 environment and install `requirements-dev.txt`, or use the stage-8 Docker entry point.
- The Docker image build and clean-Linux verification are being finished; the current verified baseline is the WSL environment described above.
- Installing dependencies downloads packages from PyPI. The dependency lists are `requirements.txt`, `requirements-dev.txt` and `requirements-lisa.txt`.

## 5. Pages

| Page | Current state | Target stage |
|---|---|---|
| 01 Home | Available; live environment and run-record status | Stage 1 |
| 02 Waveform generation | Seven templates real; comparison/plots/export/records; ROM needs data | Stage 2 |
| 03 Lens models | Point-mass and SIS wave-optics F(f), lensed waveforms, diagnostics, records | Stages 3–4 |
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
├── pages/                      six pages
├── tests/                      automated tests
├── scripts/                    environment and launch scripts
├── docs/                       architecture, development plan, environment report
├── data/                       user data (ignored by Git by default)
├── results/                    run records and artifacts (ignored by default)
├── docker/                     Dockerfile, compose file and deployment notes
├── .github/workflows/          CI placeholder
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

Current result: **87 passed** (2026-12-27, `.venv/bin/python -m pytest -q`).

Coverage: configuration/storage/environment; navigation and six-page AppTest rendering; waveform grid/spin/parameter validation; seven real templates; adaptive SEOBNRv4; NPZ/JSON and run records; multi-template comparison and phase alignment; point-mass Kummer/axial checks and image-arrival direction; SIS time scale and series accuracy; LISA/Taiji/TianQin PSDs and SNR; PSO/RT-PSO-BR convergence, reflection and 2D lens recovery; Bilby+Dynesty posterior samples; UI regressions for waveform, lens, analysis and estimation.

## 9. License

GPL-3.0-or-later.

Core dependency licenses were checked: PyCBC is GPLv3, LALSuite is GPL-2.0-or-later, Bilby is MIT, and NumPy/SciPy/pandas/h5py use BSD-style licenses. Optional LISA dependencies and any later third-party code will be reviewed before release.

## 10. Current limitations and next steps

This repository is a course/research prototype and must not be used directly for published detection claims. Remaining stage-8 work:

- Docker image build, container run and health check;
- Clean Linux installation and a second-machine run;
- GitHub remote, Actions execution and release tag;
- Course report/presentation and final theory/experiment notes.

Bilby+Dynesty on a high-SNR injection can take minutes; the page exposes `nlive`, `dlogz` and a frequency-subsampling stride and defaults to a moderate-SNR source. Version 1 searches only the lens scale and y; source, lens redshift and SIS distances are fixed.

### Current blockers

- **GitHub**: local repo is on `main`; there is no GitHub credential, SSH key or `gh`, and `github.com` resolves to loopback in WSL. Remote delivery needs a repository URL and authentication.
- **SEOBNRv4_ROM**: the official `SEOBNRv4ROM_v3.0.hdf5` data download is not complete yet. The template remains explicitly unavailable until verified.
- **Docker Hub**: Docker Engine is installed and running, but `registry-1.docker.io` resets connections. The same official `python:3.11-slim-bookworm` base was pulled from `mirror.gcr.io` / `public.ecr.aws`; the local image build is in progress.
