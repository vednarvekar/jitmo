# How other products and fields turn messy input into a correct, safe action

Outside-in study for the owner. Written 15 Dec 2026. Short plain English on purpose.
**Scope: English first.** Typos, slang and messy English are in. Hinglish and other languages are
only in the short "later" appendix at the end (owner's order: English app first).
Every claim has a link in the notes (`docs/research/notes/1` to `6`). **VENDOR** means the maker's own
claim, not checked by anyone else. "Not found" means I read the page and it did not say.
The code and raw numbers of our own tests are in `docs/research/experiments/`.

## 0. The short answer (read this if nothing else)

1. **Nobody else solves typos with a big idea.** Launchers (PowerToys, Flow, Alfred, Keypirinha)
   have no typo tolerance at all. Cloud agents (Skydive, Operator, Anthropic, UFO) hand messy
   text to a huge model and take seconds to minutes per task. The one close cousin is Microsoft's
   Windows Settings agent (330M model "Mu"), and its recipe is plain: **3.6 million synthetic
   examples with noise injected, plus a gate that keeps short or partial queries away from the model.**
2. **The things that work are cheap and boring, and our own English tests agree:**
   - **Train the picker on typos.** The typo-trained MiniLM head picked the right tool on **80 of 83**
     messy English typo requests; the shipped head got **71** (wrong tools 3 vs 11). On held-out
     English: 221 vs 208 of 244. (E1)
   - **Two different readers that must agree, else ask.** Typo-trained MiniLM + a tiny character
     n-gram model: **79 right, 2 wrong, 2 asked of 83** typo requests. On held-out: 203 right, 14 wrong,
     27 asked of 244. The n-gram model alone ties the typo head on typos (80 of 83). (E1)
   - **Guarded spelling repair of single words** (SymSpell idea + an English known-word list) lifted the real
     engine on the typo set from **52 to 59 of 83**, and changed **no English word** in the non-typo requests. Without the guard it
     broke good words ("books" to "book", "deadline" to "decline"). (E2)
3. **What to stop doing:** growing hand-written rule lists for typos; trusting one score threshold alone; a generic
   "semantic router" over a few example sentences (E1: only 38 of 83 right, far below our trained head).
4. **What is unproven:** nobody publishes a typo test for small tool-calling models. Every benchmark number
   (BFCL, Mobile Actions, TinyAgent) is for clean English. We are on our own, so our own test sets matter more
   than any leaderboard.

## 1. How I did it, and what I could not read

- 12 reading agents fetched full pages and papers (not search snippets); I then ran our own tests in
  Docker (3 cores at most; two other sessions share the PC). Sources are listed per system in the notes.
- **Could not read (so nothing is claimed):** Adept ACT-1 (both pages blocked), Apple App Intents and Siri
  docs (page did not render), Windows Click to Do (404), Brill and Moore 2000 and Whitelaw 2009 spelling
  papers (PDF unreadable), Rasa's fallback docs (moved), the Google Instant technical page (text did not extract).
- Some pages were partly read through the fetch tool's summary; those numbers are marked `[summary]` in the notes.
- Models were **not downloaded** beyond tiny pip packages (scikit-learn, pyspellchecker, recognizers-text).
- All tests in section 3 use **English requests only**: the `hinglish` kind is removed from every test set
  (E1, E2, E6, E7). E3 was run before the order and still holds Hinglish rows; its English-only line is given.

## 2. Comparison matrix (about 90 systems and ideas, English-relevant)

Verdict: **ADOPT** = our tests or strong evidence say yes. **TEST** = promising, we have not
proved it. **IDEA** = borrow the idea only. **SKIP** = does not fit us. **?** = could not be verified.
"Offline small HW" = works offline on an 8 GB laptop without a GPU.

### 2.1 Command bars and launchers (notes 1)

| System | How it handles messy input | Offline small HW | Cost to us | Verdict |
|---|---|---|---|---|
| PowerToys Run / Command Palette | plugin prefixes; "selected item weight" learns picks; no typo or AI | yes | low | IDEA: recall lane `!!` |
| Flow Launcher | acronym + in-order substring, hand-tuned score; a missed letter is a hard fail | yes | low | IDEA: acronym rule |
| Raycast AI Extensions | model picks tool + args; tool builds its own confirm text; Ask/Auto/Always modes | cloud (local not confirmed) | low | IDEA: confirm text from values |
| Alfred | initials ("gc") and fuzzy from word starts; ranking opaque | yes | low | IDEA |
| Keypirinha | keyword linked to item **when it runs**; clearable | yes | low | IDEA: learn at execution |
| Spotlight | best match first; Tab shows actions for that result | partly | low | IDEA |
| Talon Voice | grammar; commands scoped by app/mode; user word-replacement list | yes | medium | IDEA: scope candidates by context |
| Siri / App Intents | **not verified** (docs did not render) | ? | ? | ? |
| Apple on-device model | ~3B, guided generation into a typed schema | Apple only | n/a | IDEA: typed output (we have it) |
| Google App Actions | built-in intent + typed params; ambiguous value goes to a picker; confirm before real-world change | cloud | n/a | IDEA: picker not guess |
| Alexa Skills | ElicitSlot / ConfirmSlot / FallbackIntent; "use confirmations sparingly" | cloud | n/a | IDEA: ask only required slots |
| Windows Settings agent (Mu 330M) | noise-injected synthetic data (3.6M), short queries bypass the model | NPU, on-device | medium | **ADOPT recipe** |
| Windows agent workspace / MCP | separate agent account; Allow Always / Ask every time / Never | local | medium | IDEA: 3-level permission |

### 2.2 Computer-use agents (notes 2)

| System | Messy input / safety | Speed (VENDOR) | Offline | Verdict |
|---|---|---|---|---|
| OpenAI Skydive | starts first step while you still talk; mouse overrides; pauses before send/delete | 17x / 26x faster click; ~2 min vs 11 min per task | no | IDEA: early start, pause before irreversible |
| Operator / CUA | confirm before external actions (recall 92% on 607 tasks); takeover; watch mode | OSWorld 38.1% | no | IDEA: **measure** confirm recall |
| Anthropic computer use | sandbox VM, allowlist, confirm; injection classifiers | "may be too slow" for interactive | no | SKIP |
| Open Interpreter | sandbox mode and approval policy are two separate settings | not found | partly | IDEA: split "may touch" and "asks" |
| UI-TARS | `CallUser()` hand-back action | not reported | open weights | IDEA: fixed hand-back action |
| Microsoft UFO / UFO2 | UI Automation first, vision fallback; risky actions pending until confirmed | ~1 min per task, ~10 s per LLM call | partly | IDEA: pending state |
| Adept ACT-1 | **not read** (403) | ? | ? | ? |

### 2.3 Small models, tool calling, constrained output, routing (notes 3)

| System | Messy input / no-fit handling | Small HW | Cost | Verdict |
|---|---|---|---|---|
| Octopus v2 (2B) | one token per function; unsolvable-query training | 2B too big | high | IDEA: closed set = one token (MiniLM does this) |
| Octopus v4 | rewrite query and route in one pass; networked | no | high | IDEA (our `{action,what,details}`) |
| TinyAgent (1.1B, 7B) | tool picker = DeBERTa-small, **multi-label, threshold 0.5**; irrelevant tools as negatives | 0.68 GB, 2.9 s | medium | **TEST**: multi-label picker |
| FunctionGemma 270M | same size as ours; clarification examples in data; zero-shot 58%, tuned 85% (VENDOR) | 288 MB, 125 tok/s on phone CPU | low-medium | TEST: better starting point |
| Gemma 3 270M | base for tuning; INT4 | yes | low | have it |
| ToolACE | keep only decisions that agree over several samples; rule + model verification | 8B | medium | **ADOPT idea** for data |
| xLAM / APIGen | **execute every generated example**, drop failures; "misspelled" prompts; shuffle tool order | 1B/7B | low for validator | **ADOPT idea** for data |
| Hammer | function masking; 7,500 no-fit examples | 1.5B+ | low | IDEA |
| Qwen3 0.6B to 4B | tool calls by prompt; BFCL 44 to 58 (VENDOR) | 0.6B small | low | SKIP |
| Llama 3.2 1B/3B | "if none of the functions can be used, point it out"; BFCL 25.7 for 1B | RSS 1.9 GB | medium | SKIP |
| SmolLM3 | no tool numbers readable | 3B | n/a | SKIP |
| BFCL / Gorilla | AST check; relevance and irrelevance scored apart | n/a | low | **ADOPT scoring idea** (we mostly have) |
| llama.cpp GBNF / JSON schema | forces output shape; enum + `none`; schema not put in the prompt | yes | low | **ADOPT small** (E3: tail 2.4 s to 1.0 s, no accuracy change) |
| Outlines / XGrammar | fast mask per token; 8B and GPU tested | n/a | high | SKIP (use llama.cpp's) |
| "Let Me Speak Freely?" | forced JSON hurt reasoning in 8B models; no sub-1B data | n/a | zero | IDEA: no reasoning inside schema |
| semantic-router | embed example sentences, nearest route, `None` + threshold | yes | low | SKIP as designed (E1: 53/129) |
| SetFit | contrastive tune of sentence encoder + LR head | MiniLM size ok | medium | TEST |
| CLINC150 | out-of-scope is hard: best OOS recall ~66%; threshold ~52% | n/a | zero | IDEA: expect it |
| ColBERT / cross-encoder | late interaction / rerank | big index | high | SKIP (55 skills) |
| ToolLLM / Re-Invoke / ToolRet | tool retrieval; MiniLM did *worse* than BM25 on ToolRet | n/a | n/a | SKIP |
| Typos vs dense retrievers (2108.12139) | typos cut MRR 52%; typo-aware training cut the loss to 27% | n/a | low | **ADOPT** (we already did; do more) |

### 2.4 Classic language understanding (notes 4)

| System | How | Small HW | Cost | Verdict |
|---|---|---|---|---|
| Rasa DIET | **char n-gram features** + transformer + CRF; dot-product intent ranker | ~80 ms | medium | **ADOPT** char n-grams (E1) |
| Snips NLU + Rustling | regex parser first, ML second; typed built-ins for numbers/dates | 1.3 ms Mac, 60 ms Pi | medium | IDEA: deterministic first |
| Picovoice Rhino | closed grammar, explicit "not understood" | <2.5 MB (VENDOR) | high, paid | IDEA |
| Duckling / Rustling | typed time/number rules; tests with fixed reference time | n/a | medium | TEST (E4: partial) |
| JointBERT | intent + slots from one BERT; 98.6/97.0 on clean English | BERT-base | high | SKIP |
| SGD / TRADE (state tracking) | per-slot none/dontcare/active across turns | big | high | IDEA: small slot dict |
| hassil (Home Assistant) | sentence templates with typed slots; no ML | yes | medium | TEST: template fast path |
| Padatious | tiny neural parser | needs FANN | high on Windows | SKIP |
| GLiNER | zero-shot name spans; no closed-list link | 50M to 300M | high | SKIP |

### 2.5 Messy input from other fields (notes 5)

| System | How | Small HW | Cost | Verdict |
|---|---|---|---|---|
| Norvig corrector | known word kept; ED1 before ED2 | yes | low | **ADOPT** rule (E2) |
| SymSpell | precomputed deletes; 0.033 ms/word at ED2 (author) | yes | low-medium | **ADOPT** (E2, Rust port exists) |
| Algolia / Elastic typo rules | 1 typo for 4+ letters, 2 for 8+; exact beats fuzzy | yes | low | **ADOPT** rule |
| Google / Bing query spelling | uses query logs; no threshold published | cloud | n/a | ? (papers unreadable) |
| Metaphone / Soundex | sound-alike codes | yes | low | SKIP (collapses words) |
| Gboard / soft-keyboard models | key-press model; bad corrections learned from reverts | on device | high | IDEA: learn from "not that" |
| T9 / IME | key group + frequency | yes | low | SKIP |
| ByT5 | byte model, robust, slow | no | high | SKIP |

### 2.6 Shells, games, accessibility, frecency (notes 6)

| System | Idea | Cost | Verdict |
|---|---|---|---|
| fish autosuggest | one ghost candidate, runs only on an accept key | low | IDEA |
| Warp | hard denylist beats any "allow" | low | **ADOPT** (sends always confirm) |
| GitHub Copilot CLI | **reject with a correction** (not just cancel) | low | **ADOPT** |
| thefuck | tiny rule = match + rewrite, priority, confirm by default | low | IDEA |
| tldr | show 2 to 3 example phrasings | low | IDEA: help when unsure |
| Inform 7 "Does the player mean" | rank readings 5 levels; ask only on a top tie; list the tied ones | low | **ADOPT** idea |
| Evennia (MUD) | ties list the matches; none gives a fixed message | low | IDEA |
| Switch Access | fixed short fallback menu always reachable | low | IDEA: "pick one of these" fallback |
| zoxide / Mozilla adaptive input | typed phrase to chosen item with decay (`n*.9+1`, 0.975/day) | low | **ADOPT** |

### 2.7 Safety and trust (notes 6)

| System | Pattern | Cost | Verdict |
|---|---|---|---|
| CaMeL | planner never sees untrusted data; data-flow policy | high | SKIP (fixed skills avoid it) |
| Action-selector pattern (2506.08837) | model only picks a predefined call with variable slots | low | **our design, confirmed** |
| Lethal trifecta / Rule of Two / OWASP | never combine private data + untrusted input + external send without a human | low | **ADOPT** as a skill-acceptance rule |
| Spotlighting | mark untrusted text; ASR 50% to under 3% (GPT-3.5, author) | low | IDEA if text ever goes to a bigger model |
| Shortcuts / Android intents | per-action prompt; explicit target, not open match | low | have it |
| NN/g confirm, Undo, Raskin | no confirm for routine acts; label options by result; undo beats warning | low | have it; keep |
| AppContainer | deny by default, grant per skill | medium-high | LATER |

### 2.8 Speed (notes 6)

| System | Idea | Numbers | Cost | Verdict |
|---|---|---|---|---|
| Google Instant / Skydive | start on partial input, cancel when changed | no verified numbers | low | **TEST** (E6) |
| Speculative decoding | draft + verify tokens | 3.4x on 11B | high | SKIP at 270M |
| AsyncLM / LLMCompiler | overlap calls with generation | 1.6x to 5.4x; needs fine-tune | medium | SKIP |
| Prefix caching (llama.cpp) | tool list first and byte-identical | on by default | low | **ADOPT** (check it is on) |
| FrugalGPT / RouteLLM / Hybrid LLM | cheap first, escalate on a quality score | 40% to 98% cost cut, other tasks | medium | have the shape (MiniLM then Gemma) |
| Quantization (llama.cpp Q4_K_M, ONNX int8) | smaller, faster | Q4_K_M 71.9 vs Q8_0 50.9 tok/s on an 8B | low | have it |
| Candle / llama-cpp-2 / ort | Rust runtimes | Candle does not list Gemma 3 270M | medium | keep llama.cpp server |
| FastBERT early exit | exit when sure | 2x FLOPs at equal accuracy | high | SKIP |
| Conformal prediction | calibrate threshold to a target error | guarantee only if test looks like calibration | low | **TEST** (E1 threshold rows) |


## 3. Our own tests (Docker, our data, English only)

Why these: the research said (a) closed-list spelling repair and char n-gram features are what other stacks
use for messy words, (b) agreement of two different cheap readers plus "ask" is the safe shape, (c) constrained
output and early start are the two big claims of the newest products, and the steer asked for three
different shapes of picker, not only fixes (kNN/semantic routing, multi-label selector, one structured call).
Sets: `testset/heldout.txt` (244 English requests), `testset/messy_typo.txt` (83), `Jitmo-sandbox/tools/messy.txt` (17),
`testset/audit_corpus.txt` (712, calibration and regression check only). Nothing here trains on a test request.
Code: `docs/research/experiments/`; raw output: `.../results/`. "Tool pick" numbers are the model's top-1 tool
(a correct decline counts as right). "Engine" numbers come from the real `jitmo-audit` (rules + MiniLM, no Gemma,
prebuilt from main) and also check the values, so they are lower.

### E1. Which reader picks the tool? (semantic routing / kNN, sparse n-grams, typo head, agreement, threshold)

Tool pick, right / wrong tool / asked.

| Reader | messy_typo (83) | heldout (244) | messy (17) |
|---|---|---|---|
| A. shipped MiniLM head | 71 / 11 / 0 | 208 / 33 / 0 | 14 / 3 / 0 |
| **B. typo-trained MiniLM head** | **80 / 3 / 0** | **221 / 22 / 0** | 16 / 1 / 0 |
| C. kNN over the same fine-tuned embeddings | 71 / 11 / 0 | 206 / 38 / 0 | 15 / 2 / 0 |
| D. **semantic-router style**: base MiniLM, kNN over the 158 skill example sentences only | **38 / 45 / 0** | 129 / 115 / 0 | 9 / 8 / 0 |
| D2. base MiniLM kNN over all 14k training rows | 68 / 15 / 0 | 191 / 51 / 0 | 13 / 4 / 0 |
| E. char n-gram TF-IDF (2 to 5) + logistic regression | 79 / 3 / 0 | 207 / 32 / 0 | 15 / 2 / 0 |
| F. same, trained with typo copies | 80 / 3 / 0 | 207 / 33 / 0 | 15 / 2 / 0 |
| A + F must agree, else ask | 70 / 2 / 11 | 195 / 15 / 33 | 13 / 0 / 4 |
| **B + F must agree, else ask** | **79 / 2 / 2** | **203 / 14 / 27** | 14 / 0 / 3 |
| 3 of (A, B, F) must agree | 70 / 2 / 11 | 193 / 13 / 38 | 12 / 0 / 5 |
| A acts only if p >= 0.79 (set on the audit corpus for 2% wrong) | 58 / 4 / 21 | 191 / 15 / 38 | 11 / 0 / 6 |
| B acts only if p >= 0.83 (same rule) | 77 / 2 / 4 | 190 / 11 / 43 | 15 / 0 / 2 |

By kind, typo requests (91 from held-out + messy_typo): A 74 right / 15 wrong; **F 86 right / 5 wrong**; A+F agree 73 right, 16 asked, 2 wrong.

What it says:
- **The typo-trained head is the main fix** for typos (80 vs 71 of 83; wrong tools 3 vs 11) and also better on held-out English (221 vs 208). The
  earlier typo study measured "+1 wrong action in the full engine"; at the picker level B is clearly ahead, so that gap is worth a second look.
- The **char n-gram model ties B on typos (80 of 83) and ties A on held-out**. It is not a better *picker* than B; its value is that it is a
  *different kind* of reader, so **B + F agreeing** is the best row: 79 right / 2 wrong / 2 asked on typos. On held-out the asks (27 of 244)
  buy wrong tools down from 22 to 14.
- **Semantic routing from a few example sentences with a generic embedding is bad for us** (38 of 83; 129 of 244). kNN over the same
  embeddings as the head does no better than the head (C). Different shape, no gain.
- A single threshold on one reader trades right for asks the same way (B at 0.83: 77 / 2 / 4 on typos but 43 asks on held-out), so **two readers agreeing is the better trade on held-out, a threshold is fine on typos**.
- Limits: tool pick only (the engine also checks values); E and F train on the same rows as MiniLM, so a gap is model type, not more data; 83 and 244 requests are small (one request is 1.2% and 0.4%); held-out wrong tools stay at 14 even with agreement (look-alike tools, as the earlier studies found).

### E2. Spelling repair against closed lists (SymSpell idea; Norvig and Algolia rules)

Method: a delete-index (SymSpell) over the domain vocabulary (words of our skills and training rows, plus app and site names), run **per word** before the
engine. Rules from the research: a known word is never changed (Norvig); 0 edits under 4 letters, 1 edit under 8, 2 from 8 (Algolia); never choose between two equally good
candidates. Versions: **naive** (domain vocabulary is the only "known" list) and **with an English list** (128,912 words from `pyspellchecker` count as known).
The repaired text then goes through the real engine. English-only results, right / total:

| Set | raw (today) | naive | **with English list** |
|---|---|---|---|
| messy_typo | 52 / 83 (62.7%) | 60 (72.3%) | **59 (71.1%)** |
| heldout | 151 / 244 | 150 | **152** |
| messy (17) | 12 / 17 | not run | **13** |
| audit corpus (712, has a few Hindi sentences) | 575 | 570 | **580** |

The naive version changed English good words in clean requests (`books` to `book`, `minute` to `minutes`, `reports` to `report`, `deadline` to `decline`) and lost 1 to 5 on three sets. **With the English list, zero English words were changed in the non-typo requests** (the only extra changes were inside the few Hindi sentences of the audit corpus), and it changed 49 of 82 typo requests on messy_typo.
It is worth about **+7 on the typo set with no loss anywhere**: the **same lesson as "five to file", now with the fix: the known-word list is what makes repair safe.** It cannot fix a typo that is itself another real word, or a domain word outside the vocabulary.
Limits: the engine already repairs a mistyped first verb and closed-list app names (`normalize.rs`, `known.rs`), so the gain is on top of that; one run of the engine; the repair itself is unoptimised Python (not timed).

### E3. Constrained schema versus free output for the structured Gemma

Same Q4_K_M model, same prompt, temperature 0, 3 threads on a shared CPU, 408 messy requests (the run was made before the English-first order; 70 are Hinglish). Output is the `{action, what, details}` JSON.

| Mode | Right tool | Wrong tool | Broken output | Median / 95th percentile ms | Mean tokens |
|---|---|---|---|---|---|
| free output (as shipped) | 337 / 408 (82.6%) | 70 | 1 | 862 / 2,378 | 16.2 |
| JSON schema, action as an enum (incl. `none`) | 337 / 408 | 71 | 0 | 829 / 983 | 16.2 |
| schema, action only (just to pick) | 337 / 408 | 71 | 0 | 740 / 909 | 7.6 |

English-only part (all modes the same): **284 of 338 right (84.0%)**; typo 81 / 102, natural 89 / 102, worker 73 / 86, student 34 / 40.
What it says: **a schema gives no accuracy gain** (the model almost never breaks the format), but it **removes the broken output and the slow tail** (95th percentile 2.4 s down to 1.0 s). That is a real, cheap gain for the "wait" feel, not for correctness. Action-only saves just 120 ms more: the cost is the 270M model's prompt and start-up, not the tokens.
Limits: the CPU was shared with two other sessions, so the milliseconds are an upper bound; the English-only wrong count was not split out.

### E4. Duckling-style parsing of times and numbers

Duckling is Haskell; I used Microsoft Recognizers-Text (Python), the same kind of typed rule parser, on 13 English time phrases (10 where our engine today asks or fails, 3 where it is right), fixed reference time Mon 9 Nov 2026 10:00.

| Result | Phrases |
|---|---|
| span **and** value right | `3pm to 4` (15:00 to 16:00), `10 minutes` (600 s); also right where we are already right: `90 second`, `two hours` + `tomorrow morning` |
| span right, **value wrong or incomplete** | `friday morning` and `sunday afternoon` (resolves to the *past* Friday and Sunday), `2:30 on wednesday` (02:30, past Wednesday), `tomorrow at 1` (01:00), `an hour later` (counted from now, not from the meeting), `3pm` in `3pm meting to 5` (misses "to 5"), `friday 3 to 5` (span only) |
| finds **nothing** | `20 minuts` (typo), `wake me in half an hour` |

What it says: a typed parser would settle **2 of our 10 hard English phrases** cleanly (range and duration forms) and half-settle 5 more. It does **not** fix am/pm by context, past versus next weekday, or typos in times: those stay in our rules. Recommendation: keep our rules; borrow Duckling's *method* (positive and negative corpora with a **fixed reference time**) and the range forms; no new dependency. Limits: 13 phrases picked from failures; a Haskell Duckling may differ from this port.

### E6. Early start: how much of a request is known before Enter?

MiniLM's top-1 on every word-prefix of 344 English requests. Typing speed is an **assumption** (the 136M-keystroke study page gave no average); median request is 28 characters.
- 257 of 344 end with a sure (p >= 0.8) and right pick. For **192 of those 257 (75%)** the pick is already stable and sure **before the last word**, with a median of **14 characters (about half the request)** still to type: 4.2 s at 40 wpm, 8.4 s at 20 wpm. A median request takes 8.4 s to type at 40 wpm.
- **It is not safe to act early**: of 507 moments where a prefix was at least 90% sure, **59 (12%)** picked a tool that is not the final right one. So early start may only **warm up** (load the prompt, run the reader on the prefix, hold the answer), never run a skill. Cancel and restart when the text changes.
- Skydive's "17x faster" is a different thing (screen to click); our equivalent is "answer ready when Enter is pressed". Our reader time (E3): Gemma 0.8 s median on this shared CPU; MiniLM about 2 ms.

### E7. Multi-label selector with a threshold (TinyAgent shape)

One sigmoid per skill (one-vs-rest); every skill above the threshold is "selected"; the answer is a set: none, one (run), or several (ask with those). OUT rows are all-negative: no OUT class, no argmax. Same training rows as E1.

| Features, threshold | Set | ran right | ran wrong tool | asked (gold in set) | none (needless) | none (right) | tool on an out-of-scope request |
|---|---|---|---|---|---|---|---|
| char n-gram, 0.3 | messy_typo (83) | 61 | **2** | 1 | 14 | 5 | 0 |
| char n-gram, 0.3 | heldout (244) | 165 | **4** | 8 | 29 | 26 | 8 |
| char n-gram, 0.5 | messy_typo | 48 | 2 | 0 | 28 | 5 | 0 |
| char n-gram, 0.5 | heldout | 159 | 2 | 6 | 39 | 29 | 6 |
| MiniLM embedding, 0.3 | messy_typo | 59 | 3 | 1 | 15 | 4 | 1 |
| MiniLM embedding, 0.3 | heldout | 184 | 7 | 3 | 12 | 25 | 12 |

(Full table, including 0.7: `results/e7_multilabel_en.log`.) What it says:
- **Very safe** (2 wrong tools in 83 typo requests; 4 in 244) but **too shy**: independent sigmoids over 50 classes give low scores to a typo'd request, so it says "none" for about a sixth of typo requests and an eighth of held-out ones. Thresholds below 0.3 were not tried.
- The thing TinyAgent liked, **"two tools" as an answer, almost never fires** (1 to 8 requests): the look-alike confusions (accept/decline, agenda/brief) do not show as two sigmoids above the line. So this shape does not by itself fix look-alikes.
- E1's agreement (B+F: 79 right, 2 wrong, 2 asked of 83) answers far more requests at the same wrong count. **Good as a safety net for the "none" decision, not a replacement for the picker.**
- What it could delete: the separate `OUT` class and no-tool training rows, and the hard-coded look-alike list, **only if** it were tuned to ask rather than say none. Not shown here. Limits: linear one-vs-rest model, one regularisation setting; TinyAgent used a fine-tuned DeBERTa.

### E8. One structured call, FunctionGemma / Octopus style (proposed Colab run, **not run**)

Shape: a single 270M model, fine-tuned on our rows, emits the whole call `call:<action>{what, details}` (Octopus v2: one function token then arguments;
FunctionGemma: same size as ours, already knows the format, Google reports 58% to 85% on its Mobile Actions set after tuning, VENDOR).
It would replace the picker, the second opinion and the value rules with one model, so it is the biggest possible simplification, and the one the research gives the least proof for on **typos** (no published test).
Notebook: `experiments/colab_single_call_finetune.ipynb` (self-contained: our 4,263 rows are embedded; T4 GPU; pinned versions from the structured notebook that ran).
It trains two models one after the other and **downloads each zip before starting the next** (no Drive, no login): `fg-clean` (our English rows, 3,675 kept of 4,263; Hindi-marker rows dropped) and `fg-typo` (rows plus one noised copy each),
and prints action and action+what accuracy on 80 held-back rows (clean and typo-noised) and action accuracy on 22 hand-written misspelt English requests. **No token needed**: the base is the ungated copy `unsloth/functiongemma-270m-it` (page checked: exists, no gate text; download not tried), with a fallback to `unsloth/gemma-3-270m-it` that the earlier notebook used.
Written without a GPU, so it is **untested**; the notebook it reuses did run. After the run, the real test is `heldout.txt` and `messy_typo.txt` in Docker with the merged model through `llama-server` (scripts exist: `Jitmo-sandbox/tools/score_gemma.py`).
Pass rule: on `messy_typo` English requests it must pick the right tool on **more than 80 of 83** and have **at most 3 wrong tools**, else keep the two-reader design.

### Three different shapes, and the code each would let us delete

| Shape | Experiment | Result | What it would let us delete if it won |
|---|---|---|---|
| Embedding kNN / semantic routing over skill examples (semantic-router, Re-Invoke, ToolLLM) | E1 rows C, D, D2 | **loses**: 38 of 83 (examples only) and 68 (all rows) vs the shipped head 71 and the typo head 80 | nothing; it would replace the trained head and the head is better |
| Multi-label selector with a threshold, "two tools" and "none" are answers (TinyAgent) | E7 | safe (2 wrong in 83) but 14 needless "none"; "two tools" almost never fires | the `OUT` class and the separate no-tool training data; the hard-coded look-alike list (accept/decline, agenda/brief): a set of two *is* the question; the `SURE_ALONE` 0.95 gate |
| Single structured call from one fine-tuned model (Octopus v2, FunctionGemma) | E8 (Colab, not run) | unknown | MiniLM picker, the agree rule, Gemma second-opinion plumbing and most of the rule-based value extraction and first-word verb repair; if it won on typos |
| (our stack) char n-gram reader + typo head, agree else ask | E1 | best so far | nothing now; it adds one small reader and lets Gemma be used for values only |

(I did not read every file in `crates/core`; the deletions are the ones named in the planning notes and `known.rs`/`normalize.rs`/`hinglish.rs`, to be confirmed by the owner of that code.)

## 4. The ideas that would change our results most (each with its experiment)

| # | Idea | Where it comes from | Supported by | Size of the effect (English) |
|---|---|---|---|---|
| 1 | **Typo-trained picker**, with much more noisy and verified training data (Mu: 3.6M noisy samples; APIGen: execute every example; Zhuang and Zuccon: typo-aware training halves the typo loss) | Mu, APIGen, ToolACE | **E1** | typo requests 71 to 80 of 83; wrong tools 11 to 3 |
| 2 | **Two different readers must agree, else ask with the two**: typo head + character n-gram model | Rasa DIET n-grams; ToolACE agreement; Inform ties | **E1** | typo: 79 right, 2 wrong, 2 asked of 83; held-out wrong tools 22 to 14 for 27 asks |
| 3 | **Guarded per-word spelling repair** (English known-word list, length-based edits, no ties) | Norvig, SymSpell, Algolia | **E2** | engine on typos 52 to 59 of 83; no loss on 1,000 other requests |
| 4 | **A schema for Gemma's output**: no accuracy change, no broken output, tail 2.4 s to 1.0 s | Apple guided generation, llama.cpp schema | **E3** | tail latency; accuracy unchanged |
| 5 | **Warm up while typing, never act early**; keep the prompt prefix identical | Skydive, Google Instant, prefix caching | **E6** | half the typing still ahead for 75% of sure picks; 12% of sure prefixes are wrong |
| 6 | **Ask with candidates; reject with a correction; learned phrase memory with decay and undo** | Inform, Copilot CLI, Switch Access, Mozilla | E1 (ask rates), research only | low code cost; gain not measured |
| 7 | **A "none" safety net** (multi-label threshold) used to trigger a question | TinyAgent, CLINC150 | **E7** | 2 wrong tools in 83, but 14 needless "none" |
| 8 | **Measure what the products measure**: confirm recall, no-fit apart from fit, fixed-reference-time time tests | Operator, BFCL, Duckling | **E4** (range forms only) | test discipline |
| 9 | One 270M model for the whole call (FunctionGemma / Octopus) | Google, Nexa | **E8 not run**; no published typo evidence | unknown; biggest possible simplification |

## 5. What everyone else does that we do not

Sparse n-gram features next to embeddings (Rasa, Snips). Millions of noisy synthetic examples (Mu). Executing or verifying generated training data (APIGen). Exact-first, length-based fuzzy matching on closed lists (Algolia, Elastic). Frecency with decay (Mozilla). A hard denylist that beats any allow (Warp). Reject-with-correction (Copilot CLI). Scoping candidates by app or mode (Talon). Measured confirm recall (Operator). A multi-label tool selector with a threshold (TinyAgent).

## 6. What we do that nobody does, and is it a mistake?

- **Two small readers with an agree rule, then ask.** I found no shipped product doing this (ToolACE uses agreement for training data, Inform for ties). **Not a mistake**: E1 shows wrong tools on typos fall from 11 to 2. The better partner is the n-gram model, not the 270M Gemma: Gemma alone got 284 of 338 English requests (E3) and costs about 0.8 s; the n-gram reader costs microseconds.
- **Hand-written rules for typos** (first-word verb repair, rule lists). Nobody found does only this; everyone with measurements trains on noise (Mu, Zhuang and Zuccon). **Growing it is likely a mistake**; the spelling repair in E2 is the data-backed version of the same job and should replace more rules than it adds.
- **A fixed catalog of checked skills with values grounded in the user's text.** This is the "action-selector" pattern the agent-security paper recommends (arXiv 2506.08837). **Not a mistake**; it is the safest design found.
- **Offline on 8 GB.** Only Apple and Mu share the goal; both depend on special hardware.

## 7. Recommendation: adopt in this order, drop the rest

| # | Do | Backed by | Cost |
|---|---|---|---|
| 1 | Guarded spelling repair pre-pass in Rust (delete index, English known-word list, length rules, no ties) | E2: +7 on typos, 0 English loss | low-medium |
| 2 | Ship the typo-trained MiniLM head as reader B; add the char n-gram reader F; agree rule on B+F, ask with the two on disagreement | E1 | low-medium |
| 3 | Pass the structured Gemma a JSON schema (action enum with `none`) in the llama.cpp request | E3 | low |
| 4 | Bigger noisy and execution-verified training data, then retrain | E1, Mu, APIGen | medium (Colab) |
| 5 | Candidate list and reject-with-correction UI; learned phrase memory with decay | Inform, Copilot CLI, Mozilla | low |
| 6 | Warm-up on typing pauses and prompt-prefix cache; cancel on change | E6 | low |
| 7 | Run the E8 notebook on Colab (owner's Chrome, T4) and judge it on `messy_typo` (must beat 80 of 83 tool picks with at most 3 wrong tools, else keep the two-reader design) | E8 | low to run |
| 8 | Add range and duration forms and fixed-reference-time tests to the time rules | E4 | low |

**Drop or do not start:** more hand-written typo rule lists; a semantic router over a few example sentences (E1: 38 of 83); ColBERT, cross-encoders, Octopus or TinyAgent-size models; Candle; Haskell Duckling; speculative decoding; acting before Enter; AppContainer for now.

## 8. Not verified or not finished

E8 (the single structured call) is written but **not run**; it needs the owner's Colab run, and the notebook itself is untested. E3 milliseconds are on a shared CPU (shape, not exact numbers). Typing speed in E6 is an assumption. The engine numbers (E2) are rules + MiniLM only (no Gemma) in the fake audit world, with the prebuilt binary from main. No Windows build of the Rust ideas was tried (Docker only). E7 tried thresholds from 0.3 up only. Unread sources are listed in section 1. Vendor numbers (Skydive, Operator, Mu, FunctionGemma, Octopus, Picovoice) are unchecked.

## Appendix: later (Hinglish and other languages)

Not studied further, by order. What the research and the one earlier pass found, so it is not lost (details in `notes/5-messy-input.md`):
- Everyone with Hinglish evidence **trains on romanized or transliterated data** (MuRIL: transliterated XNLI 68.2 vs mBERT 39.6; Mu: synthetic noisy samples). Run-time transliteration is weak: IndicXlit top-1 is about 56 to 61% on Hindi words (not run here).
- In a first test before the order, the n-gram reader got 45 of 64 Hinglish requests (the shipped head 36), and **39% of the words in Hinglish test requests never occur in the training rows**: the gap is vocabulary. A table of spelling variants added to the training rows changed nothing (51 of 71 with and without). That experiment (E5) was removed from this study on the owner's order; the finding is kept here as one line.
- The Hindi guard used in the first spelling-repair run (skip repair on sentences with Hindi marker words) mattered a lot for Hinglish and not for English.
- Unread: GLUECoS, LinCE, PHINC, Hinglish-TOP, Dakshina variant counts, industry blogs.
