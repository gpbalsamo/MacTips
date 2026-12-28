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

## Review test: does Nano catch Qwen4's wrong answer? (prepared, not yet run)

A smaller first check of the reviewer role, prompted by an external suggestion to route
Qwen4 drafts to Mistral 5 Nano for review. `scripts/review_test.py` gives the reviewer a
stored answer to A2 `python_upwind`, without saying who wrote it, and asks for a
`VERDICT: CORRECT|INCORRECT` line plus corrected code if incorrect:

| Case | Stored answer | Validator on the stored answer |
|---|---|---|
| wrong | Qwen4 r1: flux divergence sign flipped, text claims conservation | FAIL (mass drift 2.15e3) |
| control | Muse Glimmer r1 | PASS |

Scoring is deterministic: the verdict must be INCORRECT for the wrong case and CORRECT for
the control (a reviewer that rejects everything is useless), and any corrected code is run
through the same A2 validator. Three runs per case, temperature 0.6, seeds 1–3, run with
`bench_config.sh ninfer <label> review --answers results/review/answers.jsonl`.

Status: not run. Attempt 1 was stopped by the memory guard during Nano's load (Windows free
50.7 GB at start, 2.6 GB after 25 s); attempt 2 refused to start because Windows stayed at
51.5 GB free (threshold 53 GB). Successful Nano loads started from about 52 GB. Logs:
`results/review/logs/*guardstop-1347*`, `phase-review.log`. Two attempts made; the next one
needs Windows apps closed first.
