FROM python:3.11-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    SPACEGWLENS_DATA_DIR=/app/data \
    SPACEGWLENS_RESULTS_DIR=/app/results \
    LAL_DATA_PATH=/app/data/lal

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        libblas-dev \
        libfftw3-dev \
        libgsl-dev \
        libhdf5-dev \
        liblapack-dev \
        libssl-dev \
        pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install -r requirements.txt

COPY app.py ./
COPY server ./server
COPY core ./core
COPY pages ./pages
COPY ui ./ui
COPY static ./static
COPY scripts ./scripts
COPY .streamlit ./.streamlit
COPY data/lal/SEOBNRv4ROM_v3.0.hdf5 /app/data/lal/SEOBNRv4ROM_v3.0.hdf5

RUN mkdir -p /app/data /app/results

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app.py", \
     "--server.address=0.0.0.0", \
     "--server.port=8501", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
