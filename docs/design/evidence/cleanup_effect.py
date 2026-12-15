"""What do the cleanup layer (hinglish + normalize) and the keyword rule (direct_skill) do to the tool choice?
Only requests that should run one tool. Uses the stage traces (no Gemma needed).
Usage: python3 -I cleanup_effect.py <repo> <sandbox-design-dir>"""
import json, sys, collections, re
repo, d = sys.argv[1:3]
SETS = {"heldout": f"{repo}/testset/heldout.txt", "vision_corpus": f"{repo}/testset/vision_corpus.txt",
        "audit_corpus": f"{repo}/testset/audit_corpus.txt", "messy_typo": f"{repo}/testset/messy_typo.txt",
        "e2e": f"{d}/sets/e2e.txt"}
def corpus(path):
    out = {}
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        s = line.rstrip("\n")
        if not s.strip() or s.lstrip().startswith("#"): continue
        p = s.split("|")
        if len(p) >= 4: out[ln] = {"kind": p[1].strip(), "expect": p[3].strip(), "input": p[2].strip()}
    return out
def wants(e):
    alts = [a.strip() for a in re.split(r" or |/", e.split(";")[0])]
    return {a[4:] for a in alts if a.startswith("run:")}
cx = collections.Counter(); kw = collections.Counter(); changed = collections.Counter(); ex = collections.defaultdict(list)
total = 0; n_h = n_n = 0; n_run = 0
for name, path in SETS.items():
    c = corpus(path)
    for l in open(f"{d}/trace/{name}.jsonl", encoding="utf-8"):
        t = json.loads(l); case = c[t["line"]]; w = wants(case["expect"])
        total += 1
        if t["hinglish"] is not None: n_h += 1
        if t["norm"].lower() != (t["hinglish"] or t["said"]).lower(): n_n += 1
        if not w: continue
        n_run += 1
        raw = t["raw_top3"][0][0] if t["raw_top3"] else None
        nrm = t["top3"][0][0] if t["top3"] else None
        text_changed = t["norm"].lower().strip() != t["said"].lower().strip()
        if text_changed:
            key = ("raw right" if raw in w else "raw wrong", "cleaned right" if nrm in w else "cleaned wrong")
            cx[key] += 1
            if key == ("raw right", "cleaned wrong"): ex["cleanup HURT"].append((t["said"], t["norm"], raw, nrm))
            if key == ("raw wrong", "cleaned right"): ex["cleanup HELPED"].append((t["said"], t["norm"], raw, nrm))
        if t["direct"]:
            kw["keyword rule fired"] += 1
            kw["  and right" if t["direct"] in w else "  and WRONG"] += 1
            if t["direct"] not in w:
                ex["keyword WRONG"].append((t["said"], t["direct"], sorted(w), "MiniLM said " + str(t["top3"][0] if t["top3"] else None)))
                if (t["top3"][0][0] if t["top3"] else None) in w: kw["  (wrong, but MiniLM was right: the rule overruled it)"] += 1
            elif (t["top3"][0][0] if t["top3"] else None) not in w: kw["  (right, and MiniLM was wrong: the rule rescued it)"] += 1
            if (t["top3"][0][0] if t["top3"] else None) in w and t["direct"] in w: kw["  right, MiniLM also right (rule not needed)"] += 1
print(f"requests {total}; Hinglish rewrite changed {n_h}; normalize changed {n_n} more; requests that should run a tool: {n_run}")
print("text changed by cleanup, MiniLM top tool on raw vs on cleaned text:")
for k, v in sorted(cx.items()): print("  ", k, v)
print("keyword rule (direct_skill):")
for k, v in kw.items(): print("  ", k, v)
for k, v in ex.items():
    print(f"\n{k} ({len(v)}):")
    for r in v[:14]: print("   ", r)

# ---- how far can MiniLM's score be trusted? (rows that should run one tool)
print("\nMiniLM top-1 score vs being right (cleaned text; requests that should run a tool):")
buckets = [(0.95, 1.01), (0.8, 0.95), (0.5, 0.8), (0.3, 0.5), (0.0, 0.3)]
agg = collections.Counter(); ok = collections.Counter(); qs = collections.Counter()
for name, path in SETS.items():
    c = corpus(path)
    for l in open(f"{d}/trace/{name}.jsonl", encoding="utf-8"):
        t = json.loads(l); w = wants(c[t["line"]]["expect"])
        if not w or not t["top3"]: continue
        s = t["top3"][0][1]
        for lo, hi in buckets:
            if lo <= s < hi:
                agg[(lo, hi)] += 1; ok[(lo, hi)] += t["top3"][0][0] in w
for b in buckets:
    n = agg[b]
    print(f"  score {b[0]:.2f}-{min(b[1],1.0):.2f}: {n:4d} requests, top tool right in {ok[b]:4d} ({100*ok[b]/max(n,1):.0f}%)")
