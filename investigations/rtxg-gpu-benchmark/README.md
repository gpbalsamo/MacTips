# RTXG GPU benchmark: RTX 5060 Ti (Blackwell SM120) vs DGX Spark reference

Measured 2026-12-22 on RTXG. Each number below is labelled:

- **measured**: from these runs.
- **published**: from the reference figures given in the request.
- **derived**: computed from published figures by the stated ratio.

Nothing in the tables is emulated. A precision the stack could not run is reported as unsupported.

## 1. Configuration (measured, `results/gpu_config_nvidia_smi_q_20261222.txt`)

| Item | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 5060 Ti 16 GB (Zephyr), Blackwell, compute capability 12.0, VBIOS 98.06.39.40.34 |
| Memory | 16,311 MiB usable GDDR7, max memory clock 14,001 MHz |
| Clocks | max SM clock 3,090 MHz; observed under load 2,400–2,770 MHz (rated boost 2,572 MHz) |
| Power | limit 180 W (default 180, min 150, max 180), so there is no headroom to raise it |
| Link | PCIe Gen4 ×8 (host↔device 13–14 GB/s, doc 11) |
| Driver | Windows 616.56 (WDDM), CUDA UMD 13.4, WSL2 Ubuntu 24.04 |
| Software | PyTorch 2.14.0+cu130 (`~/venvs/cuda`, existing env used read-only), cuBLAS/cuBLASLt 13.1.1, cuSPARSELt 0.8.1, Triton 3.8 |
| Tools | NVHPC 26.11 CUDA 13.4 in `~/nvhpc` (headers, `cuobjdump`, Nsight Systems, Nsight Compute); no system CUDA toolkit |
| Idle | 28–43 °C, 3.6–8 W |

## 2. Method

- **GEMM** (`scripts/gemm_bench.py`): square M = N = K ∈ {2048, 4096, 8192, 16384}.
  - Operands are allocated and filled before timing. The timed region contains only back-to-back kernel launches between CUDA events, with no allocation and no host-to-device transfer.
  - Warm-up is synchronised and lasts at least 1 s. Each case then runs 7 timed batches of about 0.25 s each.
  - **Peak** = best batch. **Median** = median batch.
  - TFLOPS = 2·M·N·K / t / 10¹².
- **2:4 sparse**: TFLOPS uses the same dense-equivalent FLOP count. These are **effective** TFLOPS (marked *); the hardware performs half the multiplies.
- **FP32**: TF32 is explicitly off (`allow_tf32=False`, `float32_matmul_precision('highest')`). TF32 is a separate case.
- **Accumulation**: FP16, BF16 and FP8 accumulate in FP32 unless stated. `fp16acc16` uses `CUBLAS_COMPUTE_16F`.
- **NVFP4 dense**: `torch._scaled_mm` with E2M1 operands and E4M3 scales per 16 elements, which dispatches to cuBLASLt.
- **NVFP4 2:4 sparse**: PyTorch does not wrap this path. It runs through the cuSPARSELt C API using a small host-only C++ driver (`scripts/sparse_lt_bench.cpp`, E2M1 + `VEC32_UE4M3` scales).
- **Telemetry** (`scripts/telemetry.py`): `nvidia-smi` sampled every 100 ms for power, SM and memory clocks, temperature, fan and clock-event reasons, averaged over each timed window. GFLOPS/W uses board power.
- **Bandwidth** (`scripts/membw_bench.py`): 1 GiB fp32 buffers, much larger than the 32 MB L2.
- **Sustained** (`scripts/sustained_bench.py`): 8192³ GEMMs back-to-back:

  | Precision | Duration |
  |---|---|
  | BF16 | 180 s |
  | NVFP4 dense | 120 s |
  | NVFP4 sparse | 60 s |

- **Ollama** (`scripts/ollama_bench.py`):
  - Setup: existing service (0.40.25) left unchanged; 2.85k-token prompt, 8k context, 256 generated tokens.
  - Runs: 3 per model, median reported, each with a unique prefix so the prompt cache cannot skip prefill.
  - Exclusions: model load excluded.

## 3. Results

### 3.1 GEMM throughput (`results/summary_table_20261222.csv`, `plots/gemm_peak_vs_theoretical.png`, `plots/gemm_vs_size.png`)

**Theoretical values.**
- Published: FP32 23.7, NVFP4 dense ≈379.5, NVFP4 sparse 759.
- Derived: every other row, from those figures at the 2,572 MHz rated boost clock.
  - FP8 and INT8 = FP4 / 2.
  - FP16 and BF16 with FP16 accumulation = FP4 / 4.
  - GeForce runs **FP32-accumulate** FP16, BF16 and TF32 at half that rate. The measurements confirm this.
  - FP64 = FP32 / 64.
