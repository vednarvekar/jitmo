"""Builds colab_single_call_finetune.ipynb from the structured-Gemma notebook (reuses its embedded training rows).
Docker: mounts /n (Jitmo-sandbox/notebooks, ro), /repo (checkout, ro), /exp (this folder).
No Hugging Face token, no Drive: the base model is an ungated unsloth copy, and each model is downloaded as a zip right after it is trained."""
import json, re, glob
src = json.load(open("/n/finetune_structured_colab.ipynb", encoding="utf-8"))
data_cell = "".join(src["cells"][2]["source"])
D_line = [l for l in data_cell.splitlines() if l.startswith('D = "')][0]
# clearly-Hindi marker words (hinglish.rs STRONG list + a few function words that are never English): rows with them are left out
hs = open("/repo/crates/core/src/hinglish.rs", encoding="utf-8").read()
marks = sorted(set(re.findall(r'"([a-z]+)"', hs.split("const STRONG")[1].split("];")[0])) | {"yaar", "bhai", "hai", "hain", "kya", "ko", "ka", "ki", "ke", "kar", "kardo", "nahi", "mera", "meri", "mere", "mujhe", "aap", "tum", "abhi", "zara", "thoda", "wala", "wali", "karna", "karke", "bolo", "likh", "khol", "kholo", "band"} - {"mein", "kal", "naya", "baja", "dena"}) 
import base64, gzip
_rows = [json.loads(l) for l in gzip.decompress(base64.b64decode(re.search(r'D = "([^"]+)"', D_line).group(1))).decode().splitlines() if l.strip()]
_actions = _rows[0]["messages"][0]["content"].split("Actions: ")[1].rstrip(".").split(", ")
IDS = ['apps.open', 'browser.site', 'browser.search', 'browser.youtube_latest', 'calc.math', 'calc.moon', 'calc.time_in', 'calendar.accept', 'calendar.decline', 'calendar.add', 'calendar.agenda', 'calendar.block', 'calendar.context', 'calendar.free', 'calendar.invite', 'calendar.move', 'chat.post', 'files.email', 'files.find', 'files.move', 'files.open', 'files.recent', 'files.share', 'mail.archive_newsletters', 'mail.draft', 'mail.find', 'mail.inbox', 'mail.send', 'mail.summarize', 'mail.unanswered', 'mail.urgent', 'music.control', 'music.play', 'reminders.remind', 'reminders.timer', 'settings.place', 'system.dnd', 'system.lock', 'system.radio', 'system.screenshot', 'system.volume', 'web.fact', 'web.weather', 'whatsapp.send_file', 'whatsapp.send_message', 'work.event_from_email', 'work.forward_attachment', 'work.morning_brief', 'work.save_attachments', 'work.send_report']
assert len(_actions) == 1 + len(IDS)
titles = dict(zip(IDS, _actions[1:]))  # skill id -> the action name the model says (e.g. "open app")
# small hand-written set of misspelt English requests (a sanity check, NOT the pass test; the pass test is testset/messy_typo.txt in Docker)
SANITY = [("opne notepad", "apps.open"), ("lanch spotfy", "apps.open"), ("plya some jazz", "music.play"), ("pasue the music", "music.control"),
          ("serch for cheap flihgts to goa", "browser.search"), ("go to youtub", "browser.site"), ("set a tmer for 20 minuts", "reminders.timer"),
          ("remnd me to cal mom at 6pm", "reminders.remind"), ("tak a screnshot", "system.screenshot"), ("wats the wether in delhi", "web.weather"),
          ("lok my pc", "system.lock"), ("turn the volum down", "system.volume"), ("find my resme file", "files.find"),
          ("any urgnt mails", "mail.urgent"), ("draf a reply to priya", "mail.draft"), ("wat meetings do i hav today", "calendar.agenda"),
          ("acept the invite from priya", "calendar.accept"), ("declne the 4pm invite", "calendar.decline"), ("mvoe report.pdf to documnts", "files.move"),
          ("whatsap mom that i reached", "whatsapp.send_message"), ("calcualte 45 times 19", "calc.math"), ("snd the weekly reprot to my manger", "work.send_report")]
