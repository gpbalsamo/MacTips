# RTXG hardware and software audit for Mistral 5 Nano

Audit date: **2026-12-20**, machine idle (no simulation running, GPU at
83 MiB used). Every value below was **measured** on RTXG that day unless it
is marked otherwise. Commands are in `scripts/`; nothing was installed and
no setting was changed for this audit.

## Memory tiers

| Tier | Capacity usable for a model | Measured bandwidth | How measured |
|------|-----------------------------|--------------------|--------------|
| GPU VRAM (RTX 5060 Ti, GDDR7, 128-bit) | 16,311 MiB total; ~15 GB usable after Windows' own share (~0.3–1.1 GB seen) and CUDA context | 378 GB/s device copy (doc 11 §7, 2026-12-04); 448 GB/s published peak | earlier measurement |
| PCIe link GPU ↔ RAM | Gen4 ×8 | 13.1 GB/s RAM→GPU, 14.3 GB/s GPU→RAM, pinned (doc 11 §7) | earlier measurement; link re-checked today: Gen4 ×8 |
| System RAM (64 GB DDR5, running at 5600 MT/s) | WSL limit 60 GB; `free`: 58.9 GiB total, 57.8 GiB available | **70 GB/s read**, 51 GB/s triad, 44 GB/s copy (10 threads; 64 GB/s read with 6 threads, 47 with 4) | `scripts/membw.c`, 6 GiB arrays, best of 6 |
| Swap | 16 GB WSL swap file, unused | not a tier: must stay unused | `swapon` |
| WSL virtual disk (on the Lexar NM790 2 TB, PCIe 4.0 ×4) | 337 GB free of 1 TB | **3.6–4.2 GB/s** sequential (O_DIRECT, 10 GB); random reads 1.9 GB/s (1 MiB, one at a time) to **5.1 GB/s** (4–16 MiB, 8 in flight) | `dd iflag=direct`; `scripts/disk_random_read.py` |
| Windows `C:` (same NVMe) | 385 GB free of 1.9 TB | not measured from WSL (the 9P/DrvFs path is much slower than the virtual disk; do not keep weights there) | |
| External 4 TB SSD | **not connected**: Windows lists only `C:` and the Lexar as physical disk | n/a | `Get-Volume`, `Get-PhysicalDisk` |

The NM790 is rated at 7.4 GB/s sequential read; through the WSL virtual disk
about 55–70 % of that was reached.

Ratios that drive the design (bytes per second relative to RAM):

- VRAM ≈ 5× RAM bandwidth;
- RAM ≈ 5× PCIe Gen4 ×8;
- PCIe ×8 ≈ 2.6–3× the SSD's best random-read rate.

## Processor and host

- Intel Core Ultra 5 225F, 10 cores (6P + 4E), no SMT, no iGPU.
- Windows 11, WSL 3.0.5.0, kernel 6.18.58.1-microsoft-standard-WSL2,
  Ubuntu 24.04.
- `.wslconfig`: `memory=60GB`, `swap=16GB`, `networkingMode=mirrored`,
  `autoMemoryReclaim=gradual`, `instanceIdleTimeout=-1`.
- Windows reported 53.6 of 63.7 GB free with WSL idle. A model that
  fills the WSL limit leaves Windows about 4 GB: budget models to stay well
  below 60 GB inside WSL (see `memory_budget.md`).

## GPU software

| Item | Version |
|------|---------|
| Driver | 616.56 (Windows host driver passed into WSL) |
| GPU | RTX 5060 Ti, compute capability **12.0 (SM120)** |
| CUDA toolkit (`nvcc`) | **not on `PATH`**; CUDA 13.4 exists inside the NVIDIA HPC SDK (`~/nvhpc/Linux_x86_64/26.11/cuda/13.4`), usable for a llama.cpp build without a system-wide install |
| PyTorch | 2.14.0+cu130 in `~/venvs/cuda` |
| `sudo` | not available to the agent (password required) |

## Inference engines already installed

| Engine | Version | Notes |
|--------|---------|-------|
| Ollama | 0.40.19, listening on 127.0.0.1:11434 | 7 models, 65 GB in `/usr/share/ollama/.ollama/models` |
| Strata | 0.2.23 (build 0.1.70) | Qwen3.8 Flash-Next IQ2_XS installed (68 GB, two GGUF parts); its installer's model families are qwen, swift, coder, unsloth, gyro, nvfp4, qwen36, ornith, hy4-flash, inkling-2-mini: **no Mistral family in this version** |
| llama.cpp | **not installed** (Ollama and Strata embed their own builds) | |
| vLLM / SGLang / KTransformers | not installed | |

Existing model weights (do not duplicate): the Ollama models above, Strata's
Qwen3.8 Flash-Next, and in `~/.cache/huggingface` Varda, faster-whisper and
Laya (1.5 GB). **No Mistral 5 Nano weights exist on the machine.**

## Network

- Wired Ethernet at 1 Gbps (Intel I219-V); Tailscale also up.
- HTTPS reachable: huggingface.co 0.12 s, github.com 0.16 s, ollama.com
  0.22 s (HTTP 200 each). Ping to 1.1.1.1: 0 % loss, 15.0 ms, jitter 0.04 ms.
- At 1 Gbps a 55 GB download takes at least ~8 minutes; earlier large
  downloads on this network stalled with open connections (doc 12 §8), so
  downloads must be resumable and checksummed.
- Tailscale DNS can fail for ~2 minutes after WSL starts (doc 13).

## Free disk for weights

337 GB on the WSL virtual disk is enough for two or three quantizations of
a 95B model side by side. Keep weights on the WSL disk (ext4 in the VHDX), not
on `/mnt/c`.
