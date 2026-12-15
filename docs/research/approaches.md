# How other products and fields turn messy input into a correct, safe action

Outside-in study for the owner. Written 15 Dec 2026. Short plain English on purpose.
Every claim has a link in the notes (`docs/research/notes/1` to `6`). **VENDOR** means the maker's own
claim, not checked by anyone else. "Not found" means I read the page and it did not say.
The code and raw numbers of our own tests are in `docs/research/experiments/`.

## 0. The short answer (read this if nothing else)

1. **Nobody else solves typos with a big idea.** Launchers (PowerToys, Flow, Alfred, Keypirinha)
   have no typo tolerance at all. Cloud agents (Skydive, Operator, Anthropic, UFO) hand messy
   text to a huge model and take seconds to minutes per task. The only close cousin is Microsoft's
   Windows Settings agent (330M model "Mu"), and its recipe is plain: **3.6 million synthetic
   examples with noise injected, plus a gate that keeps short or partial queries away from the model.**
2. **The things that work are cheap and boring**, and our own tests agree:
   - A **tiny character n-gram model** (a 15-line linear classifier) picked the right tool on **112 of
     129** messy typo requests. Our shipped MiniLM head got **97**. (E1)
   - **Guarded spelling repair** of single words (SymSpell idea) lifted the real engine on the typo
     set from **82 to 89 of 129** and changed **zero words** in the 1,100 non-typo requests. The
     same repair without the guards broke good words (the old "five to file" problem). (E2)
   - **Two readers that must agree**, else ask with candidates, is the pattern with the best
     wrong-action numbers (E1: down to 2 wrong actions in 129 messy requests).
3. **What we should stop doing:** growing rule lists for Hinglish and typos by hand; trusting one
   score threshold alone; generic "semantic router" over a few example sentences (E1: **53 of 129**,
   far worse than our trained head).
4. **What is unproven:** nobody publishes a typo or Hinglish test for small tool-calling models.
   All benchmark numbers (BFCL, Mobile Actions, TinyAgent) are for clean English. We are on our own.
   That is why our own test sets matter more than any leaderboard.

## 1. How I did it, and what I could not read

- 12 reading agents fetched full pages and papers (not search snippets); I then ran our own
  tests in Docker. Sources are listed per system in the notes.
- **Could not read (so nothing is claimed):** Adept ACT-1 (both pages blocked), Apple App Intents
  and Siri docs (page did not render), Windows Click to Do (404), Brill and Moore 2000 and
  Whitelaw 2009 spelling papers (PDF unreadable), Dakshina variant counts (PDF unreadable),
  GLUECoS, LinCE, PHINC, Hinglish-TOP (wrong or dead links), Rasa's fallback docs (moved),
  Google Instant technical page (text did not extract), any Flipkart/Meesho/Google blog on Hinglish.
- Some pages were partly read through the fetch tool's summary; those numbers are marked `[summary]`
  in the notes.
- Models were **not downloaded** beyond tiny pip packages (scikit-learn, pyspellchecker,
  recognizers-text). IndicXlit (Hindi transliteration, 11M parameters) was **not run**: its
  checkpoint is a fairseq file and I did not set that up.

## 2. Comparison matrix (65 systems and ideas, 10 groups)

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
| llama.cpp GBNF / JSON schema | forces output shape; enum + `none`; schema not put in the prompt | yes | low | **TEST** (E3) |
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
| IndicXlit | word-level Roman to Devanagari; top-1 ~56 to 61% | 11M | medium | TEST later; weak alone |
| Dakshina | lexicon of how people really romanize Hindi | data | low | **TEST** as variant source |
| MuRIL / IndicBERT | trained with transliterated data; hi-tr XNLI 68.2 vs mBERT 39.6 | 236M too big | high | IDEA: train on romanized data |
| RomanSetu | Roman text is cheaper and as good for LLMs | LLM size | high | IDEA |
| fastText LID | no Roman-Hindi label (inference) | 1 MB | low | SKIP |
| MASSIVE | 60 intents, 51 languages, native script | data | low | IDEA: taxonomy |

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

