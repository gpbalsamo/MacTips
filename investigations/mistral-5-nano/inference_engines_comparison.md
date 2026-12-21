# Inference engines for Mistral 5 Nano on RTXG

Checked 2026-12-20 against the repositories (GitHub API, Hugging Face API,
READMEs and docs at HEAD). "Published" figures come from the named source
and were **not** reproduced on RTXG. Nothing was installed.

RTXG constraints that decide the choice: one 16 GB consumer Blackwell GPU
(SM120) under WSL2, Windows driver exposing CUDA 13.4, 64 GB RAM (WSL 60 GB),
no `sudo` for the agent, and a model whose native files are 50–55 GiB.

## Summary

| Engine | Nano support | Fits RTXG? | Offload model | Published speed on a 16 GB card | Verdict |
|--------|--------------|-----------|---------------|---------------------------------|---------|
| **llama.cpp** (ggml-org) | merged: PR #35028 (2026-12-17), MTP #35052, recurrent rollback #35206 (b13518); latest b13559 | **yes** | non-expert weights on GPU; experts in RAM (`-cmoe`/`-ncmoe`/`-ot`); VRAM LRU expert cache (`--moe-cache-mib`, PR #29887); direct-I/O from disk when the model exceeds RAM | 5060 Ti: **25.7–26.5 tok/s** (PCIe ×4, njannasch.dev); 5070 Ti: 35 tok/s (abliter8-ai card) | **Recommended first** |
| **Strata** 0.2.36 (2026-12-20) | "NemoChonk-Nano-95B-A7B" packs: Ultra 47.22 GiB, Compact 35.53 GiB | yes (RTXG has 0.2.23; `strata update` needed) | all experts in RAM, adaptive VRAM cache of most-used experts, CPU computes misses, next-layer prefetch; no SSD reads during generation | 5060 Ti (vendor, Linux, CUDA 12.8): Ultra 56 tok/s, Compact 70 tok/s (85 with its MTP drafter), prefill 2,000–2,800 tok/s | **Second**: fastest claims, already proven on RTXG for Qwen3.8 Flash-Next; packs are Strata's own format, quality to be checked |
| **DwarfStar** (antirez/ds4, MIT) | yes, Nano and Flash, Metal/CUDA/ROCm; own GGUF layout (`antirez/mistral-5-nano-gguf`: best 54.49, balanced 45.66, compact 36.82, smallest 33.76 GiB) | **not on one 16 GB card**: its CUDA target is the DGX Spark (unified memory); `make cuda-generic` places whole layers in VRAM and stops if CPU execution would be needed. SSD streaming exists on CUDA but for models larger than (unified) RAM | SSD-streamed expert cache with router prefetch | none for discrete cards; DGX Spark 35.7–43 tok/s | Not now; its published quality table is the best guide to quantization (see `memory_budget.md` §6) |
| Ollama | v0.40.25 (2026-12-19) adds NemoChonk through its **MLX** engine (CUDA 13 + cuDNN); bundled llama.cpp b13494 contains the architecture but GGUF import is not documented | RTXG runs 0.40.19 (system install, needs `sudo` to upgrade) | does not expose `-ot`/`--n-cpu-moe`/MoE cache | none | Not now |
| vLLM upstream | PR #75326 open | no | `--cpu-offload-gb`, no expert cache | none | No |
| Mistral's vLLM fork | official reference ("not performance-optimised"), SM90/SM100/SM103 | no: needs ~58 GiB on the GPU | none | none | No |
| SGLang SSD Expert Pack | DeepSeek-V4-Flash and Kimi-K3 only | no | NVMe → pinned RAM → VRAM cache | ~2 tok/s (other models, RTX 5090) | No |
| ik_llama.cpp | merged PR #3229 (2026-12-19), CPU and CUDA, MTP | probably (same offload flags as llama.cpp) | `-ot` family, fused MoE | GB10 only | Possible later comparison |
| KTransformers | PR #2351 open (AVX2 MXFP4 CPU experts) | n/a | hot experts on GPU, cold on CPU | **7.6 tok/s** on a 16 GB SM120 GPU (PR) | No: slower, unmerged, and this CPU has no AVX-512/AMX (AVX2 + AVX-VNNI only, checked) |
| NInfer-all | yes (MXFP4, 2026-12-17) | unverified | GPU / RAM / disk expert residency | "~10 tok/s" disk mode on a 5060 Ti (second-hand, no config) | Watch |
| Basalt (Strata fork) | yes | SM120 only; WSL not stated | experts in RAM | unverified aggregator claim 80 tok/s on a 5060 Ti | Watch |
| chonk.cpp | patches on llama.cpp 80ca635 | probably | VRAM expert cache | A4000 16 GB: 54 tok/s (self-reported) | Watch: upstream MoE cache now covers the idea |
| MoE-Infinity, PowerInfer, FlashMoE | no | — | — | — | No |

