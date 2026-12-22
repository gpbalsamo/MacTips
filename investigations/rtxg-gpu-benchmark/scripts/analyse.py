"""Build the comparison table (CSV) and plots from the raw benchmark results.
Run with an env that has numpy + matplotlib (e.g. ~/venvs/rtxg-bench)."""
import csv, json, os, glob, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = os.path.join(os.path.dirname(__file__), "..", "results"); P = os.path.join(os.path.dirname(__file__), "..", "plots")
DATE = sys.argv[1] if len(sys.argv) > 1 else "20261222"
INK, GRID = "#222222", "#dddddd"
C = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"]  # Okabe-Ito order
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#888888", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})

# Theoretical dense rates at the 2,572 MHz rated boost clock.
#   published (given): FP32 23.7, FP4 dense ~379.5 / sparse 759, 448 GB/s; DGX Spark FP4 sparse 1000, 273 GB/s
#   derived: ratios from FP4 dense; GeForce runs FP32-accumulate FP16/BF16/TF32 at half rate; FP64 = FP32/64.
THEO = {"fp64": (0.37, "derived FP32/64"), "fp32": (23.7, "published"), "tf32": (23.7, "derived (FP32 acc, GeForce half rate)"),
        "fp16": (47.4, "derived (FP32 acc, GeForce half rate)"), "fp16acc16": (94.9, "derived (FP16 acc)"),
        "bf16": (47.4, "derived (FP32 acc, GeForce half rate)"), "int8": (189.8, "derived = FP8 rate"), "fp8": (189.8, "derived FP4/2"),
        "nvfp4": (379.5, "published (approx.)"), "sp_fp16": (94.9, "derived 2x FP16 FP32-acc"), "sp_bf16": (94.9, "derived 2x BF16 FP32-acc"),
        "sp_fp8": (379.5, "derived 2x FP8"), "sp_nvfp4": (759.0, "published")}
SPARK = {"nvfp4": 500.0, "sp_nvfp4": 1000.0}  # Spark: 1000 published (sparse); 500 dense derived
LABEL = {"fp64": "FP64", "fp32": "FP32 (TF32 off)", "tf32": "TF32", "fp16": "FP16 (FP32 acc)", "fp16acc16": "FP16 (FP16 acc)",
         "bf16": "BF16 (FP32 acc)", "int8": "INT8 (TOPS)", "fp8": "FP8 E4M3", "nvfp4": "NVFP4 dense", "sp_fp16": "FP16 2:4 sparse*",
         "sp_bf16": "BF16 2:4 sparse*", "sp_fp8": "FP8 2:4 sparse*", "sp_nvfp4": "NVFP4 2:4 sparse*"}

rows = [json.loads(l) for l in open(f"{R}/gemm_sweep_{DATE}.jsonl")]
meta = rows[0]["meta"]; rows = [r for r in rows[1:] if "tflops_best" in r]
# the NVFP4 rows were re-run with a corrected telemetry window for the external sparse driver; prefer those
rr = f"{R}/gemm_sweep_spnvfp4_rerun_{DATE}.jsonl"
if os.path.exists(rr):
    new = {(r["prec"], r["M"]): r for r in map(json.loads, open(rr)) if "tflops_best" in r}
    rows = [new.get((r["prec"], r["M"]), r) for r in rows]
sus = {}
for f in glob.glob(f"{R}/sustained_*_{DATE}_summary.json"):
    s = json.load(open(f))
    if "prec" in s: sus[s["prec"]] = s
    else: sus["sp_nvfp4"] = {"tflops_last60s_median": s["tflops_median"], "last60s": s["last30s"]}  # 60 s cuSPARSELt run, median of 7 batches

