"""Does the structured Gemma's own `what` / `details` already hold the value the test expects?
Only e2e rows whose expectation checks a value (arg=key~text or url~text). The engine today throws
`what` and `details` away; this asks how much it throws away.
Usage: python3 -I values_check.py <sandbox-design-dir> <classified.json>"""
import json, re, sys, glob
d, cj = sys.argv[1:3]
cases = {}
for ln, line in enumerate(open(f"{d}/sets/e2e.txt", encoding="utf-8"), 1):
    s = line.rstrip("\n")
    if not s.strip() or s.startswith("#"): continue
    p = s.split("|")
    if len(p) >= 4: cases[ln] = {"input": p[2], "expect": p[3], "kind": p[1]}
gem = {}
for sub in ("gemma", "gemma_pass", "gemma_pass2"):
    try:
        for l in open(f"{d}/{sub}/e2e.jsonl", encoding="utf-8"):
            r = json.loads(l); gem[r["line"]] = r
    except FileNotFoundError: pass
cls = {r["line"]: r for r in json.load(open(cj, encoding="utf-8")) if r["set"] == "e2e"}
def needles(e):
    out = []
    for m in e.split(";")[1:]:
        m = m.strip()
        mm = re.match(r"(?:arg=\w+|url)~(.+)$", m)
        if mm: out.append(mm.group(1).strip().lower())
    return out
rows = []
for ln, c in cases.items():
    n = needles(c["expect"])
    if not n or ln not in gem or "reply" not in gem[ln]: continue
    try: j = json.loads(gem[ln]["reply"])
    except Exception: j = {}
    blob = (str(j.get("what", "")) + " " + str(j.get("details", ""))).lower().replace("%20", " ")
    has = all(x.replace("+", " ") in blob for x in n)
    rows.append((ln, c, cls[ln]["pass_gemma"], has, j.get("action"), j.get("what"), j.get("details")))
N = len(rows)
eng = sum(r[2] for r in rows); g = sum(r[3] for r in rows)
both = sum(r[2] and r[3] for r in rows); gonly = sum((not r[2]) and r[3] for r in rows); eonly = sum(r[2] and not r[3] for r in rows)
print(f"e2e requests that check a value: {N}")
print(f"  engine passes today:                       {eng} ({100*eng/N:.0f}%)")
print(f"  Gemma what/details already hold the value: {g} ({100*g/N:.0f}%)")
print(f"  both {both}; only the engine {eonly}; only Gemma's reading {gonly}")
print("\nrows where the engine fails but Gemma's reading holds the value:")
for r in rows:
    if (not r[2]) and r[3]: print("  ", r[1]["input"], "|", r[1]["expect"], "|", r[4], r[5], r[6])
print("\nrows where the engine passes but Gemma's reading lacks the value (first 12):")
for r in [r for r in rows if r[2] and not r[3]][:12]: print("  ", r[1]["input"], "|", r[1]["expect"], "|", r[4], r[5], r[6])
