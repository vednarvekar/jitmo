"""Routing score from a `jitmo-audit --verbose` log (doc 19). A rewrite of "none" counts as a decline.

usage: python tools/rewrite_probe/score.py <audit.log> <corpus.txt>
"""
import re, sys

log, corpus = sys.argv[1], sys.argv[2]
expect = {}
for line in open(corpus, encoding="utf-8"):
    p = line.rstrip("\n").split("|")
    if not line.startswith("#") and len(p) >= 4:
        expect.setdefault(p[2], []).append(p[3].split(";")[0])

cases, cur = [], None
for line in open(log, encoding="utf-8", errors="replace"):
    m = re.match(r'^(ok  |FAIL) \[[^\]]*\] "(.*)"$', line.rstrip("\n"))
    if m:
        cur = [m.group(1).strip(), m.group(2)]
        continue
    m = re.match(r"^\s+route=(\S+)@[\d.]+ oos=[\d.]+ -> (\w+)", line)
    if cur and m:
        cases.append((cur[0], cur[1], m.group(1), m.group(2)))
        cur = None

n = sure = unsure = wrong_run = decl_ok = decl_n = passed = 0
for status, text, route, decision in cases:
    want = expect.get(text, ["?"]).pop(0) if expect.get(text) else "?"
    n += 1
    passed += status == "ok"
    if text == "none":
        decision, route = "DECLINE", "-"
    if want == "decline":
        decl_n += 1
        decl_ok += decision == "DECLINE"
    elif want.startswith("run:"):
        s = want[4:]
        if route == s and decision == "RUN":
            sure += 1
        elif route == s:
            unsure += 1
        elif decision == "RUN":
            wrong_run += 1
tools = n - decl_n
print(f"{log.rsplit('/',1)[-1]}: {n} cases, end-to-end pass {passed}")
print(f"  tool cases {tools}: right and sure {sure}, right but asks {unsure}, top-1 right {sure+unsure} ({(sure+unsure)/tools:.1%}), wrong tool run without asking {wrong_run}")
print(f"  decline cases {decl_n}: declined {decl_ok}")
