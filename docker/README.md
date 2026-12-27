# Docker deployment

The image installs the pinned runtime dependencies from `requirements.txt` and runs
the Streamlit application on port 8501. The LALSuite waveform data and generated
results are mounted at runtime rather than baked into the image.

## Build and run

From the project root:

```bash
docker compose -f docker/compose.yaml up --build
```

Then open <http://127.0.0.1:8501>.

The compose file mounts:

- `data/` to `/app/data` (including `data/lal/SEOBNRv4ROM_v3.0.hdf5` if present);
- `results/` to `/app/results`.

## SEOBNRv4_ROM data

Obtain the official waveform data file from the LIGO/LALSuite distribution and
place it at `data/lal/SEOBNRv4ROM_v3.0.hdf5`. The application prepends the project
`data/lal` directory to `LAL_DATA_PATH` when it exists. Without this file,
`SEOBNRv4_ROM` remains explicitly blocked with a clear message.

## Without compose

```bash
docker build -f docker/Dockerfile -t spacegw-lens:0.7.0 .
docker run --rm -p 8501:8501 \
  -v "$(pwd)/data:/app/data" \
  -v "$(pwd)/results:/app/results" \
  spacegw-lens:0.7.0
```

## Scope

The image provides the Python runtime and the web application. It does not run a
TDI waveform response; detector noise curves are sky/polarization-averaged
effective PSDs. GPU/CUDA is not required.
