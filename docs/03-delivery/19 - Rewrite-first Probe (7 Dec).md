# 19. Rewrite-first probe (7 Dec 2026)

Idea (owner): a small language model first turns what the user typed into a plain command, then the tool encoder picks the tool from that. The encoder is good at matching meanings, bad at reading typos, Hinglish and odd phrasing.

## Setup

- `tools/rewrite_probe/rewrite.py`: one prompt (~1,300 tokens), built only from the skills' titles and examples plus seven hand-written examples that are not in the held-out set. The model answers one line: a command, or `none`.
- Models untuned, on jitmo-runtime `engine = "inproc"`, CPU.
- The rewritten held-out set goes through `jitmo-audit --verbose`, the encoder only (no value model). `tools/rewrite_probe/score.py` counts routing; `none` counts as a decline.
- "Only when unsure": keep the encoder's answer when it is sure (RUN); use the rewrite for the rest (70 of 262 requests).

## Results, held-out (225 tool cases, 37 decline cases)

| | Right tool, sure | Wrong tool run without asking | Declined right | Extra time |
|---|---|---|---|---|
| Encoder alone | 174 | 11 | 17 | — |
| Granite 4.0-H Micro, always | 170 | 18 | 29 | 1.1 s p50, every request |
| Granite, only when unsure | 196 | 15 | 26 | 1.1 s on 27% |
| Gemma 3n E2B, always | 175 | 15 | 29 | 0.7 s p50, every request |
| **Gemma 3n, only when unsure** | **199** | 14 | 27 | 0.7 s on 27% |

End-to-end passes (rewritten text also used for values): 173 → 189 (Granite), 185 (Gemma 3n).

## What it does