table = []
for p in THEO:
    rs = [r for r in rows if r["prec"] == p]
    if not rs: continue
    best = max(rs, key=lambda r: r["tflops_best"])
    th, src = THEO[p]
    sp = SPARK.get(p)
    s = sus.get(p)
    table.append({"precision": LABEL[p], "theoretical_tflops": th, "theoretical_source": src,
                  "measured_peak_tflops": round(best["tflops_best"], 2), "peak_size": best["M"],
                  "median_at_peak_size": round(best["tflops_median"], 2),
                  "pct_of_theoretical": round(best["tflops_best"] / th * 100, 1),
                  "sustained_tflops": round(s["tflops_last60s_median"], 1) if s else "",
                  "power_w_at_peak": round(best["power_avg_w"], 1), "sm_clock_mhz_at_peak": round(best["sm_clock_avg_mhz"]),
                  "gflops_per_w": round(best["tflops_median"] * 1e3 / best["power_avg_w"], 1),
                  "sustained_power_w": round(s["last60s"]["power_avg_w"], 1) if s else "",
                  "sustained_gflops_per_w": round(s["tflops_last60s_median"] * 1e3 / s["last60s"]["power_avg_w"]) if s else "",
                  "sustained_temp_max_c": s["last60s"]["temp_max_c"] if s else "",
                  "dgx_spark_theoretical": sp or "", "rtxg_measured_vs_spark_theoretical": f"{best['tflops_best']/sp:.2f}x" if sp else "",
                  "kernel": best["kernel"][:120]})
with open(f"{R}/summary_table_{DATE}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(table[0])); w.writeheader(); w.writerows(table)
for t in table: print({k: t[k] for k in ("precision", "theoretical_tflops", "measured_peak_tflops", "peak_size", "pct_of_theoretical", "sustained_tflops", "power_w_at_peak", "gflops_per_w", "rtxg_measured_vs_spark_theoretical")})

# Plot 1: measured peak vs theoretical (log scale), horizontal
fig, ax = plt.subplots(figsize=(7.5, 5.0))
ys = range(len(table))[::-1]
for y, t in zip(ys, table):
    ax.barh(y, t["measured_peak_tflops"], color=C[0], height=0.55)
    ax.plot([t["theoretical_tflops"]] * 2, [y - 0.38, y + 0.38], color=INK, lw=1.6)
    ax.text(max(t["measured_peak_tflops"], t["theoretical_tflops"], t["dgx_spark_theoretical"] or 0) * 1.15, y, f"{t['measured_peak_tflops']:.3g}  ({t['pct_of_theoretical']:.0f}%)", va="center", fontsize=8, color=INK)
    if t["dgx_spark_theoretical"]:
        ax.plot([t["dgx_spark_theoretical"]] * 2, [y - 0.38, y + 0.38], color=C[5], lw=1.6, ls="--")
ax.set_yticks(list(ys)); ax.set_yticklabels([t["precision"] for t in table]); ax.set_xscale("log"); ax.set_xlim(0.2, 6000)
ax.set_xlabel("TFLOPS (log scale; sparse = dense-equivalent 'effective')")
fig.suptitle("RTX 5060 Ti (RTXG): measured peak GEMM throughput, % of theoretical", x=0.02, ha="left", fontsize=10, color=INK)
from matplotlib.lines import Line2D
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=C[0]), Line2D([], [], color=INK, lw=1.6), Line2D([], [], color=C[5], lw=1.6, ls="--")],
          labels=["measured peak (best of 7 batches)", "RTX 5060 Ti theoretical", "DGX Spark theoretical (FP4)"], loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=8, frameon=False)
ax.grid(axis="y", visible=False); fig.tight_layout(); fig.savefig(f"{P}/gemm_peak_vs_theoretical.png", dpi=160); plt.close(fig)

