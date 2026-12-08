"""A second MiniLM tool encoder that reads the language model's structured answer
("<action> <what> <details>", from rewrite.py --structured) instead of the user's words (doc 19).
Same recipe and export format as tools/router/train_tool_encoder.py.

    PY=C:/V/jitmo-sandbox/train/venv312/Scripts/python.exe
    $PY -I tools/rewrite_probe/train_structured_encoder.py --data training/structured_train.jsonl \
        --out models/tools-structured --score <rewritten held-out .txt>

Training: training/structured_train.jsonl (answers to training requests, never held-out ones)
plus each skill's title and examples. 10% is kept back to set the confidence. --score rates the
exported int8 model on a rewritten held-out file (structured text, right skill) once, at the end.
"""
import argparse, sys, glob, json, random, re, time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
OUT = "OUT"
SCALE = 20.0

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="sentence-transformers/all-MiniLM-L6-v2")
ap.add_argument("--data", default=str(ROOT / "training" / "structured_train.jsonl"))
ap.add_argument("--out", default=str(ROOT / "models" / "tools-structured"))
ap.add_argument("--epochs", type=int, default=6)
ap.add_argument("--threads", type=int, default=2)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--score", help="rewritten held-out corpus (input = structured text)")
ap.add_argument("--gemma", help="training/encoder_structured_gemma.jsonl: Gemma's answers for every dataset row; "
                "split by build_encoder_data.split_of (train / val / test); val sets the confidence and the best epoch")
a = ap.parse_args()
torch.set_num_threads(a.threads)
torch.manual_seed(a.seed)
random.seed(a.seed)

skills = {}
for f in sorted(glob.glob(str(ROOT / "skills" / "*.yaml"))):
    t = open(f, encoding="utf-8").read()
    sid = re.search(r"^id:\s*(\S+)", t, re.M).group(1)
    if sid.startswith("account.") or sid == "stub.send":
        continue
    title = re.search(r'^title:\s*"([^"]+)"', t, re.M)
    ex = re.search(r"^examples:\n((?:\s+-.*\n)+)", t, re.M)
    exs = [re.sub(r'^\s*-\s*"?|"?\s*$', "", l) for l in ex.group(1).splitlines()] if ex else []
    skills[sid] = [title.group(1)] if title else []
    skills[sid] += [re.sub(r"[{}]", "", e) for e in exs]
classes = sorted(skills) + [OUT]
index = {c: i for i, c in enumerate(classes)}

val_rows, test_rows = [], []
if a.gemma:
    sys.path.insert(0, str(ROOT / "training"))
    from build_encoder_data import split_of
    for l in open(a.gemma, encoding="utf-8"):
        r = json.loads(l)
        t = r["text"].strip().lower()
        if not t or t == "none" or r["label"] not in index:
            continue  # "none" is declined before the encoder; nothing to learn from it here
        {"train": [], "val": val_rows, "test": test_rows}.get(split_of(r["from"]), []).append((t, r["label"]))
rows = []
if a.gemma:
    for l in open(a.gemma, encoding="utf-8"):
        r = json.loads(l)
        t = r["text"].strip().lower()
        if t and t != "none" and r["label"] in index and split_of(r["from"]) == "train":
            rows.append((t, r["label"]))
held = {t for t, _ in val_rows + test_rows}
for l in open(a.data, encoding="utf-8"):
    r = json.loads(l)
    lab = r["label"] if r["label"] in index else None
    if lab and r["text"].strip() and r["text"].strip().lower() not in held:
        rows.append((r["text"].strip().lower(), lab))
random.shuffle(rows)
if a.gemma:
    calib, fit = val_rows, rows
else:
    cut = max(1, len(rows) // 10)
    calib, fit = rows[:cut], rows[cut:]
fit += [(t.lower(), s) for s, ts in skills.items() for t in ts]
random.shuffle(fit)
print(f"{len(fit)} training rows, {len(calib)} kept back to set the confidence, {len(classes)} classes", flush=True)

tok = AutoTokenizer.from_pretrained(a.base)
model = AutoModel.from_pretrained(a.base)
head = torch.nn.Linear(model.config.hidden_size, len(classes))


def pooled(texts, grad):
    out = []
    for i in range(0, len(texts), 64):
        b = tok(texts[i:i + 64], padding=True, truncation=True, max_length=64, return_tensors="pt")
        with torch.set_grad_enabled(grad):
            h = model(**b).last_hidden_state
        m = b["attention_mask"].unsqueeze(-1).float()
        out.append(torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=1))
    return torch.cat(out)


opt = torch.optim.AdamW([{"params": model.parameters(), "lr": 5e-5}, {"params": head.parameters(), "lr": 2e-3}],
                        weight_decay=0.01)
