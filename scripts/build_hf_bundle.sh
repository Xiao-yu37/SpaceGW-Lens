#!/usr/bin/env bash
# Assemble the exact file set uploaded to the Hugging Face Docker Space.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-/tmp/spacegw-hf-space}"

rm -rf "$OUT"
mkdir -p "$OUT/data/lal"
cd "$ROOT"

cp app.py "$OUT/"
cp requirements.txt "$OUT/"
cp -r server "$OUT/server"
cp -r core "$OUT/core"
cp -r pages "$OUT/pages"
cp -r ui "$OUT/ui"
cp -r static "$OUT/static"
cp -r scripts "$OUT/scripts"
cp -r .streamlit "$OUT/.streamlit"
cp deploy/huggingface/Dockerfile "$OUT/Dockerfile"
cp deploy/huggingface/README.md "$OUT/README.md"
cp data/lal/SEOBNRv4ROM_v3.0.hdf5 "$OUT/data/lal/SEOBNRv4ROM_v3.0.hdf5"

find "$OUT" -type d -name '__pycache__' -prune -exec rm -rf {} +
echo "Hugging Face bundle prepared at $OUT"
du -sh "$OUT"
