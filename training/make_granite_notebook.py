# Builds training/finetune_granite_values.ipynb: a Colab notebook that LoRA-tunes Granite 4.0-H Micro
# to fill tool values (router_train_args.jsonl only, embedded), checks it against the untuned model,
# and exports Q4_K_M GGUF. Run from the repo root: python training/make_granite_notebook.py
import base64, gzip, json

data = base64.b64encode(gzip.compress(open("training/router_train_args.jsonl", "rb").read(), 9)).decode()


def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.strip("\n").splitlines(True)}


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(True)}


cells = [
    md("""
# jitmo value-filler: Granite 4.0-H Micro fine-tune (LoRA) and GGUF export

Teaches Granite to fill a tool's typed values from the request (doc 18: untuned it already gets 97.3%, the best of all models). The tool is picked by jitmo's encoder, not by this model.

**Before you run:** `Runtime > Change runtime type > T4 GPU`, then `Runtime > Run all`. About 30 to 45 minutes. The training data is inside the notebook; nothing to upload.

Written without being run. If a cell fails, send the error text to the coding agent.

**Never train on `testset/heldout.txt`.** It is not used here.
"""),
    code("""
#@title 1. Settings
BASE_MODEL = "unsloth/granite-4.0-h-micro"  #@param ["unsloth/granite-4.0-h-micro", "ibm-granite/granite-4.0-h-micro"]
EPOCHS = 2  #@param {type:"integer"}
LEARNING_RATE = 1e-4  #@param {type:"number"}
LORA_RANK = 16  #@param {type:"integer"}
SAVE_TO_DRIVE = True  #@param {type:"boolean"}
NAME = "granite-4.0-h-micro-values"
"""),
    code("""
#@title 2. Install (and mount Drive: the model is ~1.9 GB, Drive is safer than a browser download)
!pip -q install unsloth
!pip -q install gguf
import os
OUT_DIR = "/content/out"
if SAVE_TO_DRIVE:
    from google.colab import drive
    drive.mount('/content/drive')
    OUT_DIR = "/content/drive/MyDrive/jitmo/out"
os.makedirs(OUT_DIR, exist_ok=True)
"""),
    code(f"""
#@title 3. The training data (embedded; 960 value examples, 16 skills)
import base64, gzip, json, random
from datasets import Dataset
D = "{data}"
rows = [json.loads(l) for l in gzip.decompress(base64.b64decode(D)).decode('utf-8').splitlines() if l.strip()]
random.Random(1).shuffle(rows)
data = [{{"prompt": r["messages"][:2], "completion": r["messages"][2:]}} for r in rows]
split = int(len(data) * 0.95)
train_ds, eval_ds = Dataset.from_list(data[:split]), Dataset.from_list(data[split:])
print(len(train_ds), 'train,', len(eval_ds), 'eval')
"""),
    code("""
#@title 4. Load Granite in 4-bit and add LoRA
from unsloth import FastLanguageModel, is_bf16_supported
import torch
model, tok = FastLanguageModel.from_pretrained(BASE_MODEL, max_seq_length=1024, load_in_4bit=True)
# Every linear layer except the output head (attention, MLP and Mamba projections); names differ by model.
targets = sorted({n.split('.')[-1] for n, m in model.named_modules()
                  if isinstance(m, torch.nn.Linear) and not n.endswith('lm_head')})
print('LoRA on:', targets)
model = FastLanguageModel.get_peft_model(model, r=LORA_RANK, lora_alpha=LORA_RANK * 2, lora_dropout=0,
                                         target_modules=targets, use_gradient_checkpointing="unsloth", random_state=1)
"""),
    code("""
#@title 5. Exact-match check (used before and after training)
def check(ds, n=48, label=''):
    FastLanguageModel.for_inference(model)
    ok = 0
    for ex in ds.select(range(min(n, len(ds)))):
        text = tok.apply_chat_template(ex['prompt'], tokenize=False, add_generation_prompt=True)
        ids = tok(text, return_tensors='pt', add_special_tokens=False).to(model.device)
        out = model.generate(**ids, max_new_tokens=96, do_sample=False)
        got = tok.decode(out[0][ids['input_ids'].shape[1]:], skip_special_tokens=True).strip()
        want = ex['completion'][0]['content'].strip()
        try: same = json.loads(got) == json.loads(want)
        except Exception: same = False
        ok += same
        if not same and label: print('  want', want, '| got', got[:120])
    print(f'{label}: {ok}/{min(n, len(ds))} right')
    FastLanguageModel.for_training(model)
    return ok

with model.disable_adapter():
    before = check(eval_ds, label='untuned')
"""),
    code("""
#@title 6. Train (the loss is only on the answer)
from trl import SFTTrainer, SFTConfig
steps_per_epoch = -(-len(train_ds) // 8)
cfg = SFTConfig(output_dir='/content/run', num_train_epochs=EPOCHS, learning_rate=LEARNING_RATE,
                per_device_train_batch_size=4, gradient_accumulation_steps=2, logging_steps=20,
                eval_strategy='epoch', save_strategy='no', report_to='none', max_length=1024,
                completion_only_loss=True, lr_scheduler_type='cosine', warmup_steps=int(0.05 * EPOCHS * steps_per_epoch),
                optim='adamw_8bit', bf16=is_bf16_supported(), fp16=not is_bf16_supported(), seed=1)
trainer = SFTTrainer(model=model, args=cfg, train_dataset=train_ds, eval_dataset=eval_ds, processing_class=tok)
trainer.train()
"""),
    code("""
#@title 7. Tuned vs untuned on the held-back split
after = check(eval_ds, label='tuned')
print(f'untuned {before}, tuned {after}. If tuned is lower, stop here and tell the coding agent.')
"""),
    code("""
#@title 8. Merge, convert to GGUF, quantise to Q4_K_M (builds llama.cpp on the CPU, a few minutes)
model.save_pretrained_merged('/content/merged', tok, save_method='merged_16bit')
!git clone -q --depth 1 https://github.com/ggml-org/llama.cpp /content/llama.cpp
!pip -q install -r /content/llama.cpp/requirements/requirements-convert_hf_to_gguf.txt
!python /content/llama.cpp/convert_hf_to_gguf.py /content/merged --outfile /content/{NAME}-f16.gguf --outtype f16
!cmake -S /content/llama.cpp -B /content/llama.cpp/build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF > /dev/null
!cmake --build /content/llama.cpp/build --target llama-quantize -j 4 > /dev/null
!/content/llama.cpp/build/bin/llama-quantize /content/{NAME}-f16.gguf /content/{NAME}-Q4_K_M.gguf Q4_K_M
!cp /content/{NAME}-Q4_K_M.gguf {OUT_DIR}/
!ls -l {OUT_DIR}
"""),
    md("""
Done. The model is at `MyDrive/jitmo/out/granite-4.0-h-micro-values-Q4_K_M.gguf` (or `/content/out` without Drive: download it from the Files panel). Copy it to `C:\\V\\jitmo-sandbox\\models\\` and tell the coding agent; it is tested with `jitmo-llmbench` on `testset/heldout.txt`, which this notebook never saw.
"""),
]

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4"},
                                   "kernelspec": {"display_name": "Python 3", "name": "python3"}},
      "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("training/finetune_granite_values.ipynb", "w", encoding="utf-8"), indent=1)
print("written")
