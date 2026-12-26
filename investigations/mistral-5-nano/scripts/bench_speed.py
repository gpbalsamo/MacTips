#!/usr/bin/env python3
"""Speed and resource benchmark for any local OpenAI-compatible server
(llama-server, Strata) or Ollama, one request at a time.

For each prompt length it measures time to first token (first streamed
token, reasoning included), time to the first answer token, prompt and
generation speed, and samples during the run:
  GPU memory, utilisation and power (nvidia-smi, 0.2 s);
  server process RSS and bytes read from storage (/proc/<pid>/io);
  WSL swap use (/proc/meminfo).
Prompts are built from a fixed word list with a fixed seed, so runs are
reproducible; a run tag changes the first words to defeat prompt caching.

Usage:
  bench_speed.py --url http://127.0.0.1:8081/v1 --model nano --pid <server pid> \
      --lengths 64 4096 8192 16384 --repeats 3 --gen 256 --out results.jsonl
  bench_speed.py --ollama gpt-oss:20b-32k ...   (Ollama native API)
  bench_speed.py ... --sustain 1800            (repeat 4K requests for 30 min)

2026-12-26 additions (NInfer comparison): engine-independent client-side
timings (gen_tok_s_client = (completion_tokens - 1) / time from first to last
streamed chunk), PCIe rx/tx MB/s from `nvidia-smi dmon -s t`, WSL disk
(/proc/diskstats) read/write MB, optional --stats-url snapshot before and
after each request (NInfer /stats: speculative acceptance), --label.
"""
import argparse
import json
import random
import statistics as st
import subprocess
import threading
import time
import urllib.request

DISK = "sdd"  # the WSL root disk on RTXG


def diskstats():
    for line in open("/proc/diskstats"):
        f = line.split()
        if f[2] == DISK:
            return int(f[5]) * 512, int(f[9]) * 512
    return 0, 0


def get_json(url):
    try:
        return json.load(urllib.request.urlopen(url, timeout=10))
    except Exception as e:  # stats are optional
        return {"error": str(e)}

WORDS = ("soil moisture runoff canopy snow albedo evaporation latent sensible "
         "heat flux river basin discharge aquifer infiltration lake ice layer "
         "timestep grid column fortran module subroutine array kernel stencil "
         "tolerance conservation budget residual").split()


def prompt(n_words, tag):
    r = random.Random(n_words)
    body = " ".join(r.choice(WORDS) for _ in range(n_words))
    return (f"Run {tag}. Here is a list of words:\n{body}\n\n"
            "In two sentences, say which Earth-system topic these words suggest.")


class Sampler(threading.Thread):
    def __init__(self, pid):
        super().__init__(daemon=True)
        self.pid, self.rows, self.stop = pid, [], False
        self.pcie = []  # (t, rx MB/s, tx MB/s)
        threading.Thread(target=self.dmon, daemon=True).start()

    def dmon(self):
        p = subprocess.Popen(["nvidia-smi", "dmon", "-s", "t", "-d", "1"],
                             stdout=subprocess.PIPE, text=True)
        for line in p.stdout:
            if self.stop:
                break
            f = line.split()
            if not f or f[0].startswith("#"):
                continue
            try:
                self.pcie.append((time.monotonic(), float(f[1]), float(f[2])))
            except (ValueError, IndexError):
                continue
        p.kill()

    def proc(self):
        if not self.pid:
            return 0, 0
        rss = read = 0
        try:
            for line in open(f"/proc/{self.pid}/status"):
                if line.startswith("VmRSS:"):
                    rss = int(line.split()[1]) * 1024
            for line in open(f"/proc/{self.pid}/io"):
                if line.startswith("read_bytes:"):
                    read = int(line.split()[1])
        except OSError:
            pass
        return rss, read

    def run(self):
        q = ["nvidia-smi", "--query-gpu=memory.used,utilization.gpu,power.draw",
             "--format=csv,noheader,nounits", "-lms", "200"]
        p = subprocess.Popen(q, stdout=subprocess.PIPE, text=True)
        for line in p.stdout:
            if self.stop:
                break
            try:
                mem, util, watt = (float(x) for x in line.split(","))
            except ValueError:
                continue
            rss, read = self.proc()
            swap = 0
            for m in open("/proc/meminfo"):
                if m.startswith(("SwapTotal", "SwapFree")):
                    swap += int(m.split()[1]) * (1 if m.startswith("SwapTotal") else -1)
            self.rows.append((time.monotonic(), mem, util, watt, rss, read, swap * 1024))
        p.kill()

    def window(self, t0, t1):
        return [r for r in self.rows if t0 <= r[0] <= t1]


