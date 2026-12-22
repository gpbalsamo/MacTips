# 12 — Scientific AI and Earth-system workstation: audit and roadmap

This page extends MacTips from "an AI-assistant node for ecLand" towards a
reproducible scientific AI environment covering physical models, AI weather
models and local LLMs on RTXG (Windows 11 + WSL2, RTX 5060 Ti), the M3 MacBook
and, prospectively, an M5 Max 128 GB MacBook Pro.

Every number on this page is labelled:

- **measured**: run on our hardware, with the command and date given;
- **published**: taken from a named external source, not reproduced here;
- **projection**: an engineering estimate, with its basis stated.

Projections never come from peak FLOPS or memory bandwidth alone.

## 1. Repository audit (December 2026)

What MacTips already provides, and what it doesn't yet have:

| Area | Exists | Where | Gap |
|------|--------|-------|-----|
| Mac setup, Python stack | yes | docs 01–02, `scripts/bootstrap_mac.sh`, `check_science_stack.sh` | no WSL2 install script; GRIB/Zarr/Dask stack not checked |
| ecLand build and tests | yes | docs 03, 11; `scripts/check_ecland_build.sh` | timings recorded in prose, not in a machine-readable result file |
| Local LLM serving | yes | doc 04 (Ollama), doc 11 §8 (Strata) | no llama.cpp or MLX-LM measurements |
| LLM agent benchmark | yes | `scripts/benchmark_ollama_agent.py`, 7 ecLand tasks, free/fixed modes, `--openai-url` | no multi-file edit, compile or numerical-conservation tasks |
| Guarded agent | yes | `scripts/guarded_agent.py`, AGENTS.md | none for this phase |
| Hardware profiles | yes | doc 10 | prospective M5 Max not yet assessed from measurements |
| GPU health check | yes | doc 11 §7 | none |
| AI weather models (Anemoi, Bris, …) | **no** | none | nothing installed (see §3) |
| Physical NWP (WRF, IFS variants) | **no** | none | nothing installed |
| Unified benchmark results and dashboard | **no** | results are spread over `~/agent_runs/benchmarks/*.jsonl` and doc tables | needs one result schema |

Related repositories on RTXG (outside MacTips, source of truth for their own
science): `~/ecland` (fork), `~/ecland-base` (upstream 87021f4, reference),
`~/ailand_v1` (AI-Land code, no trained checkpoint present), `~/airiver_v1`
(Anemoi-based river model plan; `requirements-anemoi.txt` not installed),
`~/ifs-{land,lake,river,flood}bench`, several site/regional ecLand set-ups,
and `~/fiab-*` (Forecast-in-a-Box experiments; the `fiab-live` venv has
earthkit-data and eccodes but no torch or anemoi).

## 2. Hardware inventory

### RTXG (measured 2026-12-13 unless stated)

| Item | Value |
|------|-------|
| CPU | Intel Core Ultra 5 225F, 10 cores |
| RAM | 64 GB DDR5 (2 × 32 GB); WSL limit 56 GB (`free`: 54 GiB) |
| GPU | RTX 5060 Ti 16 GB, driver 616.56, PCIe Gen 4 ×8, 0 replays |
| Disk (WSL) | 1 TB virtual disk, 602 GB free; `C:` 666 GB free |
| External 4 TB SSD | **not visible inside WSL** (not mounted; to check from Windows) |
| Toolchain | gfortran, OpenMPI (`mpirun`), cmake, Python 3.12.3 |
| CUDA in Python | `~/venvs/cuda`: torch 2.14.0+cu130, CUDA available |
| CUDA toolkit (`nvcc`) | not installed (needed for a llama.cpp CUDA build) |
| Earth-system Python | xarray 2026.9.0, netCDF4 (ecland_venv); eccodes 2.50, earthkit-data 1.3.1 (fiab-live); **no dask, zarr, cfgrib, onnxruntime, anemoi, torch_geometric** |
| Performance baseline | doc 11 §7, measured 2026-12-04: PCIe 13.1/14.3 GB/s, VRAM copy 378 GB/s, FP16 ~49 TFLOPS, STREAM 68 GB/s at DDR5-5600 (78 GB/s at 6400) |

Open hardware items: XMP (DDR5-6400) re-enable and MemTest86, PCIe link-state
power management off, WHEA recount (doc 11 §7).

### M3 MacBook Pro, 16 GB

Profile A in doc 10. Not re-measured in this phase; the same benchmark
scripts will be run on it (§5).

### M5 Max MacBook Pro, 128 GB (prospective)

No measurements. Assessed only after RTXG and M3 baselines exist (§5, phase 4).

## 3. Software to investigate: verification status

Nothing below may be called "available" until its repository, licence and
checkpoint have been checked. Status at the time of writing:

