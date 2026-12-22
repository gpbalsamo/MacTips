"""Kernel-only GEMM throughput on the RTX 5060 Ti for each precision and size.

Timing: CUDA events around a batch of back-to-back GEMMs on pre-allocated
device operands (no allocation or H2D in the timed region). Each (precision,
size) gets warm-up for >= 1 s, then REPEATS timed batches of ~0.25 s each.
TFLOPS = 2*M*N*K / t / 1e12. For 2:4 sparse kernels the same dense-equivalent
FLOP count is used ("effective" TFLOPS); the hardware does half the multiplies.
Telemetry (power, clocks, temperature) is averaged over the timed window.
"""
import argparse, json, subprocess, sys, time, os
import torch
from torch.profiler import profile, ProfilerActivity
sys.path.insert(0, os.path.dirname(__file__))
from telemetry import Telemetry

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--sizes", default="2048,4096,8192,16384")
ap.add_argument("--precs", default="fp64,fp32,tf32,fp16,fp16acc16,bf16,int8,fp8,nvfp4,sp_fp16,sp_bf16,sp_fp8,sp_nvfp4")
ap.add_argument("--repeats", type=int, default=7)
ap.add_argument("--batch-seconds", type=float, default=0.25)
ap.add_argument("--max-gemm-seconds", type=float, default=4.0, help="skip sizes where one GEMM would exceed this")
ap.add_argument("--sparse-bin", default=os.path.join(os.path.dirname(__file__), "..", "build", "sparse_lt_bench"))
args = ap.parse_args()

dev = "cuda"
torch.manual_seed(0)
torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
torch.set_float32_matmul_precision("highest")
tel = Telemetry(args.out.replace(".jsonl", "_telemetry.csv"))
outf = open(args.out, "w")

