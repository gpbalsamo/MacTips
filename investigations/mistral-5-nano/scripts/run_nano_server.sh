#!/usr/bin/env bash
# Start llama-server for Mistral 5 Nano on RTXG: non-expert weights on the
# GPU, routed experts in RAM, a VRAM cache for the most used experts.
# Loopback only, no API key needed because nothing outside the machine can
# reach it. Stop with Ctrl-C (or kill the PID it prints).
#
# Usage: run_nano_server.sh [ctx] [extra llama-server args...]
#   ctx default 16384. Example with MTP sidecar:
#   run_nano_server.sh 16384 --spec-type draft-mtp -md ~/llm/models/.../mtp-...gguf
set -euo pipefail
ctx="${1:-16384}"; shift || true
bin="${LLAMA_DIR:-$(ls -d "$HOME"/llm/llama.cpp-* | sort | tail -1)}"
model="${MODEL:-$HOME/llm/models/ggml-org__NemoChonk-Nano-95B-A7B-Preview-GGUF/NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf}"
port="${PORT:-8081}"   # 8080 is Strata's port on this machine

# Refuse to start beside a large job: the model needs ~47-50 GB of WSL RAM.
# --cache-ram 2048: llama-server's host prompt cache defaults to 8 GiB,
# which pushed WSL to 3.5 GB free and into swap on 2026-12-21.
avail=$(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo)
(( avail >= 52 )) || { echo "Only ${avail} GiB available; need >= 52 GiB. Is a simulation or another model running?" >&2; exit 1; }
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | grep -q . \
  && { echo "Another process is using the GPU:"; nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader; exit 1; }

tmpl=()
[[ -f "$bin/mistralai-NemoChonk.jinja" ]] && tmpl=(--jinja --chat-template-file "$bin/mistralai-NemoChonk.jinja")

# GGML_CUDA_MMQ_PREC=q8: on RTX 50 the default W4A4 MXFP4 path was reported
# to lose quality for no speed gain (abliter8-ai model card, 2026-12-19).
# Set GGML_CUDA_MMQ_PREC= (empty) to run llama.cpp's default MMQ precision instead.
export GGML_CUDA_MMQ_PREC="${GGML_CUDA_MMQ_PREC-q8}"
[[ -z "$GGML_CUDA_MMQ_PREC" ]] && unset GGML_CUDA_MMQ_PREC
export LD_LIBRARY_PATH="$bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$bin/llama-server" -m "$model" --host 127.0.0.1 --port "$port" \
  -c "$ctx" -ngl 99 -cmoe --moe-cache-fit -fa on \
  -ctk q8_0 -ctv q8_0 -t 8 --cache-reuse 256 --metrics \
  --cache-ram 2048 \
  "${tmpl[@]}" "$@"