| Item | Status | Next step |
|------|--------|-----------|
| ecLand | **measured**: builds and passes the reference suite (§6) | keep as the physical baseline |
| CaMa-Flood | exercised through ecLand's `ifsbench_2d_gl_t21_cmf` test (§6) | standalone build later |
| AI-Land | code in `~/ailand_v1`; no checkpoint on disk | find a published checkpoint or train small (needs approval) |
| Anemoi (models, inference, training) | known to run (user); not installed on RTXG | installed only as needed by Bris/Varda (phase 3) |
| Bris (MET Norway) | **verified 2026-12-13**: Hugging Face `met-no/bris-forecaster` (Apache-2.0, not gated; inference checkpoint 1.45 GB, training 3.29 GB) and `met-no/bris-forecaster-pretrained`; code `github.com/metno/bris-inference` (public, Apache-2.0). Global N320 + 2.5 km MEPS (Nordic) cutout, 54 h lead time. Input datasets are **not** published with it, and the model card says the Anemoi-Inference config "will be added once that interface is finalized" | known to run on RTXG: California Bris (CA-BRIS) runs daily there, see §9; no separate test needed |
| Varda (MeteoSwiss) | **verified 2026-12-13**: Hugging Face `MeteoSwiss/Varda-single-1.0` (CC BY 4.0, not gated; forecaster 1.48 GB + temporal downscaler 1.47 GB), paper arXiv:2610.01835. Stretched grid: global 31 km refined to 1 km over Switzerland; runs with anemoi-inference from MeteoSwiss and ECMWF **open data**, with an end-to-end notebook. Model card: needs **about 30 GB of GPU memory** and 14 GB RAM per GPU; a 16 GB T4 runs out of memory | does not fit RTXG's 16 GB as published; try only with anemoi-inference memory reduction (chunking), or on a larger-memory machine |
| PMAP-IFS | not verified | identify repository and licence |
| WRF | not installed | apt/Spack build in WSL; CONUS 12 km benchmark case |
| llama.cpp (incl. MoE cache) | source checked, not built | needs CUDA toolkit (system-wide: ask first) |
| MLX-LM | Mac only | run on the M3 |
| Colibri, Larder, Edge0 | not verified | confirm these projects exist and what they are |
| Bonsai 2.5 | removed 2026-12-13 (agent benchmark stopped at 9/42 runs) | none |

## 4. Benchmark framework design

Reuse rather than replace: existing tools keep their own output, and
`scripts/collect_results.py` maps every result onto one record format, so
ecLand, AI-weather and LLM results can share one table and, later, one
dashboard. One JSON object per line:

```json
{"suite": "ecland-ctest", "case": "ecland_ifsbench_v1_EU_default_dp",
 "host": "rtxg", "date": "2026-12-13", "date_source": "given",
 "config": {"commit": "87021f4", "note": "DDR5-5600 (XMP off)"},
 "wall_s": 99.37, "result": "PASS", "metrics": {},
 "validator": "ctest comparison with the shipped control files at the tests' own tolerances",
 "source": "ecland_ctest_rtxg_20261213.ctest.log"}
```

| Field | Meaning |
|-------|---------|
| `suite` | `ecland-ctest`, `llm-speed`, `llm-agent`; new suites add their own name |
| `case` | test, task or prompt |
| `config` | settings that define the run (model, mode, commit, …) |
| `wall_s` | wall-clock seconds, or `null` |
| `result` | `PASS`, `FAIL`, `NOT_RUN`, or `MEASURE` for a measurement with no pass/fail |
| `metrics` | measured numbers only, e.g. `peak_rss_mb`, `cpu_util_pct`, `io_read_mb`, `io_write_mb`, `gen_tok_s`; later `gpu_peak_mb`, `energy_j`, `forecast_h_per_s` |
| `date_source` | `given`, or `file mtime` for older files that did not record a date |

- `result` always comes from a deterministic validator (ctest control files,
  reference-forecast scores, the LLM harness validators), never from a model.
- A value that was not measured is left out; nothing is estimated in place.
- Figures measured for a whole run (e.g. `/usr/bin/time -v` around all of
  ctest) go into one `(whole run)` record, not onto the individual tests.
- GPU use is recorded from `nvidia-smi` sampling (RTXG) or `powermetrics`
  (Mac), so silent CPU fallback shows as near-zero GPU memory and utilisation.
- For AI weather models: simulated forecast hours per wall-clock second,
  maximum domain that fits, and scores against a stored reference run.
- For LLMs, the existing fields: prompt tok/s, generation tok/s, load time,
  CPU/GPU split, task pass rate and time per task.

## 5. Roadmap

Ordered by what can be done without large downloads or system-wide installs.

| Phase | Work | Needs approval for |
|-------|------|--------------------|
| 0 | **Done 2026-12-13**: ecLand reference suite timed (§6). Still open: qwen3.6:35b once its download completes | none |
| 1 | **Done 2026-12-13** (§7): shared result format + `scripts/collect_results.py`; `scripts/bootstrap_wsl.sh` mirroring `bootstrap_mac.sh` | none |
| 2 | **Skipped 2026-12-13**: Anemoi is already known to run (user decision); no separate Anemoi baseline on RTXG | none |
| 3 | **Done 2026-12-14**: Varda does not fit 16 GB (§8); Bris known to run (CA-BRIS, §9). Remaining: the 10 / 5 / 2.5 km domain-size series | checkpoint downloads |
| 4 | Same suites on the M3 (MPS / MLX); CUDA-vs-MPS operator coverage list; record CPU fallbacks | none |
| 5 | **WRF done 2026-12-15** on RTXG: 1 km around San Francisco, 6 h, compared with CA-BRIS (§10). In progress: pmap-ifs (§11), MPAS 3 km on CPU and GPU (§12). Remaining: M3 | installs |
| 6 | LLM scientific-coding tasks: multi-file Fortran edit + build + ctest, xarray/GRIB workflow, conservation check, using the guarded-agent pattern | none |
| 7 | Dashboard artifact from the shared results; M5 Max procurement note with measured / published / projection columns; HPC hand-off strategy | none |

