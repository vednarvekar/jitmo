"""Training data for a MiniLM that picks the tool from the language model's structured answer
(doc 19). Takes requests from training/router_train.jsonl (never testset/heldout.txt), has the
model write {action, what, details} for each (rewrite.py --structured), and writes
{"text": "<action> <what> <details>", "label": "<skill id or OUT>"} lines.

usage: python tools/rewrite_probe/gen_structured.py <runtime-url> <out.jsonl> [per-skill] [none-count]
"""
import json, random, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rewrite as rw

ROOT = Path(__file__).resolve().parents[2]
url, out = sys.argv[1].rstrip("/"), sys.argv[2]
per = int(sys.argv[3]) if len(sys.argv) > 3 else 20
nones = int(sys.argv[4]) if len(sys.argv) > 4 else 120

by_title = {}
for f in sorted(ROOT.glob("skills/*.yaml")):
    t = f.read_text(encoding="utf-8")
    sid = re.search(r"^id:\s*(\S+)", t, re.M).group(1)
    title = re.search(r'^title:\s*"([^"]+)"', t, re.M)
    if title and not sid.startswith("account.") and sid != "stub.send":
        by_title[title.group(1)] = sid

heldout = {l.split("|")[2].lower() for l in open(ROOT / "testset/heldout.txt", encoding="utf-8")
           if not l.startswith("#") and l.count("|") >= 3}
rows, zero = {}, set()
for l in open(ROOT / "training/router_train.jsonl", encoding="utf-8"):
    m = json.loads(l)["messages"]
    listed = dict(re.findall(r"^(\d): (.+)$", m[0]["content"], re.M))
    text, ans = m[1]["content"], m[2]["content"].strip()
    if text.lower() in heldout:
        continue
    if ans == "0" and not listed:
        zero.add(text)
    elif listed.get(ans) in by_title:
        rows.setdefault(by_title[listed[ans]], set()).add(text)

rng = random.Random(1)
picked = [(t, s) for s, ts in sorted(rows.items()) for t in rng.sample(sorted(ts), min(per, len(ts)))]
picked += [(t, "OUT") for t in rng.sample(sorted(zero), min(nones, len(zero)))]
rng.shuffle(picked)
system = rw.SYSTEM_JSON.format(skills=rw.skills())
with open(out, "w", encoding="utf-8") as f:
    for i, (text, label) in enumerate(picked):
        s = rw.rewrite_json(url, "jitmo-router", system, text)
        f.write(json.dumps({"request": text, "text": s, "label": label}) + "\n")
        f.flush()
        if i % 50 == 0:
            print(f"{i}/{len(picked)}  {text!r} -> {s!r} ({label})", flush=True)
print(f"wrote {len(picked)} to {out}")