- Above 100%: the card boosts to about 2.7 GHz when it is not power-limited, so a measured value can exceed the theoretical one.

| Precision | Theoretical TFLOPS | Measured peak (size) | % of theor. | Sustained | Board W at peak | GFLOPS/W | DGX Spark theor. | RTXG / Spark |
|---|---|---|---|---|---|---|---|---|
| FP64 | 0.37 derived | 0.35 (8k) | 94% | – | 45 | 8 | – | – |
| FP32, TF32 off | 23.7 published | 17.4 (8k) | 73% | – | 180 (cap) | 96 | – | – |
| TF32 | 23.7 derived | 24.6 (16k) | 104% | – | 139 | 177 | – | – |
| FP16, FP32 acc | 47.4 derived | 49.4 (16k) | 104% | – | 159 | 312 | – | – |
| FP16, FP16 acc | 94.9 derived | 83.5 (16k) | 88% | – | 180 (cap) | 462 | – | – |
| BF16, FP32 acc | 47.4 derived | 49.4 (16k) | 104% | 47.7 (3 min) | 153 | 324 (265 sustained) | – | – |
| INT8 (TOPS) | 189.8 derived | 175.9 (16k) | 93% | – | 180 (cap) | 975 | – | – |
| FP8 E4M3 | 189.8 derived | 175.1 (16k) | 92% | – | 180 (cap) | 968 | – | – |
| **NVFP4 dense** | 379.5 published | **332.9** (16k) | **88%** | **324.3** (2 min) | 180 (cap) | 1,835 (1,802 sustained) | 500 derived (1000/2) | **0.67×** |
| FP16 2:4 sparse* | 94.9 derived | 89.0 (4k) | 94% | – | 139 | 637 | – | – |
| BF16 2:4 sparse* | 94.9 derived | 89.6 (4k) | 94% | – | 134 | 668 | – | – |
| FP8 2:4 sparse* | 379.5 derived | 178.7 (16k) | 47% | – | 168 | 1,063 | – | – |
| **NVFP4 2:4 sparse*** | 759 published | **530.7** (8k) | **70%** | **508.2** (1 min) | 180 (sustained) | 2,823 sustained† | 1,000 published | **0.53×** |

\* Effective (dense-equivalent) TFLOPS.

† The 8k burst reads 4,046 GFLOPS/W, but power during that burst was under-sampled while clocks dipped (see 3.4). The sustained figure of 508 TFLOPS at 180 W is the one to use.

**What the table shows:**

- Every tensor-core case from 4096 upwards runs into the **180 W board limit**. Throughput is set by power, not by temperature.
- FP16 with FP32 accumulation is **half** the FP16-accumulate rate (49 vs 83). This is a GeForce product limit. BF16 behaves the same.
- **2:4 sparsity:**
  - FP16 and BF16 gain **1.8×** over dense (89 vs 49), from about 4k upwards. cuSPARSELt uses SM80 sparse kernels for these.
  - NVFP4 gains **1.6×** over dense (531 vs 333).
  - FP8 gains **nothing** with cuSPARSELt 0.8.1 (179 vs 175).
- FP32 without TF32 reaches only 73% of 23.7. cuBLAS picks an SM80 SIMT kernel, and the card is at 180 W while doing it. TF32 gives 1.4× over FP32, and BF16 gives 2.8×.

### 3.2 FP4 really runs on SM120 FP4 tensor cores

Three independent checks agree:

**1. Kernel names (PyTorch profiler and Nsight Systems)**

| Path | Kernel |
|---|---|
| Dense | `cutlass3x_sm120_bstensorop_s16864gemm_block_scaled_ue4m3xe2m1_ue4m3xe2m1_f32_bf16_bf16_128x128x256…` (cuBLASLt) |
| Sparse | `cutlass3x_sm120_bssptensorop_s168128spgemm_block_scaled_ue4m3xe2m1…` (cuSPARSELt) |

**2. SASS of the kernel that actually ran** (Nsight Compute `--print-source sass`, `results/sass/`)

| Path | Instruction | Count |
|---|---|---|
| Dense | `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` | 256 |
| Sparse | `OMMA.SF.SP.168128.F32.E2M1.E2M1.UE4M3.4X` | 64 |

These are native block-scaled FP4 MMA instructions. There is no conversion to FP8 or FP16 in the main loop.

**3. Throughput and numerics**
- Dense NVFP4 reaches 333 TFLOPS. That is 1.9× the measured FP8 rate and above the derived FP8 ceiling of 190, which would be impossible if FP4 were dequantised to FP8.
- Numerics: dense relative error vs an exact reference built from the same E2M1 codes and E4M3-rounded scales is **0.0017**; sparse vs an exact host reference on the pruned operand is **0.0017**. Both are just BF16 output rounding.

