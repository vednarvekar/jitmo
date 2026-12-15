"""Shared loaders for the approach experiments. Runs inside the jitmo-train image.
Mounts: /repo (read-only checkout), /sandbox (models), /exp (this folder)."""
import glob, json, re, random
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

REPO, SB = Path("/repo"), Path("/sandbox")


def load_skills():
    skills = {}
    for f in sorted(glob.glob(str(REPO / "skills" / "*.yaml"))):
        t = open(f, encoding="utf-8").read()
        sid = re.search(r"^id:\s*(\S+)", t, re.M).group(1)
        if sid.startswith("account.") or sid == "stub.send":
            continue
        title = re.search(r'^title:\s*"([^"]+)"', t, re.M)
        ex = re.search(r"^examples:\n((?:\s+-.*\n)+)", t, re.M)
        exs = [re.sub(r'^\s*-\s*"?|"?\s*$', "", l) for l in ex.group(1).splitlines()] if ex else []
        task = re.search(r"^task:\s*(\S+)", t, re.M)
        skills[sid] = dict(title=title.group(1) if title else sid, examples=exs, task=task.group(1) if task else None)
    return skills


def load_train(skills):
    """Same rows as tools/router/train_tool_encoder.py (request -> skill id or OUT)."""
    by_title = {v["title"]: k for k, v in skills.items()}
    train, zero = {}, set()
    for l in open(REPO / "training/router_train.jsonl", encoding="utf-8"):
        m = json.loads(l)["messages"]
        listed = dict(re.findall(r"^(\d): (.+)$", m[0]["content"], re.M))
        text, ans = m[1]["content"], m[2]["content"].strip()
        if ans == "0":
            zero.add(text)
        elif listed.get(ans) in by_title:
            train[text] = by_title[listed[ans]]
    for sid, v in skills.items():
        for e in v["examples"]:
            train.setdefault(re.sub(r"[{}]", "", e), sid)
    by_task = {v["task"]: k for k, v in skills.items() if v["task"]}
    for l in open(REPO / "tools/router/data/train.jsonl", encoding="utf-8"):
        r = json.loads(l)
        if len(r["labels"]) != 1 or r["text"] in train or r["text"] in zero:
            continue
        lab = r["labels"][0]
        if lab == "OUT":
            zero.add(r["text"])
        elif lab in by_task:
            train[r["text"]] = by_task[lab]
    rows = list(train.items()) + [(t, "OUT") for t in sorted(zero) if t not in train]
    return rows


import os
ENGLISH = os.environ.get("ENGLISH", "1") == "1"


def load_set(path, skills):
    """Rows (text, gold, kind, source) for plain `run:<skill>` and `decline` lines."""
    out = []
    for line in open(path, encoding="utf-8"):
        p = line.rstrip("\n").split("|")
        if not line.strip() or line.startswith("#") or len(p) < 4 or "&&" in p[2] or p[2].startswith("<") or not p[2].strip():
            continue
        if ENGLISH and p[1] == "hinglish":
            continue
        first = p[3].split(";")[0]
        if first.startswith("run:") and first[4:].split("/")[0] in skills:
            out.append((p[2], first[4:].split("/")[0], p[1], Path(path).name))
        elif first == "decline":
            out.append((p[2], "OUT", p[1], Path(path).name))
    return out


def all_sets(skills):
    d = {}
    d["heldout"] = load_set(REPO / "testset/heldout.txt", skills)
    d["messy_typo"] = load_set(REPO / "testset/messy_typo.txt", skills)
    d["messy24"] = load_set(SB / "tools/messy.txt", skills)
    d["audit"] = load_set(REPO / "testset/audit_corpus.txt", skills)
    return d


class Mini:
    """The shipped tool encoder: int8 ONNX, mean pool, L2 norm, linear head."""
    def __init__(self, d):
        d = Path(d)
        self.sess = ort.InferenceSession(str(d / "model_int8.onnx"), providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        H = json.load(open(d / "head.json"))
        self.W, self.B, self.classes = np.array(H["coef"], np.float32), np.array(H["b"], np.float32), H["classes"]

    def embed(self, text):
        ids = np.array([self.tok.encode(text).ids[:128]], dtype=np.int64)
        h = self.sess.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids)})[0][0]
        v = h.mean(0)
        return v / max(np.linalg.norm(v), 1e-12)

    def probs_from_emb(self, v):
        z = self.W @ v + self.B
        z = np.exp(z - z.max())
        return z / z.sum()

    def probs(self, text):
        return self.probs_from_emb(self.embed(text))


KB = {c: n for n, row in enumerate(["qwertyuiop", "asdfghjkl", "zxcvbnm"]) for c in row}
ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]


def neighbours(c):
    for r, row in enumerate(ROWS):
        if c in row:
            i = row.index(c)
            return [x for x in (row[i - 1] if i else "", row[i + 1] if i + 1 < len(row) else "") if x]
    return []


def typo_word(w, rng):
    if len(w) < 4 or not w.isalpha():
        return w
    op = rng.choice(["swap", "drop", "dup", "sub", "vowel"])
    i = rng.randrange(1, len(w) - 1)
    if op == "swap":
        return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    if op == "drop":
        return w[:i] + w[i + 1:]
    if op == "dup":
        return w[:i] + w[i] + w[i:]
    if op == "sub":
        n = neighbours(w[i])
        return w[:i] + (rng.choice(n) if n else w[i]) + w[i + 1:]
    v = "aeiou"
    return w[:i] + (rng.choice(v) if w[i] in v else w[i]) + w[i + 1:]


def typo_text(t, rng, p=0.5):
    ws = t.split()
    return " ".join(typo_word(w, rng) if rng.random() < p else w for w in ws)
