#!/usr/bin/env bash
# Run one benchmark configuration end to end, for either engine:
#   start server -> memory guard -> wait for readiness -> benchmark -> stop -> wait for RAM.
#
# Usage: bench_config.sh <engine: ninfer|llamacpp> <label> <bench: speed|sci|agent|w1|review|none> [bench args...]
#   Server settings come from the environment (see run_ninfer_server.sh / run_nano_server.sh):
#   ninfer:   CTX CACHE SPEC DRAFT HOSTCACHE
#   llamacpp: CTX GGML_CUDA_MMQ_PREC
#   LENGTHS="64 2000"  (speed: prompt lengths in words)   REPEATS=3
# Logs: $LOGDIR/<label>.{server,guard,bench}.log ; results: $RESDIR/*.jsonl
set -uo pipefail
engine=$1; label=$2; bench=$3; shift 3
HERE="$(cd "$(dirname "$0")" && pwd)"
RESDIR="${RESDIR:-$HERE/../results/ninfer}"; LOGDIR="${LOGDIR:-$RESDIR/logs}"
mkdir -p "$RESDIR" "$LOGDIR"
REPEATS="${REPEATS:-3}"; LENGTHS="${LENGTHS:-64 2000}"; CTX="${CTX:-4096}"

# Wait (up to 15 min) until Windows has >= WIN_START_MB free: WSL returns a stopped server's
# memory to Windows lazily (12 GB free right after one stop, 43 GB a minute later, 2026-12-26).
WIN_START_MB="${WIN_START_MB:-45000}"   # 20000 was too low: guard stop during load at 13:58 (start 26 GB free)
for _ in $(seq 180); do
  wf=$(timeout 20 powershell.exe -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" 2>/dev/null | tr -dc '0-9')
  [[ -n "$wf" && "$wf" -ge "$WIN_START_MB" ]] && break; sleep 5
done
echo "$(date +%T) [$label] Windows free ${wf:-NA} MB at start"
# Refuse rather than start low: at 17:09 the 5-min wait ran out at 9.7 GB free and the load hit 1.0 GB.
if [[ -z "$wf" || "$wf" -lt "$WIN_START_MB" ]]; then echo "$(date +%T) [$label] REFUSED: Windows free below ${WIN_START_MB} MB after 15 min"; exit 6; fi

case $engine in
  ninfer)   port=8082; url=http://127.0.0.1:8082/v1; stats=http://127.0.0.1:8083/stats; health=http://127.0.0.1:8083/health
            MODEL_ID="$label" PORT=$port "$HERE/run_ninfer_server.sh" > "$LOGDIR/$label.server.log" 2>&1 & ;;
  llamacpp) port=8081; url=http://127.0.0.1:8081/v1; stats=""; health=http://127.0.0.1:8081/health
            read -r -a lx <<< "${LLAMA_EXTRA:-}"   # e.g. LLAMA_EXTRA="-lm mmap"
            # MEMCAP (e.g. 44G): run in a user systemd scope with that memory cap, so the
            # kernel must evict llama.cpp's mmapped expert pages inside it (WSL otherwise
            # keeps them and Windows runs out first; guard stop 14:37). Same PID, no sudo.
            cap=(); [[ -n "${MEMCAP:-}" ]] && cap=(systemd-run --user --scope --quiet -p MemoryMax="$MEMCAP" -p MemorySwapMax=0)
            PORT=$port "${cap[@]}" "$HERE/${LLAMA_LAUNCHER:-run_nano_server.sh}" "$CTX" "${lx[@]}" > "$LOGDIR/$label.server.log" 2>&1 & ;;
  *) echo "unknown engine $engine"; exit 1 ;;
esac
spid=$!
: > "$LOGDIR/$label.guard.log"   # fresh per run: a stale GUARD STOP from an earlier run under this label gave a false rc=5 (2026-12-27)
"$HERE/memguard.sh" "$spid" "$LOGDIR/$label.guard.csv" 2>>"$LOGDIR/$label.guard.log" &
gpid=$!
t0=$(date +%s)
# Drop the model file's page cache every second while it loads (and once when ready):
# WSL otherwise holds the file in cache beside the pinned copy of the experts, which took
# Windows free RAM to 2.5 GB on 2026-12-26 13:32 (memory guard stop). Pinned pages are unaffected.
case $engine in
  ninfer)   mfile="${MODEL:-$HOME/llm/models/ninfer/NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer}" ;;
  llamacpp) mfile="${MODEL:-$HOME/llm/models/ggml-org__NemoChonk-Nano-95B-A7B-Preview-GGUF/NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf}" ;;
