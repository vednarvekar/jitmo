"""Count code size, branches and hand-written phrase lists per file (non-test code only).
Run: python3 -I count_structure.py <repo-root>   (read-only; prints a markdown table)
A "phrase list" is a Rust slice `&[ "a", "b", ... ]` (or tuples of strings) made only of
string literals; each literal is one hand-written entry."""
import re, sys, pathlib

root = pathlib.Path(sys.argv[1])
GROUPS = {
    "text cleanup (core)": ["crates/core/src/normalize.rs", "crates/core/src/hinglish.rs", "crates/core/src/followup.rs"],
    "flow + routing (core)": ["crates/core/src/flow.rs", "crates/core/src/router.rs", "crates/core/src/clarify.rs",
                              "crates/core/src/plan.rs", "crates/core/src/known.rs", "crates/core/src/learned.rs",
                              "crates/core/src/retrieval.rs", "crates/core/src/grounding.rs"],
    "slot values (core resolver)": ["crates/core/src/resolver.rs"],
    "slot extraction (worker)": ["crates/model-worker/src/rules.rs", "crates/model-worker/src/refine.rs",
                                 "crates/model-worker/src/extractor.rs", "crates/model-worker/src/ner.rs"],
    "tool encoder (worker)": ["crates/model-worker/src/router.rs", "crates/model-worker/src/engine.rs"],
    "language model client": ["crates/llm/src/lib.rs", "crates/llm/src/structured.rs", "crates/llm/src/runtime.rs"],
}
conn = sorted(str(p.relative_to(root)).replace("\\", "/") for p in (root / "crates/connectors/src").glob("*.rs"))
GROUPS["connectors (all)"] = conn

LIST = re.compile(r"&\[((?:\s*(?:\(\s*)?\"(?:[^\"\\]|\\.)*\"(?:\s*,\s*\"(?:[^\"\\]|\\.)*\")*\s*(?:\)\s*)?,?\s*)+)\]", re.S)
STR = re.compile(r"\"(?:[^\"\\]|\\.)*\"")
BRANCH = re.compile(r"\bif\b|\bmatch\b|\belse\b|=>|&&|\|\|")

def nontest(text):
    i = text.find("#[cfg(test)]")
    return text if i < 0 else text[:i]

def stats(path):
    t = (root / path).read_text(encoding="utf-8")
    body = nontest(t)
    lines = body.count("\n")
    lists = LIST.findall(body)
    entries = sum(len(STR.findall(l)) for l in lists)
    ifs = len(re.findall(r"\bif\b", body)); ms = len(re.findall(r"\bmatch\b", body))
    arms = len(re.findall(r"=>", body))
    return lines, t.count("\n") - lines, len(lists), entries, ifs, ms, arms

print("| group | non-test lines | test lines | phrase lists | list entries | `if` | `match` | `=>` arms |")
print("|---|---:|---:|---:|---:|---:|---:|---:|")
tot = [0] * 7
per_file = []
for g, files in GROUPS.items():
    s = [0] * 7
    for f in files:
        if not (root / f).exists():
            continue
        x = stats(f)
        per_file.append((f, x))
        s = [a + b for a, b in zip(s, x)]
    tot = [a + b for a, b in zip(tot, s)]
    print(f"| {g} | " + " | ".join(f"{v:,}" for v in s) + " |")
print("| **all** | " + " | ".join(f"**{v:,}**" for v in tot) + " |")
print()
print("| file | non-test lines | phrase lists | list entries | `if` | `match` | `=>` |")
print("|---|---:|---:|---:|---:|---:|---:|")
for f, x in sorted(per_file, key=lambda r: -r[1][0])[:25]:
    print(f"| {f} | {x[0]:,} | {x[2]} | {x[3]:,} | {x[4]} | {x[5]} | {x[6]} |")
