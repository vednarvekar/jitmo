"""E5: Hinglish spelling variants as DATA instead of rules.
Part 1 (measure the problem): of the words in Hinglish-kind test requests, how many never occur in the training rows,
and how many of those are one or two edits from a training word (= a spelling variant of a known word).
Part 2 (try the fix): train the char n-gram reader on the training rows, with and without synthetic romanization
variants of the Hindi words in the training rows (generated from a small table of the usual alternations:
aa/a, ee/i/ii, oo/u, kh/k, v/w, ai/ae, double letters, final -a/-aa, h-drop). Score on the Hinglish test requests.
IndicXlit (an 11M-param transliteration model, MIT) was NOT run: its checkpoint is a fairseq file and this study
did not download models over 200 MB or set up fairseq; see the report."""
import random, re, sys, collections, json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
sys.path.insert(0, "/exp")
from common import *
skills = load_skills(); rows = load_train(skills); sets = all_sets(skills)
test_texts = {r[0].lower() for n in ("heldout", "messy_typo", "messy24") for r in sets[n]}
rows = [(t, s) for t, s in rows if t.lower() not in test_texts]
hing_test = [(t, g) for n in ("heldout", "messy_typo", "messy24") for t, g, k, _ in sets[n] if k == "hinglish"]
tok = lambda s: re.findall(r"[a-z]+", s.lower())
vocab = collections.Counter(w for t, _ in rows for w in tok(t))
HING = set(re.findall(r'"([a-z]+)"', open(REPO / "crates/core/src/hinglish.rs", encoding="utf-8").read().split("const STRONG")[1].split("];")[0]))
HING |= {"ka", "ke", "ki", "ko", "pe", "par", "hai", "kya", "kar", "karo", "do", "de", "bhai", "yaar", "wali", "wala", "mera", "meri", "mere", "mujhe", "nahi", "kholo", "khol", "band", "bolo", "likh", "kitna", "kaunsi", "aur", "se", "tak", "zara", "thoda", "hoga", "gaya", "aaya", "dena", "dila", "laga", "lagao", "daal", "chalu", "gaane", "gaana", "baje"}
print("hinglish test requests:", len(hing_test))
words = [w for t, _ in hing_test for w in tok(t)]
oov = [w for w in words if vocab[w] == 0]
def ed(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        c = [i]
        for j, y in enumerate(b, 1):
            c.append(min(p[j] + 1, c[-1] + 1, p[j - 1] + (x != y)))
        p = c
    return p[-1]
near = [w for w in oov if len(w) >= 4 and any(abs(len(v) - len(w)) <= 2 and ed(w, v) <= 2 for v in vocab if vocab[v] >= 2)]
print(f"words {len(words)}; never seen in training {len(oov)} ({100*len(oov)/len(words):.0f}%); of those within 2 edits of a training word {len(near)}")
print("never seen:", sorted(set(oov)))

ALT = [("aa", "a"), ("a", "aa"), ("ee", "i"), ("i", "ee"), ("oo", "u"), ("u", "oo"), ("kh", "k"), ("v", "w"), ("w", "v"), ("ai", "ae"), ("ai", "e"), ("au", "ou"),
       ("h", ""), ("ng", "n"), ("o", "oo"), ("e", "ee"), ("ya", "iya"), ("th", "t"), ("dh", "d"), ("sh", "s"), ("ch", "chh")]
def variant(w, rng):
    for _ in range(3):
        a, b = rng.choice(ALT)
        if a in w:
            i = rng.choice([m.start() for m in re.finditer(a, w)])
            return w[:i] + b + w[i + len(a):]
    return w
rng = random.Random(3)
def hing_variants(t):
    out = []
    for _ in range(3):
        out.append(" ".join(variant(w, rng) if w.lower() in HING and len(w) >= 3 else w for w in t.split()))
    return out
h_rows = [(t, s) for t, s in rows if any(w in HING for w in tok(t))]
print("training rows with Hindi words:", len(h_rows))
aug = [(v, s) for t, s in h_rows for v in hing_variants(t) if v != t]
classes = sorted(set(s for _, s in rows)); ci = {c: i for i, c in enumerate(classes)}
def fit(rs):
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
    X = vec.fit_transform([t for t, _ in rs]); lr = LogisticRegression(C=20, max_iter=200).fit(X, [ci[s] for _, s in rs]); return vec, lr
def evaluate(vec, lr, cases):
    p = lr.predict(vec.transform([t for t, _ in cases]))
    return sum(classes[i] == g for i, (_, g) in zip(p, cases)), len(cases)
base = fit(rows); plus = fit(rows + aug)
print("hinglish test, char n-gram reader: without variants %d/%d, with %d synthetic variants %d/%d" % (*evaluate(*base, hing_test), len(aug), *evaluate(*plus, hing_test)))
# the other kinds must not get worse
other = [(t, g) for n in ("heldout", "messy_typo") for t, g, k, _ in sets[n] if k != "hinglish"]
print("other kinds: without %d/%d, with %d/%d" % (*evaluate(*base, other), *evaluate(*plus, other)))
# hinglish test requests written with a *different spelling* of the same words: respell test words and re-score
respelled = [(" ".join(variant(w, rng) if w in HING and len(w) >= 3 else w for w in t.lower().split()), g) for t, g in hing_test]
print("hinglish test with extra respelling: without %d/%d, with %d/%d" % (*evaluate(*base, respelled), *evaluate(*plus, respelled)))
