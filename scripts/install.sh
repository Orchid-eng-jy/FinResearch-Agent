#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .local
py="${PYTHON:-python3.10}"
if command -v uv >/dev/null; then
    uv_bin=uv
elif [[ -x .local/uv ]]; then
    uv_bin=.local/uv
else
    python3 -m venv .local/bootstrap
    .local/bootstrap/bin/python -m pip install uv==0.13.16
    uv_bin=.local/bootstrap/bin/uv
fi
if [[ ! -x .venv310/bin/python ]]; then "$uv_bin" venv --python "$py" .venv310; fi
"$uv_bin" pip install --python .venv310/bin/python -r requirements.lock
"$uv_bin" pip check --python .venv310/bin/python
if [[ "${FETCH_BGE:-0}" == 1 ]]; then
    .venv310/bin/python scripts/bge.py
fi