steps = a.epochs * (len(fit) // 32 + 1)
sched = torch.optim.lr_scheduler.LinearLR(opt, 1.0, 0.05, steps)
def accuracy(pairs):
    model.eval()
    with torch.no_grad():
        pred = head(pooled([t for t, _ in pairs], False) * SCALE).argmax(1).tolist()
    return sum(classes[p] == y for p, (_, y) in zip(pred, pairs)) / max(1, len(pairs))


best = (-1.0, None)
t0 = time.time()
for ep in range(a.epochs):
    model.train()
    random.shuffle(fit)
    total = 0.0
    for i in range(0, len(fit), 32):
        b = fit[i:i + 32]
        logits = head(pooled([t for t, _ in b], True) * SCALE)
        loss = torch.nn.functional.cross_entropy(logits, torch.tensor([index[s] for _, s in b]), label_smoothing=0.1)
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        total += loss.item()
    msg = ""
    if a.gemma:
        acc = accuracy(val_rows)
        msg = f"  val {100 * acc:.1f}%"
        if acc > best[0]:
            best = (acc, ({k: v.clone() for k, v in model.state_dict().items()},
                          {k: v.clone() for k, v in head.state_dict().items()}, ep + 1))
    print(f"epoch {ep + 1}/{a.epochs}  loss {total / (len(fit) / 32):.3f}{msg}  {time.time() - t0:.0f}s", flush=True)
if best[1]:
    model.load_state_dict(best[1][0])
    head.load_state_dict(best[1][1])
    print(f"kept epoch {best[1][2]} (val {100 * best[0]:.1f}%)", flush=True)
model.eval()
if test_rows:
    acc_t = accuracy([r for r in test_rows if r[1] != OUT])
    acc_o = accuracy([r for r in test_rows if r[1] == OUT])
    print(f"test split (fp32): tools {100 * acc_t:.1f}%, OUT {100 * acc_o:.1f}%  ({len(test_rows)} rows)", flush=True)

with torch.no_grad():
    cal_logits = head(pooled([t for t, _ in calib], False) * SCALE)
cal_y = torch.tensor([index[s] for _, s in calib])
temp = min((x / 20 for x in range(8, 61)),
           key=lambda T: torch.nn.functional.cross_entropy(cal_logits / T, cal_y).item())
print(f"kept-back rows: {100 * (cal_logits.argmax(1) == cal_y).float().mean().item():.1f}% right, temperature {temp:.2f}", flush=True)

out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
json.dump({"classes": classes,
           "coef": [[round(x, 5) for x in r] for r in (head.weight.detach() * SCALE / temp).tolist()],
           "b": [round(x, 5) for x in (head.bias.detach() / temp).tolist()]}, open(out / "head.json", "w"))
bt = tok.backend_tokenizer
bt.no_padding()
bt.no_truncation()
bt.save(str(out / "tokenizer.json"))


class Tokens(torch.nn.Module):
    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, input_ids, attention_mask, token_type_ids):
        return self.m(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids).last_hidden_state


from onnxruntime.quantization import QuantType, quantize_dynamic

ids = torch.tensor([tok("open app notepad")["input_ids"]])
fp32 = out / "model.onnx"
torch.onnx.export(Tokens(model), (ids, torch.ones_like(ids), torch.zeros_like(ids)), str(fp32),
                  input_names=["input_ids", "attention_mask", "token_type_ids"], output_names=["tokens"],
                  dynamic_axes={k: {0: "b", 1: "n"} for k in ["input_ids", "attention_mask", "token_type_ids", "tokens"]},
                  opset_version=17, dynamo=False)
quantize_dynamic(str(fp32), str(out / "model_int8.onnx"), weight_type=QuantType.QInt8)
fp32.unlink()
print("wrote", ", ".join(f"{p.name} {p.stat().st_size / 1e6:.1f} MB" for p in sorted(out.iterdir())), flush=True)

if a.score:
    import onnxruntime as ort
    from tokenizers import Tokenizer

    sess = ort.InferenceSession(str(out / "model_int8.onnx"), providers=["CPUExecutionProvider"])
    rt = Tokenizer.from_file(str(out / "tokenizer.json"))
    H = json.load(open(out / "head.json"))
    W, B = np.array(H["coef"], dtype=np.float32), np.array(H["b"], dtype=np.float32)

    def probs(text):
        e = rt.encode(text)
        x = np.array([e.ids[:128]], dtype=np.int64)
        h = sess.run(None, {"input_ids": x, "attention_mask": np.ones_like(x), "token_type_ids": np.zeros_like(x)})[0][0]
        v = h.mean(0)
        v = v / max(np.linalg.norm(v), 1e-12)
        z = W @ v + B
        z = np.exp(z - z.max())
        return z / z.sum()

    cases = []
    for l in open(a.score, encoding="utf-8"):
        p = l.rstrip("\n").split("|")
        if l.startswith("#") or len(p) < 4:
            continue
        first = p[3].split(";")[0]
        gold = OUT if first == "decline" else first[4:] if first.startswith("run:") else None
        if gold in index:
            cases.append((p[2], gold))
    n = len(cases)
    tool = [(t, g) for t, g in cases if g != OUT]
    right = sure_right = wrong_sure = dec = 0
    for t, g in cases:
        if t == "none":
            top, conf = OUT, 1.0
        else:
            p = probs(t)
            top, conf = classes[int(p.argmax())], float(p.max())
        if g == OUT:
            dec += top == OUT
        else:
            right += top == g
            sure_right += top == g and conf >= 0.8
            wrong_sure += top != g and top != OUT and conf >= 0.8
    print(f"scored on {a.score.rsplit('/', 1)[-1]}: tools {right}/{len(tool)} = {100 * right / len(tool):.1f}% top-1; "
          f"sure (>=0.8) and right {sure_right}; sure and wrong {wrong_sure}; declines {dec}/{n - len(tool)}")