sanity = [(t, titles[s]) for t, s in SANITY]
def md(t): return {"cell_type": "markdown", "metadata": {}, "source": t.splitlines(True)}
def code(t): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.splitlines(True)}
cells = [md("""# jitmo experiment: ONE structured call, FunctionGemma-style (Octopus v2 / FunctionGemma idea)
Question: can a single 270M model **fine-tuned on our English rows** emit the whole call, `call:<action>{what, details}`, well enough to replace the MiniLM picker + agree rule + rule-based value extraction?

**Run:** `Runtime > Change runtime type > T4 GPU`, then `Runtime > Run all` (about 25 to 40 minutes for both models). **No token, no Drive, no login.**
Base model: `unsloth/functiongemma-270m-it` (ungated copy of Google's FunctionGemma, which already knows the call format). If it cannot be loaded the notebook falls back to `unsloth/gemma-3-270m-it` (the base of our earlier notebook) and the training rows teach the format.
**Untested notebook:** it reuses the recipe and pinned versions of `finetune_structured_colab.ipynb`, which ran; this file was written without a GPU.

Two models are trained one after the other. **Each zip is downloaded right after its model finishes**, so a disconnect loses at most one:
1. `fg-clean`: our English rows as they are.
2. `fg-typo`: the same rows plus one typo-noised copy of each (Mu / Zhuang-Zuccon recipe).

English only: rows that contain clearly-Hindi marker words are dropped (the count is printed). Never trains on `testset/`.
For each model it prints: action match and action+`what` match on the held-back rows (clean and typo-noised), and the action match on %d hand-written misspelt English requests.

**Pass line (checked afterwards in Docker, not here):** with the merged model behind `llama-server`, on `testset/messy_typo.txt` English requests it must pick the right tool on **more than 80 of 83** with **at most 3 wrong tools**. Otherwise we keep the two-reader design.""" % len(sanity)),
code('''#@title 1. Install (pinned like the structured notebook)
!pip -q install "trl==0.23.1" "transformers==4.57.6" peft datasets accelerate
import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NO GPU: set Runtime > T4 GPU")'''),
code('''#@title 2. Data (embedded): English rows only -> FunctionGemma call format
import base64, gzip, json, random, re
from datasets import Dataset
''' + D_line + '''
rows = [json.loads(l) for l in gzip.decompress(base64.b64decode(D)).decode("utf-8").splitlines() if l.strip()]
HINDI = set(''' + json.dumps(marks) + ''')
is_hindi = lambda t: any(w in HINDI for w in re.findall(r"[a-z]+", t.lower()))
n0 = len(rows); rows = [r for r in rows if not is_hindi(r["messages"][1]["content"])]
print(f"{n0} rows, {n0 - len(rows)} dropped as Hindi/Hinglish, {len(rows)} English rows kept")
random.Random(1).shuffle(rows)
def to_call(content):
    j = json.loads(content)
    esc = lambda s: "<escape>" + str(s) + "<escape>"
    return "<start_function_call>call:" + re.sub(r"\\s+", "_", j["action"]) + "{what:" + esc(j.get("what", "")) + ",details:" + esc(j.get("details", "")) + "}<end_function_call>"
data = [{"prompt": r["messages"][:2], "completion": [{"role": "assistant", "content": to_call(r["messages"][2]["content"])}]} for r in rows]
split = int(len(data) * 0.95)
train_rows, eval_rows = data[:split], data[split:]
SYSTEM = rows[0]["messages"][0]
SANITY = ''' + json.dumps(sanity) + '''
sanity_rows = [{"prompt": [SYSTEM, {"role": "user", "content": t}], "completion": [{"role": "assistant", "content": "<start_function_call>call:" + re.sub(r"\\s+", "_", a) + "{what:<escape><escape>,details:<escape><escape>}<end_function_call>"}]} for t, a in SANITY]
print(len(train_rows), "train,", len(eval_rows), "eval,", len(sanity_rows), "misspelt sanity"); print(data[0])'''),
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
code('''#@title 4. Train, score, and DOWNLOAD each model before starting the next
import time, shutil, torch, os
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer
from google.colab import files
EPOCHS = 2
def load_base():
    for base in ["unsloth/functiongemma-270m-it", "unsloth/gemma-3-270m-it"]:
        try:
            tok = AutoTokenizer.from_pretrained(base); model = AutoModelForCausalLM.from_pretrained(base, dtype=torch.float32)
            print("base model:", base); return base, tok, model
        except Exception as e: print("could not load", base, "->", repr(e)[:200])
    raise SystemExit("no base model could be loaded")
def parse(s):
    m = re.search(r"call:([A-Za-z0-9_]+)\\{what:<escape>(.*?)<escape>", s); return (m.group(1), m.group(2)) if m else (None, None)
def score(model, tok, rows_, name, what=True):
    ok_a = ok_w = 0
    with torch.no_grad():
        for ex in rows_:
            text = tok.apply_chat_template(ex["prompt"], tokenize=False, add_generation_prompt=True)
            ids = tok(text, return_tensors="pt", add_special_tokens=False).to(model.device)
            got = tok.decode(model.generate(**ids, max_new_tokens=80, do_sample=False)[0][ids["input_ids"].shape[1]:], skip_special_tokens=False)
            ga, gw = parse(got); wa, ww = parse(ex["completion"][0]["content"])
            ok_a += ga == wa; ok_w += (ga == wa and gw == ww)
    print(f"  {name}: action {ok_a}/{len(rows_)}" + (f"  action+what {ok_w}/{len(rows_)}" if what else ""))
for name, ds in [("fg-clean", ds_clean), ("fg-typo", ds_typo)]:
    print("=== training", name)
    base, tok, model = load_base()
    lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM", target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"])
    steps = -(-len(ds) // 16)
    cfg = SFTConfig(output_dir="/content/run_" + name, num_train_epochs=EPOCHS, learning_rate=2e-4, per_device_train_batch_size=4, gradient_accumulation_steps=4,
                    logging_steps=20, save_strategy="no", report_to="none", max_length=512, completion_only_loss=True, lr_scheduler_type="cosine",
                    warmup_steps=int(0.05 * EPOCHS * steps), bf16=False, fp16=False)
    tr = SFTTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok, peft_config=lora)
    t0 = time.time(); tr.train(); print(f"  trained in {(time.time()-t0)/60:.1f} min")
    m = tr.model.eval()
    score(m, tok, eval_clean[:80], name + " held-back, clean"); score(m, tok, eval_noisy[:80], name + " held-back, typo-noised")
    score(m, tok, sanity_rows, name + " hand-written misspelt English", what=False)
    merged = m.merge_and_unload().to(torch.bfloat16); d = "/content/merged_" + name
    merged.save_pretrained(d, safe_serialization=True); tok.save_pretrained(d)
    z = shutil.make_archive("/content/gemma-" + name + "-merged", "zip", d); print("  saved", z, "(", os.path.getsize(z) // 2**20, "MB )")
    try: files.download(z)
    except Exception as e: print("  download skipped:", e)
    del tr, m, merged, model; torch.cuda.empty_cache()'''),
]
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("/exp/colab_single_call_finetune.ipynb", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for c in cells:
    if c["cell_type"] == "code":
        compile("".join(l for l in c["source"] if not l.startswith("!")), "cell", "exec")
print("ok", len(cells), "cells;", len(marks), "marker words;", len(sanity), "sanity requests")