## Can 7B active parameters compensate for 16 GB of VRAM?

Partly, and the arithmetic says where the limit is:

- Per token the model reads ~5 GB of always-used weights and 0.94 GB of
  routed experts (`memory_budget.md` §1). The always-used part fits in VRAM.
- The experts sit in RAM. Reading 0.94 GB per token at the measured 70 GB/s
  would cap decode at ~75 tok/s if the CPU did all expert work at full
  bandwidth; in practice llama.cpp reaches 40–60 % of that, and a VRAM
  expert cache (~11 % of the experts in 5–6 GB, 70–77 % hit rate published
  for a model of the same shape) removes most of the CPU work.
- So **decode** is fine: the published 26–35 tok/s on 16 GB cards is
  comfortable for interactive use, and Strata claims ~2× that.
- **Prefill** is the weak spot: large batches stream the experts over PCIe
  (13 GB/s measured), so an 8K prompt takes ~8–15 s (projection) against
  6.7 s on a DGX Spark. Strata's claimed 2,000+ tok/s prefill would remove
  most of that gap if it holds on RTXG.

## VRAM, RAM and SSD as three tiers

Possible (llama.cpp MoE cache with direct I/O, DwarfStar SSD streaming,
NInfer-all disk residency), but **not useful for Nano on RTXG**: the native
MXFP4 file fits in RAM with ~9–12 GB to spare, and every published SSD-tier
result on a 16–32 GB GPU is 2–10 tok/s. The measured random-read rate of the
WSL disk (5.1 GB/s at best) is ~14× slower than RAM. The SSD tier is worth
testing only for Mistral 5 Flash (422B) or to run Nano while a simulation
holds most of the RAM.

## Settings that matter (llama.cpp)

- `-ngl 99 -cmoe` (all experts in RAM) with `--moe-cache-fit` (sizes the
  VRAM cache and picks pinned memory when it fits); or `-ncmoe N` to keep
  some whole MoE layers in VRAM. Note `-ncmoe N` covers layers `0..N-1`.
- `GGML_CUDA_MMQ_PREC=q8` on RTX 50: the default W4A4 MXFP4 path was
  reported to raise KL divergence ~20× (0.0304 vs 0.0014) for no speed gain
  (abliter8-ai model card, 2026-12-19; not verified upstream).
- Chat template: `models/templates/mistralai-NemoChonk.jinja` from the same
  llama.cpp tag (AtomicChat card: otherwise reasoning and answer mix).
  Unsloth reports the official template matches 255 of 301 reference
  conversations, theirs 292; to be checked on our tasks.
- MTP: a 3.29 GiB sidecar (`mtp-…-MXFP4.gguf`); with experts in RAM it was
  **slower** than plain decoding on a 5070 Ti (29.3 / 26.4 vs 35.0 tok/s,
  GSQ card). Test, don't assume.
- `--moe-cache-cpu-share F`: whether the CPU should compute part of the
  misses depends on RAM speed vs the link; `scripts/moe-cache-tune.py`
  measures it.
