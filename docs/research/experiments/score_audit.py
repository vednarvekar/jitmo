"""Score jitmo-audit markdown reports.
right            = verdict pass
needless_ask     = failed, decision ASK (a question instead of the action)
declined         = failed, decision DECLINE ("I can't do that")
wrong_tool_ran   = failed, a tool ran (RUN/CONFIRM) and the routed skill is not the expected one (or the expected is 'none')
right_tool_bad   = failed, the right tool was picked but its values/wording/outcome failed the check"""
import os, re, sys
def load(path):
    rows = []
    for l in open(path, encoding="utf-8"):
        if not l.startswith("| ") or l.startswith("| skill") or l.startswith("|---"): continue
        c = [x.strip() for x in re.split(r"(?<!\\)\|", l.strip().strip("|"))]
        if len(c) < 7: continue
        m = re.search(r"route=(\S+?)@", c[6])
        if os.environ.get("ENGLISH") == "1" and c[1] == "hinglish": continue
        rows.append(dict(skill=c[0], kind=c[1], text=c[2].strip("`"), decision=c[4], what=c[5], verdict=c[6], route=m.group(1) if m else c[3].split("@")[0]))
    return rows
def summarise(rows):
    n = len(rows); ok = sum(r["verdict"] == "pass" for r in rows)
    f = [r for r in rows if r["verdict"] != "pass"]
    ask = sum(r["decision"] == "ASK" for r in f)
    dec = sum(r["decision"] == "DECLINE" for r in f)
    ran = [r for r in f if r["decision"] in ("RUN", "CONFIRM")]
    wrong = sum(r["route"] != r["skill"] for r in ran)
    return dict(n=n, right=ok, pct=round(100 * ok / n, 1), needless_ask=ask, declined=dec, wrong_tool_ran=wrong, right_tool_bad=len(ran) - wrong)
def by_kind(rows):
    d = {}
    for r in rows:
        c = d.setdefault(r["kind"], [0, 0]); c[0] += 1; c[1] += r["verdict"] == "pass"
    return {k: f"{v[1]}/{v[0]}" for k, v in sorted(d.items())}
if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = load(p); print(p.split("/")[-1], summarise(r), by_kind(r) if "-k" in sys.argv else "")
