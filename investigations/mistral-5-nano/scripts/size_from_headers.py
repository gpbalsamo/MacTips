#!/usr/bin/env python3
"""Split a Hugging Face safetensors checkpoint's size by component without
downloading the weights: reads only each shard's JSON header (HTTP range
requests, a few MB in total).

Usage: python3 -I size_from_headers.py [repo] [n_shards]
Default: mistralai/NemoChonk-Nano-95B-A7B-Preview, 4 shards.
"""
import collections
import json
import re
import struct
import sys
import urllib.request

repo = sys.argv[1] if len(sys.argv) > 1 else "mistralai/NemoChonk-Nano-95B-A7B-Preview"
shards = int(sys.argv[2]) if len(sys.argv) > 2 else 4
base = f"https://huggingface.co/{repo}/resolve/main/"


def get(url, a, b):
    req = urllib.request.Request(url, headers={"Range": f"bytes={a}-{b}"})
    return urllib.request.urlopen(req, timeout=60).read()


tensors = {}
for i in range(1, shards + 1):
    url = base + f"consolidated-{i:05d}-of-{shards:05d}.safetensors"
    n = struct.unpack("<Q", get(url, 0, 7))[0]
    header = json.loads(get(url, 8, 7 + n))
    header.pop("__metadata__", None)
    tensors.update(header)


def category(name):
    if "mtp" in name:
        return "MTP (multi-token prediction) head"
    if "vision" in name or "patch_merger" in name:
        return "vision encoder"
    if "experts" in name and "shared" not in name:
        return "routed experts (MXFP4 + scales)"
    if "shared" in name:
        return "shared expert"
    if "tok_embeddings" in name:
        return "token embedding"
    if name.startswith("output"):
        return "output head"
    return "attention, GDP, dense FFN, router, norms"


size = collections.Counter()
count = collections.Counter()
for name, v in tensors.items():
    c = category(name)
    size[c] += v["data_offsets"][1] - v["data_offsets"][0]
    count[c] += 1

for c, s in size.most_common():
    print(f"{c:42s} {s / 1e9:7.2f} GB  ({count[c]} tensors)")
print(f"{'total':42s} {sum(size.values()) / 1e9:7.2f} GB")

experts = [n for n in tensors if re.search(r"\.experts\.\d+\.", n) and "mtp" not in n]
layers = {re.search(r"layers\.(\d+)\.", n).group(1) for n in experts}
n_exp = len({re.search(r"experts\.(\d+)\.", n).group(1) for n in experts})
per_expert = size["routed experts (MXFP4 + scales)"] / (len(layers) * n_exp)
print(f"MoE layers {len(layers)}, experts per layer {n_exp}, "
      f"bytes per routed expert {per_expert / 1e6:.2f} MB")