- **Fixes:** typos and Hinglish ("fnd my invoise" → find invoice, "dubai mein abhi kitne baje hain" → what time is it in dubai, "aaj mausam kaisa hai" → what's the weather today), and catches chat and writing requests as `none`.
- **Breaks (untuned):** `none` far too often (35 to 46 of 262, including "next track please", "who invented the telephone"); meaning changes (invite → accept, draft → send, shut down → lock, "awaaz kam karo" → focus time); copies prompt examples too literally (every search became "search YouTube for …").

## Conclusion

- **Rewrite only when the encoder is unsure**: +25 right and sure, +10 right declines, no cost on the 73% of requests the encoder is sure of. Rewriting every request is worse than the encoder alone.
- **Untuned models are not good enough** (+3 wrong actions). Needed: a fine-tune on messy → plain pairs (the data generator already makes them), and a confirm ("Did you mean …?") whenever the tool came from a rewrite, so a meaning change never runs silently.
- Values still come from the user's own words (grounding check), never from the rewrite.

## Structured output (Gemma 3n only, `rewrite.py --structured`)

JSON `{action, what, details}` held by a schema; `action` is one of 50 fixed actions or `none`. The encoder reads "<action> <what> <details>".

| Gemma 3n | Right tool, sure | Wrong tool run without asking | Declined right | p50 |
|---|---|---|---|---|
| Plain line, only when unsure | **199** | **14** | **27** | 0.7 s |
| JSON, only when unsure | 194 | 19 | 23 | 1.6 s |
| JSON, always | 150 | 33 | 25 | 1.6 s |

- **Worse than the plain line.** The encoder learned from normal sentences, and "add event the planning meeting invite neha" is not one.
- **The action alone** (Gemma picking from all 50, no encoder): 143/225 = **63.6%**, against the encoder's 88%. Untuned, so a floor, not a ceiling.
- Keep the plain-line output.

## Short prompt, no skill list (Gemma 3n, `rewrite.py --short`)

~350 tokens instead of ~1,300: only the exact answer format (`<verb> <what> <details>`, one line) and five examples. No `none`: the encoder decides.

| Gemma 3n, only when unsure | Right tool, sure | Wrong run | Declined right | p50 |
|---|---|---|---|---|
| Long prompt (skill list) | 199 | 14 | 27 | 0.7 s |
| Short prompt | 196 | 13 | 16 | 0.9 s |

Rewrites are as good; declines drop (the model no longer knows what jitmo can't do: "tell me a joke" stays "tell me a joke"). Not faster: the time is in writing the answer, not reading the prompt.

## Training data written by hand (7 Dec)

`training/claude_examples/*.txt`: 391 requests across all 50 skills plus 38 that no tool covers, each with a plain command and a structured `{action, what, details}`. Written by Claude, not from templates (Hinglish, slang, typos). 10 dropped by `gen_rewrite_pairs.py` as equal or close (word overlap >= 0.7) to a held-out request. Caveat: the author had seen about 90 held-out requests in the same session.

- `training/rewrite_train.jsonl` (4,934 pairs): the 381 hand-written + 2 typo copies each, template pairs, and `none` for requests no tool covers.
- `training/structured_all.jsonl` (490 rows): 381 hand-written + 107 written by Gemma 3n.

## A second MiniLM on structured answers

`tools/rewrite_probe/train_structured_encoder.py` -> `models/tools-structured` (same recipe as the tool encoder; 6 epochs, ~1.5 min on CPU). Scored on Gemma 3n's structured answers for the held-out set:

| Reading Gemma's JSON | Top-1 right | Sure and right | Sure and wrong | Declined right |
|---|---|---|---|---|
| Old tool encoder | 169 | 150 | 33 | 25 |
| **Structured MiniLM** | **181** | **168** | 27 | 25 |

**Combined** (old encoder on the user's words when it is sure; else Gemma JSON -> structured MiniLM): **204 right and sure**, 15 wrong runs, 23 declines. Best so far (encoder alone 174; plain rewrite 199).


## Fine-tuned Gemma 3 270M as the rewriter (8 Dec)

LoRA on `unsloth/gemma-3-270m-it`, 2 epochs on CPU (8 h), `training/rewrite_train.jsonl` (4,934 pairs: gendata templates with the same slot values on both sides, the hand-written examples, "none" for requests no tool covers). Q4_K_M, runtime inproc, `rewrite.py --tuned` (the training prompt, raw user text). Quick check after training: 58/60 exact on held-back training rows.

| Held-out, old tool encoder after the rewrite | Right tool, sure | Wrong run | Declined right | p50 |
|---|---|---|---|---|
| Encoder alone | 174 | 11 | 17 | — |
| Gemma 3n untuned, only when unsure | 199 | 14 | 27 | 0.7 s |
| **270M tuned, only when unsure** | **196** | 17 | **28** | 0.46 s* |
| 270M tuned, always | 189 | 19 | 31 | 0.46 s* |

\* measured while the structured fine-tune was using 4 cores; alone it should be well under that.

- The tuned 270M nearly matches the untuned Gemma 3n (8x the size) and declines better.
- "Always" loses 7 sure-right against "only when unsure": the encoder alone is still better on the requests it is already sure about.
- The structured 270M (JSON answers, for the structured MiniLM) is still training; results go below.

## Tool encoder retrained on a large, diverse set (8 Dec)

`training/build_encoder_data.py` builds one labelled set with a fixed hash split (80 / 10 / 10 train / val / test; a Gemma rewrite goes to the split of its source request). Sources:

- **MASSIVE** (Amazon, CC BY 4.0, en-US) and **CLINC150** "plus" (CC BY 3.0), intents mapped to our skills or OUT by `training/gen_encoder_public.py`; unclear intents (alarms, "what time is it", texting) left out; open questions in CLINC's out-of-scope set dropped (they are often web.fact). 9,128 rows, 4,025 OUT.
- ~600 hand-written requests (`training/encoder_examples/`), mostly English, for skills the public sets lack (Teams, WhatsApp, files, calendar accept/decline/block, system), plus a typo copy of each.
- gendata templates (messy and plain forms), `training/claude_examples`.
- 683 real rewrites by the tuned 270M (`tools/rewrite_probe/gemma_rewrites.py`).
- Anything equal or close (Jaccard >= 0.7) to the held-out set is dropped (732 rows).

Train 11,836 + the older router files = 25,305 rows; val 1,482; test 1,448. `train_tool_encoder.py --splits training/encoder` keeps the best epoch on val. 4 epochs, 35 min on CPU.

| New encoder | |
|---|---|
| val (best epoch 4) | 95.2% |
| test split | tools 94.9%, OUT 94.8% |
| held-out top-1 (int8) | **87.4%** (old: 84%) |
| held-out right tool in top 3 | 98.7% |

Engine routing on held-out (`jitmo-audit`, 225 tool / 37 decline cases):

| | Right tool, sure | Wrong run | Declined right |
|---|---|---|---|
| Old encoder alone | 174 | 11 | 17 |
| **New encoder alone** | **178** | **8** | **23** |
| Old encoder + tuned 270M, only when unsure | 196 | 17 | 28 |
| **New encoder + tuned 270M, only when unsure** | **202** | **14** | 27 |
| New encoder + tuned 270M, always | 194 | 14 | 30 |

Best so far: new encoder with the tuned 270M rewriting only when the encoder is unsure, better than the untuned Gemma 3n (199 / 14 / 27) at a tenth of the size. The new model is in `models/tools-v2` (not yet the default `models/tools`).

The structured 270M moved to Colab (`training/finetune_structured_colab.ipynb`, built by `make_structured_notebook.py`): 4 h left on CPU against ~15 min on a T4.

## Structured 270M (Colab) + structured MiniLM on the same data (8 Dec)

The structured 270M was trained on a Colab T4 (`finetune_structured_colab.ipynb`, same recipe, 4,263 rows), Q4_K_M: p50 **233 ms** a request. It answered every row of the encoder dataset (14,083, `gemma_rewrites.py --structured --all`); the structured MiniLM (`train_structured_encoder.py --gemma`) trained on those answers with the same hash split, 4 epochs.

| | Plain MiniLM (on requests) | Structured MiniLM (on Gemma's JSON) |
|---|---|---|
| val | 95.2% | 83.5% |
| test split, tools / OUT | 94.9% / 94.8% | 88.5% / 78.9% |

Engine routing on held-out (225 tool / 37 decline):

| Tuned 270M in front of the new MiniLM | Right tool, sure | Wrong run | Declined right |
|---|---|---|---|
| **Plain line, only when unsure** | **202** | 14 | 27 |
| Plain line, always | 194 | 14 | 30 |
| Structured, only when unsure | 194 | **11** | 25 |
| Structured, always | 149 | 12 | 29 |

**The structured form loses.** Squeezing a request into `action what details` throws away words the encoder needs and makes it less sure (149 sure-right against 194 for the plain line). Out-of-scope requests get forced into an action ("cash my credit card points" -> "calculate my credit card points"), so OUT falls to 79% on the test split. Its one gain is 3 fewer wrong runs when gated.

**Decision:** keep the plain pipeline, the new MiniLM (`models/tools-v2`) first and the tuned 270M rewriter only when it is unsure. The structured models stay in `models/tools-structured-v2` and `gemma-3-270m-structured-Q4_K_M.gguf` for reference.

### Why the structured pipeline lost: the MiniLM, not Gemma

Per held-out failure, which stage broke (225 tool cases):

- The structured 270M picks the **right action in 206 / 225 (91.6%)**; 18 wrong actions, 1 "none".
- The structured MiniLM then **doubts clean input**: 45 cases right but unsure ("check inbox" 0.71, "lock pc" 0.53, "do not disturb on" 0.13) and 13 wrong ("summarize email" -> mail.inbox).
- Cause: it was trained on Gemma's answers labelled with the *true* skill, so every Gemma mistake taught it that a clean action string can mean another skill (noisy labels). Val was only 83.5% for the same reason: training was not good either.

The action list maps 1:1 to skills, so the action needs no encoder at all:

| Structured 270M on held-out | Right tool, sure | Wrong run | Declined right |
|---|---|---|---|
| Action -> skill lookup only | **206** | 19 | 25 |
| **Lookup, run only if the plain MiniLM agrees (else ask)** | 188 | **2** | 25 |
| Lookup + the plain MiniLM wins when it is sure | 199 | 9 | 21 |
| (Plain pipeline, gated, for reference) | 202 | 14 | 27 |

Two independent readers that must agree cut wrong runs from 14 to **2**; a disagreement becomes a question with the two candidates.

## The agreement rule in the real engine (11 Dec)

`Flow::with_interpreter` (`crates/core/src/interpret.rs`), off by default; `jitmo-audit --interpret jitmo-interpreter`. The app does not turn it on yet. The structured 270M names an action; its skill runs when the tool encoder's best pick is the same, the user chooses when they differ, "none" declines. A keyword rule (`direct_skill`) stands unless both readers agree on another skill.

Held-out through the engine, value model on (225 tool, 37 decline):

| | Right tool, sure | Wrong tool | Out-of-scope request that ran | Declined right | Passed end to end |
|---|---|---|---|---|---|
| Old MiniLM | 180 | 16 | 4 | 14 | 175 / 262 |
| New MiniLM | 184 | 15 | 6 | 17 | 180 |
| Old MiniLM + rule | 192 | **4** | 5 | 18 | 176 |
| **New MiniLM + rule** | **197** | 5 | 7 | 18 | **181** |

- Wrong tools drop by two thirds. End-to-end passes barely move: 10 cases gained, 9 lost. Most losses are right routes that became a question ("push my 3pm to 4"), and two out-of-scope requests now get a question instead of a decline ("format my hard drive").
- The rule does not help out-of-scope requests: 7 still ran, mostly general questions to web.fact.
- About 0.3 s more per request in the audit.
- **These numbers are optimistic.** "Both readers beat a keyword rule" was added after reading held-out failures, so held-out is no longer unseen for it. Check it on fresh requests before trusting the size of the gain.
- The offline "2 wrong runs" above left out the engine's keyword rules.

Two bugs found on the way:

- **jitmo's request put the JSON keys in the wrong order** (`serde_json` sorts them): `details` before `what`, unlike training, so the model rambled and some answers were cut off. The engine now asks for the action only, under a grammar.
- **jitmo-runtime could restore another request's prompt cache** (`engine.rs` `best_prefix`: an index read after an eviction). Rare: 1 clearly wrong answer in 786 requests before the fix, none after. The 8 Dec structured held-out answers are identical on the fixed runtime; the plain rewriter's were not rechecked.

## Fresh set check (13 Dec)

`testset/fresh_dec.txt`: 218 tool and 35 decline cases, written by Claude from the skill definitions alone and committed (89441a7) before any run. None of its inputs appears in the held-out set, the audit corpus or any training file. Never tune on it.

Same setup as 11 Dec: value model on, jitmo-runtime with both 270M models, four runs. Re-running held-out first gave the 11 Dec table exactly, every column. One change: on 13 Dec `models/tools` was overwritten with the new encoder, so "old MiniLM" here is `models/tools-v1`.

| | Right tool, sure | Wrong tool | Out-of-scope request that ran | Declined right | Passed end to end |
|---|---|---|---|---|---|
| Old MiniLM | 162 | 11 | 2 | 27 | 154 / 253 |
| New MiniLM | 168 | 12 | 1 | 27 | 154 |
| Old MiniLM + rule | 175 | **5** | 4 | 20 | 147 |
| New MiniLM + rule | **176** | 8 | 4 | 20 | 149 |

**Verdict: the drop in wrong tools holds, but it is about half the size, and it costs more than held-out showed.**

- Wrong tools: 11 to 5 with the old encoder, 12 to 8 with the new one. Held-out said 16 to 4 and 15 to 5.
- End-to-end passes go down. Old: 11 cases gained, 18 lost. New: 11 gained, 16 lost.
- Declines suffer most: 27 right becomes 20. Nine out-of-scope requests that were declined now get a question, and more of them run a tool (1 to 4 with the new encoder). Held-out showed no such loss.
- Right routes turned into questions: 10 (old), 13 (new). The right tool was one of the two choices every time. The rule also removes many "did you mean" confirmations, so questions overall rise less: 33 to 41 out of 253 with the new encoder, 40 to 45 with the old.
- With the new encoder, 4 of the 8 wrong runs are the rule's own: the request got a question or a decline before.
- Latency: about 0.2 to 0.3 s more per request (audit wall time divided by cases, not a per-request timing).
- The new encoder is not clearly better than the old one here: 6 more sure and right, 1 more wrong, the same passes.

Recommendation: do not turn the rule on as it stands.

Telling failures (new MiniLM + rule unless it says otherwise):

| Request | What happened |
|---|---|
| "how are you feeling today" (decline) | Ran the morning brief. The encoder alone declined it (score 0.01). |
| "shtudown the laptop" (decline), old + rule | Locked the PC. Declined without the rule. |
| "is there anything in my mail that can't wait" | Asked before; now runs unanswered emails instead of urgent. |
| "turn down the 6pm townhall invite" | Ran the decline before (0.98); now asks, with block time as the other choice. |
| "push the 10am one on one to 2pm" | Ran the move before (0.99); now asks, with invite as the other choice. |
| "too many newsletters, archive them all" | Ran before (0.96); now declines. The interpreter said "none". |
| "compress the video so it is under 25 mb" (decline) | Declined before; now asks: move files or change volume. |
| "my manager needs the weekly status report, mail it over" | Emails a file instead of the weekly report, with or without the rule. |

Why declines suffer: when the interpreter names a skill, the encoder's top pick counts even if the encoder was ready to decline. Agreement then runs the tool, and disagreement asks. This is how the rule is written, not a bug. Requiring the encoder not to decline before the rule may run or ask would be worth a try, but on a new fresh set, since these failures have now been read.

Limits: one author wrote all the requests (Claude, which also wrote part of the training data), so they are not real user text. Differences of a few cases are noise. Some labels are arguable: "any free hour in my day tomorrow" is marked find-free-time, but the agenda skill's examples cover it. The audit does not load `whatsapp.send_file`, so its 3 cases fail in every row. The set was left as committed.
