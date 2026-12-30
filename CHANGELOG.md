# Changelog

All notable changes to SpaceGW-Lens are recorded here.

## [Unreleased]

### Changed

- Point-mass lens now explicitly implements Takahashi & Nakamura (2003), ApJ 595, 1039, §2.1 Eq. (17), with the existing Gamma/Kummer and y=0 axial paths preserved. The old `w>300` geometric shortcut was removed: exact Kummer remains the fast path, unreliable cases use an 80-digit mpmath Eq. (17) reference/fallback, and the Eq. (18) high-frequency limit is used only with the engineering guards `w>300` and `w y²>1000`.
- Added a page-level collapsible "理论基础与计算公式" panel with Eq. (17)/(18), PyCBC conjugation, lensed-waveform relations, parameter units and explicit engineering thresholds.
- Corrected the point-mass citation to Takahashi & Nakamura (2003), ApJ 595, 1039 (previously mis-cited as ApJ 611, 1044).
- Corrected the PyCBC one-sided Gaussian-noise standard deviation to `sqrt(S_n(f)/(4*delta_f))` and the Gaussian likelihood variance to `S_n(f)/(4*delta_f)`. Added tests for noise mean/variance, fixed-seed reproducibility, chi2/dof over seeds, likelihood normalisation and noisy/noiseless recovery.
- Added SIS FFT-window/fringe timing diagnostics (`T_FFT=1/delta_f`, `delta_t=2*y*t_E`, `delta_f_fringe=1/delta_t`) with alias guards, single-image warnings for `y>=1`, and a high-chi2 penalty for invalid PSO/Bilby candidates.
- Changed the parameter-estimation default frequency stride to 1, with explicit 2/4/8/16 fast-preview labels and warnings that subsampling changes effective SNR/likelihood recovery.
- Added shared session-state invalidation so a new waveform clears lensing/SNR/estimation payloads, a new lens result clears analysis/estimation, and detector/polarization changes clear SNR and scan results; saved experiment records are untouched.
- Connected the custom detector's arm length, acceleration noise and OMS noise to detector-page PSDs, lensed/unlensed SNR and cumulative SNR, parameter-estimation PSD/noise generation, and estimation result metadata.
- Added the seventh "理论基础与参考文献" page with grouped, DOI/arXiv-linked references and explicit code mappings, plus compact citation-backed theory panels on the waveform, analysis, estimation and detector pages.
- Added a one-click home experiment (IMRPhenomD 3e4+3e4 M☉ → point-mass lens → LISA SNR) that uses the same real calculation path and jumps to the analysis page.
- Added a session report generator that writes the current real results to a Markdown artifact and run record, and paper-ready white charts for report figures.
- Added PSO/RT-PSO-BR repeated experiments (1/5/10/20), a statistics table, a recovered-scale box plot, and CSV download.
- Added waveform derived quantities (total/chirp mass, η, f_ISCO, phase coverage, FFT duration/Nyquist, source/detector-frame note) and a stage hint.
- Fixed the theory panels' math delimiters to Streamlit/KaTeX-compatible `$...$` and `$$...$$`; verified in the running app that no raw `\(`/`\[` delimiters remain. Key waveform equations now use display-math blocks.
- Switched two-waveform comparison plots to the high-contrast Okabe-Ito blue/orange pair, with dashed unlensed lines, and applied the shared white-paper chart layout to the waveform page as well.
- Redesigned the Streamlit workbench and public showcase toward a premium light workspace: dark navy navigation rail, dark image page headers, white cards, an original generated deep-space lensing background, and defaults to white paper-style charts. Simplified the home page by removing the redundant workflow/module grids, project-version card, hero metadata pills, and duplicate sidebar label.
- Extended the waveform page's default IMR/EOB band to cover merger/ringdown (`f_final >= 4×f_ISCO`), exposed the auto-extension, and added a time-view selector with a merger/ringdown zoom default and a complete time-axis view.
- Made the visible waveform form default `f_final=8.8e-3 Hz`, invalidated pre-fix session results so stale 472-bin waveforms cannot linger, and increased the Bilby test sampling budget to remove a stochastic CI failure.
- Added a Windows one-click launcher (`启动SpaceGW-Lens.cmd` / `start_spacegw.ps1`) that starts the Docker container after WSL/Docker sleep, waits for health, and opens the local workbench; set the container restart policy to `unless-stopped`.
- Added a WeChat Mini Program client (`miniprogram/`) and a Starlette real-computation API (`server/`) for waveform, point-mass/SIS lensing, PSD-weighted SNR and low-budget PSO; added 4 API regressions, Docker API service and AppID/HTTPS deployment docs.
- Added the "use previous lens result" estimation mode, inheriting source, lens kind/truth, z_lens/SIS distances, grid and detector/polarization; added Bilby auto/full/custom budget modes; added SIS and PSO-preview home presets.

### Verified

- 113 tests pass locally, including mpmath Eq. (17) accuracy checks, high-w/small-y regressions, axial solution, geometric-limit guard, second-image direction, Gaussian-noise statistics, SIS timing guards, noisy/noiseless recovery, custom-detector propagation into estimation, the one-click demo, session report artifacts, the three home presets and pipeline inheritance.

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
- Refined interface: active-state sidebar navigation, environment status card, instrument-style page headers, segmented radio controls, framed forms and plots, a subtle workbench grid, and a guided no-result workflow on the analysis page.
- Dockerfile, compose file, `.dockerignore`, Docker deployment notes and GitHub Actions test workflow.
- mpmath pinned as an explicit runtime dependency.

### Verified

- 87 tests pass in the project environment (`pytest -q`).
- AppTest regression covers six pages, waveform/lens/save, analysis SNR and estimation PSO form submission.
- Chrome UI checks for real waveform generation and saving.
- Docker Engine 29.1.3 installed and running in WSL.
- Docker image `spacegw-lens:0.7.0` built successfully and the container health endpoint returned `ok`.
- SEOBNRv4_ROM official data file verified (333,279,176 bytes, MD5 `bb0eab9ae721af6abd06c4872b13e477`) and generated successfully in both stellar and LISA configurations.
- All 87 tests passed with all eight templates available.
- Public GitHub repository [Xiao-yu37/SpaceGW-Lens](https://github.com/Xiao-yu37/SpaceGW-Lens) created and `main` pushed; first GitHub Actions run [52084463326](https://github.com/Xiao-yu37/SpaceGW-Lens/actions/runs/52084463326) passed in 55 s with `87 passed, 1 warning` on Ubuntu 22.04/Python 3.11.

### Known limitations in 0.7.0

- SEOBNRv4_ROM requires the official LAL data file (already placed under `data/lal/` locally; not part of Git). Its data file documents a mass range of 2–500 M☉ for f_lower ≥ 20 Hz; the LISA high-mass case is outside that nominal range.
- The first-version analysis uses effective PSDs without per-source antenna response or full TDI waveform projection.
- SIS high-w and point-mass high-w branches use geometric optics and report fallback frequencies.
- Bilby high-SNR posteriors can require minutes; the UI exposes sampling budget and frequency-subsampling controls.
- A second-machine run, report and PPT remain stage-8 items.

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


