# Notes 3: tool calling with small models, constrained decoding, routing, tool retrieval

Read 15 Dec 2026 (arXiv HTML full text where possible). "author" = the paper's own claim; VENDOR =
company claim. Numbers from a fetch-tool summary instead of verbatim text are marked [summary].

## Small function-calling models

### Octopus v2 (Nexa AI) https://arxiv.org/abs/2404.01744 (html v7)
- 2B Gemma fine-tune. **Each function gets its own special token** `<nexa_i>`; the output head grows by N; one token picks the function, then arguments. Prompt is just "Query: ... Response:" (no function list). Training adds "unsolvable queries" paired with unrelated functions (1000 per API). 
- Table 1 (20 Android APIs, **their own Gemini-made test set**, A100): Octopus 99.524% at 0.38 s; GPT-4 98.571% at 1.02 s; Llama-7B+RAG 68.095% at 13.46 s. Phone, quantised: "1.1 to 1.7 seconds" for 20-30 tokens. No no-fit metric of its own. Licence CC BY-NC-SA 4.0 (paper).
- Idea: closed action set = one token choice. We already do this with MiniLM (2 ms, 22 MB). Too big (2B) for us. VENDOR-type numbers.

### TinyAgent (Berkeley) https://arxiv.org/abs/2409.00608 , https://bair.berkeley.edu/blog/2024/05/29/tiny-agent/
- 1.1B (TinyLlama) and 7B models write a plan (LLMCompiler style) over 16 Mac tools (mail, contacts, calendar, SMS, notes, reminders...). **Tool RAG = a fine-tuned DeBERTa-v3-small with 16 sigmoid outputs, keep tools with p > 0.5 (3.97 tools on average)**; plain embedding retrieval missed auxiliary tools. Irrelevant tool descriptions are included as negatives in training.
- Table 2: 1.1B at 4-bit = 0.68 GB, 2.9 s end to end; 7B = 4.37 GB, 13.1 s. Success on its own 1K synthetic test set: 1.1B 80.06%, 7B 84.95%, GPT-4-Turbo 79.08%, GPT-3.5 65.04%. Data: 80K examples, about $500 of GPT-4-Turbo. (The blog and Table 1 give different tool-recall numbers: 0.968 at top-6 vs 0.949 at top-3; author claims.)
- Idea: **multi-label threshold selector instead of top-1/top-k**, which is the cleanest way to say "two tools" or "none". Same-hardware class as ours; a good model of our MiniLM + Gemma pair.

### FunctionGemma 270M (Google, 18 Dec 2025) https://blog.google/technology/developers/functiongemma/ , https://huggingface.co/google/functiongemma-270m-it
- Gemma 3 270M tuned for function calls; output `<start_function_call>call:name{arg:<escape>x<escape>}<end_function_call>`. Training data includes "request clarifications when the prompt is ambiguous or incomplete".
- Numbers (VENDOR): Mobile Actions 58% base to 85% fine-tuned. BFCL 0-shot: Simple 61.6, Multiple 63.5, Parallel 39, Relevance 61.1, Irrelevance 73.7. Samsung S25 Ultra, CPU, dynamic int8, 4 threads: prefill 1718 tok/s, decode 125.9 tok/s, TTFT 0.3 s, model 288 MB, peak RSS 551 MB. Not measured on Windows. Card: "not intended for use as a direct dialogue model".
- Dataset: https://huggingface.co/datasets/google/mobile-actions (CC BY 4.0, 9.65k rows, 7 tools).
- Idea: a ready base that knows the call format; zero-shot is only 58%, so fine-tuning is required. Same size as our structured Gemma.

### Gemma 3 270M https://developers.googleblog.com/en/introducing-gemma-3-270m/ , https://huggingface.co/google/gemma-3-270m-it
- 170M of the parameters are embeddings (256k vocab), 100M transformer blocks. VENDOR: INT4, 25 conversations use 0.75% battery on a Pixel 9 Pro. IFEval 51.2. Blog: "not designed for complex conversational use cases".