Procurement (phase 7) is written last, because it must rest on phases 0–6.

## 6. First benchmark: ecLand reference suite on RTXG

**Measured 2026-12-13**, `~/ecland-base` at upstream `87021f4`, WSL2 56 GB,
RAM at DDR5-5600 (XMP off), `HWLOC_COMPONENTS=-gl`, command:

```bash
cd ~/ecland-base/build
/usr/bin/time -v ctest -R 'ecland_test_insitu_US-Ha1_1991-1996_dp|ecland_test_2D_EU-001_20220101-20220102_dp|ecland_ifsbench' --timeout 1800
```

**Result: 9/9 PASS** against the shipped control files at the tests' own
tolerances (`v1_EU_forward` is disabled upstream).

| Test | Wall time (s) | 2026-09-30 (16 GB host) |
|------|--------------:|------------------------:|
| `test_insitu_US-Ha1_1991-1996` | 66.1 | 73 |
| `test_2D_EU-001_20220101-20220102` | 102.3 | 110 |
| `ifsbench_v1_EU_default` | 99.4 | — |
| `ifsbench_v1_EU_multiprocess` | 52.3 | — |
| `ifsbench_v1_EU_multithread` | 98.2 | — |
| `ifsbench_v1_EU_multiprocess_thread` | 53.0 | — |
| `ifsbench_v1_EU_centered` | 102.8 | — |
| `ifsbench_2d_gl_t21_cmf` (with CaMa-Flood) | 37.2 | — |
| `ifsbench_2d_gl_t21_nocmf` | 5.5 | — |
| **Total** (ctest) | 616.6 | — |

Whole run: 10 min 53 s elapsed, 122 % CPU on average (mostly one core
busy), largest process 0.41 GB resident, about 0.43 GB read and 0.35 GB
written (`/usr/bin/time -v` block counts × 512 B). No GPU use: ecLand is a
CPU Fortran code.

What this shows:

- The node is still valid after the GPU repair and RAM upgrade, so later
  failures on the fork are code differences, not node faults.
- On this test case, multi-process MPI halves the time (99 → 52 s);
  multi-threading alone gives nothing (99 → 98 s).
- In the T21 global test, CaMa-Flood accounts for about 32 of the 37 s
  (cmf vs nocmf), so river routing, not land physics, dominates at this
  resolution.
- The two site/2D tests are 7–10 % faster than on 2026-09-30. Several things
  changed between the runs (RAM, WSL memory limit, repair), so this is not
  attributed to any one of them.

Raw results: `~/agent_runs/benchmarks/physical/ecland_ctest_rtxg_20261213.jsonl`
(records in the §4 format, generated from the ctest and `time -v` logs kept
beside it).

## 7. Phase 1: shared results and WSL2 set-up check

### Collecting results

```bash
# a timed ctest run → records
/usr/bin/time -v ctest -R '<tests>' > ctest.log 2> time.log
python3 scripts/collect_results.py ctest ctest.log --time-log time.log \
    --commit "$(git -C .. rev-parse --short HEAD)" --note "what was special" > ecland.jsonl

# any mix of result files → one table per suite (markdown, csv or jsonl)
python3 scripts/collect_results.py table ecland.jsonl ollama_speed_*.jsonl v6_qwen38.jsonl --strict
```

`table` recognises three inputs without changing the tools that wrote them:
records already in the §4 format, agent runs from
`benchmark_ollama_agent.py`, and speed records from the Ollama speed sweep.
Unrecognised lines are listed on stderr, and `--strict` makes them an error,
so nothing is dropped silently. Tests: `python3 -m unittest
scripts/test_collect_results.py`.

On RTXG the existing results (ecLand suite, the 2026-12-05 speed sweep, agent
runs v4–v7) give 495 records, 0 unrecognised. The agent table agrees with
[04](04-local-llm-with-ollama.md) once the task count is allowed for: the
v6/v7 runs include the later seventh task (`routine_action`), so for example
qwen3.8:27b shows 20/21 per mode here and 17 of 18 per mode in doc 04,
whose tables leave that task out (it scored 3/3 on it).

### Checking a WSL2 node

```bash
./scripts/bootstrap_wsl.sh            # read-only; exit 1 if a required item is missing
./scripts/bootstrap_wsl.sh --install  # shows the apt-get command, asks, then runs it
```

It checks WSL itself, systemd, mirrored networking, `HWLOC_COMPONENTS=-gl`,
the GPU and its PCIe link width, the apt packages of
[11](11-rtx-linux-node.md) §3 and whether Ollama listens on loopback only.
It installs apt packages only, after a typed `yes`, and never edits
`.wslconfig`, `/etc/wsl.conf`, shell start-up files, drivers or Ollama: those
are reported with the fix. On RTXG every item passes.

## 8. Phase 3: Varda-single-1.0 on RTXG (in progress)

Set-up (2026-12-13), outside the repository in `~/varda`:

