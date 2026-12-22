#!/usr/bin/env bash
# Install a pinned prebuilt llama.cpp release into ~/llm (user space only:
# no sudo, no system paths, nothing else touched). Remove with
#   rm -rf ~/llm/llama.cpp-<tag>
#
# Usage: install_llama_cpp.sh [--yes] [tag] [cuda]
#   default tag b13559 (2026-12-20; NemoChonk support since b13465,
#   recurrent rollback for MTP since b13518), default cuda 12.8.
#   CUDA 12.8 because the RTXG driver (616.56) exposes CUDA 13.4 and the
#   13.5 build needs a newer driver; 12.8 includes Blackwell (sm_120).
# Without --yes it only prints what it would download.
set -euo pipefail
yes=0; [[ "${1:-}" == "--yes" ]] && { yes=1; shift; }
tag="${1:-b13559}"; cuda="${2:-12.8}"
dest="$HOME/llm/llama.cpp-$tag-cuda$cuda"
api="https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/$tag"

mapfile -t assets < <(curl -fsS -m 30 "$api" | python3 -I -c '
import json, sys
cuda = sys.argv[1]
for a in json.load(sys.stdin)["assets"]:
    n = a["name"]
    if n.endswith(f"ubuntu-cuda-{cuda}-x64.tar.gz"):
        print(n, a["size"], a["digest"].split(":", 1)[1], a["browser_download_url"])
' "$cuda")
[[ ${#assets[@]} -eq 2 ]] || { echo "expected 2 assets (llama + cudart) for CUDA $cuda in $tag, found ${#assets[@]}" >&2; exit 1; }

total=0
for a in "${assets[@]}"; do read -r n s _ _ <<<"$a"; total=$((total + s)); echo "  $n  $((s / 1048576)) MiB"; done
echo "Download: $((total / 1048576)) MiB into $dest"
[[ $yes -eq 1 ]] || { echo "Dry run. Re-run with --yes to download."; exit 0; }
[[ -e "$dest/llama-server" ]] && { echo "Already installed: $dest"; exit 0; }

dl="$HOME/llm/downloads"; mkdir -p "$dl" "$dest"
for a in "${assets[@]}"; do
  read -r n s sha url <<<"$a"
  curl -fL --retry 5 --retry-delay 5 -C - -o "$dl/$n" "$url"
  echo "$sha  $dl/$n" | sha256sum -c -
  tar -xzf "$dl/$n" -C "$dest" --strip-components=1
done

# The chat template recommended by the GGUF makers (reasoning kept apart).
curl -fsS -m 30 -o "$dest/mistralai-NemoChonk.jinja" \
  "https://raw.githubusercontent.com/ggml-org/llama.cpp/$tag/models/templates/mistralai-NemoChonk.jinja" \
  || echo "note: template not found at $tag; the GGUF's built-in template will be used"

"$dest/llama-server" --version
echo "Installed in $dest"
