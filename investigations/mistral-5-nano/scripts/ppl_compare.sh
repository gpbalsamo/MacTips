#!/usr/bin/env bash
# Perplexity of Mistral 5 Nano on identical texts in both engines:
#   NInfer native artifact (ninfer-perplexity) and llama.cpp GGUF (llama-perplexity,
#   MMQ q8 and default precision). Same window (CTX) and stride (STRIDE) in both.
# The texts stay local (~/llm/ninfer/ppl/text_*.txt): MacTips docs, Python stdlib
# source, ecLand Fortran source. Only the numbers are recorded in the repository.
# Each run is watched by memguard.sh. Memory settings as in the benchmarks that held the
# Windows guard: NInfer --expert-locked-mib 0, llama.cpp -lm mmap (2026-12-26).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
RES="${RESDIR:-$HERE/../results/ninfer}"; LOG="$RES/logs"; mkdir -p "$LOG"
T="${TEXTS:-$HOME/llm/ninfer/ppl}"; CTX="${CTX:-2048}"; STRIDE="${STRIDE:-1024}"; CACHE="${CACHE:-2048}"
NI="$(ls -d "$HOME"/llm/ninfer/pkg/ninfer-linux-x64-cuda13.4-* | sort | tail -1)"
NM="$HOME/llm/models/ninfer/NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer"
LB="$(ls -d "$HOME"/llm/llama.cpp-* | sort | tail -1)"
LM="$HOME/llm/models/ggml-org__NemoChonk-Nano-95B-A7B-Preview-GGUF/NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf"

winfree() { timeout 20 powershell.exe -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" 2>/dev/null | tr -dc '0-9'; }
dropcache() { python3 -c 'import os,sys; fd=os.open(sys.argv[1],os.O_RDONLY); os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED); os.close(fd)' "$1" 2>/dev/null; }
guarded() {  # guarded <label> <model file> <cmd...>
  local label=$1 mfile=$2; shift 2
  # same protections as bench_config.sh: wait for Windows to recover (>= 45 GB free),
  # drop the model file's page cache while the run lasts (guard stops at 15:22 without them)
  local wf; for _ in $(seq 180); do wf=$(winfree); [[ -n "$wf" && "$wf" -ge 45000 ]] && break; sleep 5; done
  echo "$(date +%T) ppl $label: Windows free ${wf:-NA} MB at start"
  if [[ -z "$wf" || "$wf" -lt 45000 ]]; then echo "$(date +%T) ppl $label REFUSED: Windows free below 45000 MB after 15 min"; return 6; fi
  "$@" > "$LOG/ppl-$label.log" 2>&1 &
  local pid=$!
  ( while kill -0 $pid 2>/dev/null; do dropcache "$mfile"; sleep 1; done ) &
  "$HERE/memguard.sh" $pid "$LOG/ppl-$label.guard.csv" 2>>"$LOG/ppl-$label.guard.log" &
  wait $pid; local rc=$?
  echo "$(date +%T) ppl $label rc=$rc"; tail -3 "$LOG/ppl-$label.log"
}

ENGINES="${ENGINES:-ninfer llamacpp}"   # e.g. ENGINES=ninfer
cd "$HOME/llm/ninfer/ppl"   # ninfer-perplexity writes profiles/ into the working directory; keep it out of the repo
for f in "$T"/text_*.txt; do
  name=$(basename "$f" .txt)
  [[ " $ENGINES " == *" ninfer "* ]] && guarded "ninfer-$name" "$NM" "$NI/ninfer-perplexity" "$NM" --text "$f" --context "$CTX" --stride "$STRIDE" \
     --expert-residency host --expert-cache-mib "$CACHE" --expert-locked-mib 0
  [[ " $ENGINES " == *" llamacpp "* ]] && for prec in q8 default; do
    if [[ $prec == q8 ]]; then export GGML_CUDA_MMQ_PREC=q8; else unset GGML_CUDA_MMQ_PREC; fi
    LD_LIBRARY_PATH="$LB" guarded "llamacpp-$prec-$name" "$LM" systemd-run --user --scope --quiet -p MemoryMax="${MEMCAP:-44G}" -p MemorySwapMax=0 "$LB/llama-perplexity" -m "$LM" -f "$f" \
       -c "$CTX" --ppl-stride "$STRIDE" -ngl 99 -cmoe -fa on -t 8 -lm mmap
  done
done