## 3. Our own tests (Docker, our data)

How I chose them: the research said (a) closed-list spelling repair and char n-gram features are what
other stacks use for messy words (Algolia, SymSpell, Rasa DIET), (b) agreement of two cheap readers
plus "ask" is the safe shape (ToolACE, Inform, our own agree rule), (c) constrained output and early
start are the two big claims of the newest products (Apple, Octopus, Skydive). Each test below
answers one of those on our own requests.
Sets: `testset/heldout.txt` (262 usable requests), `testset/messy_typo.txt` (129), `Jitmo-sandbox/tools/messy.txt` (24),
`testset/audit_corpus.txt` (712, used only for calibration and for catching regressions).
Nothing here trains on a test request. Code: `docs/research/experiments/`. Raw output: `.../results/`.
"Tool pick" numbers are the model's top-1 tool (a correct decline counts as right); "engine" numbers
come from the real `jitmo-audit` (rules + MiniLM, no Gemma, built from main) and also check the values,
so they are lower.

### E1. Which reader picks the tool? (a: embedding kNN / semantic routing, f: sparse n-grams, agreement, calibrated threshold)

Tool pick, right / wrong tool / asked. Higher right and lower wrong is better.

| Reader | messy_typo (129) | heldout (262) | messy (24) |
|---|---|---|---|
| A. shipped MiniLM head | 97 / 23 / 0 | 218 / 37 / 0 | 18 / 4 / 0 |
| B. typo-trained MiniLM head | 106 / 7 / 0 | 231 / 25 / 0 | 21 / 2 / 0 |
| C. kNN over the same fine-tuned embeddings | 104 / 23 / 0 | 219 / 42 / 0 | 21 / 3 / 0 |
| D. **semantic-router style**: base MiniLM, kNN over the 158 skill example sentences only | **53 / 76 / 0** | 135 / 127 / 0 | 12 / 12 / 0 |
| D2. base MiniLM kNN over all 14k training rows | 93 / 33 / 0 | 202 / 56 / 0 | 18 / 6 / 0 |
| E. **char n-gram TF-IDF (2 to 5) + logistic regression** | **112 / 8 / 0** | 219 / 34 / 0 | 21 / 3 / 0 |
| F. same, trained with typo copies | 113 / 9 / 0 | 219 / 34 / 0 | 21 / 3 / 0 |
| A + F must agree, else ask | 94 / 5 / 27 | 203 / 15 / 41 | 17 / 1 / 6 |
| **B + F must agree, else ask** | **103 / 4 / 16** | **212 / 14 / 33** | 19 / 1 / 4 |
| 3 of (A, B, F) must agree | 91 / 2 / 34 | 201 / 13 / 46 | 16 / 1 / 7 |
| A acts only if p >= 0.79 (set on audit corpus for 2% wrong) | 73 / 6 / 50 | 198 / 16 / 46 | 14 / 1 / 9 |
| B acts only if p >= 0.83 (same rule) | 94 / 2 / 28 | 196 / 12 / 51 | 18 / 1 / 4 |

By kind (heldout + messy_typo): Hinglish (64 requests): A 36 right / 16 wrong; **F 45 right / 7 wrong**;
A+F agree 32 right, 24 asked, 3 wrong. Typo (91): A 74 / 15 wrong; **F 86 / 5 wrong**.

What it says:
- **A 15-line sparse model beats the shipped MiniLM head on typos and Hinglish** and ties it on held-out.
  It is a second, *different* kind of reader, which is what makes agreement useful.
- **Semantic routing from a few example sentences with a generic embedding is bad for us** (53 of 129).
  The semantic-router and kNN-over-examples idea loses badly to a model trained on thousands of messy rows.
- Agreement of two different readers cuts wrong tools from 23 to 4 to 5 on the typo set, at the price of
  asking on 12% to 21% of requests. A threshold alone on one reader (B at 0.83) gets 2 wrong but asks on 22%.
  These numbers are about equal in cost, so the **choice is about which question is cheaper to ask**; the point is
  both beat the single-reader result.
