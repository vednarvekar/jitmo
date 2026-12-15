"""Per-stage time of the early layers (stage_trace output) and Gemma timings (gemma_probe output).
Usage: python3 -I latency_stats.py <sandbox-design-dir>"""
import json, glob, statistics as st, sys
d = sys.argv[1]
def pct(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(p / 100 * len(v)))]
print("== early layers, microseconds per request (worker warm, container limited to 2 CPUs)")
rows = []
for f in sorted(glob.glob(f"{d}/latency/minilm-*.jsonl")):
    rows += [json.loads(l) for l in open(f, encoding="utf-8")]
rows = rows[1:] if rows else rows
print(f"requests measured: {len(rows)}")
for k in ["hinglish", "normalize", "direct", "minilm_plus_extract", "stub_router_only"]:
    v = [r["us"][k] for r in rows if k in r["us"]]
    if v: print(f"  {k:22s} p50 {pct(v,50):8.0f}   p95 {pct(v,95):8.0f}   max {max(v):8.0f}")
for f in sorted(glob.glob(f"{d}/latency/gemma-*.jsonl")):
    r = [json.loads(l) for l in open(f, encoding="utf-8")]
    r = [x for x in r if "reply" in x and x.get("predicted_ms") is not None]
    if not r: continue
    print(f"\n== {f.split('/')[-1]}: {len(r)} requests")
    for k, lab in [("wall_ms", "round trip ms"), ("prompt_ms", "prompt ms"), ("predicted_ms", "generate ms"), ("predicted_n", "tokens out"), ("prompt_n", "prompt tokens not cached"), ("cache_n", "prompt tokens from cache")]:
        v = [x[k] for x in r if x.get(k) is not None]
        if v: print(f"  {lab:26s} p50 {pct(v,50):8.1f}  p95 {pct(v,95):8.1f}  min {min(v):8.1f}")
