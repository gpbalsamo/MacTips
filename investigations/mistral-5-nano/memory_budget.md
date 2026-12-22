# Memory budget: Mistral 5 Nano on RTXG

Date: 2026-12-20. Labels as in [doc 12](../../docs/12-scientific-ai-workstation-plan.md):
**measured** (on RTXG), **published** (named source, not reproduced),
**projection** (estimate; basis stated). No weights have been downloaded.

## 1. What the model is made of (measured from the official files)

`scripts/size_from_headers.py` reads only the safetensors headers of
`mistralai/NemoChonk-Nano-95B-A7B-Preview` (4 shards, 63.28 GB):

| Component | Official checkpoint | Format |
|-----------|--------------------:|--------|
| Routed experts: 28 MoE layers × 512 experts, 3.34 MB each | **47.92 GB** | MXFP4 (4-bit values + 8-bit block scales), the format the experts were trained in (`experts_fake_quant: mxfp4`) |
| Attention, GDP recurrent layers, 4 dense FFNs, routers, norms | 5.43 GB | BF16 (quantized to FP8 at load by the official engine) |
| Shared expert | 1.50 GB | BF16 |
| Token embedding / output head | 1.61 / 1.61 GB | BF16 |
| MTP head (3-token speculative decoding) | 1.88 GB | mixed |
| Vision encoder | 3.34 GB | BF16 |

Architecture (official `params.json`): 72 sublayers = 32 Gated DeltaProduct
(linear-attention, recurrent) + 8 sparse MQA attention + 28 MoE + 4 dense
FFN; hidden 3072; attention 16 query heads, **1 KV head**, head dim 256;
DeepSeek-style sparse attention indexer (top-k 2048) with FP8 KV;
10 routed + 1 shared expert per token; vocabulary 262,144; context 1M.

What a token reads:

- routed experts: 28 layers × 10 experts × 3.34 MB = **0.94 GB per token**;
- everything else (except the vision encoder and the embedding table,
  of which only one row is read): about 4.5–5 GB at Q8_0, or 9 GB in BF16.

The second item is **always** read, so it belongs in VRAM. The first is
spread over 14,336 experts, of which 280 are used per token: it can live in
RAM, with a VRAM cache for the most-used experts.

## 2. KV cache and recurrent state

Only the 8 attention layers keep a KV cache:

| Item | Per token | 4K | 8K | 16K | 128K |
|------|----------:|---:|---:|----:|-----:|
| K+V, 8 layers × 1 head × 256 × 2, F16 | 8 KiB | 32 MiB | 64 MiB | 128 MiB | 1.0 GiB |
| + sparse-attention indexer keys (8 × 128, F16) | 2 KiB | 8 MiB | 16 MiB | 32 MiB | 256 MiB |
| K+V at Q8_0 | ~4.3 KiB | 17 MiB | 34 MiB | 68 MiB | 0.53 GiB |
| GDP recurrent state (independent of length) | — | 54 MiB | 54 MiB | 54 MiB | 54 MiB |

The 8K F16 figure (64 MiB) and the 54 MiB recurrent state match what
Classmethod **published** from llama.cpp on a DGX Spark. **Context costs
almost no memory on this model**; the practical limit is prefill time
(section 5), not KV size. Start at 4K, 8K and 16K as planned; 32K–128K is
affordable in memory and worth one test.

## 3. Candidate files (sizes published by each source)

| File | Experts up / down | Size | Source |
|------|-------------------|-----:|--------|
| **ggml-org MXFP4** (experts MXFP4, rest Q8_0; text only) | MXFP4 / MXFP4 | **53,382,640,032 B = 49.72 GiB** | HF API, 2026-12-20 |
| ggml-org "Q2_K" (no imatrix) | MXFP4 / Q2_K | 44,222,280,096 B = 41.19 GiB | HF API |
| ggml-org MTP sidecar (optional) | MXFP4 | 3.29 GiB | HF API |
| unsloth UD-Q4_K_XL / UD-Q3_K_XL / UD-Q2_K_XL / UD-IQ2_XXS | mixed | 49.72 / 46.48 / 35.69 / 24.92 GiB | HF API |
| AtomicChat Q4_K_M | Q4_K | 55.00 GiB | HF API; **larger than MXFP4 and no better**: MXFP4 is the experts' native format |
| DwarfStar `mistral5-nano-best` (with vision + MTP) | MXFP4 / MXFP4 | 54.49 GiB | antirez/ds4 docs/MODELS.md |
| DwarfStar `mistral5-nano-balanced` | MXFP4 / Q2_K | 45.66 GiB | same |
| DwarfStar `mistral5-nano-compact` | Q2_K / Q2_K | 36.82 GiB | same |
| DwarfStar `mistral5-nano-smallest` | IQ2_XXS / Q2_K | 33.76 GiB | same |
| Strata NemoChonk Ultra | Strata format | 47.22 GiB | Strata v0.2.36 release notes |
| Strata NemoChonk Compact | Strata format | 35.53 GiB | same |

**NVFP4:** no NVFP4 file for this model was found; Basalt (a Strata fork)
advertises NVFP4 generally. On SM120 the FP4 tensor cores help prefill
(compute-bound), not decode (bandwidth-bound); not a priority.

## 4. Placement on RTXG

Limits: VRAM 16,311 MiB of which ~15 GB usable; WSL RAM 58.9 GiB total,
57.8 GiB available when idle; Windows keeps ~4–10 GB outside WSL.

### Recommended: MXFP4 experts in RAM, everything else in VRAM (llama.cpp)

