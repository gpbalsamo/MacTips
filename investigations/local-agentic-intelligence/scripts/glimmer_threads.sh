#!/bin/bash
# Glimmer under llama.cpp: generation speed with 8 vs 6 CPU threads (A-B-A), same speed bench as 27 Dec
cd $HOME/MacTips/investigations/mistral-5-nano/scripts
export RESDIR=$HOME/MacTips/investigations/local-agentic-intelligence/results/threads LOGDIR=$HOME/MacTips/investigations/local-agentic-intelligence/results/threads/logs
mkdir -p $LOGDIR
export CTX=16384 REPEATS=3 LENGTHS="64 2000" WIN_START_MB=20000 MIN_AVAIL_GIB=20
export LLAMA_LAUNCHER=run_llamacpp_dense.sh MODEL=$HOME/llm/models/gguf/muse-glimmer-1.5-30b/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf
for t in 8 6 8; do
  n=$((n+1)); LLAMA_EXTRA="-t $t" ./bench_config.sh llamacpp glimmer15-t$t-run$n speed
  python3 -c 'import os,sys; fd=os.open(sys.argv[1],os.O_RDONLY); os.posix_fadvise(fd,0,0,4); os.close(fd)' "$MODEL"
done
echo THREADS DONE
