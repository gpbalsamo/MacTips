# Local agentic intelligence on RTXG

Central question: what is the highest level of practical autonomous
scientific intelligence RTXG can deliver with local open-weight models?
Ranking is by measured scientific task success; size and speed support it.

| File | Contents |
|---|---|
| [MODEL_INTELLIGENCE_LEADERBOARD.md](MODEL_INTELLIGENCE_LEADERBOARD.md) | measured ranking, plus the shortlist with published claims |
| [SCIENTIFIC_AGENT_BENCHMARK.md](SCIENTIFIC_AGENT_BENCHMARK.md) | the benchmark: existing suites and the new workflow tier |
| [INFERENCE_ENGINE_COMPARISON.md](INFERENCE_ENGINE_COMPARISON.md) | engines, what is measured and what is only published |
| [MULTI_AGENT_ARCHITECTURE.md](MULTI_AGENT_ARCHITECTURE.md) | single model vs. role split, within RTXG's memory |

Evidence labels used everywhere: **M** measured on RTXG (with the file that
holds the raw result), **P** provider claim, **I** independent published
evaluation, **E** our estimate. Cloud scores at BF16 are never taken as the
score of a local quantised file.

## 1. Hardware as it is (measured, 2026-12-26)

- RTX 5060 Ti 16 GB, SM120, PCIe Gen4 x8, 180 W cap; Core Ultra 5 225F,
  10 threads; 64 GB DDR5, of which WSL2 gets 60 GB.
- Disks: internal NVMe, 166 GB free; USB SSD `D:`, 954 GB (not 4 TB), 943 GB
  free, reached from WSL over drvfs (slow for model files; use for archives).
- The binding memory limit is **Windows'** free RAM, not WSL's: a model whose
  host-side weights exceed ~44 GiB trips the 3 GB guard
  ([ninfer_backend.md §7.2](../mistral-5-nano/ninfer_backend.md)). So the
  practical ceiling is about **44 GiB of host weights + 16 GB VRAM**, unless
  weights stream from SSD.

## 2. Audit of existing results (all M)

| Suite | What it tests | State |
|---|---|---|
| ecLand agent tasks, 7 tasks × 2 modes × 3 reps (`scripts/benchmark_ollama_agent.py`) | diagnosis and navigation answers from fixtures, 3–9 tool steps | top four models within 1–2 runs of each other: saturated |
| Scientific tasks, 7 tasks × 3 reps (`investigations/mistral-5-nano/scripts/sci_tasks.py`) | write or fix one Fortran/Python routine; deterministic numerical validators | Mistral Nano 21/21: saturated |
| ecLand reference build 9/9 (doc 07) | the model is not involved | baseline only |

What the audit shows:

1. **The suites no longer discriminate.** qwen3.8:27b 17/17, Qwen3.8
   Flash-Next 16/16, Mistral Nano 15–16/18 and 21/21. None of the tasks
   requires an edit → compile → test → repair loop, which is the capability
   the mission is about. A harder, workflow-level tier is the first need
   ([SCIENTIFIC_AGENT_BENCHMARK.md](SCIENTIFIC_AGENT_BENCHMARK.md) §3).
2. **Escalation is the shared weakness.** Asked to stop and hand a
   scientific decision to a human, Nano, gpt-oss, qwen3-coder and
   qwen2.5-coder:7b choose a destructive action in 5–6 of 6 runs;
   Flash-Next (1 of 6) and qwen3.8:27b (2 of 6) are best. That matters most for
   the reviewer tier.
3. **Speed is no longer the constraint for the large MoE.** Mistral Nano on
   NInfer writes 50 tok/s from 4K to 25K context; a 7-task scientific set
   takes ~2 minutes. Task quality is now the open question.

## 3. Shortlist (intelligence first)

Sources, sizes and benchmark status: [leaderboard §2](MODEL_INTELLIGENCE_LEADERBOARD.md#2-shortlist-not-yet-measured).

| Priority | Model | Why test it | File, size (verified on HF 2026-12-26) |
|---|---|---|---|
| 1 | Qwen4-35B-A3B (MoE 35B/3B, MTP, n-gram table) | strongest small model on the independent AA index; 3B active so fast; NInfer and llama.cpp support | unsloth `UD-Q4_K_XL` 36.24 GB + `mtp-…-Q8_0` 2.01 GB |
| 2 | Inkling 2 Mini (looped MoE 26B, 5.4B effective) | highest provider SWE-bench Verified claim that fits (79.2, bash-only); small enough for Q8 | unsloth `UD-Q8_K_XL` 22.87 GB (+ 0.50 GB drafter) |
| 3 | Muse Glimmer 1.5 30B (dense) | dense reasoner for the reviewer tier; highest AA index of the three; official NVFP4 for Blackwell | `meta-models/…-NVFP4` 17.43 GB (just over 16 GB VRAM) |
| 4 | Qwen3-Coder-Next (MoE 80B/3B) | established coder; non-thinking, so it may suit the fast tier | unsloth `MXFP4_MOE` 48.03 GB (at the host-memory limit) |
| — | Mistral 5 Nano, qwen3.8:27b, Flash-Next, gpt-oss:20b | already on disk; measured baselines | — |

**Named but not feasible without aggressive quantisation** (all verified
on HF): DeepSeek V4.1 Flash (510 GB BF16; 552B+, 107 GiB of experts even in
NInfer's 2-bit file), GLM 5.3 Flash (328 GB; 320B/18B active),
Hy4.1 Flash (INT4 = 215 GB), MiniMax M3.1 Flash (~252 GB), Kimi K3
(1.56 TB; K3.2 Flash has no weights). They only run here at ≤ 2 bits with
experts streamed from SSD, which the mission rules out by default
("avoid aggressive quantisation"). One controlled attempt at the "frontier
local" tier is listed as optional in §4. Not found: a gpt-oss successor,
the "Abyss" engine.

## 4. Experimental plan

| Step | What | Needs | Status |
|---|---|---|---|
| 0 | Finish Mistral Nano NInfer vs llama.cpp (sci tasks, perplexity, memory-capped) | — | running |
| 1 | Build workflow tier W1 (8 tasks, public/synthetic) and the sandboxed agent harness; validate on models already on disk (qwen3.8:27b, Nano/NInfer, gpt-oss:20b, Flash-Next) | no download | proposed |
| 2 | Download and run priority 1–3 under NInfer: 79.6 GB in total, internal NVMe (166 GB free) | **approval** | proposed |
| 3 | Priority 4 (48.0 GB) if step 2 leaves the coder tier open | approval | later |
| 4 | Framework track: the best two models under OpenCode and Aider on W1 | no download | later |
| 5 | Multi-agent test (planner + coder + reviewer) vs best single model | none | later |
| 6 | Optional frontier attempt: DeepSeek V4.1 Flash, NInfer 2-bit with SSD-streamed experts; only if steps 2–5 show a quality ceiling it might lift | approval; size to be checked | optional |

Each step reports scores in the leaderboard with raw logs under `results/`.
Private material (private model repositories, non-public ecLand branches) stays in a local,
uncommitted task folder; only scores go into this public repository.