def stream(args, text, n_gen):
    if args.ollama:
        url = "http://127.0.0.1:11434/api/generate"
        body = dict(model=args.ollama, prompt=text, stream=True,
                    options=dict(num_predict=n_gen, seed=1, temperature=0))
    else:
        url = args.url.rstrip("/") + "/chat/completions"
        body = dict(model=args.model, stream=True, max_tokens=n_gen, temperature=0,
                    seed=1, stream_options={"include_usage": True},
                    messages=[{"role": "user", "content": text}])
    req = urllib.request.Request(url, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.monotonic()
    first = answer = last = None
    usage = {}
    for raw in urllib.request.urlopen(req, timeout=args.timeout):
        line = raw.decode().strip()
        if args.ollama:
            if not line:
                continue
            d = json.loads(line)
            think, resp = d.get("thinking"), d.get("response")
            if d.get("done"):
                usage = dict(prompt_tokens=d.get("prompt_eval_count"),
                             completion_tokens=d.get("eval_count"),
                             prompt_s=d.get("prompt_eval_duration", 0) / 1e9,
                             gen_s=d.get("eval_duration", 0) / 1e9)
        else:
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            d = json.loads(line[5:])
            if d.get("usage"):
                usage.update(d["usage"])
            if d.get("timings"):
                usage["timings"] = d["timings"]
            delta = (d.get("choices") or [{}])[0].get("delta", {})
            think, resp = delta.get("reasoning_content"), delta.get("content")
        now = time.monotonic() - t0
        if think or resp:
            last = now
        if first is None and (think or resp):
            first = now
        if answer is None and resp:
            answer = now
    usage["_last_chunk_s"] = last
    return t0, time.monotonic(), first, answer, usage


def one(args, sampler, n_words, tag):
    s0 = get_json(args.stats_url) if args.stats_url else None
    d0 = diskstats()
    t0, t1, first, answer, usage = stream(args, prompt(n_words, tag), args.gen)
    d1 = diskstats()
    s1 = get_json(args.stats_url) if args.stats_url else None
    w = sampler.window(t0, t1)
    rec = dict(engine="ollama" if args.ollama else args.url, model=args.ollama or args.model,
               n_words=n_words, wall_s=round(t1 - t0, 3),
               ttft_s=first and round(first, 3), first_answer_s=answer and round(answer, 3),
               usage=usage, date=time.strftime("%Y-%m-%d %H:%M:%S"), label=args.label,
               disk_read_mb=round((d1[0] - d0[0]) / 1e6, 1),
               disk_write_mb=round((d1[1] - d0[1]) / 1e6, 1))
    last, n = usage.pop("_last_chunk_s", None), usage.get("completion_tokens")
    if first is not None and last and n and n > 1 and last > first:
        rec["gen_tok_s_client"] = round((n - 1) / (last - first), 2)
    if s0 is not None:
        rec["stats_before"], rec["stats_after"] = s0, s1
    pw = [r for r in sampler.pcie if t0 <= r[0] <= t1]
    if pw:
        rec.update(pcie_rx_mb_s_mean=round(st.mean(r[1] for r in pw), 1),
                   pcie_rx_mb_s_max=max(r[1] for r in pw),
                   pcie_tx_mb_s_mean=round(st.mean(r[2] for r in pw), 1))
    tm = usage.get("timings") or {}
    if tm:  # llama-server reports its own timings
        rec["prompt_tok_s"] = tm.get("prompt_per_second")
        rec["gen_tok_s"] = tm.get("predicted_per_second")
        rec["prompt_tokens"] = tm.get("prompt_n")
    elif usage.get("prompt_s"):
        rec["prompt_tok_s"] = usage["prompt_tokens"] / usage["prompt_s"]
        rec["gen_tok_s"] = usage["completion_tokens"] / usage["gen_s"]
        rec["prompt_tokens"] = usage["prompt_tokens"]
    if w:
        rec.update(gpu_mem_peak_mib=max(r[1] for r in w),
                   gpu_util_mean=round(st.mean(r[2] for r in w), 1),
                   gpu_watt_mean=round(st.mean(r[3] for r in w), 1),
                   rss_peak_gib=round(max(r[4] for r in w) / 2**30, 2),
                   storage_read_mb=round((w[-1][5] - w[0][5]) / 1e6, 1),
                   swap_used_mib=round(max(r[6] for r in w) / 2**20, 1))
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8081/v1")
    ap.add_argument("--model", default="local")
    ap.add_argument("--ollama", help="use Ollama's native API with this model")
    ap.add_argument("--pid", type=int, help="server process id, for RSS and storage reads")
    ap.add_argument("--lengths", type=int, nargs="+", default=[64, 3000, 6000, 12000],
                    help="prompt lengths in words (~1.3 tokens per word); check prompt_tokens")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--gen", type=int, default=256)
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--sustain", type=float, default=0, help="seconds of repeated 3000-word requests")
    ap.add_argument("--out", help="append JSON lines here")
    ap.add_argument("--stats-url", help="GET this JSON before and after each request")
    ap.add_argument("--label", default="", help="configuration label stored in each record")
    args = ap.parse_args()
    sampler = Sampler(args.pid)
    sampler.start()
    time.sleep(1)
    out = open(args.out, "a") if args.out else None
    seq = 0

    def emit(rec):
        print(json.dumps(rec), flush=True)
        if out:
            out.write(json.dumps(rec) + "\n")
            out.flush()

    for n in args.lengths:
        for _ in range(args.repeats):
            seq += 1
            emit(one(args, sampler, n, f"{int(time.time())}-{seq}"))
    end = time.monotonic() + args.sustain
    while time.monotonic() < end:
        seq += 1
        rec = one(args, sampler, 3000, f"{int(time.time())}-{seq}")
        rec["phase"] = "sustain"
        emit(rec)
    sampler.stop = True


if __name__ == "__main__":
    main()
