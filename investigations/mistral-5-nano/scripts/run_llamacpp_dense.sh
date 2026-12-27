#!/bin/bash
# Dense model under llama.cpp b13559: --fit on puts as many layers on the GPU as fit
# (1 GiB margin) and keeps the rest in system RAM.
# Usage: MODEL=<gguf> PORT=8081 run_llamacpp_dense.sh [ctx] [extra llama-server args...]
set -euo pipefail
ctx="${1:-16384}"; shift || true
bin="$HOME/llm/llama.cpp-b13559-cuda12.8"
port="${PORT:-8081}"
: "${MODEL:?set MODEL to the GGUF file}"
export LD_LIBRARY_PATH="$bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$bin/llama-server" -m "$MODEL" --host 127.0.0.1 --port "$port" \
  -c "$ctx" --fit on --fit-target 1024 -fa on \
  -ctk q8_0 -ctv q8_0 -t 8 --cache-reuse 256 --metrics --cache-ram 2048 \
  --jinja "$@"
