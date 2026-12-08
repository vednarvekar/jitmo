# Builds training/finetune_structured_colab.ipynb: the same LoRA recipe as train_local.py on a Colab
# GPU (minutes instead of hours on this PC's CPU), data embedded. Output: one zip with the merged
# model; convert it to GGUF here with llama.cpp (doc 19).
#   python training/make_structured_notebook.py [--data training/structured_rewrite_train.jsonl] [--name ...]
import argparse, base64, gzip, json

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="training/structured_rewrite_train.jsonl")
ap.add_argument("--name", default="gemma-3-270m-structured")
ap.add_argument("--out", default="training/finetune_structured_colab.ipynb")
ap.add_argument("--answer-tokens", type=int, default=60)
a = ap.parse_args()
raw = open(a.data, "rb").read()
n = raw.count(b"\n")
data = base64.b64encode(gzip.compress(raw, 9)).decode()


def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": src.strip("\n").splitlines(True)}


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(True)}


cells = [
    md(f"""
# jitmo: Gemma 3 270M fine-tune on a Colab GPU ({a.name})

Same recipe as `training/train_local.py` (LoRA r16, lr 2e-4, batch 16, cosine, 2 epochs, completion-only loss), {n} rows embedded.

**Run:** `Runtime > Change runtime type > T4 GPU`, then `Runtime > Run all`. About 10 to 20 minutes. At the end the browser downloads `{a.name}-merged.zip` (~0.5 GB): give it to the coding agent.

Never trains on `testset/heldout.txt` (it is not in this notebook).
"""),
    code("""
#@title 1. Install (pinned: newer trl crashes on Gemma 3 with completion-only loss)
!pip -q install "trl==0.23.1" "transformers==4.57.6" peft datasets accelerate
import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NO GPU: set Runtime > T4 GPU")
"""),
    code(f"""
#@title 2. Data (embedded)
import base64, gzip, json, random
from datasets import Dataset
D = "{data}"
rows = [json.loads(l) for l in gzip.decompress(base64.b64decode(D)).decode("utf-8").splitlines() if l.strip()]
random.Random(1).shuffle(rows)
data = [{{"prompt": r["messages"][:2], "completion": r["messages"][2:]}} for r in rows]
split = int(len(data) * 0.95)
train_ds, eval_ds = Dataset.from_list(data[:split]), Dataset.from_list(data[split:])
print(len(train_ds), "train,", len(eval_ds), "eval")
print(data[0])
"""),
    code("""
#@title 3. Train
import time, torch
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer
BASE = "unsloth/gemma-3-270m-it"
EPOCHS = 2
tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
steps_per_epoch = -(-len(train_ds) // 16)
cfg = SFTConfig(output_dir="/content/run", num_train_epochs=EPOCHS, learning_rate=2e-4,
                per_device_train_batch_size=4, per_device_eval_batch_size=4, gradient_accumulation_steps=4,
                logging_steps=10, eval_strategy="epoch", save_strategy="no", report_to="none",
                max_length=512, completion_only_loss=True, lr_scheduler_type="cosine",
                warmup_steps=int(0.05 * EPOCHS * steps_per_epoch), bf16=False, fp16=False)
trainer = SFTTrainer(model=model, args=cfg, train_dataset=train_ds, eval_dataset=eval_ds,
                     processing_class=tok, peft_config=lora)
t0 = time.time(); trainer.train(); print(f"trained in {(time.time()-t0)/60:.1f} min")
"""),
    code(f"""
#@title 4. Quick check on held-back training rows
m = trainer.model.eval()
ok, n = 0, min(60, len(eval_ds))
with torch.no_grad():
    for ex in eval_ds.select(range(n)):
        text = tok.apply_chat_template(ex["prompt"], tokenize=False, add_generation_prompt=True)
        ids = tok(text, return_tensors="pt", add_special_tokens=False).to(m.device)
        out = m.generate(**ids, max_new_tokens={a.answer_tokens}, do_sample=False)
        got = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        ok += got == ex["completion"][0]["content"].strip()
        if n - ok <= 3 and got != ex["completion"][0]["content"].strip():
            print("miss:", ex["prompt"][1]["content"], "->", got)
print(f"{{ok}}/{{n}} exact matches")
"""),
    code(f"""
#@title 5. Merge and download
import shutil
from google.colab import files
merged = trainer.model.merge_and_unload().to(torch.bfloat16)
merged.save_pretrained("/content/merged", safe_serialization=True)
tok.save_pretrained("/content/merged")
shutil.make_archive("/content/{a.name}-merged", "zip", "/content/merged")
files.download("/content/{a.name}-merged.zip")
"""),
]
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(a.out, "w", encoding="utf-8"), indent=1)
print(f"wrote {a.out} ({n} rows embedded)")
