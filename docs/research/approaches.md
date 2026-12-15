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
