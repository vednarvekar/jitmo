"""How good is each reader at the TOOL choice alone, on requests that should run one tool?
MiniLM on the cleaned text, MiniLM on the raw text, Gemma on the cleaned text, either, both (agree).
Usage: python3 -I readers.py <repo> <sandbox-design-dir>"""
import json, re, sys, collections
repo, d = sys.argv[1:3]
sys.argv = [sys.argv[0], repo, d, "/tmp/_unused"]
src = open(f"{repo}/crates/llm/src/structured.rs", encoding="utf-8").read()
ACT = dict(re.findall(r'\("([^"]+)",\s*"([a-z0-9_.]+)"\)', src.split("pub const ACTIONS")[1].split("];")[0]))
SETS = {"heldout": f"{repo}/testset/heldout.txt", "vision_corpus": f"{repo}/testset/vision_corpus.txt",
        "audit_corpus": f"{repo}/testset/audit_corpus.txt", "messy_typo": f"{repo}/testset/messy_typo.txt",
        "e2e": f"{d}/sets/e2e.txt"}

def corpus(path):
    out = []
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        s = line.rstrip("\n")
        if not s.strip() or s.lstrip().startswith("#"): continue
        p = s.split("|")
        if len(p) >= 4: out.append({"line": ln, "kind": p[1].strip(), "expect": p[3].strip()})
    return out

def wants(e):
    alts = [a.strip() for a in re.split(r" or |/", e.split(";")[0])]
    return {a[4:] for a in alts if a.startswith("run:")}

tot = collections.Counter(); bykind = collections.defaultdict(collections.Counter)
for name, path in SETS.items():
    tr = {json.loads(l)["line"]: json.loads(l) for l in open(f"{d}/trace/{name}.jsonl", encoding="utf-8")}
    gj = {}
    import glob
    for sub in ("gemma", "gemma_pass", "gemma_pass2"):
        for fn in sorted(glob.glob(f"{d}/{sub}/{name}.jsonl") + glob.glob(f"{d}/{sub}/{name}.[0-9a-z].jsonl")):
            for l in open(fn, encoding="utf-8"):
                r = json.loads(l)
                if "reply" in r: gj[r["line"]] = r
    for c in corpus(path):
        w = wants(c["expect"])
        if not w or c["line"] not in gj or "reply" not in gj[c["line"]]: continue
        t = tr[c["line"]]
        try: a = json.loads(gj[c["line"]]["reply"])["action"]; g = None if a == "none" else ACT.get(a)
        except Exception: g = "unusable"
        m = t["top3"][0][0] if t["top3"] else None
        mr = t["raw_top3"][0][0] if t["raw_top3"] else None
        ok_m, ok_mr, ok_g = m in w, mr in w, g in w
        sure = t["decision"] == "RUN" and t["top3"] and t["top3"][0][1] >= 0.95
        row = {"n": 1, "minilm": ok_m, "minilm_raw": ok_mr, "gemma": ok_g, "either": ok_m or ok_g, "both": ok_m and ok_g,
               "agree_right": (m == g and ok_m), "agree_wrong": (m == g and not ok_m and m is not None),
               "disagree": (m != g), "top3_has": any(x[0] in w for x in t["top3"]),
               "sure": bool(sure), "sure_wrong": bool(sure and not ok_m)}
        for k, v in row.items():
            tot[k] += int(v); bykind[c["kind"]][k] += int(v)
n = tot["n"]
print(f"requests that should run a tool and have a Gemma reading: {n}")
for k in ["minilm", "minilm_raw", "gemma", "either", "both", "top3_has", "agree_right", "agree_wrong", "disagree", "sure", "sure_wrong"]:
    print(f"  {k:12s} {tot[k]:5d}  {100*tot[k]/n:5.1f}%")
print("\nby kind (n, minilm%, gemma%, either%, both%):")
for k, v in sorted(bykind.items(), key=lambda kv: -kv[1]["n"]):
    if v["n"] >= 15:
        print(f"  {k:12s} n={v['n']:4d} minilm {100*v['minilm']/v['n']:5.1f}  gemma {100*v['gemma']/v['n']:5.1f}  either {100*v['either']/v['n']:5.1f}  both {100*v['both']/v['n']:5.1f}")