Disassembling the full libraries with `cuobjdump` 13.4 found SM120 `QMMA` (FP8), `HMMA`, `IMMA` and `DMMA` code but not the FP4 kernels, which appear to be stored in a form it does not decode. Nsight Compute on the running kernel is the authoritative check.

**Unsupported or not obtained:**
- **MXFP4** (E8M0 scales, 32-element blocks) through `torch._scaled_mm` returned `Invalid scaling configuration`. I did not investigate further; NVFP4 is the format NVIDIA rates for this card.
- **FP64 at 16384** was skipped: one GEMM takes about 25 s.

### 3.3 Memory bandwidth (measured, `results/membw_20261222.json`)

| Test | GB/s | % of 448 |
|---|---|---|
| Read (sum) | 425 | 95% |
| Write (fill) | 424 | 95% |
| Copy (1 read + 1 write) | 387 | 86% |
| a + b → c (2 reads + 1 write) | 397 | 89% |

Compared with DGX Spark's **published 273 GB/s**, RTXG's measured read bandwidth is **1.56×** higher.

### 3.4 Sustained load and thermals in the 5-litre case (`plots/sustained_*.png`)

| Run | First 10 s | Last 60 s | Drop | Power | SM clock | GPU temp | Fan |
|---|---|---|---|---|---|---|---|
| BF16 8192³, 180 s | 49.1 | 47.7 | 2.9% | 180 W | 2,700 → 2,632 MHz | 36 → 78 °C | 41 → 85% |
| NVFP4 8192³, 120 s | 331 | 324 | 2.1% | 180 W | 2,490 → 2,430 MHz | 39 → 78 °C | 53 → 86% |
| NVFP4 2:4 8192³, 60 s | 516 (best) | 508 (median) | ~1.5% | 178–180 W | ~2,390 MHz | → 78 °C | 83% |

There was **no thermal throttling**:

- `nvidia-smi -q` during each run shows HW/SW thermal slowdown and power-brake slowdown as *Not Active*.
- The only active clock-event reason is **"Reliability"** (`0x400`, the voltage/reliability boost limit), and power sits at the 180 W cap.
- The GPU levels off at 78 °C with fans at about 85%. The small 2–3% decline is the clock easing as temperature rises at constant power.
- Sparse FP4 also triggers brief **SW power-cap** events (`0x4`) during ramp-up, with momentary SM clock dips. These disappear once it settles.

### 3.5 Ollama inference (measured, `results/ollama_summary_20261222.csv`, `plots/ollama_tokens.png`)

| Model | Prefill tok/s | Generation tok/s | TTFT (2.85k prompt) | GPU mem | On GPU | Avg W |
|---|---|---|---|---|---|---|
| qwen3.5:4b | 5,060 | 101.9 | 0.56 s | 4.8 GB | 100% | 114 |
| qwen3.5:9b | 3,159 | 65.8 | 0.90 s | 7.4 GB | 100% | 128 |
| qwen2.5-coder:14b | 1,886 | 41.1 | 1.52 s | 10.8 GB | 100% | 140 |
| gpt-oss:20b (MXFP4) | 5,289 | 89.7 | 0.55 s | 13.3 GB | 100% | 126 |
| qwen3-coder:30b (MoE) | 1,134 | 35.3 | 2.51 s | 15.0 GB | 98.6% | 50 |
| qwen3.8:27b (dense, 17 GB) | 450 | 14.3 | 6.33 s | 15.2 GB | 77% | 52 |

**Measured side-finding:** the first qwen3.8:27b pass ran while a CPU-only disassembly job of mine held one core. Generation fell to **1.0–1.4 tok/s**, and prefill to about 190 tok/s. Ollama runs 10 threads for the CPU-resident layers, so a single busy core stalls every token. The raw pass is kept in `results/ollama_20261222.jsonl`; the table uses the clean re-run.

## 4. RTXG vs DGX Spark

| Metric | RTXG (measured) | DGX Spark | Ratio |
|---|---|---|---|
| NVFP4 dense | 333 peak / 324 sustained TFLOPS | 500 (derived from 1000 sparse) | 0.67× / 0.65× |
| NVFP4 2:4 sparse | 531 peak / 508 sustained | 1000 (published) | 0.53× / 0.51× |
| Memory bandwidth | 425 GB/s | 273 GB/s (published) | 1.56× |

The Spark figures are spec-sheet maxima, not measurements. A measured Spark would also land below its theoretical values, so these ratios understate RTXG somewhat.

**For local LLMs:**
- **Generation is limited by memory bandwidth.** For a model that fits in 16 GB, RTXG should generate about 1.5× faster per token than Spark (projected from the bandwidth ratio, not measured on a Spark).
- **Prefill and batched serving are limited by compute.** There Spark's FP4 is about 1.5–2× higher.
- **Spark's 128 GB of unified memory is the decisive difference** (Spark's published memory size, not one of the reference figures). It holds 27B–120B models whole. Each RTXG model above 16 GB spills into system RAM over PCIe ×8 and slows down, e.g. qwen3.8:27b at 14 tok/s. The Mistral 5 Nano investigation runs at 30–36 tok/s only because of careful expert placement in RAM.