### Octopus v4 / Nexa https://arxiv.org/abs/2404.19296
- A 3B master picks one worker model and **rewrites the query** in the same generation. Needs a networked deployment (Kubernetes, Redis), not offline. MMLU is not a function-calling metric. Idea: rewrite-and-route in one go = our `{action, what, details}`. NexaQuant: not researched.

### ToolACE https://arxiv.org/abs/2409.00920
- Synthetic data pipeline (tool self-evolution, multi-agent dialogs, **dual-layer verification: rules + model**). Samples each assistant action several times and **keeps only consistent decisions**. LoRA on Llama-3.1-8B. BFCL-v3 (Sep 2024, author): ToolACE-8B 59.22 overall, relevance 85.37, irrelevance 83.81. Paper licence CC BY-NC-ND.
- Idea: label data with several teacher samples and keep only agreement.

### xLAM / APIGen https://arxiv.org/abs/2409.03215 , https://arxiv.org/abs/2406.18518
- APIGen prompt sampler includes "ambiguous or misspelled user requests". Three verifications: format, **real execution**, LLM semantic check. Execution pass rate depends on the generator: 84.15% (DeepSeek-V2-Chat) vs 34.42% (DeepSeek-Coder-33B). About 8,000 relevance-detection items with the right tool removed. xLAM training shuffles tool order and varies the output format (15 formats). BFCL (Sep 2024, author): xLAM-7b-fc 79.41, xLAM-1.3b-fc 74.90. Snapshots shift ranks.
- Idea: **execute every generated example against the real schema** before training on it.

### Hammer https://arxiv.org/abs/2410.04587
- Function masking: randomise function and parameter **names** in training so the model reads descriptions, not names. 7,500 irrelevance examples (correct function removed). BFCL: Hammer-1.5B 73.04, irrelevance 72.18; 7B 83.92. Table 1 shows rankings flip across benchmarks (xLAM-7B: 79.41 BFCL vs 57.5 Nexus Raven). Warns that tuning on call selection "may unintentionally impair" irrelevance detection.

### Qwen3 small, Llama 3.2 1B/3B, SmolLM3
- Qwen3 BFCL v3 (VENDOR, [summary]): 0.6B 44.1 non-thinking / 46.4 thinking; 1.7B 52.2 / 56.6; 4B 57.6 / 65.9. Docs: "not guaranteed that the model generation will always follow the protocol"; parse yourself. https://qwen.readthedocs.io/en/latest/framework/function_call.html , https://arxiv.org/abs/2505.09388
- Llama 3.2: system prompt tells the model "If none of the functions can be used, point it out". BFCL V2 (VENDOR): 1B 25.7 (SpinQuant 15.9), 3B 67.0. OnePlus 12 ExecuTorch: 1B SpinQuant 50.2 tok/s, RSS 1,921 MB, TTFT 0.3 s. https://github.com/meta-llama/llama-models/blob/main/models/llama3_2/MODEL_CARD.md
- SmolLM3 (3B): no tool-calling numbers in readable text. https://huggingface.co/blog/smollm3

### Apple on-device model: see notes 1.

### BFCL and Gorilla https://gorilla.cs.berkeley.edu/blogs/8_berkeley_function_calling_leaderboard.html , https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html , https://arxiv.org/abs/2305.15334
- AST matching of the parsed call; **relevance detection** (expects no call when no function fits) scored apart. Known limits stated by the authors: strict matching, outdated v1 composition. Gorilla: TorchHub zero-shot 59.13% with 6.98% hallucination vs GPT-4 38.70% / 36.55%. **No source found** for how any of these models handle typos, paraphrase or Hinglish; the task-completion numbers are all for clean English. An independent BFCL critique was not found (the earlier planning note mentions an Epoch AI review; I could not confirm it).

## Constrained decoding

