"""E2: per-token spelling repair against a CLOSED vocabulary (SymSpell-style delete index), done
as a text pre-pass, then the REAL engine (jitmo-audit) is run on the repaired text.
Rules (from the research): a word that is already known is never touched (Norvig/Algolia exact-first);
edit allowance by length (Algolia: 4+ chars -> 1, 8+ -> 2); never guess between two equally good
candidates; adjacent-key and swap edits are the cheap ones. Vocabulary = words of the skills' own
examples and training rows (not the test requests) + the audit world's app names.
Writes repaired copies of each corpus to /exp/results/corpora/ and prints every change made."""
import re, sys, collections, itertools, json
sys.path.insert(0, "/exp")
from common import *

skills = load_skills()
rows = load_train(skills)
sets = all_sets(skills)
test_texts = {r[0].lower() for n in ("heldout", "messy_typo", "messy24") for r in sets[n]}
rows = [(t, s) for t, s in rows if t.lower() not in test_texts]
APPS = ["Spotify", "Calculator", "Notepad", "Google Chrome", "Microsoft Edge", "Visual Studio Code", "WhatsApp", "Settings", "File Explorer",
        "Word", "Excel", "Task Manager", "Paint", "Discord", "Telegram", "Zoom", "VLC media player", "Snipping Tool"]
EXTRA = ["youtube", "gmail", "google", "netflix", "amazon", "flipkart", "instagram", "facebook", "twitter", "linkedin", "github", "reddit", "chrome", "outlook",
         "teams", "powerpoint", "wikipedia", "spotify", "whatsapp", "notepad"]
tok = lambda s: re.findall(r"[a-z]+", s.lower())
freq = collections.Counter(w for t, _ in rows for w in tok(t))
for a in APPS + EXTRA:
    for w in tok(a):
        freq[w] += 5
known = {w for w, c in freq.items() if c >= 2}
# a word seen once in training may itself be a typo; words seen >=2 times count as vocabulary
print("vocabulary", len(known), "words")

def dl(a, b):
    la, lb = len(a), len(b)
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1): d[i][0] = i
    for j in range(lb + 1): d[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            c = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[la][lb]

def deletes(w, k):
    out = {w}
    frontier = {w}
    for _ in range(k):
        nxt = set()
        for x in frontier:
            for i in range(len(x)):
                nxt.add(x[:i] + x[i + 1:])
        out |= nxt; frontier = nxt
    return out

index = collections.defaultdict(set)
for w in known:
    if len(w) >= 3:
        for d in deletes(w, 2): index[d].add(w)

def allowed(w):
    n = len(w)
    return 0 if n < 4 else (1 if n < 8 else 2)

def fix(word):
    lw = word.lower()
    if lw in guard_known or not lw.isalpha() or allowed(lw) == 0: return None
    cands = {}
    for d in deletes(lw, allowed(lw)):
        for c in index.get(d, ()):
            dist = dl(lw, c)
            if dist <= allowed(lw): cands[c] = dist
    if not cands: return None
    best = min(cands.values())
    top = sorted([c for c, v in cands.items() if v == best], key=lambda c: -freq[c])
    if len(top) > 1 and freq[top[0]] < 3 * freq[top[1]]: return None   # no guessing between look-alikes
    return top[0]

HING = set(re.findall(r"\"([a-z]+)\"", open(REPO / "crates/core/src/hinglish.rs", encoding="utf-8").read().split("const STRONG")[1].split("];")[0])) | {"ka","ke","ki","ko","pe","par","hai","hain","kya","kar","karo","do","de","bhai","yaar","wali","wala","mera","meri","mere","tum","aap","main","mujhe","mat","nahi","na","ho","hoga","gaya","gaye","aaya","band","khol","likh","bolo","kitna","kaun","kaunsi","aur","se","tak","liye","zara","thoda"}
import os as _o
GUARD = _o.environ.get("GUARD", "1") == "1"
DICT = _o.environ.get("DICT", "0") == "1"
guard_known = set(known)
if DICT:
    from spellchecker import SpellChecker
    guard_known |= {w for w in SpellChecker().word_frequency.words() if w.isalpha()}
    print("english guard words", len(guard_known))

def repair(text):
    if GUARD and any(w in HING for w in tok(text)):
        return text, []
    changes, out = [], []
    for w in text.split():
        core = re.match(r"^(\W*)(.*?)(\W*)$", w)
        pre, mid, post = core.groups()
        f = fix(mid) if mid else None
        if f: changes.append((mid, f)); out.append(pre + f + post)
        else: out.append(w)
    return " ".join(out), changes

import os
os.makedirs("/exp/results/corpora", exist_ok=True)
report = {}
for name, path in [("messy_typo", REPO / "testset/messy_typo.txt"), ("heldout", REPO / "testset/heldout.txt"), ("messy24", SB / "tools/messy.txt"), ("audit_corpus", REPO / "testset/audit_corpus.txt")]:
    lines_out, per_kind = [], collections.defaultdict(lambda: [0, 0])
    log = []
    for line in open(path, encoding="utf-8"):
        p = line.rstrip("\n").split("|")
        if line.startswith("#") or len(p) < 4 or not line.strip():
            lines_out.append(line.rstrip("\n")); continue
        new, ch = repair(p[2])
        k = p[1]; per_kind[k][0] += 1; per_kind[k][1] += bool(ch)
        if ch: log.append((k, p[2], new, ch))
        p[2] = new
        lines_out.append("|".join(p))
    open(f"/exp/results/corpora/{name}.fixed{'_guard' if GUARD else ''}{'_dict' if DICT else ''}.txt", "w", encoding="utf-8").write("\n".join(lines_out) + "\n")
    report[name] = {k: f"{v[1]}/{v[0]} changed" for k, v in sorted(per_kind.items())}
    print("\n==", name, report[name])
    for k, a, b, ch in log:
        if k in ("typo", "plain", "natural", "student", "worker", "partial", "hinglish", "notes", "chain", "outofscope", "messy") and len(log) < 400:
            print(f"  [{k}] {a!r} -> {b!r}   {ch}")
json.dump(report, open("/exp/results/e2_changed.json", "w"), indent=1)
