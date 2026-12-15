"""E7: TinyAgent-style multi-label tool selector. One sigmoid (one-vs-rest) per skill; every skill with p >= t is "selected".
The answer is then a SET: {} = none fits, {x} = run x, {x,y} = ask with both. No argmax, no separate OUT class (OUT rows are all-negative).
Two feature sets: char n-grams (TF-IDF 2-5) and the shipped fine-tuned MiniLM embedding (384-d). Same training rows as E1, tests never trained on.
Outcomes per request: run_right, run_wrong, ask_has_gold (set of 2-3 containing the gold), ask_no_gold, none_right (gold is OUT and set empty), none_wrong (gold is a tool, set empty),
wrong_on_out (gold is OUT but a tool was selected alone)."""
import sys, json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
sys.path.insert(0, "/exp")
from common import *
skills = load_skills(); rows = load_train(skills); sets = all_sets(skills)
test_texts = {r[0].lower() for n in ("heldout", "messy_typo", "messy24") for r in sets[n]}
rows = [(t, s) for t, s in rows if t.lower() not in test_texts]
ids = sorted(skills); ix = {s: i for i, s in enumerate(ids)}
Y = np.zeros((len(rows), len(ids)), dtype=int)
for r, (_, s) in enumerate(rows):
    if s != "OUT": Y[r, ix[s]] = 1
keep = Y.sum(0) > 0
print("rows", len(rows), "OUT rows", int((Y.sum(1) == 0).sum()), "skills with data", int(keep.sum()), "of", len(ids))
A = Mini(SB / "models/minilm_tools")
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
Xc = vec.fit_transform([t for t, _ in rows])
Xe = np.stack([A.embed(t) for t, _ in rows])
models = {}
models["char n-gram"] = (OneVsRestClassifier(LogisticRegression(C=20, solver="liblinear", max_iter=200)).fit(Xc, Y[:, keep]), lambda t: vec.transform([t]))
models["MiniLM embedding"] = (OneVsRestClassifier(LogisticRegression(C=20, solver="liblinear", max_iter=300)).fit(Xe, Y[:, keep]), lambda t: A.embed(t)[None, :])
kept = [s for s, k in zip(ids, keep) if k]
out = {}
for mname, (m, feat) in models.items():
    P = {}
    for n in ("messy_typo", "heldout", "messy24"):
        P[n] = [(m.predict_proba(feat(t))[0], g, k) for t, g, k, _ in sets[n]]
    for thr in (0.3, 0.5, 0.7):
        for n in ("messy_typo", "heldout", "messy24"):
            c = dict(run_right=0, run_wrong=0, ask_has_gold=0, ask_no_gold=0, none_right=0, none_wrong=0, wrong_on_out=0)
            for p, g, k in P[n]:
                S = [kept[i] for i in np.where(p >= thr)[0]]
                if len(S) == 0: c["none_right" if g == "OUT" else "none_wrong"] += 1
                elif len(S) == 1:
                    if g == "OUT": c["wrong_on_out"] += 1
                    elif S[0] == g: c["run_right"] += 1
                    else: c["run_wrong"] += 1
                else: c["ask_has_gold" if g in S else "ask_no_gold"] += 1
            out[f"{mname} t={thr} {n}"] = c
            print(f"{mname:18s} t={thr} {n:10s} n={len(P[n]):3d} " + " ".join(f"{k}={v}" for k, v in c.items()), flush=True)
json.dump(out, open("/exp/results/e7_multilabel_en.json", "w"), indent=1)
