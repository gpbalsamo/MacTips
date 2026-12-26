#!/usr/bin/env bash
# Memory guard for large-model benchmarks on RTXG (WSL2).
# Every INTERVAL seconds logs: Windows free RAM, WSL MemAvailable, WSL swap used,
# GPU memory used, WSL disk (sdd) read/write MB since start. If Windows free RAM
# falls below WIN_MIN_MB, WSL MemAvailable below WSL_MIN_MB or swap use above
# SWAP_MAX_MB, it sends SIGTERM (graceful) to the watched PID only, then SIGKILL
# after 30 s if it is still alive. It never touches other processes.
#
# Usage: memguard.sh <pid> <logfile>
set -uo pipefail
PID=$1; LOG=$2
INTERVAL=${INTERVAL:-5}; WIN_MIN_MB=${WIN_MIN_MB:-3000}; WSL_MIN_MB=${WSL_MIN_MB:-2048}
SWAP_MAX_MB=${SWAP_MAX_MB:-1024}; DISK=${DISK:-sdd}
disk() { awk -v d="$DISK" '$3==d {print $6*512, $10*512}' /proc/diskstats; }
read r0 w0 < <(disk)
echo "time,win_free_mb,wsl_avail_mb,swap_used_mb,gpu_mem_mib,disk_read_mb,disk_write_mb" >> "$LOG"
while kill -0 "$PID" 2>/dev/null; do
  win=$(timeout 20 powershell.exe -NoProfile -Command \
        "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" 2>/dev/null | tr -dc '0-9')
  avail=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
  swap=$(awk '/SwapTotal/ {t=$2} /SwapFree/ {f=$2} END {print int((t-f)/1024)}' /proc/meminfo)
  gpu=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1)
  read r w < <(disk)
  echo "$(date +%T),${win:-NA},$avail,$swap,$gpu,$(( (r-r0)/1000000 )),$(( (w-w0)/1000000 ))" >> "$LOG"
  reason=""
  [[ -n "$win" && "$win" -lt "$WIN_MIN_MB" ]] && reason="Windows free ${win} MB < ${WIN_MIN_MB}"
  (( avail < WSL_MIN_MB )) && reason="WSL available ${avail} MB < ${WSL_MIN_MB}"
  (( swap > SWAP_MAX_MB )) && reason="swap used ${swap} MB > ${SWAP_MAX_MB}"
  if [[ -n "$reason" ]]; then
    echo "$(date +%T) GUARD STOP pid $PID: $reason" | tee -a "$LOG" >&2
    kill -TERM "$PID" 2>/dev/null
    for _ in $(seq 30); do kill -0 "$PID" 2>/dev/null || exit 2; sleep 1; done
    kill -KILL "$PID" 2>/dev/null; exit 2
  fi
  sleep "$INTERVAL"
done
