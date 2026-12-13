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
| Anemoi (models, inference, training) | not installed | install `anemoi-inference` in a new venv (small, pip) |
| Bris (MET Norway) | not verified | check repository, licence, checkpoint size before any download |
| Varda | not verified | identify repository and owner |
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
| 2 | Anemoi inference venv; run the smallest public checkpoint (candidate: ECMWF AIFS-Single; size to check before download) on RTXG, check GPU vs CPU fallback; time one 10-day global forecast | checkpoint download size |
| 3 | Regional: verify Bris / Varda availability; if public, one regional forecast at the coarsest resolution first (10 km), then 5 / 2.5 km until VRAM or RAM limits | checkpoint downloads |
| 4 | Same suites on the M3 (MPS / MLX); CUDA-vs-MPS operator coverage list; record CPU fallbacks | none |
| 5 | WRF CONUS benchmark (OpenMP/MPI) on RTXG and M3 | installs |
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

