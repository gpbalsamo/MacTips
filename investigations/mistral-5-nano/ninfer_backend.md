# NInfer-all as a second Mistral 5 Nano backend on RTXG

Status (2026-12-26): **binary check passed; existing-GGUF check failed**; no
model weights downloaded. Results in §6.

Labels: **measured** = run on RTXG; **published** = NInfer-all's own
documentation (self-reported unless stated); **projection** = my estimate.

## 1. Proposed success criteria (set by the user, not predictions)

| Criterion | Target |
|---|---|
| Minimum useful decode speed | 15 tok/s |
| Preferred decode speed | 30+ tok/s |
| Initial context | 8–16K tokens |
| Target model class | 95B (Mistral 5 Nano, 95B total / ~7B active MoE) |

Baseline to beat (**measured**, 2026-12-21, llama.cpp b13559, MXFP4 GGUF,
experts in RAM): 30–36 tok/s decode, first token 8 s at 8K and 16 s at 16K,
ecLand agent benchmark 31/36. llama.cpp already meets both speed targets,
so NInfer is worth adopting only if it is clearly faster (decode or prompt),
lighter on memory, or adds something useful (MTP drafting), at equal quality.

## 2. What NInfer-all is (published)

- Project: github.com/iamwavecut/ninfer-all, Apache-2.0, C++/CUDA, very
  active (release tag 2026-12-26.14, same day as this note). Fork of
  Don-Chad/ninfer-3090. Not to be confused with Neroued/ninfer.
- Supports "Mistral 5 Nano" (the model's preview name is NemoChonk Nano
  95B-A7B), with the MTP block for speculative drafting.
- Its own file format (`.ninfer`, artifact v4). Ready-made file:
  `WaveCut/NemoChonk-Nano-95B-A7B-Preview-MXFP4-NInfer-all`,
  **61.1 GB** (Hugging Face display, decimal).
- Expert residency: `device` (needs ~51.7 GiB VRAM; impossible here),
  `host` (44.6 GiB of experts in pinned RAM, ~5.6 GiB fixed weights plus
  an expert cache on the GPU), `disk` (read through the page cache).
- Server: OpenAI-compatible (also Anthropic Messages and llama.cpp-style
  endpoints), default 127.0.0.1:8080. No telemetry documented.
- Blackwell consumer GPUs: `sm_120a`; the docs name the RTX 5060 Ti among
  tested SM120 cards, but give **no 5060 Ti Nano speed**.

### Published Nano speeds, experts in host RAM (self-reported)

| GPU | Link | Prompt | Prompt tok/s | Decode tok/s | + MTP |
|---|---|---|---|---|---|
| RTX 3060 12 GB, 170 W | PCIe 3.0 x16 | 3,676 | 1,130 | 36.5 | 43.0 |
| RTX 3060 12 GB | PCIe 3.0 x16 | 56,955 | 1,980 | 35.3 | 40.6 |
| RTX 3090, 350 W | PCIe 4.0 x16 | 4,096 | 2,610 | 81.0 | 95.3 |
| RTX 4090, 450 W | — | 4,096 | 2,910 | 101.9 | 119.7 |

## 3. Projection for RTXG (projection, not a measurement)

