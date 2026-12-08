"""Tool-encoder dataset with train / val / test splits (doc 19).

Sources (label = skill id or OUT):
  training/encoder_examples/*.txt   hand-written, "skill|request"
  training/claude_examples/*.txt    hand-written, messy request and its plain command
  training/encoder_public.jsonl     MASSIVE + CLINC150 mapped (gen_encoder_public.py)
  jitmo-gendata templates           filled and roughened (gen_rewrite_pairs), messy and plain forms
  training/encoder_gemma.jsonl      the tuned Gemma 270M's rewrites of requests above (optional)

Every request gets a fixed split from a hash of its text: 80% train, 10% val, 10% test. A Gemma
rewrite goes to the split of the request it was made from, so no test request leaks into train.
Requests equal or close (word Jaccard >= 0.7) to testset/heldout.txt are dropped: the held-out
set stays the final, unseen test.

usage: python training/build_encoder_data.py [--per-skill 80]
writes training/encoder_{train,val,test}.jsonl and training/encoder_pool.txt (the requests, for Gemma)
"""
import argparse, glob, hashlib, json, random, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "training"))
import gen_rewrite_pairs as g  # noqa: E402


def split_of(text):
    h = int(hashlib.md5(text.lower().strip().encode()).hexdigest(), 16) % 10
    return "val" if h == 0 else "test" if h == 1 else "train"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-skill", type=int, default=80, help="gendata requests per skill")
    ap.add_argument("--seed", type=int, default=5)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    heldout = {l.split("|")[2].lower().strip() for l in open(ROOT / "testset/heldout.txt", encoding="utf-8")
               if not l.startswith("#") and l.count("|") >= 3}
    held_words = [set(re.findall(r"\w+", h)) for h in heldout]

    rows = []  # (text, label, source)
    for f in sorted(glob.glob(str(ROOT / "training/encoder_examples/*.txt"))):
        for l in open(f, encoding="utf-8"):
            if l.startswith("#") or "|" not in l:
                continue
            lab, text = [x.strip() for x in l.rstrip("\n").split("|", 1)]
            rows.append((text, lab, "hand"))
            rows.append((g.roughen(text, rng), lab, "hand-typo"))
    for f in sorted(glob.glob(str(ROOT / "training/claude_examples/*.txt"))):
        for l in open(f, encoding="utf-8"):
            if l.startswith("#") or l.count("|") < 5:
                continue
            skill, messy, plain = [x.strip() for x in l.split("|")[:3]]
            lab = "OUT" if skill == "none" else skill
            rows.append((messy, lab, "hand"))
            if plain != "none":
                rows.append((plain, lab, "hand-plain"))
    for l in open(ROOT / "training/encoder_public.jsonl", encoding="utf-8"):
        r = json.loads(l)
        rows.append((r["text"], r["label"], r["src"].split(":")[0]))
    for skill, temps in sorted(g.TEMPLATES.items()):
        for _ in range(a.per_skill):
            t = rng.choice(temps)
            values = {k: rng.choice(g.FILL.get(k, ["x"])) for k in g.slots(t)}
            rows.append((g.roughen(g.fill(t, values), rng), skill, "gendata"))
            plain = g.SAME_MEANING.get(t) or next((p for p in g.PLAIN.get(skill, []) if g.slots(p) == g.slots(t)), None)
            if plain:
                rows.append((g.fill(plain, values), skill, "gendata-plain"))
    for t in g.NONE_REQUESTS:
        rows.append((t, "OUT", "gendata"))
        rows.append((g.roughen(t, rng), "OUT", "gendata"))

    gem = ROOT / "training/encoder_gemma.jsonl"
    gemma = [json.loads(l) for l in open(gem, encoding="utf-8")] if gem.exists() else []

    labels, dropped = {}, 0
    for text, lab, src in rows:
        k = text.lower().strip()
        if not k:
            continue
        w = set(re.findall(r"\w+", k))
        if k in heldout or any(len(w & h) / max(1, len(w | h)) >= 0.7 for h in held_words):
            dropped += 1
            continue
        labels.setdefault(k, {}).setdefault(lab, (text, src, split_of(text)))
    out = {"train": [], "val": [], "test": []}
    conflicts = 0
    for k, by in labels.items():
        if len(by) > 1:
            conflicts += 1
            continue
        (lab, (text, src, sp)), = by.items()
        out[sp].append({"text": text, "label": lab, "src": src})
    pool = [r["text"] for sp in out for r in out[sp]]
    added = 0
    for r in gemma:  # {"from": request, "text": rewrite, "label": label of the request}
        k = r["text"].lower().strip()
        if not k or k in labels or k == "none" or r["from"].lower().strip() not in labels:
            continue
        w = set(re.findall(r"\w+", k))
        if k in heldout or any(len(w & h) / max(1, len(w | h)) >= 0.7 for h in held_words):
            continue
        labels[k] = {r["label"]: None}
        out[split_of(r["from"])].append({"text": r["text"], "label": r["label"], "src": "gemma"})
        added += 1
    for sp, rs in out.items():
        rng.shuffle(rs)
        with open(ROOT / f"training/encoder_{sp}.jsonl", "w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r) + "\n")
    open(ROOT / "training/encoder_pool.txt", "w", encoding="utf-8").write(
        "\n".join(f"{t}" for t in pool) + "\n")
    print(f"{dropped} dropped near held-out, {conflicts} requests with two labels dropped, {added} gemma rewrites")
    for sp, rs in out.items():
        srcs = {}
        for r in rs:
            srcs[r["src"]] = srcs.get(r["src"], 0) + 1
        nout = sum(r["label"] == "OUT" for r in rs)
        print(f"{sp}: {len(rs)} rows ({nout} OUT, {len({r['label'] for r in rs})} labels)  {srcs}")


if __name__ == "__main__":
    main()
