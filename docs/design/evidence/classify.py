"""Blame every failing request on the FIRST layer of the engine that went wrong.
Inputs (made by run-audit.sh, stage_trace.rs, gemma_probe.py):
  results/<set>-rules.md, results/<set>-gemma.md   audit tables (rules+MiniLM, and the app as it runs)
  trace/<set>.jsonl                                 what each early layer did (stage_trace)
  gemma/<set>.jsonl                                 the structured Gemma's reply to the cleaned text
  the corpus file                                    the expectation of every request
Usage: python3 -I classify.py <repo> <sandbox-design-dir> <out-dir>
Order of layers (the order a request goes through them):
  1 cleanup   hinglish::to_english + normalize  (rewrites the text before anything else)
  2 keyword   normalize::direct_skill / work_skill (a keyword rule that picks the tool, no model)
  3 minilm    the tool encoder's top tool is wrong
  4 agree     MiniLM was right (or Gemma was), but the threshold / agree rule turned it into a question
  5 gemma     Gemma overruled a right MiniLM
  6 slot      right tool, but a value is missing or wrong (extractor / resolver / typed value)
  7 connector right tool and values, the connector's own parser or action failed
  8 output    only an output-quality rule (G*) failed, not the understanding
  protocol    a connector call or a late failure was used to find out a value was missing
  outofscope  no skill fits; the app asked or guessed instead of declining
  missing     the request needs a capability no skill has
  9 world     the audit world has no network, so a web answer cannot be right (not an engine fault)
  10 test     the expectation, not the engine, looks wrong (manual)
"""
import json, re, sys, collections, pathlib

repo, d, out = sys.argv[1:4]
OUT = pathlib.Path(out); OUT.mkdir(parents=True, exist_ok=True)
SETS = {"heldout": "testset/heldout.txt", "vision_corpus": "testset/vision_corpus.txt",
        "audit_corpus": "testset/audit_corpus.txt", "messy_typo": "testset/messy_typo.txt",
        "e2e": None}
src = open(f"{repo}/crates/llm/src/structured.rs", encoding="utf-8").read()
ACT = dict(re.findall(r'\("([^"]+)",\s*"([a-z0-9_.]+)"\)', src.split("pub const ACTIONS")[1].split("];")[0]))

def corpus(path):
    cases = []
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        s = line.rstrip("\n")
        if not s.strip() or s.lstrip().startswith("#"):
            continue
        p = s.split("|")
        if len(p) < 4:
            continue
        cases.append({"line": ln, "skill": p[0].strip(), "kind": p[1].strip(), "input": p[2].strip(),
                      "expect": p[3].strip(), "note": "|".join(p[4:]).strip()})
    return cases

