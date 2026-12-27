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
