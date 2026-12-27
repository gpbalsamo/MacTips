#!/usr/bin/env bash
# Start NInfer-all's ninfer-serve for Mistral 5 Nano on RTXG: routed experts in
# pinned host RAM, a fixed GPU expert cache, loopback only.
#
# Usage: run_ninfer_server.sh            (settings from the environment below)
#   CTX=4096 CACHE=2048 SPEC=none DRAFT=2 run_ninfer_server.sh
#   PLAN=1 ... run_ninfer_server.sh      (--memory-plan: report memory, exit)
# Extra ninfer-serve arguments may follow.
#
# Settings chosen for comparability with the llama.cpp runs of 2026-12-21:
#   one request at a time; reasoning effort "high" (the llama.cpp template's
#   default); --thinking-answer-reserve 0 (llama.cpp has no answer reserve);
#   --host-cache-mib caps NInfer's pinned host prompt/state cache, which
#   otherwise defaults to 8 GiB of host KV (the same trap as llama-server's
#   --cache-ram on 2026-12-21).
set -euo pipefail
NINFER_DIR="${NINFER_DIR:-$(ls -d "$HOME"/llm/ninfer/pkg/ninfer-linux-x64-cuda13.4-* | sort | tail -1)}"
MODEL="${MODEL:-$HOME/llm/models/ninfer/NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer}"
CTX="${CTX:-4096}"; CACHE="${CACHE:-2048}"; SPEC="${SPEC:-none}"; DRAFT="${DRAFT:-2}"
HOSTCACHE="${HOSTCACHE:-1024}"; PORT="${PORT:-8082}"; STATS_PORT="${STATS_PORT:-8083}"

args=("$MODEL" --host 127.0.0.1 --port "$PORT" --stats-port "$STATS_PORT"
      --model-id "${MODEL_ID:-nano}" --max-context "$CTX" --max-concurrency 1
      --host-cache-mib "$HOSTCACHE"
      --default-reasoning-effort high --thinking-answer-reserve 0
      --spec "$SPEC")
# DENSE=1: dense models (e.g. Muse Glimmer) refuse every expert option
[[ -z "${DENSE:-}" ]] && args+=(--expert-residency host --expert-cache-mib "$CACHE")
[[ "$SPEC" != none ]] && args+=(--draft-tokens "$DRAFT")
# LOCKED=N: --expert-locked-mib N (0: experts outside the pinned block are read from the
#   artifact through the page cache, which Linux can drop under pressure, instead of being
#   held as unlockable anonymous copies; added after a guard stop at 13:35 on 2026-12-26)
[[ -n "${LOCKED:-}" && -z "${DENSE:-}" ]] && args+=(--expert-locked-mib "$LOCKED")
# GRAPH=1: force CUDA graphs (NInfer turns them off for host experts under WDDM/WSL2)
[[ -n "${GRAPH:-}" ]] && args+=(--cuda-graph)
# EXTRA: additional server flags, e.g. EXTRA="--adaptive-mtp"
read -r -a extra <<< "${EXTRA:-}"; args+=("${extra[@]}")

if [[ -n "${PLAN:-}" ]]; then
  exec "$NINFER_DIR/ninfer-serve" "${args[@]}" --memory-plan "$@"
fi

# Refuse to start beside a large job: experts pin ~44.6 GiB.
avail=$(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo)
# MIN_AVAIL_GIB: 52 for Mistral Nano (44 GiB host); smaller models need less (Qwen4 ~19, Inkling ~15)
MIN_AVAIL_GIB="${MIN_AVAIL_GIB:-52}"
(( avail >= MIN_AVAIL_GIB )) || { echo "Only ${avail} GiB available; need >= ${MIN_AVAIL_GIB} GiB. Is a simulation or another model running?" >&2; exit 1; }
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | grep -q . \
  && { echo "Another process is using the GPU:"; nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader; exit 1; }

echo "ninfer-serve $("$NINFER_DIR/ninfer-serve" --version 2>&1 | head -1) | ${args[*]} $*"
exec "$NINFER_DIR/ninfer-serve" "${args[@]}" "$@"