- The typo-trained head B is better than A here (106 vs 97 right, 7 vs 23 wrong). The earlier typo
  study found "+1 wrong action in the full engine"; at the model level B is clearly ahead.
- Limits: tool pick only (the engine also checks values); E and F use the same training rows as MiniLM,
  so any gap is the model type, not more data; 129 and 262 requests are small (one request is 0.8% and 0.4%).

### E2. Spelling repair against closed lists (b: SymSpell / trie over names; Norvig, Algolia rules)

Method: a delete-index (SymSpell idea) over the domain vocabulary (words of our skills and training rows, plus app and site
names), run **per word** before the engine. Rules taken from the research: a known word is never changed (Norvig); allowance 0 edits
under 4 letters, 1 edit under 8, 2 edits from 8 (Algolia); never choose between two equally good candidates;
swapped neighbours cost one edit (our `edit_distance`). Three versions: **naive** (vocabulary only), **guard** (skip any
sentence that has a Hindi marker word, taken from `hinglish.rs`), **guard + dictionary** (a 128,912-word English list, `pyspellchecker`, counts as known).
The corrected text is then run through the real engine.

Engine result, right / total:

| Set | raw (today) | naive | + Hinglish guard | **+ guard + English list** |
|---|---|---|---|---|
| messy_typo | 82 / 129 (63.6%) | 90 (69.8%) | 90 (69.8%) | **89 (69.0%)** |
| heldout | 166 / 262 | 164 | 165 | **167** |
| audit corpus | 575 / 712 | 570 | 571 | **579** |
| messy (24) | 17 / 24 | 18 | not run | **18** |

Words changed in non-typo requests: naive version changed 50 words in clean sets (broke `books` to `book`, `minute` to `minutes`, `band` to `and`, `meri` to `mere`, `deadline` to `decline`); **guard + English list changed 0
words in 1,100 non-typo requests** and changed 100 of the 181 typo requests it saw (47 of 82 on messy_typo). Time to repair one request: a
few hundred microseconds in this unoptimised Python (not timed).
What it says: this is the **same lesson as "five to file"**, now with the fix: the known-word guard is what makes repair safe.
It is worth **+7 on the typo set with no loss anywhere**. It cannot fix a typo that is itself another real word, or a word
the vocabulary does not hold (a word from outside our domain). Hinglish words are protected, not repaired.
Limits: the engine already repairs a mistyped first verb and closed-list app names (`normalize.rs`, `known.rs`); the gain above is *on top of that*.

### E3. Constrained schema versus free output for the structured Gemma (c)

**Not finished.** The script `experiments/e3_gemma_constrained.py` (free output vs a JSON schema with the action as an enum incl. `none` vs an action-only schema, 408 requests, same Q4_K_M model, 3 threads) was still on its first mode when my usage ran out; the CPU was shared with another session. **No numbers are claimed.** Run it with the same `docker run` shape as the other experiments (image `jitmo-train`, mounts `/repo`, `/sandbox`, `/exp`, command `python -u -I /exp/e3_gemma_constrained.py`); results go to `experiments/results/e3_gemma_constrained.json`. Research view (not tested here): llama.cpp schema output is cheap to turn on; the only small-model evidence (FunctionGemma, Octopus) is vendor; "Let Me Speak Freely" says never make the model reason inside the schema.

### E4. Duckling-style parsing of times and numbers (d)

Duckling is Haskell; I used Microsoft Recognizers-Text (Python), the same kind of typed rule parser, on the 16 time phrases where our
engine today asks a needless question, fails, or is right (fixed reference time Mon 9 Nov 2026 10:00).

| Result | Phrases |
|---|---|
| parser gets the span **and** the value we want | `3pm to 4` (15:00 to 16:00), `10 minutes` (600 s), `90 second` (90 s), `two hours` + `tomorrow morning` |
| gets the span but a **wrong or incomplete value** | `friday morning` and `sunday afternoon` (resolves to the *past* Friday and Sunday), `2:30 on wednesday` (02:30, past Wednesday), `tomorrow at 1` (01:00), `an hour later` (counted from now, not from the meeting), `3pm` alone in `3pm meting to 5` (misses the "to 5") |
| finds **nothing** | `20 minuts` (typo), `kal 6 baje`, `3 baje ... 4 baje` (Hinglish), `aadhe ghante`, `half an hour` |