def rows(path):
    res = []
    for line in open(path, encoding="utf-8"):
        c = [x.strip() for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(c) == 7 and (c[6] == "pass" or c[6].startswith("FAIL")):
            res.append(c)
    return res

CALL = re.compile(r'CALL ([a-z0-9_]+)\.([a-z0-9_]+)\((.*?)\) => (ERR )?"')
def facts(what):
    calls = [(m.group(1), m.group(2), m.group(4) is None) for m in CALL.finditer(what)]
    return {"ran_ok": any(ok for _, _, ok in calls), "calls": calls,
            "asked": bool(re.search(r'\b(CHOICE|CONFIRM|ASK)\b', what)),
            "failed": "FAILED" in what, "cancelled": 'DONE "Cancelled."' in what,
            "err": [m for m in re.findall(r'=> ERR "([^"]*)"', what)]}

def skill_steps():
    import glob
    m = {}
    for f in glob.glob(f"{repo}/skills/*.yaml"):
        t = open(f, encoding="utf-8").read()
        sid = re.search(r"^id:\s*(\S+)", t, re.M).group(1)
        m[sid] = set(re.findall(r"connector:\s*(\w+)\s*\n\s*action:\s*(\w+)", t))
    return m
STEPS = skill_steps()

def gemma_skill(rec):
    try:
        a = json.loads(rec["reply"])["action"]
    except Exception:
        return "unusable", {}
    full = {}
    try:
        full = json.loads(rec["reply"])
    except Exception:
        pass
    return (None if a == "none" else ACT.get(a, "unknown")), full

def derive(tr, g):
    """What flow.rs::run decides, from the same inputs (decide, sure_alone, agree)."""
    if tr["direct"]:
        return ("RUN", tr["direct"], "keyword")
    top = tr["top3"][0] if tr["top3"] else None
    dec = tr["decision"]
    if dec in ("CHAINED",):
        return (dec, None, "chain")
    sure = dec == "RUN" and top and top[1] >= 0.95
    if sure:
        return ("RUN", top[0], "minilm-sure")
    mine = None if dec == "DECLINE" else (top[0] if top else None)
    if g == "unusable":
        return (dec, top[0] if top else None, "minilm-only")
    theirs = g if g not in (None, "unknown") else None
    if mine and theirs and mine == theirs:
        return ("RUN", mine, "agree")
    if mine and theirs:
        return ("ASK", mine + "|" + theirs, "disagree")
    if mine or theirs:
        return ("CONFIRM", mine or theirs, "one-reader")
    return ("DECLINE", None, "none")

def expect_parts(e):
    prim = e.split(";")[0].strip()
    alts = [a.strip() for a in re.split(r" or |/", prim)]
    runs = [a[4:] for a in alts if a.startswith("run:")]
    fails = [a[5:] for a in alts if a.startswith("fail:")]
    kinds = {a.split(":")[0] for a in alts}
    return alts, runs, fails, kinds

def classify(case, tr, gj, rg, rr):
    verdict = rg[6]
    f = facts(rg[5])
    alts, runs, fails, kinds = expect_parts(case["expect"])
    G = re.findall(r"\bG\d+\b", verdict)
    Efail = bool(re.search(r"\bE ", verdict))
    gsk, gfull = gemma_skill(gj) if gj else ("unusable", {})
    dec, final, how = derive(tr, gsk)
    mini = tr["top3"][0][0] if tr["top3"] else None
    mini_s = tr["top3"][0][1] if tr["top3"] else 0
    raw = tr["raw_top3"][0][0] if tr["raw_top3"] else None
    want = runs[0] if runs else (fails[0] if fails else None)
    info = {"dec": dec, "final": final, "how": how, "mini": mini, "mini_s": round(mini_s, 2), "gemma": gsk,
            "direct": tr["direct"], "ran_ok": f["ran_ok"], "G": G}
    # only an output-quality rule failed, the understanding was as expected
    if G and not Efail:
        return "output", "output rule " + ",".join(sorted(set(G))), info
    if f["err"] and re.search(r"internet connection|network", f["err"][0], re.I):
        return "world", "the audit world has no network: " + f["err"][0][:50], info
    # ---- nothing should have run: decline / ask / fail / done (a capability wish)
    if not runs:
        wish = "done" in kinds and not ({"decline", "ask"} & kinds)
        if wish:
            return "missing", "needs a capability no skill has (expected an answer or an action)", info
        if f["ran_ok"]:
            if how == "keyword":
                return "keyword", "a keyword rule ran it", info
            if how in ("minilm-sure", "agree", "minilm-only"):
                return "minilm", f"MiniLM {mini}@{mini_s:.2f} said run ({how}) for a request no skill fits", info
            return "slot", "ran with a value the request did not carry", info
        if re.search(r"no quick-choice option contains|nothing shown contains", verdict) and not re.search(r"expected (ask|decline)", verdict):
            return "test", "the expectation checks the wording of a choice label", info
        if case["kind"] == "partial" and (f["calls"] or f["failed"]):
            return "protocol", "a connector call (or a late failure) was used to find out that a value was missing", info
        if case["kind"] == "partial" and f["asked"]:
            return "test", "a bare request: asking what is missing is a better answer than declining", info
        return "outofscope", f"no skill fits; MiniLM {mini}@{mini_s:.2f}, Gemma {gsk}: {how}; the app asked or failed instead of declining", info
    # ---- a given skill should have run
    want = runs[0]
    if how == "keyword" and final not in runs:
        return "keyword", f"keyword rule chose {final}, wanted {want}", info
    if final not in runs or dec != "RUN":
        if mini in runs:
            if how == "disagree" or (gsk not in (None, "unusable", "unknown") and gsk not in runs and mini_s >= 0.5):
                return "gemma", f"MiniLM right ({mini_s:.2f}); Gemma said {gsk}: the agree rule asks", info
            return "agree", f"right tool at {mini_s:.2f}, not sure enough: asked to confirm", info
        if raw in runs and tr["norm"].lower() != tr["said"].lower():
            return "cleanup", "the cleanup made MiniLM wrong (raw text was right)", info
        top3 = [t[0] for t in tr["top3"]]
        if gsk in runs:
            return "minilm", f"MiniLM said {mini}@{mini_s:.2f}; Gemma was right but the app could only ask", info
        if any(r in top3 for r in runs):
            return "minilm", f"MiniLM had the right tool #{[top3.index(r) for r in runs if r in top3][0]+1}; Gemma {gsk}", info
        return "minilm", f"MiniLM said {mini}@{mini_s:.2f}; Gemma {gsk}; wanted {want}", info
    # right tool was chosen and went through; then the value / connector
    if f["err"]:
        return "connector", "connector error: " + f["err"][0][:60], info
    if f["asked"] or f["cancelled"]:
        return "slot", "asked for a value the request already had", info
    return "slot", "ran with a wrong or missing value: " + re.sub(r"\s+", " ", verdict)[:90], info

def main():
    allrows = []
    for name, cpath in SETS.items():
        cp = f"{repo}/{cpath}" if cpath else f"{d}/sets/e2e.txt"
        cases = corpus(cp)
        tr = [json.loads(l) for l in open(f"{d}/trace/{name}.jsonl", encoding="utf-8")]
        gj = {}
        import glob
        for sub in ("gemma", "gemma_pass", "gemma_pass2"):
            for fn in sorted(glob.glob(f"{d}/{sub}/{name}.jsonl") + glob.glob(f"{d}/{sub}/{name}.[0-9a-z].jsonl")):
                for l in open(fn, encoding="utf-8"):
                    r = json.loads(l)
                    if "reply" in r: gj[r["line"]] = r
        rg, rr = rows(f"{d}/results/{name}-gemma.md"), rows(f"{d}/results/{name}-rules.md")
        assert len(cases) == len(tr) == len(rg) == len(rr), (name, len(cases), len(tr), len(rg), len(rr))
        for c, t, a, b in zip(cases, tr, rg, rr):
            assert c["line"] == t["line"]
            row = {"set": name, **c, "pass_rules": b[6] == "pass", "pass_gemma": a[6] == "pass"}
            if a[6] != "pass":
                cls, why, info = classify(c, t, gj.get(c["line"]), a, b)
                row.update({"class": cls, "why": why, **info})
            f = facts(a[5])
            row["ran_ok"] = f["ran_ok"]
            row["wrong_ran"] = a[6] != "pass" and f["ran_ok"]
            row["wrong_ran_rules"] = b[6] != "pass" and facts(b[5])["ran_ok"]
            row["verdict"] = a[6][:200]; row["what"] = a[5][:300]
            allrows.append(row)
    json.dump(allrows, open(OUT / "classified.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # tables
    md = []
    names = list(SETS)
    md.append("| set | requests | pass: rules+MiniLM | pass: app as it runs (+Gemma) | wrong ran, rules+MiniLM | wrong ran, with Gemma |")
    md.append("|---|---:|---:|---:|---:|---:|")
    T = [0, 0, 0, 0, 0]
    for n in names:
        r = [x for x in allrows if x["set"] == n]
        v = [len(r), sum(x["pass_rules"] for x in r), sum(x["pass_gemma"] for x in r), sum(x["wrong_ran_rules"] for x in r), sum(x["wrong_ran"] for x in r)]
        T = [a + b for a, b in zip(T, v)]
        md.append(f"| {n} | {v[0]} | {v[1]} | {v[2]} | {v[3]} | {v[4]} |")
    md.append(f"| **all** | **{T[0]}** | **{T[1]}** | **{T[2]}** | **{T[3]}** | **{T[4]}** |")
    md.append("")
    LAYERS = ["cleanup", "keyword", "minilm", "agree", "gemma", "slot", "connector", "protocol", "outofscope", "missing", "output", "world", "test"]
    md.append("| first wrong layer | " + " | ".join(names) + " | all | of which ran something |")
    md.append("|---|" + "---:|" * (len(names) + 2))
    for L in LAYERS:
        cells = []
        for n in names:
            cells.append(sum(1 for x in allrows if x["set"] == n and x.get("class") == L))
        ran = sum(1 for x in allrows if x.get("class") == L and x["wrong_ran"])
        md.append(f"| {L} | " + " | ".join(map(str, cells)) + f" | {sum(cells)} | {ran} |")
    fails = [x for x in allrows if not x["pass_gemma"]]
    md.append(f"| **failing in total** | " + " | ".join(str(sum(1 for x in fails if x["set"] == n)) for n in names) + f" | {len(fails)} | {sum(x['wrong_ran'] for x in fails)} |")
    (OUT / "failure-classes.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    # samples
    by = collections.defaultdict(list)
    for x in fails:
        by[x["class"]].append(x)
    with open(OUT / "failure-samples.md", "w", encoding="utf-8") as f:
        for L in LAYERS:
            f.write(f"\n## {L} ({len(by[L])})\n\n| set | kind | request | expected | why | outcome |\n|---|---|---|---|---|---|\n")
            for x in by[L]:
                f.write(f"| {x['set']} | {x['kind']} | `{x['input']}` | {x['expect'][:40]} | {x['why'][:90]} | {x['what'][:110].replace('|','/')} |\n")

main()
