# Inference engines on RTXG

Detail for Mistral Nano:
[mistral-5-nano/inference_engines_comparison.md](../mistral-5-nano/inference_engines_comparison.md)
and [ninfer_backend.md](../mistral-5-nano/ninfer_backend.md).

## Measured (M)

| Engine | Version | Model | Decode tok/s | Prompt tok/s (long) | Notes |
|---|---|---|---:|---:|---|
| NInfer-all | 2026-12-26.14 (9fc22c8), prebuilt CUDA 13.4 sm_120a | Mistral Nano MXFP4 | 50–55 (CUDA graphs + MTP 1) · 42 (graphs) · 34 (neither) | ~2,500 | experts in host RAM; graphs and MTP gave identical greedy output |
| llama.cpp | b13559, CUDA 12.8 | Mistral Nano MXFP4 | 30–36 | ~1,000 | `-cmoe`; pins 46.5 GiB with `-lm dio`, which Windows memory cannot hold |
| Ollama | 0.40.25 | gpt-oss:20b / qwen3.8:27b | 92–94 / ~25 | — | dense models above 16 GB fall to ~67 % on GPU |
| Strata | 0.2.x | Qwen3.8 Flash-Next IQ2_XS | ~30 s/task | — | doc 11 §8 |

## Published only (not run here)

| Engine | Status (repo) | Relevance |
|---|---|---|
| NInfer-all | `iamwavecut/ninfer-all` | supports every shortlisted model (Qwen4, Inkling 2, Muse Glimmer, Qwen3.8, Gemma 4, Mistral 5, DeepSeek V4.1, Hy4); GPU / RAM / disk expert residency; NVFP4 |
| KTransformers | `kvcache-ai/ktransformers` v0.7 | CPU/GPU hybrid MoE, AVX2 path; Qwen4 guide; SM120 not mentioned; no SSD offload |
| ExLlamaV3 | `turboderp-org/exllamav3` v1.7 | EXL3 with MoE CPU offload; supports Inkling 2 and Flash-Next, not Muse Glimmer |
| vLLM / SGLang | upstream | strong for concurrency; under WSL2 with 16 GB, offload paths are weaker than NInfer's (E) |
| Seppia | `sfumato-ai/seppia`, BUSL-1.1, beta | only Qwen4-35B-A3B and Inkling 2 Mini; expert cache for 12–16 GB cards; claims unverified |
| DwarfStar (ds4) | `antirez/ds4`, beta | DeepSeek V4 only, Metal-focused; no CUDA found |
| Palm-Infra | `TencentYoutuResearch/Palm-Infra` | CPU runtime with SSD expert offload; CUDA only on roadmap; no tool calls |
| InferSSD | `wici-ai/inferssd` | llama.cpp-based SSD expert cache |
| Abyss | not found | — |

## Choice for the next experiments

NInfer first, because it is the only engine measured here that holds the
host-memory limit, supports every shortlisted model, and has lossless MTP
and CUDA graphs. llama.cpp is the cross-check: the same GGUF on two engines
separates engine from model. The installed b13559 predates Qwen4 support
(upstream PR #33626 per the Qwen4 docs), so a newer llama.cpp build would be
needed for that cross-check; it builds into its own directory.
