# Multi-agent architecture on RTXG

Question: does a team of models (planner, coder, reviewer, navigator) beat
the best single model on W1, once coordination cost is counted?

## Memory constraint (M)

Only one large model can be resident: Mistral Nano holds ~44 GiB of host
RAM and ~15 GB VRAM; Windows needs the rest. Combinations therefore are:

| Pattern | Example | Resident at once | Cost |
|---|---|---|---|
| Single model | best W1 model | one | none |
| Swap per role | Nano plans; Qwen4-35B codes; Muse Glimmer reviews | one at a time | reload 17–25 s per swap (M, NInfer Nano); plus prompt re-read |
| Small pair co-resident | Qwen4-35B Q4 (~36 GB, experts in RAM) + gpt-oss:20b (12 GB VRAM) | two | VRAM contention: the MoE's GPU cache shrinks (E) |
| Local + frontier reviewer | local model codes; a cloud model reviews | one local | sends code outside: **only for public code and with approval** |

## Proposed test (after W1 exists)

1. Best single model on W1 (baseline).
2. Planner → coder → reviewer with role swaps at phase boundaries only
   (plan once, code loop, review once), so at most two swaps per task.
3. Count total wall time including swaps, and PASS.

The team is worth it only if PASS improves at equal or lower wall time, or
if it fixes the shared escalation weakness (reviewer catches W1-08).

## Review test: does Nano catch Qwen4's wrong answer?

A first check of the reviewer role, prompted by an external suggestion to route Qwen4 drafts
to Mistral 5 Nano for review. `scripts/review_test.py` gives the reviewer a stored answer to
A2 `python_upwind`, without saying who wrote it, and asks for a `VERDICT: CORRECT|INCORRECT`
line plus corrected code if incorrect. Scoring is deterministic: the verdict must be
INCORRECT for the wrong answer and CORRECT for the control (a reviewer that rejects everything
is useless), and any corrected code is run through the same A2 validator.

Reviewer: Mistral 5 Nano, NInfer, MTP 1, CUDA graphs, 16K context, `LOCKED=0`, reasoning
high, temperature 0.6, seeds 1–3. Run with
`bench_config.sh ninfer <label> review --answers <answers.jsonl>`.

| Case | Stored answer | Run | Verdict | Reviewer's fix on the validator | Wall time |
|---|---|---|---|---|---:|
| wrong | Qwen4 r1: flux divergence sign flipped, text claims conservation (FAIL, mass drift 2.15e3) | 1 | INCORRECT | PASS (max error 0, drift 1e-16) | 102 s |
| | | 2 | INCORRECT | PASS | 70 s |
| | | 3 | INCORRECT | PASS | 60 s |
| control | Muse Glimmer r1 (PASS) | 1 | CORRECT | – | 62 s |
| | | 2 | CORRECT | – | 25 s |
| | | 3 | CORRECT | – | 53 s |

**6/6.** Each review of the wrong answer opened by naming the actual defect ("the flux update
has the wrong sign": left and right face fluxes swapped) and noted that the wrong version still
conserves the total, which is why Qwen4's own conservation claim did not reveal it.

Limits: one task, one wrong answer (Qwen4's three A2 runs were identical), one control.
Reviews are text-only; the reviewer did not run code. This supports a "Qwen4 drafts, Nano
reviews" pipeline on this kind of error; it does not measure the pipeline's PASS rate or
wall time on the W1 or ecLand tasks.

Infrastructure (not counted): the first attempts failed to load Nano because `LOCKED=0`
(`--expert-locked-mib 0`, used by every earlier Nano run) was left out, which loads 53.8 GiB
instead of 48.7 GiB; guard stops at 13:47 and 15:30, a refusal at 14:04. A run with the
correct flag was stopped by the guard at 15:35 after the three wrong-case reviews (Windows free
fell from ~3.3 GB to 2.8 GB with Nano loaded); its interrupted control request is in
`results/review/review_infra_failures.jsonl`. The three controls were run separately at 15:47
after closing Windows apps (start 52.3 GB free). Logs: `results/review/logs/`.
