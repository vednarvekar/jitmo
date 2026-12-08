"""The tuned Gemma 270M rewriter's real outputs for encoder training (doc 19): the encoder should
learn the sentences Gemma actually writes, not only clean templates.

Reads training/encoder_{train,val,test}.jsonl, rewrites a sample through a running jitmo-runtime,
writes training/encoder_gemma.jsonl ({"from", "text", "label"}); build_encoder_data.py then puts
each rewrite in the same split as the request it came from.

usage: python tools/rewrite_probe/gemma_rewrites.py <runtime-url> [--n 3000] [--structured --all]
"""
import argparse, json, random, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training"))
sys.path.insert(0, str(ROOT / "tools" / "rewrite_probe"))
import gen_rewrite_pairs  # noqa: E402
from rewrite import rewrite, rewrite_json  # noqa: E402
import gen_structured_pairs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--n", type=int, default=3000)
ap.add_argument("--model", default="jitmo-router")
ap.add_argument("--structured", action="store_true", help="the structured 270M: JSON -> 'action what details'")
ap.add_argument("--all", action="store_true", help="every row of every split, not a sample")
a = ap.parse_args()
rng = random.Random(9)
rows = [json.loads(l) for sp in ("train", "val", "test")
        for l in open(ROOT / f"training/encoder_{sp}.jsonl", encoding="utf-8")]
hand = [r for r in rows if r["src"].startswith("hand")]
gen = [r for r in rows if r["src"].startswith("gendata") and r["label"] != "OUT"]
pub = [r for r in rows if r["src"] in ("massive", "clinc") and r["label"] != "OUT"]
out = [r for r in rows if r["label"] == "OUT" and not r["src"].startswith("hand")]
pick = hand + rng.sample(gen, min(len(gen), 1000)) + rng.sample(pub, min(len(pub), 500)) + rng.sample(out, min(len(out), 300))
pick = [r for r in rows if r["src"] != "gemma"] if a.all else pick[:a.n]
outfile = ROOT / ("training/encoder_structured_gemma.jsonl" if a.structured else "training/encoder_gemma.jsonl")
t0 = time.time()
with open(outfile, "w", encoding="utf-8") as f:
    for i, r in enumerate(pick):
        if a.structured:
            new = rewrite_json(a.url.rstrip("/"), a.model, gen_structured_pairs.SYSTEM, r["text"], True)
        else:
            new = rewrite(a.url.rstrip("/"), a.model, gen_rewrite_pairs.SYSTEM, r["text"], True)
        f.write(json.dumps({"from": r["text"], "text": new, "label": r["label"]}) + "\n")
        if i % 200 == 0:
            print(f"{i}/{len(pick)}  {time.time() - t0:.0f}s  {r['text']!r} -> {new!r}", flush=True)
print(f"done {len(pick)} in {time.time() - t0:.0f}s")
