"""Background GPU telemetry via nvidia-smi (100 ms sampling) + helpers to summarise a time window."""
import atexit, csv, signal, subprocess, sys, time, os
csv.field_size_limit(1 << 20)

FIELDS = ["timestamp", "power.draw", "clocks.sm", "clocks.mem", "temperature.gpu", "utilization.gpu",
          "memory.used", "fan.speed", "clocks_event_reasons.active", "power.limit", "pstate"]

class Telemetry:
    def __init__(self, path, period_ms=100):
        self.path = path
        self.f = open(path, "w")
        self.p = subprocess.Popen(["nvidia-smi", f"--query-gpu={','.join(FIELDS)}", "--format=csv,noheader,nounits",
                                   f"-lms", str(period_ms)], stdout=self.f, stderr=subprocess.DEVNULL)
        atexit.register(self.stop)  # never leave the sampler running (it would keep writing to the file)
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *a: sys.exit(1))
        time.sleep(0.5)

    def stop(self):
        if self.p.poll() is None:
            self.p.terminate(); self.p.wait()
        if not self.f.closed: self.f.close()

    def rows(self, t0, t1):
        """Samples whose host timestamp falls in [t0, t1] (epoch seconds)."""
        self.f.flush(); out = []
        with open(self.path) as fh:
            for r in csv.reader(line for line in fh if "\0" not in line):
                if len(r) != len(FIELDS): continue
                try:
                    ts = time.mktime(time.strptime(r[0].strip().split(".")[0], "%Y/%m/%d %H:%M:%S")) + float("0." + r[0].strip().split(".")[1])
                except Exception:
                    continue
                if t0 <= ts <= t1: out.append([ts] + [x.strip() for x in r[1:]])
        return out

    def summary(self, t0, t1):
        rs = self.rows(t0, t1)
        num = lambda i: [float(r[i]) for r in rs if r[i] not in ("[N/A]", "N/A", "")]
        avg = lambda v: sum(v) / len(v) if v else float("nan")
        p, sm, mem, tmp = num(1), num(2), num(3), num(4)
        reasons = sorted({r[8] for r in rs})
        return {"samples": len(rs), "power_avg_w": avg(p), "power_max_w": max(p) if p else float("nan"),
                "sm_clock_avg_mhz": avg(sm), "sm_clock_min_mhz": min(sm) if sm else float("nan"),
                "mem_clock_avg_mhz": avg(mem), "temp_max_c": max(tmp) if tmp else float("nan"),
                "clock_event_reasons": "|".join(reasons)}
