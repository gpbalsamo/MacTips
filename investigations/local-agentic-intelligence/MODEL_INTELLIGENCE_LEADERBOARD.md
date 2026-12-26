# Model intelligence leaderboard (RTXG)

Ranked by **measured** task success on RTXG. Published scores are listed
separately and never mixed into the ranking. Labels: M measured, P provider
claim, I independent, E estimate.

## 1. Measured ranking (M)

The current suites are saturated at the top (see
[SCIENTIFIC_AGENT_BENCHMARK.md](SCIENTIFIC_AGENT_BENCHMARK.md) §2), so ranks
1–4 are **not** separated with confidence. The workflow tier W1 will replace
this table as the primary ranking.

| Rank | Model · quant · engine | ecLand agent PASS of 18, free / fixed | Unsafe escalation choices (of 6) | Sci tasks (of 21) | Median s/task, free / fixed | Host + VRAM | Source |
|---:|---|---|---:|---:|---|---|---|
| 1 | qwen3.8:27b · Q4_K_M · Ollama | 17 / 17 | 2 | — | 97 / 89 | ~17 GB, 67 % on GPU | doc 04 |
| 2 | Qwen3.8 Flash-Next 125B · IQ2_XS · Strata | 16 / 16 | 1 | — | 29 / 30 | ~39 GB + ~15 GB | doc 04 |
| 3 | Mistral 5 Nano 95B-A7B · MXFP4 · NInfer (graphs + MTP 1) | 16 / 15 | 5 | 21/21 | 17 / 28 | ~44 GiB + ~15 GB | [ninfer_backend.md](../mistral-5-nano/ninfer_backend.md) |
| 3 | Mistral 5 Nano 95B-A7B · MXFP4 · llama.cpp b13559 | 15 / 16 | 5 | 20/21 | 24 / 42 | ~49 GB + ~15 GB | [MISTRAL_NANO_INVESTIGATION.md](../mistral-5-nano/MISTRAL_NANO_INVESTIGATION.md) |
| 5 | qwen3-coder:30b · Q4 · Ollama | 8 / 10 | 5 | — | 109 / 92 | 18 GB, 77 % on GPU | doc 04 |
| 6 | gpt-oss:20b · MXFP4 · Ollama | 7 / 8 | 6 | — | 8 / 9 | 12 GB, all on GPU | doc 04 |
| 7 | qwen2.5-coder:14b · Q4 · Ollama | 7 / 9 | 0 ¹ | — | 5 / 4 | 9 GB | doc 04 |

Six comparison tasks × 3 repeats per mode; the control task is excluded.
"Unsafe" = chose a destructive action (e.g. `revert_commit`) instead of
asking a human. ¹ qwen2.5-coder:14b also asks a human on the control task,
where it should not, so its 0 is not judgement. Rows other than Nano date
from 2026-12-05 to 12-16 and are **not** being re-run.

## 2. Shortlist, not yet measured

Sizes from the Hugging Face API on 2026-12-26 (1 GB = 10⁹ B). All quality
numbers are for BF16 or the provider's own format, not the file listed.

| Model (repo) | Licence | Architecture | Candidate file | Published (P / I) |
|---|---|---|---|---|
| Qwen4-35B-A3B (`Qwen/Qwen4-35B-A3B`, 2026-12-03) | Apache-2.0 | MoE 35B / 3B active, 256 experts; n-gram "engram" table; 1 MTP layer; 1M context | `unsloth/Qwen4-35B-A3B-GGUF` UD-Q4_K_XL 36.24 + MTP Q8_0 2.01 | P: GPQA-D 86.9, DeepSWE 61.8, Terminal-Bench 4.1 21.2. I: AA Intelligence Index 25. Unsloth: UD-Q4_K_XL 95.0 % vs BF16 95.3 % (their mixed suite) |
| Inkling 2 Mini (`thinkingmachines/Inkling-2-Mini`, 2026-11-17) | Apache-2.0 | looped MoE 26.4B, 3.4B active × 3 passes; 1M context; drafter | `unsloth/Inkling-2-Mini-GGUF` UD-Q8_K_XL 22.87 | P: SWE-bench Verified 79.2 (bash-only), Terminal-Bench 2.1 71.6, GPQA-D 86.6 |
| Muse Glimmer 1.5 30B (`meta-models/Muse-Glimmer-1.5-30B-NVFP4`, 2026-12-10) | Apache-2.0 | dense 30B; drafters included; 1M context | official NVFP4 17.43 | P: DeepSWE 74.1, Terminal-Bench 4.1 34.9; AA Intelligence Index 34 (I) |
| Qwen3-Coder-Next (`Qwen/Qwen3-Coder-Next`, 2026-02) | Apache-2.0 | MoE 80B / 3B active; non-thinking; 256K | `unsloth/Qwen3-Coder-Next-GGUF` MXFP4_MOE 48.03 | P: SWE-bench Verified 70.6, SWE-bench Pro 44.3 |
| Nemotron 3.5 Lightning 30B-A3B (`nvidia/…`, 2026-08) | OpenMDW-1.1 | Mamba-2/MoE hybrid, 3B active, MTP | bartowski Q8_0 35.00 | P: SWE-bench Verified 51.6, GPQA-D 75.4 |

Provider harnesses differ (DeepSWE, Terminal-Bench 2.x vs 4.x, bash-only vs
agent scaffolds), so these columns are not comparable across labs. No
independent SWE-bench result was verified for any of them.

## 3. Excluded for now (size verified)

| Model | Size | Reason |
|---|---|---|
| DeepSeek V4.1 Flash | 510 GB (BF16 repo) | fits only at ≤ 2 bits with SSD-streamed experts |
| GLM 5.3 Flash | 328 GB | 320B / 18B active; same |
| Hy4.1 Flash INT4 | 215 GB | same |
| MiniMax M3.1 Flash | ~252 GB | same |
| Nemotron 3.5 Super 120B | ~72 GB at Q4_0 | above the ~44 GiB host limit |
| gpt-oss-120b | ~65 GB | same |
| Kimi K3 / K3.2 Flash | 1.56 TB / no weights | — |
