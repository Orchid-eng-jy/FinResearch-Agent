#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONPATH="$PWD"
source .venv310/bin/activate
umask 077
mkdir -p .local
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --no-access-log &
backend=$!
trap 'kill "$backend" 2>/dev/null || true' EXIT
python -m streamlit run app/ui.py --server.port 8571 --server.address 127.0.0.1