What it says: a typed parser would settle only the **range and duration forms** (`3 to 5`, `3pm to 4`, `10 minutes`) where the engine now asks,
about 2 to 4 of the 11 hard English cases. It does **not** fix the real pain: am/pm by context, past versus next weekday, typos and Hinglish times.
Those are the rules we already own. Recommendation: keep our rules; add Duckling's method (positive and negative corpora with a
**fixed reference time**) and the range forms. Do not add a new dependency. Limits: 16 phrases, hand-picked from failures; a Haskell Duckling
may behave differently from this port. Rustling (Rust port of Duckling) has no Hindi.

### E5. Hinglish: transliteration data instead of rules (e)

- The problem, measured: of 329 words in the 71 Hinglish test requests, **128 (39%) never appear in our training rows**; 93 of those are within two edits of
  some training word (but within two edits of an unrelated word is not proof of a spelling variant).
- The fix tried: add 386 synthetic romanization variants (aa/a, ee/i, oo/u, kh/k, v/w, h-drop, ...) of the 566 training rows that hold Hindi words and retrain the char n-gram reader.
  Result: **no change** (51 of 71 right with and without variants; on test requests I respelled by the same table, 49 versus 50). Other kinds 286 versus 287 of 327.
- What it says: spelling variants are **not** the main Hinglish problem for the reader; **missing Hindi vocabulary is** (`aadhe`, `abhi`, `badhao`, `dawai`, `ghante`, `kholiye`, `lene`, `mahal`...).
  More Hindi verbs and nouns in the training data helps; spelling noise on the words we already have does not (in this test). The 11M IndicXlit model (top-1 56 to 61%, word level) was **not run**; the number published says it would
  add its own errors. MuRIL gets its Hindi-in-Roman gain from **real transliterated training text**, not from a runtime fix.
- Limits: 71 requests; a simple variant table; char n-gram reader only; no MiniLM retrain (needs the Colab step).

### E6. Early start: how much of a request is known before Enter? (f)

Measured: MiniLM's top-1 on every word-prefix of 415 requests. Typing speed is an **assumption** (the 136M-keystroke study page did not give an average); median request is 27 characters.
- 282 of 415 requests end with a sure (p >= 0.8) and right pick. For **217 of those 282 (77%)** the pick is already stable and sure **before the last word**, with a median of **14 characters (about half the request)** still to type: 4.2 s at 40 wpm, 8.4 s at 20 wpm. Total typing time for a median request: 8.1 s at 40 wpm.
- But it is **not safe to act early**: of 570 moments where a prefix was at least 90% sure, **63 (11%) picked a tool that is not the final right one**. So early start may only **warm up** (load the language-model prompt, run the reader on the prefix, hold the answer), never run a skill. Cancel and restart when the text changes.
- Speed numbers of our readers are in E3. Skydive's "17x faster" is a different thing (screen to click); our equivalent is "answer ready when Enter is pressed".


## 4. The ideas that would change our results most (ranked by evidence)

