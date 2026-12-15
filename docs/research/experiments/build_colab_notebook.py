"""Builds colab_single_call_finetune.ipynb from the structured-Gemma notebook (reuses its embedded 4,263 training rows)."""
import json, sys
src = json.load(open("/n/finetune_structured_colab.ipynb", encoding="utf-8"))
data_cell = "".join(src["cells"][2]["source"])
D_line = [l for l in data_cell.splitlines() if l.startswith('D = "')][0]
def md(t): return {"cell_type": "markdown", "metadata": {}, "source": t.splitlines(True)}
def code(t): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.splitlines(True)}
cells = [md("""# jitmo experiment: ONE structured call, FunctionGemma-style (Octopus v2 / FunctionGemma idea)
Question: can a single 270M model that is **fine-tuned on our rows** emit the whole call, `call:<action>{what, details}`, well enough to replace the MiniLM picker + agree rule + rule-based value extraction? Starting point is Google's `functiongemma-270m-it`, which already knows the call format.

**Run:** `Runtime > Change runtime type > T4 GPU`, then `Runtime > Run all` (about 25 to 40 minutes for both models). **Untested notebook:** it reuses the recipe and pinned versions of `finetune_structured_colab.ipynb`, which ran, but this file was written without a GPU.
The base model is gated: accept the Gemma terms on huggingface.co/google/functiongemma-270m-it and paste a read token when cell 1 asks (the token is typed by the owner in Colab; never put it in a file).
Two models are trained one after the other, and **each is saved (Drive copy + zip download) right after it finishes**, so a disconnect loses at most one:
1. `fg-clean`: our 4,263 rows as they are.
2. `fg-typo`: the same rows plus one typo-noised copy of each (Mu / Zhuang-Zuccon recipe).
Each model is scored on the 5% held-back rows, clean and typo-noised: exact action match and exact `what` match. Never trains on `testset/`.
Bring back the two zips and the printed table; the real test is then `testset/heldout.txt` and `messy_typo.txt` in Docker."""),
code('''#@title 1. Install (pinned like the structured notebook) and Hugging Face login
!pip -q install "trl==0.23.1" "transformers==4.57.6" peft datasets accelerate
import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NO GPU: set Runtime > T4 GPU")
from huggingface_hub import login; login()   # paste a read token; the model is gated'''),
code('''#@title 2. Data (embedded) -> FunctionGemma call format
import base64, gzip, json, random, re
from datasets import Dataset
''' + D_line + '''
rows = [json.loads(l) for l in gzip.decompress(base64.b64decode(D)).decode("utf-8").splitlines() if l.strip()]
random.Random(1).shuffle(rows)
def to_call(content):
    j = json.loads(content)
    esc = lambda s: "<escape>" + str(s) + "<escape>"
    return "<start_function_call>call:" + re.sub(r"\\s+", "_", j["action"]) + "{what:" + esc(j.get("what", "")) + ",details:" + esc(j.get("details", "")) + "}<end_function_call>"
data = [{"prompt": r["messages"][:2], "completion": [{"role": "assistant", "content": to_call(r["messages"][2]["content"])}]} for r in rows]
split = int(len(data) * 0.95)
train_rows, eval_rows = data[:split], data[split:]
print(len(train_rows), "train,", len(eval_rows), "eval"); print(data[0])'''),
code('''#@title 3. Typo noise (swap, drop, double, neighbour key) and the two training sets
rng = random.Random(5)
KB = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
def nb(c):
    for r in KB:
        if c in r:
            i = r.index(c); return [r[j] for j in (i - 1, i + 1) if 0 <= j < len(r)]
    return [c]
def noisy_word(w):
    if len(w) < 4 or not w.isalpha(): return w
    i = rng.randrange(1, len(w) - 1); op = rng.choice(["swap", "drop", "dup", "sub"])
    return {"swap": w[:i] + w[i+1] + w[i] + w[i+2:], "drop": w[:i] + w[i+1:], "dup": w[:i] + w[i] + w[i:], "sub": w[:i] + rng.choice(nb(w[i])) + w[i+1:]}[op]
def noisy(t): return " ".join(noisy_word(w) if rng.random() < 0.4 else w for w in t.split())
def with_user(r, f): return {"prompt": [r["prompt"][0], {"role": "user", "content": f(r["prompt"][1]["content"])}], "completion": r["completion"]}
typo_copies = [with_user(r, noisy) for r in train_rows]
ds_clean = Dataset.from_list(train_rows)
ds_typo = Dataset.from_list(train_rows + typo_copies)
eval_clean = eval_rows; eval_noisy = [with_user(r, noisy) for r in eval_rows]
print(len(ds_clean), len(ds_typo))'''),
code('''#@title 4. Train, score and SAVE each model before starting the next
import time, shutil, torch, os
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer
BASE = "google/functiongemma-270m-it"; EPOCHS = 2
try:
    from google.colab import drive, files; drive.mount("/content/drive"); OUT = "/content/drive/MyDrive/jitmo"; os.makedirs(OUT, exist_ok=True)
except Exception as e: OUT = "/content"; print("no Drive:", e)
def parse(s):
    m = re.search(r"call:([A-Za-z0-9_]+)\\{what:<escape>(.*?)<escape>", s); return (m.group(1), m.group(2)) if m else (None, None)
def score(model, tok, rows_, name):
    ok_a = ok_w = 0
    with torch.no_grad():
        for ex in rows_:
            text = tok.apply_chat_template(ex["prompt"], tokenize=False, add_generation_prompt=True)
            ids = tok(text, return_tensors="pt", add_special_tokens=False).to(model.device)
            got = tok.decode(model.generate(**ids, max_new_tokens=80, do_sample=False)[0][ids["input_ids"].shape[1]:], skip_special_tokens=False)
            ga, gw = parse(got); wa, ww = parse(ex["completion"][0]["content"])
            ok_a += ga == wa; ok_w += (ga == wa and gw == ww)
    print(f"  {name}: action {ok_a}/{len(rows_)}  action+what {ok_w}/{len(rows_)}")
for name, ds in [("fg-clean", ds_clean), ("fg-typo", ds_typo)]:
    print("=== training", name)
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
    lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM", target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"])
    steps = -(-len(ds) // 16)
    cfg = SFTConfig(output_dir="/content/run_" + name, num_train_epochs=EPOCHS, learning_rate=2e-4, per_device_train_batch_size=4, gradient_accumulation_steps=4,
                    logging_steps=20, save_strategy="no", report_to="none", max_length=512, completion_only_loss=True, lr_scheduler_type="cosine",
                    warmup_steps=int(0.05 * EPOCHS * steps), bf16=False, fp16=False)
    tr = SFTTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok, peft_config=lora)
    t0 = time.time(); tr.train(); print(f"  trained in {(time.time()-t0)/60:.1f} min")
    m = tr.model.eval(); score(m, tok, eval_clean[:80], name + " clean"); score(m, tok, eval_noisy[:80], name + " typo-noised")
    merged = m.merge_and_unload().to(torch.bfloat16); d = "/content/merged_" + name
    merged.save_pretrained(d, safe_serialization=True); tok.save_pretrained(d)
    z = shutil.make_archive(OUT + "/gemma-" + name + "-merged", "zip", d); print("  saved", z)
    try: files.download(z)
    except Exception as e: print("  download skipped:", e)
    del tr, m, merged, model; torch.cuda.empty_cache()'''),
]
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("/exp/colab_single_call_finetune.ipynb", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# syntax check of the code cells
for c in cells:
    if c["cell_type"] == "code":
        compile("".join(l for l in c["source"] if not l.startswith("!")), "cell", "exec")
print("ok", len(cells), "cells")