## 5. Ways to improve RTXG performance

**Local LLM inference**
1. **Keep models fully inside 16 GB.** On RTXG, a model that fits in VRAM (≤ ~14 GB of weights plus KV cache) is the single largest factor. Prefer MoE or MXFP4/NVFP4 checkpoints, as gpt-oss:20b shows: 90 tok/s at 13 GB. A 17 GB dense model falls to 14 tok/s.
2. **Don't run CPU-heavy jobs alongside partially offloaded models.** One busy core cut qwen3.8:27b from 14 to 1 tok/s. Pinning Ollama to the 6 P-cores (`num_thread`) would make it more robust to background load; changing Ollama settings needs your approval.
3. **Use FP4 tensor paths for prefill-heavy work.** That includes long-context RAG and agent tool loops: NVFP4 delivers 333 TFLOPS against 175 for FP8 and 49 for BF16. llama.cpp builds with native NVFP4/MXFP4 kernels for SM120 benefit; Ollama's bundled runner may not use them.
4. **Power is the ceiling, not temperature.** At the fixed 180 W limit, the card has thermal margin (78 °C, no thermal events). An undervolt or curve change on the Windows side could raise sustained clocks at the same power. That is a driver/system change and was not done.

**Scientific AI (AI weather models, emulators)**

5. **Train and run in BF16 or FP8, not FP16 with FP32 accumulation.** BF16 runs at the same rate and is numerically safer. FP8 is 3.5× faster where the model tolerates it. FP16 accumulation reaches 83 TFLOPS but is risky for weather-model numerics.
6. **TF32 is a free 1.4× for FP32 PyTorch models.** Enable it (`torch.backends.cuda.matmul.allow_tf32=True`) where 10-bit mantissa products are acceptable. Validate against FP32 first.
7. **2:4 sparsity is worth testing for inference of pruned emulators.** It gives 1.8× for BF16 and 1.6× for NVFP4, but nothing for FP8 with the current cuSPARSELt.

**Physical Earth-system codes (e.g. ecLand)**

8. **FP64 is 0.35 TFLOPS (1:64).** Double-precision codes such as ecLand gain nothing from this GPU and should stay on the CPU unless ported to single precision.
9. **Stencil and column-physics codes are bandwidth-bound.** The FP32 roofline ridge is about 41 FLOP/byte (17.4 TFLOPS / 425 GB/s). Gains come from data layout, kernel fusion and keeping fields resident on the GPU (PCIe ×8 gives only 13–14 GB/s), not from FLOPS.

## 6. Reproduce

```bash
cd investigations/rtxg-gpu-benchmark
bash scripts/build_sparse_lt_bench.sh                        # host-only C++ build (NVHPC headers + wheel libs)
~/venvs/cuda/bin/python scripts/probe_precisions.py results/probe_precisions.json
~/venvs/cuda/bin/python scripts/gemm_bench.py --out results/gemm_sweep_$(date +%Y%m%d).jsonl   # ~8 min
~/venvs/cuda/bin/python scripts/membw_bench.py results/membw_$(date +%Y%m%d).json
~/venvs/cuda/bin/python scripts/sustained_bench.py bf16 180 results/sustained_bf16_$(date +%Y%m%d)
~/venvs/cuda/bin/python scripts/sustained_bench.py nvfp4 120 results/sustained_nvfp4_$(date +%Y%m%d)
~/venvs/cuda/bin/python scripts/ollama_bench.py results/ollama_$(date +%Y%m%d).jsonl
~/venvs/rtxg-bench/bin/python scripts/analyse.py $(date +%Y%m%d)   # isolated env: numpy + matplotlib
# FP4 SASS check (Nsight Compute):
~/nvhpc/Linux_x86_64/26.11/profilers/13.4/Nsight_Compute/ncu --set none -k regex:bstensorop -c 1 \
    --print-source sass --page source --csv ~/venvs/cuda/bin/python scripts/ncu_fp4_dense_one.py | grep -o 'OMMA[^ ,"]*' | sort | uniq -c
```

Run one benchmark at a time, with no other GPU or CPU-heavy jobs running. Check `ollama ps` shows nothing loaded before running the GEMM scripts.

## Files

- `scripts/`: benchmark, telemetry, analysis and build scripts.
- `results/`:
  - raw JSONL records per run;
  - 100 ms telemetry CSVs;
  - `nvidia-smi -q` snapshots;
  - summary CSVs;
  - SASS evidence in `results/sass/`.
- `plots/`: the four PNG charts.
- `build/`: compiled driver (git-ignored).