1. **Add a character n-gram reader as the second voter** (Rasa DIET idea; E1). Cheap (a hashed linear model, ms), independent of MiniLM, beat it on typos (112 vs 97 of 129) and Hinglish (45 vs 36 of 64). Pair it with the typo head (B+F): 4 wrong tools in 129, 14 in 262.
2. **Guarded per-word spelling repair** (SymSpell, Norvig, Algolia; E2): +7 on the typo set, 0 loss on 1,100 other requests. The English known-word list and the Hindi guard are the whole trick.
3. **Make training data noisier and larger, and check it** (Mu: 3.6M noisy samples; APIGen: run every example against the real schema; ToolACE: keep only agreed labels; typo-aware training halves the typo loss). Our rows are about 14k. Missing Hindi vocabulary, not spelling variants, is the Hinglish gap (E5).
4. **Ask with candidates when readers disagree; reject with a correction** (Inform tie lists, Copilot CLI, Switch Access fallback). The cost is the ask rate (12 to 21% in E1), so the question must be one tap.
5. **Learn the typed phrase to confirmed skill with decay; undo removes it** (Mozilla adaptive input, Keypirinha). Wrong picks poison it, so write only after a confirmed, checked run.
6. **Warm up while typing, never act early** (Skydive, Google Instant; E6): 77% of sure picks are known with half the text still to type, but 11% of sure prefixes are wrong. Keep the prompt prefix byte-identical (llama.cpp `cache_prompt`).
7. **Length/clarity gate before the model** (Mu): very short or partial text goes to plain search or a question.
8. **Measure what the products measure**: confirm recall (Operator 92% on 607), no-fit separately (BFCL), fixed reference-time corpora (Duckling).

## 5. What everyone else does that we do not

Sparse n-gram features next to embeddings (Rasa, Snips). Millions of noisy synthetic examples (Mu). Executing or verifying generated training data (APIGen). Exact-first, length-based fuzzy matching on closed lists (Algolia, Elastic). Frecency with decay (Mozilla). A hard denylist that beats any allow (Warp). Reject-with-correction (Copilot CLI). Scoping candidates by app or mode (Talon). Measured confirm recall (Operator). Multi-label tool selection with a threshold (TinyAgent).

## 6. What we do that nobody does, and is it a mistake?

- **Two small readers with an agree rule, then ask.** I found no shipped product doing this (ToolACE uses agreement for training data, Inform for ties). Not a mistake: E1 shows it cuts wrong tools about 5x. The better partner is the n-gram model, not the 270M Gemma (Gemma adds little to the pick, per the planning notes).
- **A hand-written Hinglish-to-English rule translator.** Nobody I read does this; everyone with Hinglish evidence trains on it (MuRIL, Mu). Growing it is likely a mistake; keeping it as a guard against false repair is useful (E2).
- **Fixed catalog of checked skills with values grounded in the user's text.** This is the "action-selector" pattern the agent-security paper recommends (arXiv 2506.08837). Not a mistake; it is the safest design found.
- **Offline on 8 GB.** Only Apple and Mu share the goal; both depend on special hardware.

## 7. Recommendation: adopt in this order, drop the rest

| # | Do | Why | Cost |
|---|---|---|---|
| 1 | Guarded spelling repair pre-pass in Rust (delete index, known-word list, Hindi guard, length rules, no ties) | E2: +7 typo, 0 loss | low-medium |
| 2 | Char n-gram reader in the worker; use the typo-trained MiniLM as reader B; agree rule on B+F | E1 | low-medium |
| 3 | Bigger noisy and verified training data (Dakshina-style variants, more Hindi verbs and nouns, APIGen-style execution check) then retrain | Mu, APIGen, E5 | medium (Colab) |
| 4 | Candidate list and reject-with-correction UI; learned phrase memory with decay | Inform, Copilot CLI, Mozilla | low |
| 5 | Warm-up on typing pauses and prompt-prefix cache; cancel on change | E6 | low |
| 6 | Run E3 (constrained schema) before deciding on it | untested | low |
| 7 | Add range/duration forms and fixed-reference-time tests to the time rules | E4 | low |

**Drop or do not start:** more hand-written typo and Hinglish rule lists; a semantic-router over a few example sentences (E1: 53 of 129); ColBERT, cross-encoders, Octopus or TinyAgent-size models; Candle; Haskell Duckling; run-time IndicXlit; speculative decoding; acting before Enter; AppContainer for now.

## 8. Not verified or not finished

E3 not finished (no numbers). Gemma latency on this PC not measured by me. Typing speed in E6 is an assumption. The engine numbers are rules + MiniLM only (no Gemma) and the fake audit world. No Windows build of the Rust ideas was tried (Docker only). Unread sources are listed in section 1. Vendor numbers (Skydive, Operator, Mu, FunctionGemma, Octopus, Picovoice) are unchecked.
