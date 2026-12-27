#!/usr/bin/env bash
# NInfer vs llama.cpp experiment matrix for Mistral 5 Nano on RTXG (2026-12-26).
# Each phase runs configurations one at a time through bench_config.sh, which
# starts the server, runs the memory guard, benchmarks, and stops the server.
#
# Usage: run_matrix.sh <phase> [extra]
#   cache   4K context, no MTP, GPU expert cache sizes ($CACHES)
#   graph   4K context, no MTP, CUDA graphs forced on (off by default under WSL2/WDDM)
#   mtp     4K context, best cache ($BEST_CACHE), MTP drafts ($DRAFTS) and adaptive MTP
#   ctx     context ladder 8K/16K/32K with and without MTP ($BEST_DRAFT)
#   llama   llama.cpp baseline, same speed prompts, 32K context
#   sci     scientific coding tasks: NInfer no-MTP, NInfer MTP, llama.cpp q8 and default MMQ
#   agent   ecLand agent benchmark on NInfer (best MTP setting), 16K context
#   ppl     perplexity on identical texts, both engines (see ppl section)
set -uo pipefail
# TAG: suffix appended to every label (e.g. TAG=-lm for LOCKED=0 HOSTCACHE=256)
HERE="$(cd "$(dirname "$0")" && pwd)"
B="$HERE/bench_config.sh"
CACHES="${CACHES:-1024 2048 4096 auto}"
BEST_CACHE="${BEST_CACHE:-2048}"
DRAFTS="${DRAFTS:-1 2 3}"   # Mistral 5: at most 3 MTP drafts (NInfer refuses 4)
BEST_DRAFT="${BEST_DRAFT:-2}"
export REPEATS="${REPEATS:-3}"

case ${1:-} in
cache)
  for c in $CACHES; do
    CTX=4096 CACHE=$c SPEC=none LENGTHS="64 2000" "$B" ninfer "ninfer-c${c}-nomtp-4k${TAG:-}" speed || exit $?
  done ;;
graph)
  CTX=4096 CACHE=$BEST_CACHE SPEC=none EXTRA="--cuda-graph" LENGTHS="64 2000" "$B" ninfer "ninfer-c${BEST_CACHE}-nomtp-graph-4k${TAG:-}" speed ;;
mtp)
  for d in $DRAFTS; do
    CTX=4096 CACHE=$BEST_CACHE SPEC=mtp DRAFT=$d LENGTHS="64 2000" "$B" ninfer "ninfer-c${BEST_CACHE}-mtp${d}-4k${TAG:-}" speed || exit $?
  done
  CTX=4096 CACHE=$BEST_CACHE SPEC=mtp DRAFT=3 EXTRA="--adaptive-mtp" LENGTHS="64 2000" "$B" ninfer "ninfer-c${BEST_CACHE}-mtp3adapt-4k${TAG:-}" speed ;;
ctx)
  for spec in none mtp; do
    tag=$([[ $spec == none ]] && echo nomtp || echo "mtp$BEST_DRAFT")
    CTX=8192  CACHE=$BEST_CACHE SPEC=$spec DRAFT=$BEST_DRAFT LENGTHS="64 3000 5500" "$B" ninfer "ninfer-c${BEST_CACHE}-${tag}-8k${TAG:-}" speed || exit $?
    CTX=16384 CACHE=$BEST_CACHE SPEC=$spec DRAFT=$BEST_DRAFT LENGTHS="64 3000 6000 11000" "$B" ninfer "ninfer-c${BEST_CACHE}-${tag}-16k${TAG:-}" speed || exit $?
    CTX=32768 CACHE=$BEST_CACHE SPEC=$spec DRAFT=$BEST_DRAFT LENGTHS="64 3000 6000 12000 22000" "$B" ninfer "ninfer-c${BEST_CACHE}-${tag}-32k${TAG:-}" speed || exit $?
  done ;;
llama)
  CTX=32768 LLAMA_EXTRA="-lm mmap" LENGTHS="64 2000 3000 5500 6000 11000 12000 22000" "$B" llamacpp "llamacpp-b13559-q8-mmap-32k${TAG:-}" speed ;;
sci)
  # NInfer with the memory settings that held (LOCKED=0, HOSTCACHE=256): no graphs/no MTP
  # (reference path), graphs only (checks graphs do not change greedy output), graphs + MTP 1.
  export LOCKED=0 HOSTCACHE=256
  CTX=16384 CACHE=auto SPEC=none          "$B" ninfer "ninfer-cauto-nomtp-16k-lm" sci || exit $?
  CTX=16384 CACHE=auto SPEC=none GRAPH=1  "$B" ninfer "ninfer-cauto-nomtp-16k-graph-lm" sci || exit $?
  CTX=16384 CACHE=auto SPEC=mtp DRAFT=1 GRAPH=1 "$B" ninfer "ninfer-cauto-mtp1-16k-graph-lm" sci || exit $?
  # llama.cpp memory-mapped (-lm mmap): its default -lm dio pins 46.5 GiB and took Windows
  # free RAM below 3 GB during load (guard stop 14:09). Same weights and arithmetic.
  CTX=16384 GGML_CUDA_MMQ_PREC=q8 LLAMA_EXTRA="-lm mmap" "$B" llamacpp "llamacpp-b13559-q8-mmap-16k" sci || exit $?
  CTX=16384 GGML_CUDA_MMQ_PREC=   LLAMA_EXTRA="-lm mmap" "$B" llamacpp "llamacpp-b13559-mmqdefault-mmap-16k" sci ;;
agent)
  LOCKED=0 HOSTCACHE=256 CTX=16384 CACHE=auto SPEC=mtp DRAFT=1 GRAPH=1 "$B" ninfer "ninfer-cauto-mtp1-16k-graph-lm" agent ;;
ppl)
  "$HERE/ppl_compare.sh" ;;
*) sed -n 2,14p "$0"; exit 1 ;;
esac
