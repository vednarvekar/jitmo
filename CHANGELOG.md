# Changelog

One line per change: **what** changed, then **why**. Newest first. Details: the doc named in brackets.

## 13 Dec 2026
- **Fresh blind test set `testset/fresh_dec.txt` (218 tool + 35 decline) and doc 19 results.** Why: held-out was no longer unseen for the rule. On it the rule cuts wrong tools 12 → 8 (about half the held-out gain) but passes fall 154 → 149 and right declines 27 → 20; default left on for now, pending the owner's call. [doc 19]
- **Default routing is now "Gemma interpreter + new MiniLM must agree".** Why: on held-out it cut wrong tools from 15 to 5 (right 184 → 197; with the shipped dev config 195 right, 6 wrong, 179 passes); the owner chose it for now. A fresh, blind test set is still owed. [doc 19]
- **New MiniLM tool encoder is the default `models/tools`** (old one kept as `models/tools-v1`, not in git). Why: 87.4% on held-out against 84%, fewer wrong runs alone (15 vs 16).
- **Runtime config has two models:** `jitmo-router` (fills values) and `jitmo-interpreter` (names the action). Why: the agreement rule needs both; each ~330 MB, both unload after 90 s idle.
- **App setting `interpreter` (on by default, `off` turns it off), `interpreter_model` (default `jitmo-interpreter`).** Why: one switch to go back to the router alone.
- **Added this changelog.** Why: decisions were only in long docs and commit messages.

## 11 Dec 2026
- **Agreement rule in the engine** (`crates/core/src/interpret.rs`, `Flow::with_interpreter`, `jitmo-audit --interpret`). Why: two independent readers that must agree make fewer wrong runs; a disagreement becomes a question. [doc 19]
- **A keyword rule loses when Gemma and the MiniLM agree on another skill.** Why: rules like "question → web search" overrode both readers ("when is rahul free" went to Wikipedia). Designed after reading held-out failures, so held-out numbers for it are optimistic.
- **The interpreter answers the action only, under a grammar.** Why: `serde_json` sorted the JSON keys (`details` before `what`), unlike training; the model rambled and answers were cut off. Faster too.
- **jitmo-runtime: fixed a prompt-cache restore bug** (merged into jitmo-runtime main 13 Dec). Why: after an eviction it could restore another request's state, so the model answered an earlier request (1 in 786 requests).

## 8 Dec 2026
- **Structured MiniLM dropped; the interpreter's action maps 1:1 to a skill.** Why: the MiniLM trained on Gemma's answers with true labels learned that clean actions are unreliable (val 83.5%); Gemma itself picked the right action 91.6%. [doc 19]
- **Structured Gemma 270M fine-tuned on Colab** (`training/finetune_structured_colab.ipynb`). Why: 15 min on a T4 against ~8 h on this PC's CPU.
- **MiniLM retrained on ~14.8k rows with train/val/test splits:** MASSIVE + CLINC150 (public), ~600 hand-written (mostly English), templates, Gemma's rewrites. Why: more varied wording and many more "no tool fits" examples; splits to pick the best epoch and check honestly.
- **Plain Gemma 270M rewriter fine-tuned.** Why: nearly matches the untuned Gemma 3n (196 vs 199 right) at a tenth of the size.

## 7 Dec 2026
- **Rewrite-first probe:** a language model rewrites the request, the encoder picks. Why: the encoder alone fails on typos and odd wording; the model is better at reading them. Plain line beat JSON for the untuned Gemma 3n. [doc 19]
- **Training data written by hand instead of by Gemma.** Why: owner's call; hand-written data is cleaner.

## 2 Dec 2026
- **Granite tried as value-filler; kept the 270M.** Why: same end-to-end scores, 3-4x slower, ~2 GB. [doc 18]

## 28-29 Nov 2026
- **Model bake-off on held-out; the 270M stays on the in-process engine.** Why: best tool pick, 3.3x faster than llama-server with the same scores. [doc 18]