| Where | What | Size (projection) |
|-------|------|------------------:|
| VRAM | non-expert weights at Q8_0 incl. output head | ~5.0 GB |
| VRAM | CUDA context, compute buffers (262K-vocab logits, ubatch 512–2048) | ~1.5–2.5 GB |
| VRAM | KV + GDP state at 16K | ~0.2 GB |
| VRAM | expert cache (`--moe-cache-mib`) | **5–6 GB** (≈11 % of the experts) |
| VRAM total | | ~13–14 GB of 16 |
| RAM | all routed experts, MXFP4 (`--no-mmap`, so no second copy in the page cache) | ~45–48 GB |
| RAM | llama-server process, tokenizer, buffers | ~1–2 GB |
| RAM total in WSL | | **~47–50 GB of 58.9** |
| SSD | the GGUF file only; nothing read during generation | 0 B/s target |

This fits, with ~9–12 GB spare in WSL and Windows keeping its share. It
does **not** leave room for a large simulation at the same time: running it
beside WRF or MPAS jobs would push WSL into swap. One heavy job
at a time.

### Fallback when RAM must be shared: MXFP4 up / Q2_K down (~42–46 GiB)

Saves ~9 GiB for a small, published quality loss (section 6). Whether
upstream llama.cpp loads DwarfStar's files is **not verified**; DwarfStar
itself, or a GGUF with the same recipe made by llama.cpp's own quantizer,
would be needed.

### SSD as a third tier

Not needed: the native-quality file fits in RAM. The arithmetic shows why
it is a last resort here:

- every expert miss costs 3.34 MB; at the **measured** 5.1 GB/s
  (random 4 MiB reads, 8 in flight) one token's 280 experts would take
  ~180 ms if all came from disk (ceiling ~5 tok/s);
- published VRAM-cache hit rates for the same 512-expert top-10 shape
  (llama.cpp PR #29887, Qwen3.8 Flash-Next) are 72–77 % with 6.5–11 GB of
  cache, so even with RAM as the next tier a quarter of the expert reads
  miss; with SSD as the next tier, 0.23 GB per token at 5 GB/s alone is
  ~45 ms (≤ ~20 tok/s before any computation);
- published SSD-tier systems on 16–32 GB GPUs reach 2–10 tok/s
  (SGLang SSD Expert Pack, NInfer-all disk mode, llama.cpp RFC #23324).

An SSD tier becomes useful only for a model that does not fit in RAM
(Mistral 5 Flash, 422B) or when RAM must stay free for simulations.

## 5. Expected speed (projection unless marked)

Decode, MXFP4 in RAM + 5–6 GB VRAM expert cache:

- GPU part: ~5 GB of non-expert weights per token at ~300–350 GB/s
  effective → ~15 ms;
- CPU part: 0.94 GB × (1 − hit rate). With a 60–75 % hit rate,
  0.24–0.38 GB at 40–60 GB/s effective (70 GB/s **measured** read
  bandwidth) → ~4–10 ms;
- synchronisation between GPU and CPU in 28 MoE layers: a few ms.

Projection: **~20–35 tok/s**. Published checks: an RTX 5060 Ti 16 GB with
≥64 GB DDR5 on a **PCIe 4.0 ×4** link reached **25.7–26.5 tok/s** with an
MXFP4 GGUF, llama.cpp and a 5.6 GB MoE cache (njannasch.dev, 2026-12-18;
RTXG has ×8); an RTX 5070 Ti 16 GB reached 35 tok/s (abliter8-ai model
card, 2026-12-19).
Strata reports 56–70 tok/s (85 with MTP) on a 5060 Ti for its own packs
(vendor numbers, RAM and CPU not stated).

Prefill: llama.cpp sends large batches to the GPU and streams the CPU
experts over PCIe (13.1 GB/s **measured**): ~45 GB / 13 GB/s ≈ 3.5 s per
micro-batch. With 2048–4096-token micro-batches that is ~600–1,100 tok/s,
so TTFT ≈ 1–2 s for a few hundred tokens, **~8–15 s at 8K** and
**~15–30 s at 16K**. Strata reports ~2,000–2,800 tok/s prefill (vendor).
The DGX Spark, with everything in 273 GB/s unified memory, published 6.7 s
to first token at 8K.

## 6. Quality cost of smaller files (published, DwarfStar MISTRAL5.md)

Mean negative log-probability (nats per token, lower is better), Q8_0
dense weights, expert recipe varied; scored on DGX Spark:

| Experts | GiB | Redis C code | Agent code | Mistral continuations | Answers only |
|---------|----:|------:|------:|------:|------:|
| MXFP4 (native) | 51.38 | 0.398 | 0.799 | 0.374 | 0.154 |
| MXFP4 up, Q2_K down | 42.54 | 0.434 | 0.807 | 0.388 | 0.168 |
| Q2_K, calibrated | 33.71 | 0.571 | 0.827 | 0.447 | 0.206 |
| IQ2_XXS up / Q2_K down, calibrated | 30.65 | 0.606 | 0.831 | 0.467 | 0.208 |
| Q2_K, uncalibrated | 33.71 | 0.812 | 0.859 | 0.590 | 0.241 |
| IQ2_XXS up / Q2_K down, uncalibrated | 30.65 | 0.868 | 0.914 | 0.755 | 0.325 |

Reading: Q2_K down projections cost little; quantizing the up projections
to 2 bits costs a lot unless calibrated, and even calibrated it is clearly
worse on C code. **On RTXG there is no need to go below MXFP4**, because
it fits. A 2-bit file is only worth it for speed or to share RAM, and must
then pass the same scientific tests.

## 7. Maximum practical context

Memory allows 128K+ (KV ~1.3 GiB at 128K). Prefill sets the limit: at a
projected 600–1,100 tok/s, a 32K prompt takes ~30–55 s and 128K several
minutes. Practical for interactive work: **16K–32K**, with prompt caching
(`--cache-reuse`) so that a conversation only pays for new tokens.