- **llama.cpp GBNF / JSON schema** https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md : `additionalProperties` defaults to false ("faster grammars + reduces hallucinations"); "unsupported features are skipped silently"; the schema is **not injected into the prompt**, so tell the model the format yourself; write `x{0,N}` not repeated `x?`, which "may result in extremely slow sampling". No numbers.
- **Outlines** https://arxiv.org/abs/2307.09702 : FSM index of allowed tokens per state, O(1) average per step; author claim; no tiny-model test.
- **XGrammar** https://arxiv.org/abs/2411.15100 : pushdown automaton; context-independent tokens precomputed, under 1% need runtime check; "under 40 us per token" (author); function-calling correctness 62% to 100% [summary]; measured on 8B models and GPUs, not on 270M CPU.
- **"Let Me Speak Freely?"** https://arxiv.org/abs/2408.02442 : forcing JSON on reasoning tasks hurt (LLaMA-3-8B GSM8K 75.13 text to 64.67 JSON); classification tasks did not suffer. Models tested were 8B and up; **no sub-1B evidence**. Lesson: no reasoning inside the schema; put the "action" key first.

## Routing and intent detection

- **semantic-router** https://github.com/aurelio-labs/semantic-router : utterances per route embedded once; query goes to the nearest route; `fit(X, y)` with a `None` class and a `confidence_threshold` (example 0.5) gives "no route". Local with FastEmbed. VENDOR "decides in milliseconds", no timing. 18 labelled queries in the quickstart.
- **SetFit** https://arxiv.org/abs/2209.11055 : contrastive fine-tune of a sentence encoder + logistic head; avg of 6 datasets at 8 examples/class: SetFit-MPNet 62.3 vs FineTune 43.0; MiniLM variant 60.3 [summary]. No OOS or noise test.
- **CLINC150** https://arxiv.org/abs/1909.02027 : out-of-scope detection is hard; best published OOS recall 66% (Rasa); BERT with a probability threshold had **OOS recall 52.3 at 96.2 in-scope accuracy**; a 151st "oos" class gave 40.3 / 96.9.
- **ColBERT / v2** https://arxiv.org/abs/2004.12832 , https://arxiv.org/abs/2112.01488 : MaxSim late interaction; index size is large (286 GiB at 128 dim, MS MARCO) and GPU-measured; for 55 skills nothing to gain (my judgement, not measured here).
- **Cross-encoder rerank** https://www.sbert.net/examples/applications/retrieve_rerank/README.html : retrieve about 100, rerank to top 5. The page gives no latency or gain numbers.
- **Tool retrieval:** ToolLLM trained retriever NDCG@1 84.2 (single-tool) vs OpenAI ada 57.5 vs BM25 18.4 (author, https://arxiv.org/abs/2307.16789); Re-Invoke nDCG@5 0.611 vs dense 0.596 and needs an LLM at query time (https://arxiv.org/abs/2408.01875); ToolRet: **all-MiniLM-L6-v2 scored 16.30 vs BM25s 22.32** (N@10, avg), instruction prefixes help (https://arxiv.org/abs/2503.01763). Toolshed paper: 404.
- **Typos hurt embeddings** (Zhuang and Zuccon, EMNLP 2021, https://arxiv.org/abs/2108.12139): dense retriever MRR@10 .296 down to .141 with typos (-52.3%); **typo-aware training** (typos in 50% of training queries, 1 typo per query, ops: insert, delete, substitute, swap, keyboard-neighbour) cut the drop to -27.0%, clean queries not hurt. MS MARCO, not intents. A direct match for our MiniLM-typo training.

## Take-aways
1. A closed set of ~55 skills is a **small classification problem**; the large-model tool-calling literature (BFCL, ToolACE, xLAM) targets open tool sets and 7B+ models. Small-model numbers in this field are weak: Llama-3.2-1B 25.7, Qwen3-0.6B 44.1 on BFCL.
2. The borrowable training tricks: **execution-checked synthetic data (APIGen), multi-sample agreement (ToolACE), function masking (Hammer), irrelevance negatives, typo-aware augmentation, noise injection (Mu)**.
3. **No-fit detection is the weak point everywhere** (CLINC OOS recall ~50%, FunctionGemma irrelevance 73.7). Do not trust a threshold alone: use agreement of two readers (what we do).
4. Constrained decoding: keep the schema tiny, enum for action with `none`, no reasoning inside (small-model evidence missing).
