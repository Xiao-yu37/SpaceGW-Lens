#!/usr/bin/env bash
# Start the Streamlit application with the project environment.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${SPACEGWLENS_PYTHON:-$ROOT/.venv/bin/python}"
PORT="${SPACEGWLENS_PORT:-8501}"

if [ ! -x "$PYTHON" ]; then
  echo "No project Python environment at: $PYTHON" >&2
  echo "Create a Python 3.11 environment and install requirements, or use the later Docker entry point." >&2
  echo "See README.md and requirements-dev.txt." >&2
  exit 1
fi

cd "$ROOT"
exec "$PYTHON" -m streamlit run "$ROOT/app.py" \
  --server.port "$PORT" \
  --server.headless true \
  --browser.gatherUsageStats false \
  "$@"
