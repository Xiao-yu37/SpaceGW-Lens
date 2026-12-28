---
title: SpaceGW-Lens
emoji: 🌌
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8501
pinned: false
license: gpl-3.0
short_description: Space-based gravitational-wave lensing workbench
---

# SpaceGW-Lens

Public Hugging Face Docker Space for the SpaceGW-Lens course/research prototype.

- Waveform generation with PyCBC/LALSuite, point-mass/SIS wave optics, PSD-weighted SNR.
- PSO/RT-PSO-BR/Bilby parameter estimation, detector PSDs, theory/reference page.
- The 333 MB official `SEOBNRv4ROM_v3.0.hdf5` data is included for the `SEOBNRv4_ROM` template.
- This is a fixed-source 2D lens-parameter prototype; it does not implement a full LISA TDI waveform response.

The free CPU Space can be slow for repeated PSO/Bilby runs; the results directory is ephemeral across container restarts.