- Model repository from Hugging Face `MeteoSwiss/Varda-single-1.0`
  (2.8 GB, 3 min).
- Forecaster environment built with `uv sync` from the model's own
  `pyproject.toml`, with one change: the PyTorch index `cu124` replaced by
  `cu130`, because CUDA 12.4 builds do not support the RTX 50 series
  (compute capability 12.0). Result: torch 2.10.0+cu130, anemoi-inference
  0.12.1.dev16, anemoi-models 0.13.1. The original file is kept as
  `pyproject.toml.orig`.
- The temporal downscaler pins different Anemoi versions and needs its own
  environment; not built yet.
- Run with the notebook's settings (`ANEMOI_INFERENCE_NUM_CHUNKS_MAPPER=16`,
  `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`) but **without**
  `runner.parallel.cluster.manual=1`: on one GPU the parallel runner fails
  ("Default process group has not been initialized"), and anemoi-inference
  still exits with status 0. Check the log, not the exit status.

**Measured** (1-day forecast from KENDA-CH1 2026-12-13 21 UTC, one RTX
5060 Ti, chunks: mapper 16, processor 1):

| Item | Value |
|------|-------|
| Peak GPU memory (whole card, incl. ~1 GB used by Windows) | 14,871 MiB of 16,311 |
| GPU busy (>50 % use) | 152 s, mean 108 W, peak 143 W |
| Fetching initial conditions (KENDA-CH1 + ECMWF open data) | ~7 min |
| Forecast completed | **no**: stalled on a network download (below) |

The model loaded and ran on the GPU within 16 GB, against the model card's
"about 30 GB of GPU memory" for the default set-up; chunking is what makes
the difference. This shows it can start on 16 GB, not that a full forecast
completes, and no output has been checked yet.

The run then hung: anemoi-inference fetches ECMWF open-data boundary fields
during the forecast, and one transfer stopped at 2.1 of 26 MB with the
connection left open and no timeout. ECMWF's server answered normally at
the same time. The same home-network stalls broke the qwen3.6:35b download
(phase 0). Next step: pre-fetch or cache all inputs before the run, so the
forecast itself does not depend on the network, then time a complete run
and check the output fields.

### Second attempt, 2026-12-14: inputs prefetched, forecast offline

`~/varda/varda_pinned.py` wraps anemoi-inference so the run no longer
depends on the network:

- `prefetch` builds the runner from the same config (without loading the
  model) and requests every input the forecast uses, filling the caches.
- The ECMWF open-data run is pinned (here 2026-12-13 12 UTC, saved in
  `pinned_ifs_run.txt`), because the plugin otherwise picks whatever run is
  latest at fetch time, and a newer run would change the requests.
- Every HTTP request gets a 30 s connect / 120 s read timeout, and input
  fetches are retried, so a stalled transfer fails and is retried instead
  of hanging.
- This checkpoint has no boundary forcings (no `output_mask`), and its
  time-dependent forcings are computed, so after the initial state nothing
  more is downloaded.

Prefetch: first pass 4 min 41 s with no stalls; second pass 2 min 13 s
with **0 downloads**, i.e. everything served from the cache. The 2 min is
local processing (KENDA model levels to pressure levels, on the CPU).

**6-hour forecast: failed, out of GPU memory.**

| Chunks (mapper / processor) | Peak GPU memory | Result |
|---|---|---|
| 16 / 1 | 15,980 of 16,311 MiB | `CUDA driver error: device not ready` in the first step |
| 64 / 4 | 15,945 of 16,311 MiB | same |

Both runs used no network (0 downloads) and wrote only the initial state
(step 0). The failure is in `GraphTransformerBaseBlock.run_node_dst_mlp`,
a per-node MLP that this anemoi-models version (0.13.1) applies to all
nodes at once; the inference chunking settings only split the attention and
the output projection. So more chunking cannot help, which matches the
model card's "about 30 GB of GPU memory". The earlier 14.9 GB peak was not
a successful forecast step.

### Third attempt, 2026-12-14: node-MLP chunking patch

Local patch to the installed anemoi-models (`layers/block.py`, original
kept as `block.py.orig`): `run_node_dst_mlp` / `run_node_src_mlp` process
the nodes in slices when `ANEMOI_INFERENCE_NUM_CHUNKS_NODE_MLP` > 1
(default 1 = unchanged). Checked on all 18 node-MLP layers of the Varda
checkpoint (200,000 random node vectors, 16 slices vs 1): **bit-for-bit
identical** output (`~/varda/test_node_mlp_patch.py`).

| Chunks (mapper / processor / node MLP) | Peak GPU memory | Failed in |
|---|---|---|
| 16 / 4 / 16 | 15,967 MiB | processor attention, `edges.index_select` (`apply_gt`) |
| 16 / 16 / 16 | 15,973 MiB | Triton graph-transformer kernel (`triton/gt.py`) |

The patch moved the failure past the node MLP, but memory then fills up
elsewhere: during the first forecast step GPU memory rises from about 3 GB
to the 16 GB limit within 2 seconds. The model already runs in mixed 16-bit
precision (checkpoint precision `16-mixed`), so lower precision has little
left to give.

