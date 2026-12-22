# Benchmark plan: Mistral 5 Nano against the best models on RTXG

Status 2026-12-20: **plan only**, nothing run (no weights downloaded).

## Models compared

| Model | Engine | Why |
|-------|--------|-----|
| Mistral 5 Nano, MXFP4 experts + Q8_0 dense (ggml-org) | llama.cpp b13559 | candidate, native expert precision |
| Mistral 5 Nano, Strata pack (Ultra or Compact) | Strata 0.2.36 | stage 2: fastest published claim |
| Qwen3.8 Flash-Next 125B IQ2_XS | Strata (installed) | strongest local model so far: 16/18 per mode, ~30 s/task |
| Qwen3.8 27B Q4_K_M | Ollama (installed) | most accurate so far: 17/18 per mode, ~90 s/task |
| gpt-oss 20B | Ollama (installed) | fast reference: fits in VRAM, ~90 tok/s |

Published reference points (Artificial Analysis, read 2026-12-19/20):
Nano's own card gives Intelligence Index v5.0.2 = 35.7, HLE-Diamond 24.6 %,
Terminal-Bench 4.1 32.8 %; Qwen3.8 Flash-Next 16.3 % / 24.2 %; Qwen3.8 27B
15.3 % / 5.6 %. If those hold locally, Nano is the strongest model RTXG can
run. The local benchmark has to show whether they survive quantization,
the chat template and our kind of work.

## 1. Speed and resources (`scripts/bench_speed.py`)

One request at a time, temperature 0, fixed prompts (seeded word lists):

- prompt lengths ~4K, 8K and 16K tokens plus a short prompt; 3 repeats each;
  256 generated tokens;
- recorded per request: time to first token (incl. reasoning), time to
  first answer token, prompt tok/s, generation tok/s, GPU memory peak,
  GPU utilisation and power, server RSS peak, **bytes read from storage**
  (must stay ~0 during generation), WSL swap use (must stay 0);
- a **30-minute sustained run** (`--sustain 1800`) for stability: speed
  drift, memory growth, errors;
- variants: MoE cache off / `--moe-cache-fit` / fixed 5.6 GB; MTP sidecar
  on / off; `GGML_CUDA_MMQ_PREC=q8` vs default (quality check below).

Pass condition for "practical interactive use" is the user's to set; the
report will give the numbers, not a verdict invented here.

## 2. Existing agent benchmark (reused unchanged)

`scripts/benchmark_ollama_agent.py --openai-url http://127.0.0.1:8081/v1`:
the 7 ecLand tasks (MPI hang, ifsbench not-run, validation triage,
tolerance navigation, venv navigation, escalation, routine control), free
and fixed modes, 3 repeats, deterministic validators. Directly comparable
with the recorded results of the models above (doc 04).

## 3. New scientific coding tasks (to build before stage 2)

Each with a deterministic validator; the model works through the existing
read-only tool set, and anything that builds or runs code does so in a
throw-away copy.

| Area | Task | Validator |
|------|------|-----------|
| ecLand Fortran understanding | locate where snow albedo is updated and name the controlling namelist parameter | exact routine + parameter names |
| Land-surface physics | given a soil-moisture update routine, state which fluxes enter the water budget and with which sign | fixed list |
| Numerical conservation | a short Python land-column model with a deliberate water-budget leak; find and fix it | budget residual < 1e-12 after the fix (script) |
| Python scientific workflow | xarray/NetCDF: compute a basin-mean runoff time series from a small test file | numerical answer within rounding |
| CUDA / GPU | explain why a given CUDA kernel is uncoalesced and propose the fix | kernel compiles (nvcc from the HPC SDK) and its result matches the CPU reference |
| Hydrology / data assimilation | identify the observation operator and the update equation in a small EnKF snippet | fixed answers |
| Multi-file debugging | an ecLand build failure spread over a CMake file and a module dependency | `cmake` + build succeed in the copy, `ctest` subset passes |

Scoring: PASS/FAIL from the validator, plus time per task and tokens per
task. Every model runs every task 3 times. Builds and tests count only if
they really ran (logs kept).

## 4. Quality of the quantized model

- Log-perplexity on fixed local texts (ecLand Fortran source, a MacTips
  doc) with `llama-perplexity`, for MXFP4 and, if tested, the MXFP4/Q2_K
  file, with `GGML_CUDA_MMQ_PREC=q8` and default; compared with DwarfStar's
  published values for the same recipes (different texts, so only the
  ratios are comparable).
- The agent and scientific task scores above are the real quality test.

## Safety during the runs

- Start only when no simulation is running and ≥ 52 GiB is available
  (`run_nano_server.sh` checks this and that the GPU is free).
- Server on 127.0.0.1 only. No proprietary code or data leaves the machine.
- One model loaded at a time (Ollama models unloaded, Strata stopped).
- Stop at the first sign of swap use or Windows memory pressure.
