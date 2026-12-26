#!/usr/bin/env bash
# Download one Hugging Face file, pinned to a repo commit, rate-limited and resumable;
# drops the file's page cache while writing (WSL would otherwise take Windows memory
# for cache); verifies size and SHA-256 from the HF LFS metadata of that commit.
# Usage: download_hf_file.sh <repo> <file> <outdir>     (RATE=40M default)
set -euo pipefail
REPO=$1 FILE=$2 OUT=$3 RATE="${RATE:-40M}"
mkdir -p "$OUT"; cd "$OUT"
read -r REV BYTES SHA < <(curl -sf "https://huggingface.co/api/models/$REPO?blobs=true" | python3 -c '
import json,sys; d=json.load(sys.stdin); f=sys.argv[1]
s=[x for x in d["siblings"] if x["rfilename"]==f][0]
print(d["sha"], s["size"], s["lfs"]["sha256"])' "$FILE")
echo "$(date '+%F %T') $REPO@$REV $FILE $BYTES bytes sha256 $SHA" | tee -a provenance.txt
drop() { python3 -c 'import os,sys; fd=os.open(sys.argv[1],os.O_RDONLY); os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED); os.close(fd)' "$1" 2>/dev/null || true; }
( while sleep 15; do [ -f "$FILE" ] && drop "$FILE"; done ) & DROP=$!; trap 'kill $DROP 2>/dev/null' EXIT
for i in $(seq 1 30); do
  sz=$(stat -c %s "$FILE" 2>/dev/null || echo 0); [ "$sz" -ge "$BYTES" ] && break
  echo "$(date +%T) attempt $i from $sz bytes"
  curl -L --fail -sS -C - --limit-rate "$RATE" --retry 5 --retry-delay 10 \
       -o "$FILE" "https://huggingface.co/$REPO/resolve/$REV/$FILE" || sleep 30
done
[ "$(stat -c %s "$FILE")" -eq "$BYTES" ] || { echo "size mismatch"; exit 1; }
echo "$(date +%T) download complete; hashing"
echo "$SHA  $FILE" | sha256sum -c - | tee -a provenance.txt
drop "$FILE"
