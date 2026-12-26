#!/usr/bin/env bash
# Download NInfer's official Mistral 5 Nano (NemoChonk Nano 95B-A7B) MXFP4 artifact with MTP.
# Rate-limited, resumable, and drops the file's page cache as it writes so WSL does not
# take Windows memory for cache. Verifies SHA-256 against model-catalog.txt / Hugging Face LFS.
set -euo pipefail
REPO=WaveCut/NemoChonk-Nano-95B-A7B-Preview-MXFP4-NInfer-all
FILE=NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer
SHA=338618b4d8ea0ba27971d6a056d34973370f1146a64d50aefc6ea2430c1f4792
BYTES=61109582336
OUT="${OUT:-$HOME/llm/models/ninfer}"; RATE="${RATE:-40M}"
mkdir -p "$OUT"; cd "$OUT"
curl -s "https://huggingface.co/api/models/$REPO" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("repo sha", d.get("sha"), "lastModified", d.get("lastModified"))' | tee provenance.txt
# page-cache dropper: POSIX_FADV_DONTNEED on the partial file every 15 s
( while sleep 15; do [ -f "$FILE" ] && python3 -c 'import os,sys; fd=os.open(sys.argv[1],os.O_RDONLY); os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED); os.close(fd)' "$FILE" 2>/dev/null; done ) &
DROP=$!; trap 'kill $DROP 2>/dev/null' EXIT
for i in $(seq 1 30); do
  sz=$(stat -c %s "$FILE" 2>/dev/null || echo 0)
  [ "$sz" -ge "$BYTES" ] && break
  echo "$(date +%T) attempt $i from $sz bytes"
  curl -L --fail -sS -C - --limit-rate "$RATE" --retry 5 --retry-delay 10 \
       -o "$FILE" "https://huggingface.co/$REPO/resolve/main/$FILE" || sleep 30
done
[ "$(stat -c %s "$FILE")" -eq "$BYTES" ] || { echo "size mismatch"; exit 1; }
echo "$(date +%T) download complete; hashing"
echo "$SHA  $FILE" | sha256sum -c - | tee -a provenance.txt
python3 -c 'import os,sys; fd=os.open(sys.argv[1],os.O_RDONLY); os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED)' "$FILE"
