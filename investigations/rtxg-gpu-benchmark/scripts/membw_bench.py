"""Device-memory bandwidth (GDDR7) with large buffers (>> 32 MB L2), CUDA-event timing.
Reports read-only (sum), write-only (fill), copy (1R+1W) and triad-like add (2R+1W) in GB/s (1e9 B/s)."""
import json, sys, time, os
import torch
sys.path.insert(0, os.path.dirname(__file__)); from telemetry import Telemetry
out = sys.argv[1]; tel = Telemetry(out.replace(".json", "_telemetry.csv"))
n = (1 << 30) // 4  # 1 GiB of fp32 per buffer
a = torch.rand(n, device="cuda"); b = torch.rand(n, device="cuda"); c = torch.empty_like(a); s = torch.empty((), device="cuda")
B = a.numel() * 4
tests = {"read (sum)": (lambda: torch.sum(a, dim=0, out=s), B), "write (fill)": (lambda: c.fill_(1.0), B),
         "copy": (lambda: c.copy_(a), 2 * B), "add a+b->c": (lambda: torch.add(a, b, out=c), 3 * B)}
res = {"buffer_bytes": B, "torch": torch.__version__, "tests": {}}
e0, e1 = torch.cuda.Event(True), torch.cuda.Event(True)
for name, (fn, by) in tests.items():
    for _ in range(5): fn()
    torch.cuda.synchronize(); ms = []; t0 = time.time()
    for _ in range(10):
        e0.record()
        for _ in range(10): fn()
        e1.record(); torch.cuda.synchronize(); ms.append(e0.elapsed_time(e1) / 10)
    t1 = time.time(); ms.sort()
    r = {"gbps_best": by / (ms[0] * 1e-3) / 1e9, "gbps_median": by / (ms[len(ms) // 2] * 1e-3) / 1e9}
    r.update(tel.summary(t0, t1)); res["tests"][name] = r
    print(f"{name:14s} {r['gbps_best']:7.1f} best {r['gbps_median']:7.1f} median GB/s  ({r['gbps_median']/448*100:4.1f}% of 448)  {r['power_avg_w']:.0f} W  mem {r['mem_clock_avg_mhz']:.0f} MHz", flush=True)
tel.stop(); json.dump(res, open(out, "w"), indent=1)
