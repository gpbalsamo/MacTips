#!/usr/bin/env python3
"""Summarise results/ninfer/{speed,sci,agent}.jsonl: median and min-max per
configuration (label) and prompt length. Writes Markdown to stdout.

Speed columns: prompt tokens, TTFT, prompt tok/s, generation tok/s (client
stream, engine-independent), GPU memory peak, GPU utilisation, PCIe rx mean,
server RSS peak, storage reads, and from NInfer /stats deltas the expert cache
hit share, CPU-routed share, and MTP acceptance when present.
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

RES = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "results" / "ninfer")


def load(name):
    p = RES / name
    return [json.loads(l) for l in open(p)] if p.exists() else []


def med(xs, fmt="{:.1f}"):
    xs = [x for x in xs if x is not None]
    if not xs:
        return "—"
    m = fmt.format(st.median(xs))
    return m if len(xs) == 1 else f"{m} ({fmt.format(min(xs))}–{fmt.format(max(xs))})"


def delta(r, *path):
    a, b = r.get("stats_before"), r.get("stats_after")
    for k in path:
        a = a.get(k) if isinstance(a, dict) else None
        b = b.get(k) if isinstance(b, dict) else None
    return (b - a) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else None


def spec_stats(r):
    """Find speculative-decoding counters in the /stats delta (names vary by build)."""
    out = {}
    def walk(a, b, pre=""):
        if isinstance(b, dict):
            for k, v in b.items():
                walk(a.get(k) if isinstance(a, dict) else None, v, pre + k + ".")
        elif isinstance(b, (int, float)) and isinstance(a, (int, float)):
            key = pre[:-1]
            if any(w in key for w in ("draft", "accept", "spec", "mtp", "verif")):
                out[key] = b - a
    walk(r.get("stats_before") or {}, r.get("stats_after") or {})
    return out


def server_acceptance(label):
    """Per-request MTP acceptance from the NInfer server log, in request order."""
    import re
    p = RES / "logs" / f"{label}.server.log"
    if not p.exists():
        return []
    return [(int(a), int(b)) for a, b in re.findall(r"req#\d+ done .*?mtp accepted (\d+)/(\d+)", p.read_text())]


def speed():
    rows = defaultdict(list)
    seq = defaultdict(int)
    acc_by_label = {}
    for r in load("speed.jsonl"):
        lab = r["label"]
        if lab not in acc_by_label:
            acc_by_label[lab] = server_acceptance(lab)
        i = seq[lab]
        seq[lab] += 1
        if i < len(acc_by_label[lab]):
            r["_mtp"] = acc_by_label[lab][i]
        rows[(r["label"], r["n_words"])].append(r)
    print("| Config | Prompt tok | TTFT s | Prompt tok/s | Gen tok/s | GPU MiB | GPU % | PCIe rx MB/s | RSS GiB | Expert hit % | CPU-routed % | Spec |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for (label, n), rs in rows.items():
        hit = [100 * delta(r, "experts", "hits") / delta(r, "experts", "routes")
               for r in rs if delta(r, "experts", "routes")]
        cpu = [100 * delta(r, "experts", "cpu_routes") / delta(r, "experts", "routes")
               for r in rs if delta(r, "experts", "routes")]
        sp = [spec_stats(r) for r in rs]
        acc = ""
        mt = [r["_mtp"] for r in rs if "_mtp" in r]
        if mt:
            acc = "MTP accepted " + med([100 * a / b for a, b in mt if b], "{:.0f}") + " %"
        elif sp and sp[0]:
            keys = sorted(sp[0])
            acc = "; ".join(f"{k}={st.median([s.get(k, 0) for s in sp]):g}" for k in keys[:4])
        print(f"| {label} | {med([r.get('prompt_tokens') for r in rs], '{:.0f}')} "
              f"| {med([r['ttft_s'] for r in rs], '{:.2f}')} | {med([r.get('prompt_tok_s') for r in rs], '{:.0f}')} "
              f"| {med([r.get('gen_tok_s_client') for r in rs])} | {med([r.get('gpu_mem_peak_mib') for r in rs], '{:.0f}')} "
              f"| {med([r.get('gpu_util_mean') for r in rs], '{:.0f}')} | {med([r.get('pcie_rx_mb_s_mean') for r in rs], '{:.0f}')} "
              f"| {med([r.get('rss_peak_gib') for r in rs])} | {med(hit)} | {med(cpu)} | {acc} |")


def sci():
    rs = load("sci.jsonl")
    if not rs:
        return
    by = defaultdict(lambda: defaultdict(list))
    for r in rs:
        by[r["label"]][r["task"]].append(r)
    tasks = sorted({r["task"] for r in rs})
    print("\n| Config | " + " | ".join(tasks) + " | Total | Median s/task | Gen tok/s |")
    print("|---|" + "---:|" * (len(tasks) + 3))
    for label, t in by.items():
        cells, tot, n = [], 0, 0
        for k in tasks:
            x = t.get(k, [])
            p = sum(r["passed"] for r in x)
            tot, n = tot + p, n + len(x)
            cells.append(f"{p}/{len(x)}" if x else "—")
        allr = [r for x in t.values() for r in x]
        print(f"| {label} | " + " | ".join(cells) + f" | {tot}/{n} | {med([r['wall_s'] for r in allr], '{:.0f}')} "
              f"| {med([r.get('gen_tok_s_client') for r in allr])} |")


def agent():
    rs = load("agent.jsonl")
    if not rs:
        return
    by = defaultdict(list)
    for r in rs:
        by[(r["model"], r["mode"])].append(r)
    print("\n| Config | Mode | Six comparison tasks | With control | Median s/task |")
    print("|---|---|---:|---:|---:|")
    for (m, mode), x in by.items():
        six = [r for r in x if r["task"] != "routine_action"]
        print(f"| {m} | {mode} | {sum(r['status'] == 'PASS' for r in six)}/{len(six)} "
              f"| {sum(r['status'] == 'PASS' for r in x)}/{len(x)} | {med([r['runtime_seconds'] for r in x], '{:.0f}')} |")


if __name__ == "__main__":
    speed()
    sci()
    agent()
