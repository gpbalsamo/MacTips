#!/usr/bin/env bash
# Download one GGUF file from Hugging Face into ~/llm/models, resumable,
# then check its SHA-256 against the value Hugging Face publishes.
#
# Usage: download_gguf.sh [--yes] [repo] [file]
#   default: ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF
#            NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf  (53.38 GB)
# Without --yes it only prints the size, the free disk space and the target.
set -euo pipefail
yes=0; [[ "${1:-}" == "--yes" ]] && { yes=1; shift; }
repo="${1:-ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF}"
file="${2:-NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf}"
dir="$HOME/llm/models/${repo//\//__}"

read -r size sha < <(curl -fsS -m 30 "https://huggingface.co/api/models/$repo/tree/main?recursive=1" \
  | python3 -I -c '
import json, sys
for f in json.load(sys.stdin):
    if f["path"] == sys.argv[1]:
        print(f["size"], f["lfs"]["oid"])
' "$file")
[[ -n "${sha:-}" ]] || { echo "$file not found in $repo" >&2; exit 1; }

free=$(df --output=avail -B1 "$HOME" | tail -1)
python3 -I -c 'import sys; s, f = int(sys.argv[1]), int(sys.argv[2]); print(f"File: {sys.argv[3]}\nSize: {s/1e9:.2f} GB ({s/2**30:.2f} GiB)\nFree: {f/1e9:.1f} GB on the WSL disk\nTarget: {sys.argv[4]}")' \
  "$size" "$free" "$repo/$file" "$dir"
(( free > size + 20000000000 )) || { echo "Not enough free space (need size + 20 GB margin)." >&2; exit 1; }
[[ $yes -eq 1 ]] || { echo "Dry run. Re-run with --yes to download."; exit 0; }

mkdir -p "$dir"
out="$dir/$file"
if [[ -f "$out" && $(stat -c %s "$out") -eq $size ]]; then
  echo "Already complete, checking SHA-256"
else
  # --speed-limit/--speed-time: abort a stalled transfer after 60 s below
  # 100 kB/s (stalls with open connections happened on this network);
  # --retry with -C - resumes where it stopped.
  curl -fL --retry 20 --retry-delay 10 --retry-all-errors \
       --speed-limit 100000 --speed-time 60 -C - -o "$out" \
       "https://huggingface.co/$repo/resolve/main/$file"
fi
echo "$sha  $out" | sha256sum -c -
