"""Ollama inference benchmark: prompt processing (prefill) and generation (decode) tokens/s reported
separately from Ollama's own counters, with GPU memory from nvidia-smi and /api/ps.
Each run uses a unique prefix so the prompt cache cannot skip prefill. Model load time is excluded
(one warm-up call per model). Uses the existing local Ollama service; changes nothing in it."""
import json, sys, time, os, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from telemetry import Telemetry
URL = "http://127.0.0.1:11434"
models = sys.argv[2].split(",") if len(sys.argv) > 2 else ["qwen3.5:4b", "qwen3.5:9b", "qwen2.5-coder:14b", "gpt-oss:20b", "qwen3.8:27b", "qwen3-coder:30b"]
out = sys.argv[1]; tel = Telemetry(out.replace(".jsonl", "_telemetry.csv"), period_ms=200)
NUM_CTX, NUM_PREDICT, REPEATS = 8192, 256, 3
para = ("The land-surface scheme partitions net radiation into sensible, latent and ground heat fluxes. Soil moisture "
        "in four layers controls transpiration through a root-zone stress function, while snow cover modifies albedo "
        "and insulates the soil column. Lakes, glaciers and urban tiles each have their own energy balance, and the "
        "river-routing model returns runoff to the ocean. ")
body = (para * 40)  # ~2.85k tokens of public, generic text
task = "\n\nSummarise the description above in five bullet points, then list three possible sources of model error."

def post(path, payload, timeout=900):
    req = urllib.request.Request(URL + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())

def ps():
    return json.loads(urllib.request.urlopen(URL + "/api/ps").read()).get("models", [])

f = open(out, "w")
for m in models:
    base = {"model": m, "stream": False, "options": {"num_ctx": NUM_CTX, "num_predict": NUM_PREDICT, "temperature": 0, "seed": 1}}
    think = "low" if m.startswith("gpt-oss") else False
    t = time.time(); post("/api/generate", dict(base, prompt="Say OK.", think=think)); load_s = time.time() - t
    for r in range(REPEATS):
        t0 = time.time()
        res = post("/api/generate", dict(base, prompt=f"Run {r} {t0:.0f}. " + body + task, think=think))
        t1 = time.time()
        p = ps(); me = next((x for x in p if x["name"] == m), {})
        s = tel.summary(t0, t1)
        rows = tel.rows(t0, t1); mem = max((float(x[6]) for x in rows), default=float("nan"))
        rec = {"model": m, "repeat": r, "num_ctx": NUM_CTX, "prompt_tokens": res.get("prompt_eval_count"),
               "prefill_tok_s": res["prompt_eval_count"] / (res["prompt_eval_duration"] / 1e9) if res.get("prompt_eval_duration") else None,
               "gen_tokens": res.get("eval_count"), "gen_tok_s": res["eval_count"] / (res["eval_duration"] / 1e9) if res.get("eval_duration") else None,
               "ttft_s": (res.get("load_duration", 0) + res.get("prompt_eval_duration", 0)) / 1e9, "wall_s": t1 - t0,
               "first_call_incl_load_s": load_s, "gpu_mem_used_max_mib": mem, "ollama_size_bytes": me.get("size"), "ollama_size_vram_bytes": me.get("size_vram"),
               "power_avg_w": s["power_avg_w"], "sm_clock_avg_mhz": s["sm_clock_avg_mhz"], "temp_max_c": s["temp_max_c"]}
        f.write(json.dumps(rec) + "\n"); f.flush()
        gpu_frac = (me.get("size_vram", 0) / me["size"] * 100) if me.get("size") else float("nan")
        print(f"{m:20s} r{r} prompt {rec['prompt_tokens']:5d} tok  prefill {rec['prefill_tok_s']:7.0f} tok/s  gen {rec['gen_tok_s']:6.1f} tok/s  "
              f"GPU mem {mem:6.0f} MiB  on-GPU {gpu_frac:5.1f}%  {rec['power_avg_w']:.0f} W", flush=True)
    post("/api/generate", {"model": m, "keep_alive": 0})  # unload before the next model
    time.sleep(3)
tel.stop()
