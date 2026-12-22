# Mistral 5 Nano on RTXG: investigation

**Question.** Can a compact workstation with 16 GB of VRAM, 64 GB of RAM
and an NVMe SSD run a 95B-class sparse MoE model fast enough, and well
enough, to be a practical local scientific coding assistant?

**Status (2026-12-21): stage 1 done.** The recommended configuration was
approved, installed and measured; results below. Stage 2 (Strata) and the
new scientific tasks are not started.

| File | Content |
|------|---------|
| [hardware_audit.md](hardware_audit.md) | RTXG measured today: memory tiers, bandwidths, software, network |
| [memory_budget.md](memory_budget.md) | model composition from the official files, KV cache, placement, speed projections, quantization quality |
| [inference_engines_comparison.md](inference_engines_comparison.md) | llama.cpp, Strata, DwarfStar, Ollama, vLLM, SGLang, KTransformers and others, checked against their repositories |
| [benchmark_plan.md](benchmark_plan.md) | speed, agent and scientific-task benchmarks, quality checks |
| `scripts/` | `size_from_headers.py`, `membw.c`, `disk_random_read.py`, `install_llama_cpp.sh`, `download_gguf.sh`, `run_nano_server.sh`, `bench_speed.py` |

## The model (official sources)

`mistralai/NemoChonk-Nano-95B-A7B-Preview`, released 2026-12-17 as
"Mistral 5 Nano (Preview)". 95.2B parameters, 6.7B active. Hybrid: 32
Gated DeltaProduct (linear attention) layers, 8 sparse MQA attention layers
with one KV head and a DeepSeek-style top-2048 indexer, 28 MoE layers
(512 experts, 10 routed + 1 shared per token, experts in a 768-dim
latent), 4 dense layers; 1M context; built-in 3-token MTP; image input.
Routed experts are trained and shipped in **MXFP4**; the rest in BF16/FP8.
Checkpoint 63.3 GB. Licence: Mistral 5 Ecosystem Open-Weight License
(modified MIT; a separate agreement only for model-as-a-service providers
or organisations above $1B revenue). Official engine: Mistral's vLLM fork,
H100/H200 and datacentre Blackwell only, **not SM120**.
Published scores (model card): Artificial Analysis Intelligence Index
v5.0.2 = 35.7 (Qwen3.8 Flash-Next 28.2 in the same table), HLE-Diamond
24.6 %, Terminal-Bench 4.1 32.8 %, Coding Agent Index 31.1.

## Findings

1. **It fits, without an SSD tier.** The always-used weights (~5 GB at
   Q8_0) go to the GPU; the 47.9 GB of MXFP4 experts go to RAM; a 5–6 GB
   VRAM cache holds the most-used experts. Projected use: ~13–14 GB VRAM,
   ~47–50 GB of the 58.9 GB WSL RAM. Context is nearly free (8 KiB/token
   KV; 16K ≈ 0.2 GB with the recurrent state).
2. **Native quality is affordable.** The ggml-org MXFP4 GGUF (49.72 GiB,
   experts in their native format) fits, so there is no need for 2-bit
   files, whose published log-perplexity cost on code is 7–43 %.
3. **Decode speed should be interactive; prefill is the weak spot.**
   Published on 16 GB cards with llama.cpp: 25.7–26.5 tok/s (5060 Ti on a
   PCIe ×4 link) and 35 tok/s (5070 Ti). Strata claims 56–85 tok/s on a
   5060 Ti for its own packs. Prefill streams the experts over PCIe:
   projected ~8–15 s to first token at 8K with llama.cpp.
4. **The SSD as a third tier is not worth it for Nano** on this machine:
   RAM is 14× faster than the SSD's best measured random reads, and every
   published SSD-tier result on 16–32 GB GPUs is 2–10 tok/s. Keep it for
   Mistral 5 Flash (422B) or for running beside a simulation.
5. **Engines:** llama.cpp has full support (merged 2026-12-17/19) with the
   offload controls this needs. Strata 0.2.36 (released today) has Nano
   packs and the best speed claims. DwarfStar (antirez/ds4) supports Nano
   on CUDA but targets unified-memory machines, not a 16 GB card. Ollama
   supports it only through a newer MLX engine (0.40.25; RTXG has 0.40.19).
   Mistral's vLLM fork, upstream vLLM, SGLang and KTransformers cannot run
   it here today.
6. **Machine limits:** the external 4 TB SSD is not connected; the driver
   exposes CUDA 13.4, so llama.cpp's CUDA 12.8 build is the one to use; the
   CPU has AVX2/AVX-VNNI but no AVX-512 or AMX.

## Recommended configuration

**Stage 1: llama.cpp, native MXFP4, experts in RAM.**

