"""E1: how else can the TOOL be chosen from messy text? Compare, on the same requests:
 A  the shipped MiniLM head                      (what the app does)
 B  the typo-trained MiniLM head                 (minilm_tools_typo_out)
 C  kNN over the fine-tuned MiniLM embeddings of the training rows
 D  base all-MiniLM-L6-v2 kNN over ONLY the skills' own example sentences (semantic-router style, no training)
 E  char n-gram TF-IDF + logistic regression    (Rasa 'sparse features' idea)
 F  E trained with typo-augmented copies
 and 'act only if two readers agree, else ask' combinations + a calibrated act-or-ask threshold.
Metrics per test set: right (tool or correct decline), wrong action (ran a different tool), ask (readers disagree / low confidence)."""
import json, random, sys, time
import numpy as np
from collections import defaultdict
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
import torch
from transformers import AutoTokenizer, AutoModel
sys.path.insert(0, "/exp")
from common import *

skills = load_skills()
rows = load_train(skills)
sets = all_sets(skills)
test_names = ["heldout", "messy_typo", "messy24"]
test_texts = {r[0].lower() for n in test_names for r in sets[n]}
rows = [(t, s) for t, s in rows if t.lower() not in test_texts]  # never train on a test request
print(f"train rows {len(rows)}; skills {len(skills)}; tests", {n: len(sets[n]) for n in sets})
rng = random.Random(7)

A = Mini(SB / "models/minilm_tools")
B = Mini(SB / "models/minilm_tools_typo_out")
classes = A.classes
cidx = {c: i for i, c in enumerate(classes)}

# C: embeddings of training rows with the fine-tuned encoder
t0 = time.time()
trE = np.stack([A.embed(t) for t, _ in rows]); trY = np.array([cidx[s] for _, s in rows])
print(f"embedded {len(rows)} training rows in {time.time()-t0:.0f}s")

def knn(E, Y, v, k=5):
    s = E @ v
    top = np.argsort(-s)[:k]
    p = np.zeros(len(classes))
    for i in top:
        p[Y[i]] += max(s[i], 0) ** 4
    return p / max(p.sum(), 1e-9), s[top[0]]

# D: base model kNN over skill examples only
tokb = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")
base = AutoModel.from_pretrained("sentence-transformers/all-MiniLM-L6-v2").eval()
def bembed(texts):
    out = []
    for i in range(0, len(texts), 64):
        b = tokb(texts[i:i+64], padding=True, truncation=True, max_length=64, return_tensors="pt")
        with torch.no_grad():
            h = base(**b).last_hidden_state
        m = b["attention_mask"].unsqueeze(-1)
        v = (h * m).sum(1) / m.sum(1)
        out.append(torch.nn.functional.normalize(v, dim=1).numpy())
    return np.concatenate(out)
ex = [(re.sub(r"[{}]", "", e), sid) for sid, v in skills.items() for e in v["examples"]]
exE, exY = bembed([e for e, _ in ex]), np.array([cidx[s] for _, s in ex])
print("skill examples:", len(ex))
allE = bembed([t for t, _ in rows])

# E/F: char n-gram LR
def fit_char(texts, ys):
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=True)
    X = vec.fit_transform(texts)
    lr = LogisticRegression(C=20, max_iter=300).fit(X, ys)
    return vec, lr
E_vec, E_lr = fit_char([t for t, _ in rows], trY)
aug = [(typo_text(t, rng), s) for t, s in rows for _ in range(2)]
F_vec, F_lr = fit_char([t for t, _ in rows] + [t for t, _ in aug], list(trY) + [cidx[s] for _, s in aug])
def lr_probs(vec, lr, text):
    p = np.zeros(len(classes)); p[lr.classes_] = lr.predict_proba(vec.transform([text]))[0]; return p

def readers(text):
    ea = A.embed(text)
    r = {}
    r["A head"] = A.probs_from_emb(ea)
    r["B typo head"] = B.probs(text)
    r["C kNN ft-emb"] = knn(trE, trY, ea)[0]
    be = bembed([text])[0]
    r["D base kNN skill-examples"] = knn(exE, exY, be)[0]
    r["D2 base kNN all-train"] = knn(allE, trY, be)[0]
    r["E char-ngram LR"] = lr_probs(E_vec, E_lr, text)
    r["F char-ngram LR +typo aug"] = lr_probs(F_vec, F_lr, text)
    return r

