"""Compare audit tables with and without Gemma: why cases newly fail, and actions that ran wrongly."""
import re

ASKED = re.compile(r'CHOICE "What would you like to do\?" \[([^\]]*)\]|CONFIRM "Did you mean: ([^"]*?)\?"')


def rows(path):
    out = []
    for line in open(path, encoding="utf-8"):
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) == 7 and (cells[6] == "pass" or cells[6].startswith("FAIL")):
            out.append(cells)
    return out


def acted_wrongly(r):
    # A failed case in which a connector call succeeded: something really happened.
    return r[6] != "pass" and re.search(r"CALL [^;]*=> \"", r[5]) is not None


for name in ("heldout", "vision_corpus", "audit_corpus"):
    a, b = rows(f"/s/results/{name}-rules.md"), rows(f"/s/results/{name}-gemma.md")
    assert [r[2] for r in a] == [r[2] for r in b], name
    lost = [y for x, y in zip(a, b) if x[6] == "pass" and y[6] != "pass"]
    gained = [y for x, y in zip(a, b) if x[6] != "pass" and y[6] == "pass"]
    asked = [r for r in lost if ASKED.search(r[5])]
    print(f"{name}: rows {len(a)}, pass {sum(r[6] == 'pass' for r in a)} -> {sum(r[6] == 'pass' for r in b)}; "
          f"newly failing {len(lost)} (stopped at a question {len(asked)}), newly passing {len(gained)}; "
          f"wrong actions that ran {sum(map(acted_wrongly, a))} -> {sum(map(acted_wrongly, b))}")
    for r in [r for r in lost if r not in asked][:4]:
        print("    other:", r[2], "=>", r[5][:150])

import glob

titles = {}
for f in glob.glob("/repo/skills/*.yaml"):
    t = open(f, encoding="utf-8").read()
    m = re.search(r'^title:\s*"([^"]+)"', t, re.M)
    titles[re.search(r"^id:\s*(\S+)", t, re.M).group(1)] = m.group(1) if m else ""
offered = total = 0
for name in ("heldout", "vision_corpus", "audit_corpus"):
    for x, y in zip(rows(f"/s/results/{name}-rules.md"), rows(f"/s/results/{name}-gemma.md")):
        m = ASKED.search(y[5])
        if x[6] == "pass" and y[6] != "pass" and m:
            total += 1
            skill = y[0]
            offered += bool(titles.get(skill)) and titles[skill] in (m.group(1) or m.group(2) or "")
print(f"newly stopped at a question: {total}; the right tool was offered in {offered}")