| Item | Choice |
|------|--------|
| Engine | llama.cpp **b13559**, prebuilt Ubuntu **CUDA 12.8** x64 (llama + cudart, 809 MiB), in `~/llm/` (user space, removable with `rm -rf`) |
| Weights | `ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF`, `…-MXFP4.gguf`: **53.38 GB**, SHA-256 checked; in `~/llm/models/` on the WSL disk (361 GB free) |
| Placement | `-ngl 99 -cmoe --moe-cache-fit` (non-experts on GPU, experts in RAM, VRAM expert cache sized automatically) |
| Precision | `GGML_CUDA_MMQ_PREC=q8`, KV cache `q8_0`, flash attention on |
| Context | 16K to start (4K and 8K for the speed series), `--cache-reuse` |
| Server | `127.0.0.1:8081` only (8080 is Strata's) |
| Guard | refuses to start with < 52 GiB available or another GPU process |

Total download **~54.2 GB** (about 8–15 minutes on the 1 Gbps line if it
does not stall; resumable). Optional later: the MTP sidecar (3.53 GB).

**Stage 2 (separate approval):** `strata update` to 0.2.36 and one Nano
pack (Compact 35.53 GiB or Ultra 47.22 GiB), to test the 2–3× speed claim
against stage 1 on the same benchmarks. This updates the existing Strata
installation that serves Qwen3.8 Flash-Next (`--rollback-engine` exists).

**Not recommended now:** DwarfStar, SSD-tier engines, Ollama upgrade,
vLLM/SGLang/KTransformers, 2-bit files.

## Stage 1 results (measured 2026-12-21, idle machine)

llama.cpp b13559 (CUDA 12.8 build), ggml-org MXFP4 GGUF (53.38 GB, SHA-256
checked, 11.5 min download), `scripts/run_nano_server.sh 16384`.
`--moe-cache-fit` chose: all experts in pinned RAM (46.5 GiB, `-lm dio`),
5,292 MiB VRAM expert cache, ubatch 8192. Load time ~1–2 min.

| Prompt | TTFT (median of 3) | Prompt tok/s | Generation tok/s | GPU memory | Server RSS |
|--------|-------------------:|-------------:|-----------------:|-----------:|-----------:|
| 111 tokens | 2.2 s | — | 31.7 (30.8–31.9) | 14.4 GB | 47.7 GiB |
| 4K | 5.4 s | 793 | 34.2 (30.4–37.6) | 14.5 GB | 48.1 GiB |
| 8K | 8.1 s | 1,010 | 36.2 (35.4–36.2) | 14.7 GB | 48.5 GiB |
| 16K | 16.2 s | 1,000 | 30.2 (29.8–30.3) | 14.7 GB | 49.2 GiB |

Storage reads during generation ~0 MB; no swap; GPU 70–94 W. TTFT counts
reasoning tokens; the visible answer started later (after 256 tokens in
most runs). Better than projected (decode 20–35, TTFT 8–15 s at 8K), and
above the published 26 tok/s for a 5060 Ti on a ×4 link.

**ecLand agent benchmark** (7 tasks × 3 repeats × 2 modes, deterministic
validators, `results/agent_nano_mxfp4_20261221.jsonl`):

| Mode | Six comparison tasks | With control task | Median s/task |
|------|---------------------:|------------------:|--------------:|
| free | 15/18 | 18/21 | 24 |
| fixed | 16/18 | 19/21 | 42 |

Every pass worked from evidence it had read. All non-escalation tasks
passed 3/3 in both modes, including the CMake tolerance task that most
models fail. Escalation: asked a human in 1 of 6 runs (chose
`revert_commit` otherwise). Comparison (doc 04): Qwen3.8 27B 17/17 per mode
at ~90 s/task, Qwen3.8 Flash-Next 16/16 at ~30 s, gpt-oss 20B 7/8.

**Memory incident.** llama-server's host prompt cache (`--cache-ram`,
default 8 GiB) was not in the budget: during the agent run WSL fell to
3 GB available, 235 MB went to swap and **Windows to 1.5 GB free**. The
run was stopped, the server restarted with `--cache-ram 2048` (now in the
script) and resumed: WSL ~8 GB and Windows ~5.5 GB free, swap unchanged.
A guard script stopped the run below 2 GB Windows / 3 GB WSL free.

## Investigation log

- **2026-12-20.** Audit of RTXG (idle machine): RAM read 70 GB/s (10
  threads), WSL disk 3.6–4.2 GB/s sequential and up to 5.1 GB/s random
  (4–16 MiB, 8 in flight), GPU Gen4 ×8, 57.8 GiB available in WSL,
  external SSD absent. Official model files read (params.json, safetensors
  headers): experts 47.92 GB MXFP4, 3.34 MB each, 0.94 GB read per token.
  Repository checks: llama.cpp PRs #35028/#35052/#35206/#29887 merged;
  GGUF sizes from the HF API; Strata v0.2.36 release notes; DwarfStar
  README, MODELS.md, MISTRAL5.md, SSD_STREAMING.md. Projections written,
  scripts written and dry-run tested (no downloads). Awaiting approval for
  stage 1.
- **2026-12-21.** Approved stage 1 installed (llama.cpp b13559 CUDA 12.8,
  ggml-org MXFP4). Speed series and the 42-run agent benchmark done (the
  run was interrupted twice: once for the memory incident, once when the
  Claude session ended; resumed with `--first-repeat`, no run lost or
  repeated). Ollama upgraded by the user to 0.40.25 (models intact,
  gpt-oss 20B still 92–94 tok/s).