**Conclusion (measured):** with anemoi-inference's chunking settings plus
an exact node-MLP chunking patch, Varda-single-1.0's forecaster does not
complete a step on a 16 GB GPU (RTX 5060 Ti, WSL2). This agrees with the
model card (about 30 GB). Going further on RTXG would mean deeper changes
(splitting the graph-attention edges into smaller pieces, or offloading
parts of the graph to CPU memory), each a larger modification of
third-party code. Varda is therefore a concrete memory benchmark for
phase 7: a machine needs at least ~30 GB of GPU or unified memory, such as
the prospective M5 Max with 128 GB (Apple-GPU support of this code,
including its Triton kernels, is untested).

## 9. Reference: California Bris (CA-BRIS) on RTXG

Bris is known to run on RTXG: a California Bris configuration (checkpoint
1.5 GB) produces daily 120-hour forecasts there, and its GPU feasibility
check (CP1, 2026-11, case 2026-11-17 00 UTC, 72 h) was measured and
validated against the same forecast produced on ECMWF's Atos HPC:

| Run | Settings | Time per 6 h step | 72 h total | PyTorch allocated / reserved | Result |
|---|---|---|---|---|---|
| Atos A100 | production | — | 298 s (job incl. I/O) | — | reference |
| RTXG | defaults | 38.7 s, then 95.3 s | 1138 s | 13.83 / 19.96 GiB | ok, spills into shared system memory |
| RTXG | `ANEMOI_INFERENCE_NUM_CHUNKS=16` | 90.5 s | 1084 s | 12.06 / 16.75 GiB | ok, still spills |
| RTXG | `expandable_segments` only | 4.2 s | aborted at step 3 | 13.83 / 15.11 GiB | CUDA "device not ready" |
| RTXG | chunks 16 + `expandable_segments` | 8.1 s | 129–136 s | 12.05 / 13.33 GiB | ok, bit-identical on repeat |

With chunks 16 + `expandable_segments`: peak GPU memory 14,166 of 16,311 MiB,
79–82 W. Against Atos at +72 h (35 fields × 13 lead times): RMSE 2 m
temperature 0.0040 K, 10 m wind 0.0040 m/s, mean sea-level pressure 0.37 Pa;
lowest spatial correlation 0.9977.

What the two models show together:

- On WSL2, running out of GPU memory with `expandable_segments` appears as
  `CUDA driver error: device not ready`, not as an out-of-memory error. Seen
  with both CA-BRIS (without chunking) and Varda.
- Without `expandable_segments`, the Windows driver lets the GPU spill into
  shared system memory: the run completes but about 8× slower. A run that
  "works" on WSL2 can still be far from GPU speed, so check memory use as
  well as success.
- CA-BRIS needs about 12 GiB of PyTorch memory with chunking and fits a 16 GB
  card with ~2 GB to spare; Varda's 1 km Alpine domain does not fit even with
  chunking plus the node-MLP patch (§8). A 16 GB GPU is therefore enough for
  Bris-class regional models but not for 1 km Varda-class ones.

## 10. Phase 5: WRF at 1 km around San Francisco (2026-12-14)

Aim: a physics-based counterpart to CA-BRIS (§9) on the same machine, for
the same case (2026-11-17 00 UTC), at 1 km, on a domain centred on San
Francisco, first at the size of the CA-BRIS regional domain and smaller if
that does not fit.

### Build (user space, no system packages)

| Item | Detail |
|------|--------|
| Sources | WRF v4.8.1 (release tarball, 0.2 GB), WPS v4.7.0 |
| Build system | the CMake build (`configure_new` / `compile_new`), which does not need `csh` (not installed, no sudo) |
| WRF | `configure_new -x -p "GNU (gfortran/gcc)" -- -DWRF_CORE=ARW -DWRF_NESTING=BASIC -DWRF_CASE=EM_REAL -DUSE_MPI=ON -DUSE_OPENMP=OFF`; gfortran/gcc 13.3, OpenMPI 4.1.6, NetCDF 4.9.2 from apt; **build 3 min 44 s** on 10 cores |
| WPS | `configure_new -x -p "gfortran" -- -DBUILD_EXTERNALS=ON -DWRF_ROOT=…`: uses its bundled JasPer 1.900.29 (its CMake rejects newer JasPer). Needed `-DCMAKE_C_FLAGS=-I<install>/grib2/include`, because the bundled JasPer's include path is not passed to the GRIB2 decoder |
| `link_grib.csh` | replaced by a few lines of Python (no csh) |
| Static data | `geog_high_res_mandatory` (2.8 GB download, 29 GB unpacked) |
| Forcing | GFS 0.25° from the NOAA archive on AWS, 2026-11-17 00 UTC, +0…+72 h every 6 h (13 × 0.5 GB) |

All downloads (9.5 GB) went through a resumable downloader that aborts a
transfer below 10 kB/s for 60 s and retries; none needed a retry tonight.

### Configuration

Single domain, Lambert conformal, centred 37.77 °N 122.42 °W, dx = 1 km,
45 levels, top 50 hPa, time step 6 s. Physics: Thompson microphysics,
RRTMG radiation every 10 min, MYJ boundary layer and surface layer, Noah
land surface, no cumulus scheme. A single 1 km domain driven directly by
0.25° GFS is a simplification suited to comparing compute cost; a forecast
set-up would normally nest (e.g. 9 → 3 → 1 km).

### Domain size versus memory (measured)