cache = {}
def get(text):
    if text not in cache:
        cache[text] = readers(text)
    return cache[text]

def score(preds, gold):
    """preds: class index or -1 (ask)."""
    right = sum(1 for p, g in zip(preds, gold) if p == cidx[g])
    ask = sum(1 for p in preds if p == -1)
    wrong = sum(1 for p, g in zip(preds, gold) if p != -1 and p != cidx[g] and classes[p] != "OUT")
    return right, wrong, ask

OUT = cidx["OUT"]
res = {}
def report(name, fn):
    line = [name]
    for n in test_names:
        rs = sets[n]
        preds = [fn(t) for t, *_ in rs]
        r, w, a = score(preds, [g for _, g, *_ in rs])
        res.setdefault(name, {})[n] = dict(n=len(rs), right=r, wrong=w, ask=a)
        line.append(f"{n}: right {r}/{len(rs)} wrong {w} ask {a}")
    print(" | ".join(line), flush=True)

readers_names = list(get("open notepad").keys())
for nm in readers_names:
    report(nm, lambda t, nm=nm: int(get(t)[nm].argmax()))

def agree(a, b):
    def f(t):
        r = get(t); x, y = int(r[a].argmax()), int(r[b].argmax())
        return x if x == y else -1
    return f
report("A+E agree else ask", agree("A head", "E char-ngram LR"))
report("A+F agree else ask", agree("A head", "F char-ngram LR +typo aug"))
report("A+C agree else ask", agree("A head", "C kNN ft-emb"))
report("A+D agree else ask", agree("A head", "D base kNN skill-examples"))
report("B+F agree else ask", agree("B typo head", "F char-ngram LR +typo aug"))
def vote(names, need):
    def f(t):
        r = get(t); votes = defaultdict(int)
        for n in names: votes[int(r[n].argmax())] += 1
        c, v = max(votes.items(), key=lambda kv: kv[1])
        return c if v >= need else -1
    return f
report("vote 3 of (A,B,F)", vote(["A head", "B typo head", "F char-ngram LR +typo aug"], 3))
report("vote 2 of (A,F,C)", vote(["A head", "F char-ngram LR +typo aug", "C kNN ft-emb"], 2))

# Calibrated act-or-ask on A (conformal style): choose the threshold on the audit corpus so that
# the wrong-action rate there is at most alpha; then look at the three test sets.
def prob_of(nm):
    return lambda t: get(t)[nm]
cal = sets["audit"][:400]
for nm in ["A head", "B typo head"]:
    cp = [(get(t)[nm], cidx[g]) for t, g, *_ in cal]
    for alpha in (0.02, 0.05):
        best = None
        for thr in np.linspace(0.3, 0.99, 70):
            w = sum(1 for p, g in cp if p.max() >= thr and p.argmax() != g and classes[p.argmax()] != "OUT")
            if w / len(cp) <= alpha: best = thr; break
        thr = best or 0.99
        def f(t, nm=nm, thr=thr):
            p = get(t)[nm]; return int(p.argmax()) if p.max() >= thr else -1
        report(f"{nm} act if p>={thr:.2f} (cal wrong<= {alpha})", f)

# per-kind view for A and the best combos
kinds = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, 0]))
for nm, fn in [("A head", lambda t: int(get(t)["A head"].argmax())), ("F char", lambda t: int(get(t)["F char-ngram LR +typo aug"].argmax())), ("A+F agree", agree("A head", "F char-ngram LR +typo aug"))]:
    for n in ("heldout", "messy_typo"):
        for t, g, k, _ in sets[n]:
            p = fn(t); c = kinds[nm][k]
            c[0] += 1; c[1] += p == cidx[g]; c[2] += p == -1; c[3] += (p != -1 and p != cidx[g] and classes[p] != "OUT")
print("\nper kind (n, right, ask, wrong) over heldout+messy_typo")
for nm in kinds:
    print(nm, {k: tuple(v) for k, v in sorted(kinds[nm].items())})
json.dump(dict(res=res, kinds={k: dict(v) for k, v in kinds.items()}), open("/exp/results/e1_routing_en.json", "w"), indent=1)
