"""Short-prompt time to first token (TTFT) through the local Ollama service, streamed.
TTFT = time from sending the request to the first streamed token of any kind (thinking or answer),
model already loaded (one warm-up call, excluded). Each repeat uses a unique prefix so the prompt
cache cannot be reused. Changes nothing in Ollama.  Usage: ollama_ttft_short.py OUT.jsonl model1,model2"""
import json, sys, time, urllib.request
URL = "http://127.0.0.1:11434"
out, models = sys.argv[1], sys.argv[2].split(",")
f = open(out, "a")
for m in models:
    think = "low" if m.startswith("gpt-oss") else False
    opts = {"num_ctx": 8192, "num_predict": 32, "temperature": 0, "seed": 1}
    def gen(prompt, stream):
        req = urllib.request.Request(URL + "/api/generate", headers={"Content-Type": "application/json"},
              data=json.dumps({"model": m, "prompt": prompt, "stream": stream, "think": think, "options": opts}).encode())
        return urllib.request.urlopen(req, timeout=900)
    gen("Say OK.", False).read()                      # load + warm-up, excluded
    for r in range(3):
        p = f"Run {r} {time.time():.0f}. Explain in two sentences what a land-surface model does."
        t0 = time.time(); resp = gen(p, True); ttft = None; last = {}
        for line in resp:
            ev = json.loads(line)
            if ttft is None and (ev.get("response") or ev.get("thinking")):
                ttft = time.time() - t0
            last = ev
        rec = {"model": m, "repeat": r, "prompt_tokens": last.get("prompt_eval_count"), "ttft_s": round(ttft, 3),
               "prompt_eval_s": round(last.get("prompt_eval_duration", 0) / 1e9, 3), "date": time.strftime("%Y-%m-%d %H:%M:%S")}
        f.write(json.dumps(rec) + "\n"); f.flush(); print(rec, flush=True)
    gen("", False)  # no-op
    urllib.request.urlopen(urllib.request.Request(URL + "/api/generate", headers={"Content-Type": "application/json"},
        data=json.dumps({"model": m, "keep_alive": 0}).encode())).read()   # unload
    time.sleep(3)
