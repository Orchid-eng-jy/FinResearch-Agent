#!/usr/bin/env bash
set -euo pipefail
export OLLAMA_HOST=127.0.0.1:11500 OLLAMA_NO_CLOUD=1 CUDA_VISIBLE_DEVICES=-1
export OLLAMA_VULKAN=0 OLLAMA_NUM_PARALLEL=1
exec nice -n 15 ollama serve