esac
dropcache() { python3 -c 'import os,sys; fd=os.open(sys.argv[1],os.O_RDONLY); os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED); os.close(fd)' "$mfile" 2>/dev/null; }
( while kill -0 $spid 2>/dev/null && ! curl -sf "$health" >/dev/null 2>&1; do dropcache; sleep 1; done; dropcache ) &
echo "$(date +%T) [$label] server pid $spid; waiting for $health"
until curl -sf "$health" >/dev/null 2>&1; do
  if ! kill -0 $spid 2>/dev/null; then wait $spid; src=$?; echo "$(date +%T) [$label] SERVER EXITED during load (exit $src)"; grep -h "GUARD STOP" "$LOGDIR/$label.guard.log" 2>/dev/null; tail -5 "$LOGDIR/$label.server.log"; exit 3; fi
  (( $(date +%s) - t0 > 900 )) && { echo "[$label] load timeout"; kill -TERM $spid; exit 4; }
  sleep 2
done
load_s=$(( $(date +%s) - t0 ))
echo "$(date +%T) [$label] ready after ${load_s}s"
echo "{\"label\": \"$label\", \"engine\": \"$engine\", \"load_s\": $load_s, \"ctx\": $CTX, \"cache\": \"${CACHE:-}\", \"spec\": \"${SPEC:-}\", \"draft\": \"${DRAFT:-}\", \"mmq_prec\": \"${GGML_CUDA_MMQ_PREC-unset(q8)}\", \"extra\": \"${EXTRA:-}\", \"graph\": \"${GRAPH:-}\", \"locked\": \"${LOCKED:-}\", \"hostcache\": \"${HOSTCACHE:-1024}\", \"llama_extra\": \"${LLAMA_EXTRA:-}\", \"memcap\": \"${MEMCAP:-}\", \"date\": \"$(date '+%F %T')\"}" >> "$RESDIR/configs.jsonl"

rc=0
case $bench in
  speed) python3 "$HERE/bench_speed.py" --url "$url" --model "$label" --pid $spid ${stats:+--stats-url $stats} \
            --label "$label" --lengths $LENGTHS --repeats "$REPEATS" --gen 256 \
            --out "$RESDIR/speed.jsonl" "$@" > "$LOGDIR/$label.bench.log" 2>&1 || rc=$? ;;
  sci)   python3 "$HERE/sci_tasks.py" --url "$url" --model "$label" ${stats:+--stats-url $stats} --label "$label" \
            --repeats "$REPEATS" --out "$RESDIR/sci.jsonl" "$@" 2>&1 | tee "$LOGDIR/$label.bench.log" || rc=$? ;;
  agent) for mode in free fixed; do
           python3 "$HERE/../../../scripts/benchmark_ollama_agent.py" --model "$label" --openai-url "$url" \
             --ecland "$HOME/ecland" --mode "$mode" --repeats "$REPEATS" --num-ctx "$CTX" --output "$RESDIR/agent.jsonl" "$@" \
             2>&1 | tee -a "$LOGDIR/$label.bench.log" || rc=$?
         done ;;
  w1)    python3 "$HERE/../../local-agentic-intelligence/scripts/sciagent_bench.py" --url "$url" --model "$label" \
            --label "$label" --repeats "$REPEATS" --out "$RESDIR/w1.jsonl" "$@" 2>&1 | tee "$LOGDIR/$label.w1.log" || rc=$? ;;
  review) python3 "$HERE/../../local-agentic-intelligence/scripts/review_test.py" --url "$url" --model "$label" \
            --label "$label" --repeats "$REPEATS" --out "$RESDIR/review.jsonl" "$@" 2>&1 | tee "$LOGDIR/$label.review.log" || rc=$? ;;
  none)  echo "[$label] no benchmark; holding 20 s"; sleep 20 ;;
esac
echo "$(date +%T) [$label] benchmark exit $rc; stopping server"
kill -TERM $spid 2>/dev/null
for _ in $(seq 60); do kill -0 $spid 2>/dev/null || break; sleep 1; done
kill -0 $spid 2>/dev/null && { echo "[$label] SIGKILL"; kill -KILL $spid; }
wait $gpid 2>/dev/null
grep -h "GUARD STOP" "$LOGDIR/$label.guard.log" 2>/dev/null && rc=5
# wait until the pinned memory is back before the next configuration
for _ in $(seq 60); do (( $(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo) >= 52 )) && break; sleep 2; done
echo "$(date +%T) [$label] done rc=$rc"
exit $rc