The closest published case is the RTX 3060: a slower GPU with less memory,
but a host link of similar measured size (PCIe 3.0 x16 ≈ RTXG's Gen4 x8,
13–14 GB/s measured). On that basis I expect **~35–45 tok/s decode, ~40–50
with MTP drafts, and faster prompt reading than llama.cpp** (perhaps 1–2k
tok/s vs ~1k). That would pass the 30 tok/s preference, but the decode gain
over llama.cpp may be small; the prompt-reading gain is the likelier win.
Unknowns: the CPU (Core Ultra 5 225F vs the 3060's dual Xeons), WSL2
pinned-memory behaviour, and the 180 W cap.

## 4. Blockers and risks found on RTXG (measured / checked)

1. ~~glibc~~ **resolved (§6.1):** the package is built on glibc 2.41 but
   its symbols need at most GLIBC_2.38; RTXG has 2.39.
2. **No CUDA toolkit for a source build** (not needed: the prebuilt
   package works, §6.1). No `nvcc` on the system;
   NInfer needs CUDA ≥ 13.1 (13.3+ preferred) for `sm_120a`; the driver
   (616.56) exposes CUDA 13.4, so a 13.4 toolkit fits. `meson`, `nasm`,
   `libzstd-dev` are also missing (gcc-13, cmake, ninja are present).
3. **WSL2 not mentioned** anywhere in the docs read.
4. **Memory.** Host mode pins 44.6 GiB, like llama.cpp's 46.5 GiB. The same
   rules apply: nothing else large running, watch **Windows** free RAM,
   stop the server after use.
5. **Disk.** 224 GB free on the WSL disk; the 61.1 GB file fits. The
   existing 50 GB llama.cpp GGUF is kept.
6. **Converting the existing GGUF instead of downloading:** checked in §6.2;
   the converter rejects it.

## 5. Proposed steps (each needs approval where marked)

| # | Step | Download | Approval |
|---|---|---|---|
| 1 | Fetch the sm_120a / CUDA 13.4 Linux package to `~/llm/ninfer/`, check SHA256SUMS, extract, list required GLIBC symbol versions | 0.66 GiB | yes |
| 2a | If glibc ≥ 2.40 symbols are needed: build from source with a user-local CUDA 13.4 toolkit in `~/llm/cuda-13.4` (runfile, `--toolkit --installpath`, no driver change) | ~4–5 GB toolkit | yes, plus `sudo apt install meson nasm libzstd-dev` by the user |
| 2b | Alternative to 2a: the Windows x64 package, run natively on Windows (no WSL) | ~1.5 GB | yes; uses Windows RAM outside WSL's 60 GB, so WSL must be idle |
| 3 | Download the 61.1 GB `.ninfer` MXFP4 file to `~/llm/models/`, verify SHA256 `338618b4…4792` | 61.1 GB | **yes** |
| 4 | Smoke test (CLI, 512 context, `--expert-residency host`) | — | — |
| 5 | Serve on 127.0.0.1:8082, `--max-context 16384`, run `scripts/bench_speed.py` at the same prompt sizes as llama.cpp (short, 2.8K, 8K, 16K), with and without MTP (`--spec none`) | — | — |
| 6 | ecLand agent benchmark (same 36 tasks) for quality parity with 31/36 | — | — |
| 7 | Report against the criteria in §1 and the llama.cpp baseline; stop server | — | — |

Pass/fail per run: decode tok/s ≥ 15 (minimum) / ≥ 30 (preferred) at 8K and
16K context; quality not below llama.cpp's 31/36 beyond run-to-run noise
(noise level to be measured, not invented). Memory guard: abort if Windows
free RAM drops below 3 GB.

## 6. Results of the two compatibility checks (2026-12-26)

### 6.1 Prebuilt binary under WSL2: PASS (up to model load)

Release `2026-12-26.14`, commit `9fc22c823b7bbe03e377dd3140abad4471c9b7ae`
(master was already at `323399c`; the release commit was used).

```bash
mkdir -p ~/llm/ninfer/dl && cd ~/llm/ninfer/dl
gh release download 2026-12-26.14 -R iamwavecut/ninfer-all \
  -p 'ninfer-linux-x64-cuda13.4-sm75-80-86-89-120a-9fc22c823b7b.tar.zst.001' \
  -p 'SHA256SUMS-ninfer-linux-x64-cuda13.4-sm75-80-86-89-120a-9fc22c823b7b.txt'
sha256sum -c SHA256SUMS-*.txt        # OK, 9a2c09d9…3a4e, 707,311,637 bytes
mkdir -p ~/llm/ninfer/pkg && cd ~/llm/ninfer/pkg && cat ../dl/*.tar.zst.001 | tar --zstd -x
```

| Check | Result (measured) |
|---|---|
| Extracted size | 914 MB; one 935 MB runtime `backends/cuda13/libninfer-runtime.so` |
| BUILD-INFO.json | nvcc 13.4.92, architectures 75/80/86/89/**120a**, `cuda_ptx: false`, Debian 13, glibc 2.41, "GPU inference was not tested" |
| SM120 | native `sm_120a` cubins, no PTX; the GPU reports CC 12.0, so no PTX is needed |
| `readelf -d` | executables need only libstdc++, libgcc_s, libc; runtime adds libcuda.so.1, libz, libm, RPATH `$ORIGIN` |
| Highest symbol versions (`objdump -T`) | GLIBC_2.38, GLIBCXX_3.4.32; system has GLIBC_2.39, GLIBCXX_3.4.33 |
| `ldd` | no missing libraries; libcuda → `/usr/lib/wsl/lib/libcuda.so.1` |
| Driver API (ctypes `cuDriverGetVersion`) | 13040 (CUDA 13.4), above the documented 13.0 minimum |
| `./ninfer --version` | `ninfer 2026-12-26.14+9fc22c8` |
| Start with a dummy 4 KB file | "CUDA 13 backend … starting engine", then `expected NInfer v3 or v4 entry magic` (expected); `LD_DEBUG=libs` shows the WSL libcuda and the runtime library initialised |

The CUDA runtime and cuBLAS are linked into the runtime library: **no CUDA
toolkit is needed**, none was installed, and no system package was changed.
Not yet shown: GPU kernels actually running under WSL2. That needs a real
`.ninfer` file; the smallest standalone artifact in the package's
`model-catalog.txt` is 9.5 GB, so there is no cheap smoke model.

### 6.2 Existing ggml-org MXFP4 GGUF: FAIL (converter refuses it)

File: `~/llm/models/ggml-org__NemoChonk-Nano-95B-A7B-Preview-GGUF/NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf`,
53,382,640,032 bytes, byte-identical in size to the current file in
ggml-org's repository (last changed 2026-12-19). Inspected with NInfer's own
reader (`tools.convert.sources.gguf.GGUFFile`) in an isolated venv
`~/llm/ninfer/venv-convert` (Python 3.12, numpy only); headers only, no
tensor data read.

| Item | Value |
|---|---|
| Architecture | `nemochonk`, 40 blocks, 512 experts, 10 used, latent 768, hidden 3072, vocab 262,144, 3 hyper-connections, context 1,048,576 |
| Tensors | 1,048: MXFP4 (type 39) 56 tensors / 44.62 GiB (routed experts), Q8_0 394 / 4.90 GiB, F32 518 / 0.17 GiB, **BF16 80** |
| BF16 tensors | `blk.N.hc_attn_mix.weight` and `blk.N.hc_ffn_mix.weight` (3 × 3, the residual streams' retention) |
| MTP block | not in this file (separate `mtp-…-MXFP4.gguf`, 3.53 GB, in the same repo) |

Converter (`tools/convert/mistral5.py`, recipe `mistral5_gguf`):

- Supports this architecture and MXFP4: the experts are copied "block for
  block" as `gguf_mxfp4` (no dequantise/requantise); some BF16 matrices are
  re-encoded to the engine's 12-bit form; it also needs the release's
  `params.json` and `tekken.json` (weights not read) and an MTP GGUF for MTP.
- But in `gguf_text()` it **raises** when `hc_*_mix` is BF16: *"an early
  llama.cpp conversion, which rounds the streams' retention to BF16. Take a
  GGUF that stores it in F32"*. Our file is that case, so conversion stops
  before any output. A trial conversion was not run because the code path is
  explicit and it would also need `params.json`/`tekken.json` downloaded.
- Patching the check would change the model's numerics: not done.
- Peak RAM / temporary disk were therefore not measured; the output would
  have been roughly the GGUF's size (~54–58 GB) plus the MTP block.

### 6.3 Consequence

Step 3 (inference test) is not started: it requires both checks to pass.
The remaining route is NInfer's own artifact from the catalog:
`WaveCut/NemoChonk-Nano-95B-A7B-Preview-MXFP4-NInfer-all`, file
`NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer`,
**61,109,582,336 bytes (56.9 GiB)**, SHA-256 `338618b4…4792`, includes the
MTP block. Disk: 224 GB free. Needs approval.

Planned first run once approved (4K context, host experts, memory guard):

```bash
cd ~/llm/ninfer/pkg/ninfer-linux-x64-cuda13.4-sm75-80-86-89-120a-9fc22c823b7b
./ninfer ~/llm/models/NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer \
  --expert-residency host --max-context 4096 --reasoning-effort low \
  --max-new 80 --temperature 0 --prompt 'What is the capital of France? Reply with only the city name.'
```

then `ninfer-serve` on 127.0.0.1:8082 with `--max-context 4096`, with and
without `--spec mtp`, measured with `scripts/bench_speed.py`, `nvidia-smi`
(VRAM, utilisation, PCIe rx/tx via `nvidia-smi dmon -s ut`), WSL RSS and
Windows free RAM, against the llama.cpp baseline of 2026-12-21.

## 7. Controlled experiment (approved 2026-12-26)

### 7.1 Method

**Model provenance.** `WaveCut/NemoChonk-Nano-95B-A7B-Preview-MXFP4-NInfer-all`,
repository revision `42599cd29695a7633f5e2bbd416a6aac703db790` (last modified
2026-12-24), file `NemoChonk-Nano-95B-A7B-Preview-MXFP4-ninferall-v4.ninfer`,
61,109,582,336 bytes, SHA-256 checked against NInfer's `model-catalog.txt`
(release 2026-12-26.14) and the Hugging Face LFS record
(`scripts/download_ninfer_nano.sh`: resumable, 40 MB/s cap to spare the
Ethernet link, page cache dropped while writing). The llama.cpp GGUF is kept
unchanged for comparison.

**Engines.**
- NInfer-all 2026-12-26.14 (`9fc22c8`), prebuilt CUDA 13.4 / sm_120a package,
  `scripts/run_ninfer_server.sh`: experts in pinned host RAM, fixed GPU expert
  cache (`--expert-cache-mib`), `--host-cache-mib 1024` (caps the pinned host
  prompt cache, 8 GiB by default), one request at a time.
- llama.cpp b13559 (CUDA 12.8 build), `scripts/run_nano_server.sh`, unchanged
  from 2026-12-21 (`-cmoe --moe-cache-fit`, q8_0 KV, `--cache-ram 2048`,
  `GGML_CUDA_MMQ_PREC=q8`), plus one run at llama.cpp's default MMQ precision.

**Common request settings.** Temperature 0 (greedy), seed 1, reasoning
effort "high" (the llama.cpp template's default and the 2026-12-21
baseline), NInfer `--thinking-answer-reserve 0` (llama.cpp has no answer
reserve). At least 3 repetitions per configuration; medians and min–max
reported.

**What is measured** (`scripts/bench_speed.py`, `scripts/sci_tasks.py`,
`scripts/memguard.sh`): load time; time to first token (reasoning included)
and to first answer token; prompt tok/s; generation tok/s from the client's
stream, `(completion_tokens − 1) / (last chunk − first chunk)`, identical for
both engines; NInfer `/stats` before and after each request (speculative
acceptance); GPU memory, utilisation and power (0.2 s); PCIe rx/tx
(`nvidia-smi dmon -s t`, 1 s); WSL disk reads/writes (`/proc/diskstats`);
server RSS and storage reads; WSL swap; Windows free RAM (5 s).
**Guard:** SIGTERM to the server alone if Windows free RAM < 3 GB, WSL
available < 2 GB or swap > 1 GB.

**Prompts.** Speed: the seeded word-list prompts of 2026-12-21 (64 words ≈
111 tokens up to 22,000 words ≈ 29.5K tokens), 256 generated tokens. Quality:
the same prompts on both engines:
- `sci_tasks.py`, seven new self-contained tasks (synthetic code, no
  proprietary sources): Fortran Thomas solver (compiled with gfortran
  `-fcheck=bounds`, residual check), Fortran water-conservation bug fix
  (column water drift and match to a reference), Fortran out-of-bounds line,
  Python bucket-model leak (daily budget residual and match to a reference),
  Python conservative upwind advection (mass drift and match), two numerical
  reasoning questions with a one-decimal answer. Validators were checked
  against correct and deliberately wrong answers before use. These tasks did
  not exist on 2026-12-21 (the earlier plan listed them as "not started"),
  so llama.cpp is re-run on them here.
- the ecLand agent benchmark (`scripts/benchmark_ollama_agent.py`, 7 tasks ×
  2 modes × 3 repeats, temperature 0.3 as on 2026-12-21).
- perplexity on identical local texts (`scripts/ppl_compare.sh`: MacTips
  docs, Python stdlib source, ecLand Fortran; window 2048, stride 1024).

**Separating the causes.**
- *MTP*: NInfer with and without MTP, same weights and engine. With greedy
  decoding MTP should not change the output; identical outputs are checked.
- *Engine*: NInfer without MTP vs llama.cpp. The routed experts (44.6 GiB)
  are MXFP4 in both files, so speed differences are mostly the engine; the dense weights differ (GGUF Q8_0, NInfer's own
  encodings) and the residual-stream retention is BF16 in the GGUF, F32 in
  NInfer's source.
- *Precision*: engine and precision cannot be fully separated, because each
  engine reads only its own file. Two bounds: llama.cpp's own MMQ precision
  switch (q8 vs default) shows how much a pure arithmetic change moves
  quality inside one engine; perplexity on identical text compares the two
  weight sets with the same tokens.

### 7.2 Memory: what the guard found (measured)

Windows' free RAM, not WSL's, is the binding limit. Windows free stays about
9 GB below WSL's available memory (Windows' own use plus its memory
compression, which held 17 GB at 13:36), and WSL returns a stopped server's
memory to Windows only over a minute or more (12 GB free right after a stop,
43 GB a minute later). The guard stopped six runs; none reached exhaustion:

| Time | Run | Windows free at stop | Cause | Fix |
|---|---|---:|---|---|
| 13:32 | NInfer load | 2.5 GB | file page cache beside the pinned copy | drop the model file's page cache during load |
| 13:35 | NInfer MTP, 2.4K prompt | 2.4 GB | 5.9 GB of experts held as unlockable copies; swap started | `--expert-locked-mib 0`, `--host-cache-mib 256` ("-lm" runs) |
| 13:58 | NInfer load | 1.9 GB | started before Windows had recovered (26 GB free) | wait for ≥ 45 GB free before each start |
| 14:09 | llama.cpp load (`-lm dio`, 46.5 GiB pinned) | 2.6 GB | pinned experts | — |
| 14:37 | llama.cpp `-lm mmap` | 1.5 GB | mapped pages refill WSL; WSL itself had 11 GB available, so Linux never evicts them | per-process cap (user-approved): `systemd-run --user --scope -p MemoryMax=44G -p MemorySwapMax=0` |
| 17:09 | llama.cpp capped, default MMQ | 1.0 GB | started at 9.7 GB free: the 5-min start wait expired and the script started anyway | start wait made strict (15 min, refuse below 45 GB) |
| 17:10 | llama.cpp capped, default MMQ (retry) | 1.0 GB | started at 48.7 GB free; read 67 GB from disk in 30 s re-faulting evicted experts. Pages Linux evicts inside the cap are not returned to Windows fast enough | stopped (two-attempt rule) |
| 15:22 | ninfer-perplexity ×3 | 2.1–1.5 GB | script lacked the two fixes above | fixes added |

The capped q8 run completed, with Windows free down to 3.7 GB; the
default-MMQ run failed twice. **Conclusion: llama.cpp b13559 cannot run
this model on RTXG inside the 3 GB Windows guard** in any load mode tried
(`dio` pinned, `mmap`, `mmap` + 44 GB cap). NInfer can, because it keeps
one copy of the experts in its own memory (RSS 43.8 GiB) and reads no
file pages after loading.

With the fixes, every NInfer run held: Windows free ≥ 3.3 GB at 4K and
≥ 5.0–6.3 GB in the context ladder and task runs, WSL available ≥ 12.4 GB,
no new swap. The low-memory setting ("-lm") costs ~6 % speed (45.5 → 42.0
tok/s, CUDA graphs on, 4K) and lowers server RSS from 48.0 to 43.8 GiB.

### 7.3 Speed (median of 3, min–max in `results/ninfer/summary.md`)

Generation tok/s from the client stream; all at temperature 0, 256 tokens.

**4K context, factor by factor** (expert cache auto ≈ 4.9 GiB, "-lm" memory settings):

| CUDA graphs | MTP drafts | 123-token prompt | 2.4K prompt | GPU util | MTP acceptance |
|---|---|---:|---:|---:|---:|
| off | none | 33.5 | 34.4 | 82–86 % | — |
| on | none | 42.0 | 41.7 | 99 % | — |
| off | 1 | 42.5 | 38.3 | 81 % | 70 / 61 % |
| off | 2 | 42.5 | 39.0 | 82 % | 54 / 48 % |
| off | 3 | 39.9 | 35.3 | 81 % | 41 / 34 % |
| off | adaptive (≤ 3) | 40.2 | 38.7 | 80 % | 52 / 48 % |
| **on** | **1** | **50.0** | **49.7** | 99 % | 66 / 61 % |
| on | 2 | 50.2 | 48.8 | 99 % | 57 / 45 % |

Mistral 5 accepts at most 3 MTP drafts (NInfer refuses 4). CUDA graphs are
off by default for host experts under WDDM/WSL2; forcing them on
(`--cuda-graph`) changed no output (§7.4).

**Expert cache** (no graphs, no MTP, default memory): 1 GiB 33.5 / 32.3,
2 GiB 34.3 / 33.6, 4 GiB 35.1 / 35.2, auto (4.9 GiB, shrinks with context)
36.1 / 35.2 tok/s; GPU memory 12.3 → 15.8 GB. Small effect: misses are
served at ~6–7 GB/s over PCIe (rx mean) and by 8 CPU threads (2–21 % of
routes).

**Context ladder** (graphs on, "-lm"), TTFT / prompt tok/s / generation tok/s:

| Prompt tokens | No MTP | MTP 1 |
|---:|---|---|
| 123 | 1.8 s / 71 / 42 | 1.8 s / 70 / 52 |
| 3,547 | 2.9 s / 1,243 / 42 | 3.1 s / 1,194 / 50–53 |
| 6,969 | 3.3 s / 2,150 / 43 | 3.4 s / 2,100 / 50–52 |
| 13,938 | 5.6 s / 2,531 / 45 | 5.7 s / 2,513 / 51 |
| 25,520 | 9.9 s / 2,610 / 41 | 10.0 s / 2,585 / 50 |

**llama.cpp b13559, 2026-12-21** (same script, word counts 50 / 3,400 /
6,900 / 13,500; same tokenizer: 1.16 tokens per word in both engines):
111 tokens 2.2 s / 31.7; 3,992 tokens 5.4 s / 793 / 34.2; 7,989 tokens
8.1 s / 1,010 / 36.2; 15,623 tokens 16.2 s / 1,000 / 30.2. A same-prompt
re-run today was stopped by the guard (§7.2).

Engine vs MTP: with neither graphs nor MTP NInfer decodes at llama.cpp's
speed (33–35 vs 30–36 tok/s) but reads long prompts ~2.5× faster
(2,500 vs 1,000 tok/s). The decode gain comes from CUDA graphs (+23 %) and
MTP (+15–27 %), together +46 %.

### 7.4 Quality

**Scientific tasks** (`sci_tasks.py`, 16K context, 3 repeats, greedy):

| Config | Pass | Sum of 7 tasks per repeat | Median s/task | Gen tok/s |
|---|---:|---:|---:|---:|
| NInfer, no graphs, no MTP | 21/21 | 181 s | 27 | 34.8 |
| NInfer, graphs | 21/21 | 145 s | 21 | 43.9 |
| NInfer, graphs + MTP 1 | 21/21 | 128 s | 19 | 56.2 |
| llama.cpp b13559, q8 MMQ, `-lm mmap`, 44 GB cap | 20/21 | 534 s | 86 | 13.2 ² |
| llama.cpp b13559, default MMQ | not obtainable (§7.2) | | | |

² Slowed by the memory cap (experts re-read from disk); not llama.cpp's
speed, which is 30–36 tok/s uncapped (§7.3).

All 63 NInfer answers are **identical, token for token**, across the three
configurations and the three repeats: CUDA graphs and MTP are lossless
here. One MTP repeat ran at 26.7 tok/s (python_upwind r1); the other two at
the normal rate. llama.cpp gave the same answer as NInfer on 4 of the 7 tasks. Its only
failure is fortran_thomas r2: `real(8), dimension(n), allocatable ::
cprime`, which gfortran rejects. On that task its three greedy repeats were
three different programs (r1, r3 pass with residual 2e-15), whereas
NInfer repeated itself exactly. One failure in 21 does not separate engine
from precision: the default-MMQ run that would have isolated llama.cpp's
q8 activation path, and the llama.cpp perplexity, could not be run (§7.2).

Every NInfer task passed every time, so these seven tasks do not
discriminate between engines or precisions (ceiling effect); harder tasks
are needed for that question.

**ecLand agent benchmark** (temperature 0.3, 16K, graphs + MTP 1):

| Engine | Mode | Six comparison tasks | With control | Median s/task |
|---|---|---:|---:|---:|
| NInfer | free | 16/18 | 19/21 | 17 |
| NInfer | fixed | 15/18 | 18/21 | 28 |
| llama.cpp (2026-12-21) | free | 15/18 | 18/21 | 24 |
| llama.cpp (2026-12-21) | fixed | 16/18 | 19/21 | 42 |

Failures are the escalation task only (asks a human 1/6 runs vs 1/6 on
llama.cpp); all other tasks 3/3 in both modes. Same accuracy within
run-to-run noise, 30–35 % less time per task.

**Perplexity** (window 2048, stride 1024; NInfer KV fp8): MacTips docs
4.84 (15,120 tokens), ecLand Fortran 2.52 (23,370), Python stdlib 2.02
(16,480). llama.cpp on the same texts could not be run within the guard (§7.2).

## 8. Verdict

Against the criteria of §1 (measured, 2026-12-26):

| Criterion | Target | NInfer, graphs + MTP 1 | llama.cpp b13559 |
|---|---|---|---|
| Speed | ≥ 15, preferred ≥ 30 tok/s | **50–55 tok/s** from 123 to 25,520 prompt tokens | 30–36 (2026-12-21) |
| Context | 8–16K | 32K configured; 25.5K prompt measured, TTFT 10 s | 16K measured, TTFT 16 s |
| Fits RTXG within the memory guard | — | yes, Windows ≥ 5 GB free | no (§7.2) |
| Scientific tasks | — | 21/21, deterministic | 20/21, repeats differ |
| ecLand agent tasks (6 × 3 × 2) | — | 31/36 | 31/36 |

What changed and why:

- **Engine.** Prompt reading ~2.5× faster; decode equal before graphs.
  The practical difference is memory: NInfer fits, llama.cpp does not.
- **CUDA graphs + MTP.** +46 % decode with identical output.
- **Precision.** NInfer's file keeps the hc_*_mix weights in F32 where the
  GGUF rounds them to BF16 (§6.2). We could not measure whether that
  improves scientific coding: the task suites are at their ceiling, and
  the llama.cpp comparisons that would isolate it could not run.

**Recommendation.** Use NInfer 2026-12-26.14 as the Mistral Nano backend
on RTXG, with `GRAPH=1 SPEC=mtp DRAFT=1 LOCKED=0 HOSTCACHE=256` and the
45 GB Windows start check; keep llama.cpp only for models NInfer lacks.
Nano is a practical local scientific coding agent on speed and stability;
its weak point is escalation (asks a human in 1 of 6 runs), and its
intelligence relative to newer models is the subject of
[../local-agentic-intelligence](../local-agentic-intelligence/LOCAL_AGENTIC_INTELLIGENCE.md).
