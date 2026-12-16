#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv310/bin/activate
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false FIN_MODEL="${FIN_MODEL:-qwen2.5:7b}"
python - <<'PY'
from agent.model import Model
m=Model()
assert m.chat('只回复 OK','hello',limit=10,timeout=120), "请启动 Ollama 并检查模型"
PY
mkdir -p artifacts
old=".local/previous-$(date +%s)"
mkdir -p "$old"
for file in artifacts/{A,B,C}.jsonl artifacts/{scores.csv,summary.json,results.svg,report.md}; do
    if [[ -e "$file" ]]; then mv "$file" "$old"/; fi
done
python -m evaluation.cases
python -m evaluation.baseline
python -m evaluation.augmented
python -m evaluation.full
python -m evaluation.report
