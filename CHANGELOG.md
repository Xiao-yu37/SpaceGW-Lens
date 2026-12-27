# Changelog

All notable changes to SpaceGW-Lens are recorded here.

## [0.7.0] - 2026-12-27

### Added

- Common-grid multi-template comparison with explicit skipped/failed templates, phase/group-delay alignment, time-domain overlay and generation time table.
- Wave-optics point-mass lens with Kummer/axial solutions, calibrated high-w geometric branch, image time delays and a PyCBC-sign-convention second-image test.
- SIS lens: Einstein radius/time scale from sigma_v and angular-diameter distances, Matsunaga-Yamamoto series, high-w geometric limit and branch diagnostics.
- Shared `LensModel` interface, lensed frequency/time waveform container, lens run records and NPZ/JSON export.
- Sky/polarization-averaged effective PSDs from PyCBC for LISA (SciRD), Taiji and TianQin, plus a custom LISA-like noise model.
- PSD-weighted single- and two-polarization SNR, cumulative SNR and parameter scans for lens scale/y.
- Fixed-source 2-D lens inference: PSO and RT-PSO-BR equal-budget search, bounded Nelder-Mead polishing, and real Bilby+Dynesty sampling.
- Streamlit pages for waveform generation/comparison, lensing, analysis, parameter estimation and detectors, plus live home status.
- Dockerfile, compose file, `.dockerignore`, Docker deployment notes and GitHub Actions test workflow.
- mpmath pinned as an explicit runtime dependency.

### Verified

- 87 tests pass in the project environment (`pytest -q`).
- AppTest regression covers six pages, waveform/lens/save, analysis SNR and estimation PSO form submission.
- Chrome UI checks for real waveform generation and saving.
- Docker Engine 29.1.3 installed and running in WSL.
- A local `python:3.11-slim-bookworm` base image was obtained from the public mirror because Docker Hub was blocked.

### Known limitations in 0.7.0

- SEOBNRv4_ROM still depends on the official LAL data file; the download was not complete/validated.
- The first-version analysis uses effective PSDs without per-source antenna response or full TDI waveform projection.
- SIS high-w and point-mass high-w branches use geometric optics and report fallback frequencies.
- Bilby high-SNR posteriors can require minutes; the UI exposes sampling budget and frequency-subsampling controls.
- GitHub remote, second-machine run, report and PPT remain stage-8 items.

## [0.1.0] - 2026-12-27

### Added

- Project structure and six-page Streamlit workbench.
- Unified configuration and environment overrides (`core/config.py`).
- Runtime environment snapshot and `scripts/check_env.py`.
- File-backed experiment records with manifests, statuses, artifacts, atomic writes and path safety.
- The home page's environment-snapshot action creates a real completed run record.
- Waveform template catalogue for PN, IMR and EOB templates with measured compatibility notes.
- UI theme and reusable components.
- Automated tests for configuration, experiment records, environment reporting, navigation/catalogue and six-page AppTest rendering.
- Architecture, development-plan and environment reports.
- Chinese and English README files, GPL-3.0-or-later license notice and dependency lists.
- Browser-rendered stage-1 screenshots retained under `docs/images/`.

### Verified

- WSL2 / Ubuntu 22.04.5 / Python 3.11.18 environment.
- PyCBC 2.12.1; LALSuite 8.0.2; Bilby 2.8.2; Dynesty 3.1.0.
- Streamlit 1.69.0, Plotly 7.3.0 and pytest 9.2.0 installed into a project-local environment.
- 24 tests passed on 2026-12-27.
- Fast compatibility probe of the eight requested waveform templates (see `docs/environment.md`).

### Known limitations

- No real waveform generation, lensing, SNR or parameter-estimation module is implemented yet.
- SEOBNRv4_ROM requires an official LAL waveform data file that is absent in the current environment.
- Docker and GitHub Actions are not yet implemented; the remote GitHub repository still requires credentials and repository details.
- `TaylorT4` is non-spinning and rejects non-zero spin.

## [Unreleased]

### Stage 2 progress - 2026-12-27

- Added canonical `WaveformGrid`, `WaveformRequest`, `WaveformResult` and parameter/spin models.
- Added a PyCBC/LALSuite template adapter with explicit non-spinning, aligned-spin and full 3-D spin validation.
- Added real single-template generation for the seven currently runnable templates.
- Added a self-consistent band-limited frequency/time grid with derived `delta_t` and `nyquist_factor >= 2`.
- Added automatic Nyquist retries for SEOBNRv4 in low-frequency narrow-band cases; the active analysis band remains unchanged.
- Added band-limited frequency, time and phase plots to the waveform page, with error display for unsupported or unavailable templates.
- Added NPZ/JSON waveform export and real experiment records containing `manifest.json`, `waveform.json` and `waveform.npz`.
- Added 32 further tests (56 total) covering real waveform generation, LISA parameters, precessing spins, adaptive sampling, export, waveform-run persistence and Streamlit form/tab/save interactions.
- Verified the waveform UI end-to-end in Chrome.

### Remaining stage-2 work

- Multi-template comparison UI and summary service.
- Time-window/taper controls for explicit truncation handling.
- Official LALSuite data for SEOBNRv4_ROM (still not downloaded).
- Detailed applicability/validity reporting for every template.
