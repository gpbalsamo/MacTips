"""Probe which GEMM precisions the installed PyTorch stack runs natively on this GPU.

Each probe runs one small GEMM, checks the numerics against an FP32 reference,
and records the CUDA kernel names from the profiler so we can see which
library/instruction path was used. Nothing is emulated: if a path raises,
it is reported as unsupported.
"""
import json, sys, traceback
import torch
from torch.profiler import profile, ProfilerActivity

dev = "cuda"
torch.manual_seed(0)
M = N = K = 1024
out = {"torch": torch.__version__, "cuda": torch.version.cuda,
       "cublas": None, "gpu": torch.cuda.get_device_name(),
       "cc": torch.cuda.get_device_capability(), "probes": {}}

def kernels(fn):
    fn(); torch.cuda.synchronize()
    with profile(activities=[ProfilerActivity.CUDA]) as p:
        fn(); torch.cuda.synchronize()
    return sorted({e.key for e in p.key_averages() if e.device_type.name == "CUDA"})

def rel_err(a, b):
    a, b = a.float(), b.float()
    return float((a - b).norm() / b.norm())

def run(name, fn, ref=None):
    try:
        y = fn(); torch.cuda.synchronize()
        r = {"ok": True, "kernels": kernels(fn)}
        if ref is not None:
            r["rel_err_vs_fp32"] = rel_err(y, ref)
    except Exception as e:
        r = {"ok": False, "error": f"{type(e).__name__}: {str(e).splitlines()[0][:300]}"}
    out["probes"][name] = r
    print(f"{name:28s} {'OK ' if r['ok'] else 'NO '} {r.get('rel_err_vs_fp32','')} {r.get('kernels', r.get('error'))}", flush=True)

a32 = torch.randn(M, K, device=dev); b32 = torch.randn(K, N, device=dev)
ref = a32 @ b32  # TF32 off by default for matmul in recent torch; set explicitly
torch.backends.cuda.matmul.allow_tf32 = False
ref = a32 @ b32

run("fp64", lambda: a32.double() @ b32.double(), ref)
run("fp32_noTF32", lambda: a32 @ b32, ref)
def tf32():
    torch.backends.cuda.matmul.allow_tf32 = True
    try: return a32 @ b32
    finally: torch.backends.cuda.matmul.allow_tf32 = False
run("tf32", tf32, ref)
a16, b16 = a32.half(), b32.half(); run("fp16", lambda: a16 @ b16, ref)
ab, bb = a32.bfloat16(), b32.bfloat16(); run("bf16", lambda: ab @ bb, ref)
ai = torch.randint(-8, 8, (M, K), device=dev, dtype=torch.int8)
bi = torch.randint(-8, 8, (N, K), device=dev, dtype=torch.int8).t()
run("int8", lambda: torch._int_mm(ai, bi), (ai.float() @ bi.float()))

# FP8 e4m3 with per-tensor scales (cuBLASLt)
s = torch.tensor(1.0, device=dev)
a8 = a32.to(torch.float8_e4m3fn); b8 = b32.t().contiguous().to(torch.float8_e4m3fn).t()
run("fp8_e4m3_tensorwise", lambda: torch._scaled_mm(a8, b8, s, s, out_dtype=torch.bfloat16), ref)

# NVFP4: e2m1 packed 2/byte, FP8-e4m3 scale per 16 elements along K (swizzled layout)
def quant_fp4(x, block):
    """Quantise rows of x (…,K) to e2m1 with one scale per `block` along K. Returns packed uint8 and scales (float)."""
    lut = torch.tensor([0, .5, 1, 1.5, 2, 3, 4, 6], device=x.device)
    xb = x.reshape(x.shape[0], -1, block)
    amax = xb.abs().amax(-1, keepdim=True).clamp(min=1e-8)
    scale = amax / 6.0
    if block == 16:  # NVFP4 scales are stored as E4M3: use the rounded scale in the reference too
        scale = scale.to(torch.float8_e4m3fn).float()
    q = xb / scale
    mag = (q.abs().unsqueeze(-1) - lut).abs().argmin(-1)
    code = mag | ((q < 0).to(torch.int64) << 3)
    code = code.reshape(x.shape[0], -1).to(torch.uint8)
    packed = (code[:, 0::2] | (code[:, 1::2] << 4)).contiguous()
    deq = (torch.where(code >= 8, -1.0, 1.0) * lut[(code & 7).long()]).reshape_as(xb) * scale
    return packed, scale.squeeze(-1), deq.reshape_as(x)

def to_blocked(sc):
    """cuBLAS 'swizzled' 128x4 tile layout for block scales (as in torchao)."""
    r, c = sc.shape
    rb, cb = -(-r // 128), -(-c // 4)
    p = torch.zeros(rb * 128, cb * 4, dtype=sc.dtype, device=sc.device); p[:r, :c] = sc
    blocks = p.view(rb, 128, cb, 4).permute(0, 2, 1, 3)
    return blocks.reshape(-1, 4, 32, 4).transpose(1, 2).reshape(-1, 32, 16).flatten()

for nm, block, sdt in [("nvfp4", 16, torch.float8_e4m3fn), ("mxfp4", 32, torch.float8_e8m0fnu)]:
    try:
        pa, sa, da = quant_fp4(a32, block); pb, sb, db = quant_fp4(b32.t().contiguous(), block)
        if sdt == torch.float8_e8m0fnu:  # power-of-two scales
            sa = torch.exp2(torch.ceil(torch.log2(sa))); sb = torch.exp2(torch.ceil(torch.log2(sb)))
        A = pa.view(torch.float4_e2m1fn_x2); B = pb.view(torch.float4_e2m1fn_x2).t()
        SA = to_blocked(sa.to(sdt)); SB = to_blocked(sb.to(sdt))
        refq = da @ db.t()
        run(f"{nm}_blockscaled", lambda: torch._scaled_mm(A, B, SA, SB, out_dtype=torch.bfloat16), refq)
    except Exception as e:
        out["probes"][f"{nm}_blockscaled"] = {"ok": False, "error": repr(e)[:300]}; print(nm, "setup failed", repr(e)[:300])

# 2:4 structured sparsity through cuSPARSELt
from torch.sparse import to_sparse_semi_structured, SparseSemiStructuredTensor
SparseSemiStructuredTensor._FORCE_CUTLASS = False
def mask24(x):
    x = x.clone(); v = x.view(-1, 4); idx = v.abs().argsort(-1)[:, :2]; v.scatter_(1, idx, 0); return x
for nm, dt in [("sparse24_fp16", torch.float16), ("sparse24_bf16", torch.bfloat16)]:
    w = mask24(a32).to(dt); x = b32.to(dt)
    try:
        ws = to_sparse_semi_structured(w)
        run(nm, lambda: torch.mm(ws, x), w.float() @ b32.to(dt).float())
    except Exception as e:
        out["probes"][nm] = {"ok": False, "error": repr(e)[:300]}; print(nm, "NO", repr(e)[:200])
try:
    w8 = mask24(a32).to(torch.float8_e4m3fn)
    comp = torch._cslt_compress(w8)
    x8 = b32.t().contiguous().to(torch.float8_e4m3fn).t()
    run("sparse24_fp8_cslt", lambda: torch._cslt_sparse_mm(comp, x8, out_dtype=torch.bfloat16), w8.float() @ x8.float())
except Exception as e:
    out["probes"]["sparse24_fp8_cslt"] = {"ok": False, "error": repr(e)[:300]}; print("sparse fp8 NO", repr(e)[:200])

json.dump(out, open(sys.argv[1], "w"), indent=1)