# Plot 2: TFLOPS vs size, small multiples by precision group
groups = [("Tensor, low precision", ["sp_nvfp4", "nvfp4", "sp_fp8", "fp8", "int8"]), ("Tensor, 16/19-bit", ["fp16acc16", "fp16", "bf16", "sp_fp16", "tf32"]), ("CUDA cores", ["fp32", "fp64"])]
fig, axs = plt.subplots(1, 3, figsize=(10, 4.2))
for ax, (title, ps) in zip(axs, groups):
    for i, p in enumerate(ps):
        rs = sorted([r for r in rows if r["prec"] == p], key=lambda r: r["M"])
        if not rs: continue
        xs = [r["M"] for r in rs]; vs = [r["tflops_median"] for r in rs]
        ax.plot(xs, vs, marker="o", ms=4, lw=2, color=C[i], label=LABEL[p])
    ax.set_xscale("log", base=2); ax.set_xticks([2048, 4096, 8192, 16384]); ax.set_xticklabels(["2k", "4k", "8k", "16k"]); ax.set_xlim(1800, 19000)
    ax.set_title(title, loc="left", fontsize=9); ax.set_xlabel("M = N = K"); ax.set_ylim(bottom=0)
    ax.legend(fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
axs[0].set_ylabel("median TFLOPS")
fig.tight_layout(); fig.savefig(f"{P}/gemm_vs_size.png", dpi=160); plt.close(fig)

# Plot 3: sustained runs, small multiples sharing time axis
for prec, s in sus.items():
    if not os.path.exists(f"{R}/sustained_{prec}_{DATE}_series.csv"): continue
    ser = list(csv.DictReader(open(f"{R}/sustained_{prec}_{DATE}_series.csv")))
    t = [float(r["t_end_s"]) for r in ser]
    fig, axs = plt.subplots(4, 1, figsize=(7.5, 6), sharex=True)
    for ax, (k, lab) in zip(axs, [("tflops", "TFLOPS"), ("power_w", "board power (W)"), ("sm_mhz", "SM clock (MHz)"), ("temp_c", "GPU temp (°C)")]):
        ax.plot(t, [float(r[k]) for r in ser], color=C[0], lw=1.5); ax.set_ylabel(lab, fontsize=8)
    axs[1].axhline(180, color=C[5], lw=1, ls="--"); axs[1].text(t[-1], 181, "180 W limit", ha="right", va="bottom", fontsize=7, color=INK)
    axs[-1].set_xlabel("seconds"); axs[0].set_title(f"Sustained {LABEL.get(prec, prec)} GEMM 8192³ in the 5-litre case", loc="left", fontsize=10)
    fig.tight_layout(); fig.savefig(f"{P}/sustained_{prec}.png", dpi=160); plt.close(fig)

# Plot 4: Ollama prefill and generation (two panels, separate scales)
of = f"{R}/ollama_{DATE}.jsonl"
if os.path.exists(of) and os.path.getsize(of) and "--no-ollama" not in sys.argv:
    o = [json.loads(l) for l in open(of)]
    rr = f"{R}/ollama_qwen38_rerun_{DATE}.jsonl"  # clean re-run (first pass overlapped a CPU-bound disassembly job)
    if os.path.exists(rr):
        new = [json.loads(l) for l in open(rr)]; bad = {r["model"] for r in new}
        o = [r for r in o if r["model"] not in bad] + new
    with open(f"{R}/ollama_summary_{DATE}.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["model", "prompt_tokens", "prefill_tok_s_median", "gen_tok_s_median", "ttft_s_median", "gpu_mem_used_max_mib", "on_gpu_pct", "power_avg_w"])
        for m in dict.fromkeys(r["model"] for r in o):
            rs = [r for r in o if r["model"] == m]; md = lambda k: sorted(r[k] for r in rs)[len(rs) // 2]
            w.writerow([m, rs[0]["prompt_tokens"], round(md("prefill_tok_s")), round(md("gen_tok_s"), 1), round(md("ttft_s"), 2), round(max(r["gpu_mem_used_max_mib"] for r in rs)),
                        round(rs[0]["ollama_size_vram_bytes"] / rs[0]["ollama_size_bytes"] * 100, 1), round(md("power_avg_w"))])
    ms = list(dict.fromkeys(r["model"] for r in o))
    med = lambda v: sorted(v)[len(v) // 2]
    pre = [med([r["prefill_tok_s"] for r in o if r["model"] == m]) for m in ms]
    gen = [med([r["gen_tok_s"] for r in o if r["model"] == m]) for m in ms]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
    for ax, v, lab in ((axs[0], pre, "prompt processing (tok/s)"), (axs[1], gen, "generation (tok/s)")):
        ax.barh(range(len(ms))[::-1], v, color=C[0], height=0.55)
        for y, x in zip(range(len(ms))[::-1], v): ax.text(x * 1.02, y, f"{x:,.0f}", va="center", fontsize=8)
        ax.set_xlabel(lab); ax.grid(axis="y", visible=False); ax.set_xlim(0, max(v) * 1.25)
    axs[0].set_yticks(range(len(ms))[::-1]); axs[0].set_yticklabels(ms)
    axs[0].set_title("Ollama 0.40.25 on RTXG, ~2.85k-token prompt, 8k context", loc="left", fontsize=10)
    fig.tight_layout(); fig.savefig(f"{P}/ollama_tokens.png", dpi=160); plt.close(fig)
print("plots:", sorted(os.listdir(P)))