| Domain | Grid | Columns | Result |
|--------|------|--------:|--------|
| CA-BRIS footprint | 1201 × 1301 (1,200 × 1,300 km) | 1.56 M | **does not fit**: 56 GB RAM + 16 GB swap exhausted, killed during start-up (each of 10 MPI ranks ~6 GB) |
| reduced, centred on SF | 801 × 801 (800 × 800 km, ≈34–41.5 °N) | 0.64 M | fits: peak 34.5 GB, no swapping |

Pre-processing for the full domain: geogrid 10 s, ungrib 1 min 48 s,
metgrid 8 min 35 s, real.exe 5 min 7 s (10 ranks). For 801 × 801:
geogrid 8 s, metgrid 3 min 54 s, real.exe 1 min 25 s.

### Speed (801 × 801, 2-minute and 10-minute test runs)

| MPI ranks | Median s per 6 s step |
|----------:|----------------------:|
| 6 | 8.70 |
| 8 | **7.93** |
| 10 | 8.33 |

Radiation steps (every 10 min) take ~80 s. Ranks matter little, which
points to memory bandwidth as the limit (RAM still at DDR5-5600 with XMP
off). At 8 ranks WRF runs at about 0.7× real time: a 72-hour forecast on
this domain would take about 4 days of wall time, against 129–136 s of
forecast time (2 min 20–27 s wall) for CA-BRIS's 72 hours on the GPU.

At +0 h, WRF's initial state (from GFS) and CA-BRIS's (from IFS) agree
over the 95 % of WRF points inside the Bris domain: 2 m temperature mean
difference −0.20 K, RMS 1.29 K, correlation 0.970; 10 m wind speed RMS
1.08 m/s.

### The 6-hour forecast

**First attempt hung.** The first 6-hour run stopped advancing at +3 h
while writing its restart file (`restart_interval` defaulted to 3 h). The
restart file was 48 bytes; rank 0 sat in the netCDF-4 write while ranks
1–7 waited at `mediation_integrate.F:1257`. Nothing was printed and the
process did not exit, so it looked alive for 1.5 h. The run was stopped,
its +0…+3 h output kept (`d800/run6h_hung/`), and the run repeated with
`restart_interval = 100000` (no restart output). A watcher that flags a log
not updated for 20 minutes now runs beside every long job.

**Second attempt completed** (`SUCCESS COMPLETE WRF`), 2026-12-14
14:40 → 2026-12-15 00:12 UTC:

| Item | Value |
|------|------:|
| Steps | 3,600 × 6 s |
| Wall time | 9 h 33 min (0.63× real time) |
| Mean s per step | 9.5 (≈ 8 when alone; the last hour shared the CPU with a pmap-ifs build) |
| Peak memory | 34.2 GB, 239 MB swap |
| Output | about 760 MB per hourly file |

A 72-hour forecast at this cost would take about 4.8 days.

**+6 h against CA-BRIS** (both mapped to the WRF grid; 95 % of points
inside the Bris domain). Neither model is truth: WRF starts from GFS and
CA-BRIS from IFS, and neither was compared with observations.

| Field | WRF mean | CA-BRIS mean | WRF − Bris | RMS diff | Correlation |
|-------|---------:|-------------:|-----------:|---------:|------------:|
| 2 m temperature | 8.84 °C | 8.38 °C | +0.46 K | 1.12 K | 0.988 |
| 10 m wind speed | 4.83 m/s | 4.21 m/s | +0.62 m/s | 1.78 m/s | 0.834 |
| Mean sea-level pressure | 1019.1 hPa | 1019.4 hPa | −0.28 hPa | 0.62 hPa | 0.967 |
| 6 h precipitation | 0.47 mm | 0.87 mm | −0.39 mm | 1.29 mm | 0.663 |

WRF writes no sea-level pressure; it is reduced from surface pressure
with a standard formula, which is unreliable over high ground. The models
agree closely on temperature and pressure. WRF has stronger winds on
ridges and in gaps (resolved at 1 km, smoothed at 2.5 km). Precipitation
differs most: CA-BRIS has light rain over 82 % of the area, including
most of the ocean, while WRF has rain over 21 %, concentrated on the
Sierra's western slopes (maximum 24 mm against 11 mm). Both place the
main rain on the Sierra and south of the Bay. Which is closer to reality
needs rain-gauge or radar data.

Figures and scripts (outside the repository):
`~/wrf/case_sf1km/wrf_6h_maps.png` (WRF fields at +6 h,
`~/wrf/plot_wrf6h.py`), `~/wrf/case_sf1km/wrf_vs_bris_6h.png` (WRF |
CA-BRIS | difference for the four fields, `~/wrf/plot_wrf_vs_bris.py`),
`~/wrf/compare_bris.py` (the statistics).

### Reproducing the build

`scripts/build_wrf_wsl.sh PREFIX` repeats the build above in user space
(downloads WRF and WPS, builds both, checks the executables exist). It
passes `bash -n` but has **not yet been run from scratch**.

## 11. pmap-ifs on RTXG (2026-12-15)

pmap-ifs (ECMWF, Apache-2.0, version 0.1.0, private repository) is a
Python re-implementation of the IFS forecast model: global, hydrostatic,
with real spectral transforms, semi-Lagrangian dynamics and EC physics
(CLOUDSC, convection, turbulence) in GT4Py, validated against IFS. It has
no limited-area mode, so it cannot run the regional California case;
it is benchmarked on its own global cases.