def swz(sc):  # cuBLAS/CUTLASS 128x4 swizzled block-scale layout
    r, c = sc.shape; rb, cb = -(-r // 128), -(-c // 4)
    p = torch.zeros(rb * 128, cb * 4, dtype=sc.dtype, device=sc.device); p[:r, :c] = sc
    return p.view(rb, 128, cb, 4).permute(0, 2, 1, 3).reshape(-1, 4, 32, 4).transpose(1, 2).reshape(-1, 32, 16).flatten()

def mask24(x):
    v = x.view(-1, 4); idx = v.abs().argsort(-1)[:, :2]; v.scatter_(1, idx, 0); return x

def make(prec, n):
    """Return a zero-arg callable doing one GEMM of n x n x n, operands pre-built."""
    if prec in ("fp64", "fp32", "tf32", "fp16", "fp16acc16", "bf16"):
        dt = {"fp64": torch.float64, "fp32": torch.float32, "tf32": torch.float32, "fp16": torch.float16, "fp16acc16": torch.float16, "bf16": torch.bfloat16}[prec]
        a = torch.randn(n, n, device=dev, dtype=dt); b = torch.randn(n, n, device=dev, dtype=dt); c = torch.empty(n, n, device=dev, dtype=dt)
        return lambda: torch.mm(a, b, out=c)
    if prec == "int8":
        a = torch.randint(-64, 64, (n, n), device=dev, dtype=torch.int8); b = torch.randint(-64, 64, (n, n), device=dev, dtype=torch.int8).t()
        return lambda: torch._int_mm(a, b)
    if prec == "fp8":
        a = torch.randn(n, n, device=dev).to(torch.float8_e4m3fn); b = torch.randn(n, n, device=dev).to(torch.float8_e4m3fn).t()
        s = torch.tensor(1.0, device=dev)
        return lambda: torch._scaled_mm(a, b, s, s, out_dtype=torch.bfloat16)
    if prec == "nvfp4":
        A = torch.randint(0, 256, (n, n // 2), device=dev, dtype=torch.uint8).view(torch.float4_e2m1fn_x2)
        B = torch.randint(0, 256, (n, n // 2), device=dev, dtype=torch.uint8).view(torch.float4_e2m1fn_x2).t()
        sa = swz(torch.full((n, n // 16), 1.0, device=dev).to(torch.float8_e4m3fn))
        sb = swz(torch.full((n, n // 16), 1.0, device=dev).to(torch.float8_e4m3fn))
        return lambda: torch._scaled_mm(A, B, sa, sb, out_dtype=torch.bfloat16)
    if prec in ("sp_fp16", "sp_bf16"):
        from torch.sparse import to_sparse_semi_structured, SparseSemiStructuredTensor
        SparseSemiStructuredTensor._FORCE_CUTLASS = False  # cuSPARSELt backend
        dt = torch.float16 if prec == "sp_fp16" else torch.bfloat16
        w = to_sparse_semi_structured(mask24(torch.randn(n, n, device=dev)).to(dt)); x = torch.randn(n, n, device=dev, dtype=dt)
        return lambda: torch.mm(w, x)
    if prec == "sp_fp8":
        w = torch._cslt_compress(mask24(torch.randn(n, n, device=dev)).to(torch.float8_e4m3fn))
        x = torch.randn(n, n, device=dev).to(torch.float8_e4m3fn).t()
        return lambda: torch._cslt_sparse_mm(w, x, out_dtype=torch.bfloat16)
    raise ValueError(prec)

def kernel_names(fn):
    with profile(activities=[ProfilerActivity.CUDA]) as p:
        fn(); torch.cuda.synchronize()
    ks = [e.key for e in p.key_averages() if e.device_type.name == "CUDA" and "Memset" not in e.key]
    return ";".join(sorted(set(ks)))[:400]

def set_mode(prec):
    """TF32 only for the tf32 case; FP16 accumulation (CUBLAS_COMPUTE_16F) only for fp16acc16."""
    m = torch.backends.cuda.matmul
    m.allow_tf32 = prec == "tf32"
    torch.set_float32_matmul_precision("high" if prec == "tf32" else "highest")
    m.allow_fp16_accumulation = prec == "fp16acc16"

def bench(prec, n):
    set_mode(prec)
    flop = 2.0 * n ** 3
    if prec == "sp_nvfp4":  # external cuSPARSELt C API driver (PyTorch does not wrap sparse FP4)
        iters = max(3, int(args.batch_seconds / (flop / 5e14)))  # ~batch_seconds per timed batch at ~500 TFLOPS
        r = json.loads(subprocess.check_output([args.sparse_bin, "fp4", str(n), str(n), str(n), str(iters)]).decode())
        t0, t1 = r["wall_t0"] - 0.2, r["wall_t1"]  # telemetry over the timed loop only
        res = {"ms_best": r["ms_best"], "ms_median": r["ms_median"], "kernel": "cuSPARSELt %d sm120 bssptensorop block_scaled ue4m3xe2m1 (nsys)" % r["version"], "lib": "cuSPARSELt C API", "iters_per_batch": iters}
    else:
        fn = make(prec, n); torch.cuda.synchronize()
        # one call to estimate duration
        e0, e1 = torch.cuda.Event(True), torch.cuda.Event(True)
        e0.record(); fn(); e1.record(); torch.cuda.synchronize(); est = e0.elapsed_time(e1) / 1e3
        if est > args.max_gemm_seconds:
            return {"skipped": f"one GEMM ~{est:.1f} s > {args.max_gemm_seconds} s"}
        tw = time.time()
        while time.time() - tw < 1.0:  # synchronised warm-up: never queue more than one GEMM
            fn(); torch.cuda.synchronize()
        e0.record(); fn(); fn(); fn(); e1.record(); torch.cuda.synchronize(); est = e0.elapsed_time(e1) / 3e3
        iters = max(1, int(args.batch_seconds / est))
        ks = kernel_names(fn)
        ms = []
        t0 = time.time()
        for _ in range(args.repeats):
            e0.record()
            for _ in range(iters): fn()
            e1.record(); torch.cuda.synchronize(); ms.append(e0.elapsed_time(e1) / iters)
        t1 = time.time()
        ms.sort()
        res = {"ms_best": ms[0], "ms_median": ms[len(ms) // 2], "iters_per_batch": iters, "kernel": ks, "lib": "PyTorch " + torch.__version__}
        del fn; torch.cuda.empty_cache()
    res["tflops_best"] = flop / (res["ms_best"] * 1e-3) / 1e12
    res["tflops_median"] = flop / (res["ms_median"] * 1e-3) / 1e12
    res.update(tel.summary(t0 + 0.2, t1))
    res["gflops_per_w"] = res["tflops_median"] * 1e3 / res["power_avg_w"] if res["power_avg_w"] == res["power_avg_w"] else None
    return res

meta = {"torch": torch.__version__, "cuda_runtime": torch.version.cuda, "gpu": torch.cuda.get_device_name(),
        "cc": list(torch.cuda.get_device_capability()), "cublaslt": torch.backends.cuda.preferred_blas_library().name if hasattr(torch.backends.cuda, "preferred_blas_library") else None,
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"), "repeats": args.repeats}
outf.write(json.dumps({"meta": meta}) + "\n")
for prec in args.precs.split(","):
    for n in map(int, args.sizes.split(",")):
        try:
            r = bench(prec, n)
        except Exception as e:
            r = {"error": f"{type(e).__name__}: {str(e).splitlines()[0][:300]}"}
        r.update({"prec": prec, "M": n, "N": n, "K": n})
        outf.write(json.dumps(r) + "\n"); outf.flush()
        print(f"{prec:9s} {n:6d}  " + (f"{r['tflops_best']:8.2f} best {r['tflops_median']:8.2f} med TFLOPS  {r['power_avg_w']:6.1f} W  {r['sm_clock_avg_mhz']:6.0f} MHz  {r['temp_max_c']:4.0f} C" if "tflops_best" in r else r.get("skipped", r.get("error"))), flush=True)
        time.sleep(2)  # let clocks/temperature settle between cases
tel.stop()
