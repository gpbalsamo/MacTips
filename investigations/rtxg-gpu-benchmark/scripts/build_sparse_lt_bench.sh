#!/usr/bin/env bash
# Build the cuSPARSELt driver with the host compiler only.
# Headers: CUDA 13.4 from the local NVHPC 26.11 install; libraries: the
# cuSPARSELt/cudart shipped in the ~/venvs/cuda PyTorch wheels (same ones torch uses).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); mkdir -p "$here/../build"
S=${TORCH_VENV:-$HOME/venvs/cuda}/lib/python3.12/site-packages
H=${NVHPC_ROOT:-$HOME/nvhpc/Linux_x86_64/26.11}
g++ -O2 -std=c++17 -I"$H/cuda/13.4/targets/x86_64-linux/include" -I"$H/math_libs/13.4/targets/x86_64-linux/include" \
    -I"$S/nvidia/cusparselt/include" "$here/sparse_lt_bench.cpp" -o "$here/../build/sparse_lt_bench" \
    -L"$S/nvidia/cu13/lib" -L"$S/nvidia/cusparselt/lib" -l:libcudart.so.13 -l:libcusparseLt.so.0 \
    -Wl,-rpath,"$S/nvidia/cu13/lib:$S/nvidia/cusparselt/lib"