The code was taken as a ZIP from the GitHub web page (the command-line
token was pending ECMWF approval) and lives in `~/pmap-ifs`, outside this
repository.

### CPU build

`make deps build` with gfortran/OpenMPI from apt. Four attempts:

1. The ZIP drops the executable bit, so the repository's scripts could not
   run; restored on the 63 files that start with `#!`.
2. A partial `deps/ectrans` left by attempt 1 was (correctly) refused by
   the repository's safety check; moved aside, not deleted.
3. `ectrans FAILED to find REQUIRED package LAPACK`: the OpenBLAS runtime
   was installed but not its development files.
4. After `sudo apt-get install libopenblas-dev` (run by the user): **build
   OK in 2 min** (`build OK`, `sl_kernels OK`, both transform precisions).

### Data-free test set (`make test-nodata`)

**13,572 passed, 13 failed, 840 skipped, 5 xfailed in 69 min** (one core).

| Failures | Cause |
|---------:|-------|
| 10 | `test_ecland_wave_roughness.py` imports `ecland_porting`, which comes only with `make physics-deps`; the data-free set does not skip without it |
| 3 | `test_ectrans4py_backward_compat.py` compares SHA-256 hashes of spectral-transform output with a reference keyed only by `Linux-x86_64`. That entry was most likely recorded with Intel compilers and MKL; RTXG builds with gfortran and OpenBLAS. Outputs agree to about 8 significant digits and differ in the last bits of single precision |

Neither points to wrong numerics. Tests and reference data were not
changed. The second is a portability gap to report to the maintainers
(key the reference by toolchain, or add a gfortran/OpenBLAS entry).

### GPU, stage 1

pmap-ifs's GPU path is documented for GH200 (`sm_90`), A100 (`sm_80`) and
MI250X, not consumer GPUs. Stage 1 puts the CLOUDSC microphysics on the GPU
through GT4Py `gt:gpu`, which needs `nvcc` and CuPy:

- NVIDIA HPC SDK 26.11 (CUDA 13.4) installed in `~/nvhpc` without sudo; a
  test kernel compiled for `sm_120` ran correctly on the RTX 5060 Ti.
- `cupy-cuda13x` 14.2 installed in `~/pmap-ifs/.venv`. Its installation
  silently downgraded NumPy 2.6.0rc1 → 2.5.5; the original version was
  restored so the environment matches the tested one.
- Environment for GPU runs: `~/pmap-runs/gpu_env.sh`.
- The backend-selection test passes (5/5).
- `make test-device` is strict (a skipped device test is an error) and
  stops at collection: 11 modules need stage-2 Kokkos `sl_kernels` or the
  full-physics packages. The 116 device tests that can run were started
  without the strict switch; the first CLOUDSC compile for `sm_120` was
  killed by the out-of-memory killer when an MPAS GPU test ran at the same
  time (§12), so that result must be repeated.
- The moist baroclinic case needs `ifs-inputs/tco079l137` (80 MB, on Atos).

### GPU, stage 1 results (2026-12-16 → 18)

The GPU build and tests of the cloud microphysics were completed on RTXG.
Results are in a private report, outside this public repository. No
tolerance or reference data was changed.

## 12. MPAS-Atmosphere 3 km over the CA-BRIS area (2026-12-15 → 18)

MPAS-Atmosphere 8.4.2 (NCAR), regional, 3 km, covering the CA-BRIS
footprint, same case and GFS input as WRF.

| Step | Detail | Time |
|------|--------|-----:|
| PnetCDF 1.15.1 | built from source (GNU and NVIDIA toolchains) in `~/mpas/libs` | ~2 min each |
| MPAS CPU build | `make gnu CORE=init_atmosphere` and `CORE=atmosphere`, `PRECISION=single` | 26 s + 59 s |
| Mesh | NCAR `x5.6488066` (15 → 3 km, 4.6 GB; the server throttles each connection to ~50 kB/s, so it was fetched in 16 parallel ranges); its 3 km region is uniform out to ~2,250 km from its centre | 1 h 15 min download |
| Rotation | `grid_rotate`, centre (0°, 0°) → (37.26° N, 119.74° W) | 26 s |
| Regional cut | MPAS-Limited-Area with the four CA-BRIS corners: **212,324 cells, 2.86–3.05 km**, 31.0–43.3° N, 127.3–112.2° W including the 7-row boundary zone | 35 s |
| Static fields | WRF's `WPS_GEOG`, with two changes: a 20-class copy of the MODIS land use (the WRF set has 21 classes, lake = 21, relabelled as water = 17), and Noah-MP and gravity-wave-drag static fields switched off (their datasets are not in the WRF set). Terrain 3,887 m max, 60 % land | 23 s |
| Initial and boundary conditions | from WRF's decoded GFS files; boundaries every 6 h to +72 h | 1 min + 2 min |
| Thompson tables | `build_tables` | 1 min 41 s |

Settings matched to WRF where MPAS allows: Thompson, RRTMG every 10 min,
Noah, no convection scheme, gravity-wave drag off; MYNN boundary layer
(MPAS has no MYJ); 55 levels, top 30 km; time step 18 s; no restart output.

