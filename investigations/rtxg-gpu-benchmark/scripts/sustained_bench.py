"""Sustained-load test: back-to-back GEMMs for a fixed time, logging throughput per ~0.5 s batch
alongside 100 ms GPU telemetry, to expose power capping or thermal throttling in the 5-litre case.
usage: sustained_bench.py <bf16|nvfp4> <seconds> <out_prefix>"""
import json, sys, time, os, csv
import torch
sys.path.insert(0, os.path.dirname(__file__)); from telemetry import Telemetry
prec, secs, prefix = sys.argv[1], float(sys.argv[2]), sys.argv[3]
n = 8192; dev = "cuda"
if prec == "bf16":
    a = torch.randn(n, n, device=dev, dtype=torch.bfloat16); b = torch.randn(n, n, device=dev, dtype=torch.bfloat16); c = torch.empty_like(a)
    fn = lambda: torch.mm(a, b, out=c)
elif prec == "nvfp4":
    def swz(sc):
        r, cc = sc.shape; rb, cb = -(-r // 128), -(-cc // 4)
        p = torch.zeros(rb * 128, cb * 4, dtype=sc.dtype, device=dev); p[:r, :cc] = sc
        return p.view(rb, 128, cb, 4).permute(0, 2, 1, 3).reshape(-1, 4, 32, 4).transpose(1, 2).reshape(-1, 32, 16).flatten()
    A = torch.randint(0, 256, (n, n // 2), device=dev, dtype=torch.uint8).view(torch.float4_e2m1fn_x2)
    Bm = torch.randint(0, 256, (n, n // 2), device=dev, dtype=torch.uint8).view(torch.float4_e2m1fn_x2).t()
    sa = swz(torch.ones(n, n // 16, device=dev).to(torch.float8_e4m3fn)); sb = swz(torch.ones(n, n // 16, device=dev).to(torch.float8_e4m3fn))
    fn = lambda: torch._scaled_mm(A, Bm, sa, sb, out_dtype=torch.bfloat16)
tel = Telemetry(prefix + "_telemetry.csv")
flop = 2.0 * n ** 3
e0, e1 = torch.cuda.Event(True), torch.cuda.Event(True)
e0.record(); [fn() for _ in range(3)]; e1.record(); torch.cuda.synchronize()
iters = max(1, int(0.5 / (e0.elapsed_time(e1) / 3e3)))
rows = []; start = time.time()
while time.time() - start < secs:
    t0 = time.time(); e0.record()
    for _ in range(iters): fn()
    e1.record(); torch.cuda.synchronize(); t1 = time.time()
    rows.append((t0 - start, t1 - start, flop * iters / (e0.elapsed_time(e1) * 1e-3) / 1e12))
time.sleep(0.5)
with open(prefix + "_series.csv", "w") as f:
    w = csv.writer(f); w.writerow(["t_start_s", "t_end_s", "tflops", "power_w", "sm_mhz", "mem_mhz", "temp_c", "fan_pct", "event_reasons"])
    for ts, te, tf in rows:
        s = tel.summary(start + ts, start + te)
        rr = tel.rows(start + ts, start + te)
        fan = rr[-1][7] if rr else ""
        w.writerow([f"{ts:.2f}", f"{te:.2f}", f"{tf:.2f}", f"{s['power_avg_w']:.1f}", f"{s['sm_clock_avg_mhz']:.0f}", f"{s['mem_clock_avg_mhz']:.0f}", f"{s['temp_max_c']:.0f}", fan, s["clock_event_reasons"]])
first = [r[2] for r in rows if r[1] <= 10]; last = [r[2] for r in rows if r[0] >= secs - 60]
med = lambda v: sorted(v)[len(v) // 2] if v else float("nan")
whole = tel.summary(start, start + secs); first_t = tel.summary(start, start + 10); last_t = tel.summary(start + secs - 60, start + secs)
summ = {"prec": prec, "n": n, "seconds": secs, "tflops_first10s_median": med(first), "tflops_last60s_median": med(last),
        "tflops_peak_batch": max(r[2] for r in rows), "drop_pct": (1 - med(last) / med(first)) * 100,
        "first10s": first_t, "last60s": last_t, "whole": whole}
tel.stop(); json.dump(summ, open(prefix + "_summary.json", "w"), indent=1)
print(json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in summ.items() if not isinstance(v, dict)}))
print("first 10 s:", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in first_t.items()})
print("last 60 s:", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in last_t.items()})