Two failures on the way, both from missing static datasets: the first
stopped cleanly, the second (gravity-wave-drag statistics) leaked memory
while failing on every cell and was killed at 48 GB.

**CPU, 8 MPI ranks:** the 30-minute test ran 100 steps without error at
11.8 s per step (1.45× faster than real time, ~26 GB). The 6-hour run
finished without error: 1,200 steps at 11.64 s per step, 4 h 08 min.

### MPAS at +6 h against CA-BRIS and WRF

All three models on WRF's 1 km grid by nearest neighbour, 605,306 shared
points (95 % of the WRF domain). MPAS and WRF start from GFS, CA-BRIS from
IFS. No observations are used, so this shows how far the models differ, not
which is better.

Mean difference / RMS difference / correlation:

| Field | MPAS − CA-BRIS | MPAS − WRF | WRF − CA-BRIS |
|---|---|---|---|
| 2 m temperature (K) | −0.04 / 1.25 / 0.982 | −0.50 / 1.23 / 0.985 | +0.46 / 1.12 / 0.988 |
| 10 m wind speed (m/s) | +0.86 / 2.04 / 0.794 | +0.25 / 1.25 / 0.904 | +0.62 / 1.78 / 0.834 |
| Mean sea-level pressure (hPa) | −1.06 / 1.33 / 0.947 | −0.78 / 1.21 / 0.923 | −0.28 / 0.62 / 0.967 |
| 6 h precipitation (mm) | −0.34 / 1.32 / 0.690 | +0.05 / 0.84 / 0.873 | −0.39 / 1.29 / 0.663 |

| 6 h precipitation | MPAS | WRF | CA-BRIS |
|---|---:|---:|---:|
| Area with ≥ 0.1 mm | 18.0 % | 20.9 % | 82.3 % |
| Maximum | 22.7 mm | 24.4 mm | 11.3 mm |

- MPAS is closer to WRF than to CA-BRIS for wind and precipitation.
- The MPAS pressure difference is largest over high ground. The models
  reduce pressure to sea level differently (WRF's is approximated in the
  script), so part of it may come from the method; this was not separated.

Figure and script (outside the repository):
`~/mpas/case_ca3km/mpas_vs_bris_wrf_6h.png`, `~/mpas/plot_mpas_vs_bris_wrf.py`.

### MPAS on the GPU

**GPU build:** `make nvhpc CORE=atmosphere PRECISION=single OPENACC=true`
with `-gpu=cc120` (the default `cc70,cc80` does not cover the RTX 5060 Ti),
5 min 48 s. A first 1-rank test was killed for lack of system memory: one
rank holding the whole domain needs ~24 GB of host RAM (5.5 GB of GPU
memory used when it was killed), and the CPU run was holding ~26 GB.

**GPU run, alone (2026-12-18):** 1 rank, 1 h of forecast, 200 steps, no
errors. Peak 32 GB host RAM in use (27 GB by the model), 14.7 of 16 GB GPU
memory, mean GPU utilisation 16 %.

First hour of forecast, MPAS timers, seconds per step:

| | GPU build, 1 rank | CPU, 8 ranks |
|---|---:|---:|
| Whole step | **29.3** | **12.9** |
| Physics driver (CPU code in both) | 17.0 | 3.3 (6 h mean) |
| Microphysics (CPU code in both) | 5.8 | 1.5 (6 h mean) |
| Dynamics and transport | 1.4 + about 4.7 transfers and halo | about 6.1 (6 h mean) |

On these timers the GPU build is 2.3× slower; **corrected, about 2.6×** (see
the clock note below). MPAS 8.4.2 has
OpenACC compute regions in the dynamics only and none in the physics, so with
one rank all the physics runs on one CPU core (78 % of the step). The
dynamics kernels are about 4× faster than 8 CPU cores, but data transfers
take back that gain.

At +1 h the GPU and CPU fields agree closely. RMS differences: 0.003 K (2 m
temperature), 0.001 m/s (10 m wind components), 0.05 Pa (sea-level pressure),
5e-6 mm (rain). Largest at a single cell: 0.31 K, 0.19 m/s and 16 Pa. No
acceptance threshold is defined, so this is a description, not a pass.

**The timers above read short.** WSL's `CLOCK_MONOTONIC` was running up to 9 %
slow ([13 §6](13-rtxg-network-and-autostart.md), fixed 2026-12-18). By wall
clock the GPU run took 6,514 s against 6,002 s on MPAS's timer (8.5 %), and
the 6 h CPU run 14,901 s against 14,057 s (6 %).

**CPU reference with the clock fixed** (8 ranks, nothing else running, first
10 min of forecast, 34 steps): **12.33 s per step**; timer and wall clock
agree (441.8 s and 442.5 s).

| Same 34 steps, s per step | As reported | Corrected |
|---|---:|---:|
| CPU, clean run | 12.33 | 12.33 |
| CPU, 2026-12-15 | 12.65 | about 13.4 |
| GPU, 2026-12-18 | 29.27 | about 31.8 |

Corrected values scale each run by its average clock error. The 2026-12-15
run shared the machine with other jobs, which probably explains why it was
slower. GPU against the clean CPU run: 31.8 / 12.33 = about 2.6×. Each
figure is one run.

