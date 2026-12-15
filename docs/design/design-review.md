# Design review: why jitmo's English understanding path keeps failing

Written 15 Dec 2026 on main `a63ca44`. **English first** (owner's order): Hinglish rows are set aside and not counted; typos and messy English are in scope. Documents only; no app code changed. All runs were in Docker (the English recount is plain arithmetic over the saved results). Raw tables and scripts: `docs/design/evidence/` (`english-only.txt` and `english-effects.txt` are the numbers used here; `failure-classes.md`, `cleanup-effect.txt` and `e2e-readers.txt` are the first all-language pass and include Hinglish rows). Numbers marked *estimate* are not measured.

## 0. The root cause in one paragraph

jitmo reads a request as **a sentence, over and over**. Every layer takes a sentence and gives back a sentence. When a rule or a model finds "app = chrome" or "30 minutes", that value is **turned back into English** and handed on, and the connector **reads the English again with its own rules**. So the same meaning is worked out up to five times, by five readers that disagree. A value found correctly early is lost late: for "go to youtub" Gemma writes `open website / youtube`, and the app Google-searches "youtub". Every fix then adds a rule to one layer, and rules are never removed. The models are not the main problem: MiniLM picks the right tool on 90% of English e2e requests, and on 98% when its score is 0.95 or more. The **contract between the parts** is.

## 1. What fails (English only: 1,248 of 1,371 requests, real engine, Docker)

123 Hinglish requests were set aside (28 of them fail; not counted below).

| | right | wrong action ran |
|---|---:|---:|
| rules + MiniLM | 928 (74.4%) | 71 |
| the app as it runs (+ Gemma agree rule) | 917 (73.5%) | 61 |

By set (rules+MiniLM → with Gemma, English rows only): heldout 151→144 of 244; vision 76→75 of 119; audit corpus 550→548 of 684; messy 52→50 of 83; e2e 99→100 of 118. Gemma costs 11 right answers and saves 10 wrong actions: it turns mistakes into questions; it does not add right answers. Plain English is not safe either: of the English requests, kind "clean" fails 63 of 326 (19%), "typo" 56 of 199 (28%), "natural" 33 of 117 (28%).

### The 331 English failures, by the first layer that went wrong

Method: a stage tracer prints what cleanup, the keyword rule and MiniLM did to every request; Gemma was asked the same cleaned text; a script blames the first layer that went wrong (`evidence/classify.py`, `english_only.js`). I read about 150 rows by hand. Treat counts as **±10%**.

| first wrong layer | count | real examples |
|---|---:|---|
| **Right tool, value lost: slot / value** | 58 | "invite neha to the planning meeting" and "add vikram to my 2pm call" → "I'm missing the contact"; "move budget.xlsx into documents" → "I couldn't find documents"; "email the quarterly report pdf to rahul" asks "What should it say?"; the keyword guard refuses a right pick: "mov my 3pm meting to 5", "declne the 4pm invite" |
| **Right tool, connector cannot read the sentence** | 36 | "add 349 and 782", "divide 900 by 36", "whats 20% off 1999"; "push my 3pm to 4", "reschedule the review to friday morning"; "accept the invite for the budget review" (the connector then asks "Which invite should I accept?") |
| **Connector called to find out a value is missing** | 16 | "remind me at 6pm": the connector runs, returns an error text, the engine reads the text and asks |
| **No skill fits: the app asks or guesses instead of declining** | 54 | "make flashcards from my biology chapter" → "Did you mean: Open an app?"; "format my hard drive" → "Did you mean: Move files?"; "rewrite this paragraph to sound more professional" → "Draft a reply" |
| **MiniLM picks the wrong tool** | 39 | "opn chrom" → music.control 0.53; "can you pull up spotify for me" → music.play 0.43; "switch on the snipping tool" → screenshot; "acept the planing invite" → invite. In 20 of these Gemma was right and the agree rule could only ask. 5 are the test skill `stub.send` (caveat below) |
| **Gemma overrules a right MiniLM** | 18 | "how does my week look" → morning brief; "turn of the bluetoth" → music.control; "mute spotify" |
| **Keyword rule (`direct_skill`)** | 12 | "show me emails i haven't answered" → inbox; "any emails i should look at first" → inbox; "remind me what the review meeting is for" → reminder |
| right tool, too unsure: asked | 7 | |
| text cleanup made it worse | 0 | (the cleanup is net useful, section 3) |
| not an engine fault: the audit world has no network | 39 | weather and facts |
| not an engine fault: needs a skill we do not have | 24 | "empty the recycle bin", "rename report.pdf" |
| not an engine fault: only an output-wording rule | 19 | |
| the test expectation is too strict | 9 | bare "open" expected *decline*; asking "Which app?" is better |

So of 331: 96 are not engine faults. Of the other **235**: **110 (47%) happen after the right tool was chosen** (value lost, connector re-reads the sentence, error-as-question), **71 (30%) are tool choice** (MiniLM, Gemma, keyword rule, thresholds), **54 (23%) are "nothing fits" handled badly**. Failing skills after the right tool, English: files.move 8, calc.math 7, system.dnd 7, calc.time_in 6, calendar.move 5, files.open 5, calc.moon 5, calendar.decline 4, files.email 4, files.find 4, reminders.timer 4, browser.site 4.

Caveats I found:
- `stub.send` (a test-only skill) is loaded by the audit; its example "send {text} to {contact}" scores 0.90 and steals real "send X to Y" mail requests. The app loads a fixed list (`app/src-tauri/src/registry.rs:76`), so the app probably does not have this problem. **I did not confirm it.**
- "Pass" overstates. Many expectations check only the tool. In a random sample of 50 passing requests that ran something, one had a clearly wrong value ("remind me to call mom && make it 7pm instead" saved "Make it instead"). Others counted as passing: "open the most recent video from kurzgesagt" searched "most"; "open mkbhds latest vidoe" searched "mkbhds".

## 2. The request path, and who decides

```mermaid
flowchart TD
  T[typed text] --> F[follow-up rewrite: rule]
  F --> H[Hinglish to English: rule, hinglish.rs 746 lines: set aside, see below]
  H --> N[normalize: fillers, first-verb typo, slang: rule, normalize.rs 1,063 lines]
  N --> S{10 special cases: help, greeting, several apps, saved plan,\nsequence, timers, bare command, learned cache: rules}
  S --> K{keyword rule direct_skill: 232 of 823 English tool requests fire}
  K -->|no| M[MiniLM tool encoder + example matcher + extractor rules]
  M --> D{decide: 5 hand-set thresholds}
  D --> G[Gemma second opinion, skipped if MiniLM >= 0.95]
  G --> A{agree rule}
  A --> P[post-fixes and keyword guards: rules]
  P --> R[resolve slots: resolver]
  R --> Y[policy, confirm]
  Y --> X[connector.execute gets the SENTENCE and parses it again]
  X -->|error text = a question| Q[ask user] --> RE[self.run of a NEW sentence] --> F
```

About 29 decision points in `Flow::run` (`crates/core/src/flow.rs:757-1596`, 840 lines, 187 branch tokens): about 22 rules, 1 MiniLM, 1 Gemma (+1 dead, below), and one parser inside each connector. 20 recursive `self.run(...)` calls re-enter the whole path (flow.rs 210, 220, 705, 734, 812, 850, 858, 871, 972, 1081, 1232, 1361-1470).

Size, honestly: `flow.rs` is 4,320 lines but only **2,387 are code** (1,932 are tests). The understanding path is **23,896 non-test lines** (incl. connectors 12,855), with **297 hand-written phrase lists holding 2,040 entries** (at least; `evidence/structure-counts.md`). The extractor model (NER) is **absent** from the sandbox, so every number here, and every earlier audit, used rules-only extraction (`rules.rs` + `refine.rs`, 2,686 lines).

## 3. Design flaws, ranked

1. **The contract is a sentence; typed values are lost.**
   - 38 of 57 skills pass `{request}`; **31 pass only the sentence** (`evidence/skill-contract.txt`). Only 16 have a typed `tool:` block, and they are a fallback: `reminders.rs:823-834` parses the sentence first and rebuilds "remind me to {what} {when}" only if that fails.
   - With the shipped structured Gemma the typed path is **dead**: `fill()` returns nothing (`crates/llm/src/lib.rs:542`) and `route()` returns `Nothing` (line 499). In all 1,371 audit runs (English and Hinglish) no connector call carried a model-filled value. About 165 non-test lines and 300 test lines serve a path that never runs.
   - Gemma writes `what` and `details` and the engine throws them away. On the English e2e requests, Gemma's own `what`/`details` already holds the expected value in **35 of 43** value-checked requests (81%), against the engine's **32 of 43** (74%); in 8 of the engine's 11 failures Gemma had it: "opne the calcualtor" → calculator, "opn chrom" → chrome, "go to youtub" → youtube, "mov invoice_march.pdf to teh invoices folder" → file + "the invoices folder" (`evidence/english-effects.txt`).
   - Doc 16 named this on 14 Nov ("Not fixed"). A month later it is still open.
2. **Errors are questions in disguise.** Control flow matches exact English error text: `flow.rs:1366-1473` (10 `message.starts_with`), `clarify::question_for` matches "Do you want it on or off?". The engine runs a connector to learn a value is missing, asks, then re-runs the whole path on a new sentence (clean, route and ask Gemma again).
3. **Several judges for one decision.** keyword rule → example matcher → MiniLM → Gemma → agree rule → 5 thresholds. The keyword rule fired 232 times on English tool requests, right 220; it rescued 15 wrong MiniLM answers and overruled a right MiniLM 10 times (net +5 for about 350 lines). MiniLM's score is honest: ≥0.95 on 632 of 823 English tool requests, right 98%; 0.8-0.95: 88%; 0.5-0.8: 74%; below 0.5: 50% (`evidence/english-effects.txt`). The part that needs help is below 0.95 (23% of requests).
4. **The same job in many places.** Time and date words are read in about 9 English places (rules, refine, reminders, repeat, ms365_cal, web_lookup, local_calc, clarify, followup, flow; `hinglish.rs` is a tenth, set aside). Slot values come from five mechanisms (example patterns, rules.rs, refine.rs, NER (absent), Gemma `what` (unused)).
5. **Rules patch a weak model, and only grow.** The English cleanup (first-verb typo repair, fillers) is small and works: of 98 English requests it changed, it fixed 11 and broke none. The growth is elsewhere. History: `flow.rs` +4,703 / −383 over 37 commits; `normalize.rs` +1,412/−34; `clarify.rs` +962/−16; `reminders.rs` +1,482/−52. Lines are added; almost none are removed.
6. **A closed catalog baked into three places.** Adding a skill touches: the YAML, a connector with its own parser, registration, `structured.rs` ACTIONS (and a Gemma retrain, 4,263 rows, action names are in the trained prompt), the MiniLM classes and data (`gendata.rs` holds 67 skill-id strings), `normalize.rs` (36), `flow.rs` guards (18), `clarify.rs`, `plan.rs`, test sets: **6 places always, up to 10**. (Other languages are out of scope for now.)
7. **Hard to test one part alone.** 578 unit tests, none touches a model. Whether a change helped shows only in an integrated Docker audit (about 10 minutes, Gemma varies a little). Test sets and training templates share one author; the owner's real typing is in no set yet.
8. **Cost sits in Gemma, not in rules.** Rule layers: about 40 µs together. MiniLM: p50 8 ms, p95 20 ms on 2 CPUs (machine shared, so noisy). Gemma: 12-22 generated tokens, 0.5-1.6 s in my loaded runs; its `what`/`details` tokens are produced and then discarded.

### Code that could be removed or moved out of the main path (Hinglish, set aside)

`hinglish.rs` (746 non-test lines, 193 list entries, run on **every** request before anything else, `flow.rs:760`), the Hindi words inside `reminders.rs` (the only connector with any) and the Hindi slang words in `normalize.rs`. They cost about 10 µs on English text but sit in the main path and in every English fix. Suggestion, no new Hinglish work: run them only when a clearly Hindi word is present, from a separate module, so the English path never calls them. Not counted as a saving in the options below.

## 4. Challenge to the design

| Question | Answer from our own data (and the outside notes) |
|---|---|
| Is "tool encoder + language model + agree + rewrite rules" the right shape? | The two-reader idea is sound for safety, weak for accuracy. On the English e2e requests that should run a tool (90): MiniLM right 81 (90.0%), Gemma right 79 (87.8%), either 88 (97.8%), both 72. Gemma alone is a little worse than MiniLM alone; "either" is high but the agree rule cannot use it (it asks). The **research notes** say no-fit detection is weak everywhere (CLINC: out-of-scope recall about 50%), so two readers are a fair guard; they do not say two readers *plus* rules *plus* a rewrite are needed. |
| Is the sentence-in, sentence-out contract the root problem? | Yes, the biggest single cause: 110 of 235 English engine faults happen after the tool was right, and Gemma already holds the value in 8 of 11 English e2e value failures. It is not the only one: 71 are tool choice and 54 are "nothing fits". |
| Is a closed catalog of about 57 skills the right unit? | Right as the unit of **safe action** (checks, confirm, Undo). Wrong as the unit of **understanding**: each skill must be learned by three parts. The notes say a 55-class set is a small classification problem, not an open tool-calling one (BFCL, xLAM target open sets and 7B+ models; small-model scores there are weak: Llama-3.2-1B 25.7, Qwen3-0.6B 44.1). Keep the catalog; make **adding a skill = one YAML + one connector**. |
| Would one structured parse (tool + typed values by one fine-tuned model, exact validators, confirm) be simpler and better? | Simpler: yes, if the reader is good enough to replace the rules. Better: **not shown yet.** For: Gemma raw `what`/`details` 81% value hit against the rules' 74% *with no training for values*. Against: Gemma alone picks the tool worse than MiniLM (87.8 vs 90.0%); latency (every request needs a decode); CLINC-style no-fit weakness. The experiment in option B decides it. |
| What would a team starting today do? | Define the typed call first (`Call{skill, args: typed}`). One reader fills it (small model, grammar, `action` first, `none` allowed). Exact typed parsers for time, duration and number (code, not a model). One closed-list fuzzy matcher for apps, people, sites and files. A check that each value really comes from the text. Confirm card built from the values. Real logged requests as training data. Rules only where a model cannot be exact (math, dates). |

Ideas I used from the outside research (`approaches-research` notes 1-6, read only; **not checked by me**): SymSpell-style fuzzy match over closed lists; Rustling/Duckling-style exact typed parsers for numbers, times, durations (Snips); a multi-label tool selector instead of top-1 plus thresholds (TinyAgent); typo-aware training (Zhuang and Zuccon: typos in half the training queries cut the typo drop from −52% to −27%); irrelevance negatives and function masking (Hammer); execution-checked synthetic data (APIGen); "ask only on a tie" (Inform 7); the skill builds its own confirm text from the values (Raycast); start work on a typing pause (Skydive).

## 5. Options

Both options start with the same step, **step 0: a typed `Call`** (below). Option A stops there. Option B goes on and deletes rules.

### Option A: keep the stack, fix the contract

```mermaid
flowchart LR
  T[text] --> CL[cleanup + keyword rules] --> RT[MiniLM + Gemma agree] --> EX[one extractor: rules today] --> C["Call{skill, typed args}"] --> V[validate, confirm] --> CN[connector takes typed args only]
```

- **Changes.** `Call` type. Connectors take typed args (`app`, `when: DateTime`, `length: Duration`, `event`, `to`); the sentence stays only as a log field. One shared `values` module for time/duration/number (replaces the time parsers in reminders, repeat, ms365_cal, web_lookup, local_calc). Connector failures become a typed `NeedsInput{slot}` instead of English text. Delete `run`'s error-string branches and the 20 recursions (ask the slot, then continue). Plug Gemma's `what`/`details` in as one more source of spans.
- **Kept.** MiniLM, Gemma agree rule, cleanup rules, resolver, policy, confirm, Undo, all 57 skills.
- **Deleted** (*estimate*): about 450 non-test lines (dead typed path about 165, error-string branches about 130, `question_for` about 110, duplicate time parsers) plus about 300 lines of tests for the dead path. No file is deleted. About 600 new lines (`values`, `Call`). Net: roughly even; the win is one reader per fact.
- **Migration.** (1) Add `Call` beside the sentence; connectors accept both. (2) Move 6 skills one by one (calc.math, calc.time_in, calendar.move/decline/accept, reminders.timer); after each, run the five sets; no new wrong action, no fewer right. (3) Remove the sentence argument from a skill only when its audit rows are equal or better. The app works at every step because the old path stays until a skill has moved.
- **Risk.** Low. It does not by itself fix a parser that cannot read "add 349 and 782"; it only gives that fix one place.
- **One-day experiment.** Move `calc.math`, `calc.time_in`, `calendar.move`, `calendar.decline` and `reminders.timer` (about 26 English failing rows in the classification) to typed args fed by the existing spans plus Gemma `what`/`details`. **Pass line: at least 13 of those 26 rows now pass, zero new wrong actions on all five sets.** Kill line: fewer than 7.

### Option B: delete most of the rule layer and replace it with one reader plus exact validators

```mermaid
flowchart LR
  T[text] --> M[MiniLM top-3 and score]
  M -->|score >= 0.95, no args| RUN[run]
  M --> R["Reader: Gemma 270M, grammar, action first, none allowed, typed args"]
  R --> X["exact parsers: time, duration, number (values module)"]
  R --> Z["closed-list fuzzy match: apps, people, sites, files"]
  X --> G[grounding check: every value is in the text]
  Z --> G --> C["Call"] --> V[confirm, run]
```

- **What replaces the rules.** (1) One reader fine-tuned to emit `{"action", "args"}` for the skill's own schema (training: the existing 4,263 structured rows plus 960 arg rows, plus typo augmentation, real logged English requests, irrelevance negatives, and every generated row checked by running it against the real schema). (2) The `values` module from option A. (3) One SymSpell-style matcher for names (replaces four matchers). (4) A grounding check: a value not found in the text, after fuzzy match, becomes a question. MiniLM stays as the fast path and the second vote.
- **Deleted** (*estimate*, by counting current files): `rules.rs` 999, `refine.rs` 1,687, `extractor.rs` 228, `ner.rs` 247 (3,161 lines, 4 files, plus `tools/extractor_ner` and its 8,000-row set); about 700 of `normalize.rs` 1,063 (`direct_skill`, `work_skill`, slang, verb repair; 269 entries); `clarify.rs` 735 (229 entries; asks come from each skill's own `ask:`); the connectors' sentence parsers, about 2,500 lines (*rough*); the dead typed path and error-string branches from option A. **About 7,000 of 23,896 non-test lines (about 30%) and about 1,000 of 2,040 phrase-list entries.** Dates and numbers stay exact code. (`hinglish.rs`, 746 lines and 193 entries, would also leave the main path, but I do not count it and propose no Hinglish work.)
- **Kept.** MiniLM, resolver, policy, confirm, Undo, the skills, the audit harness.
- **Migration** (the app works at every step).
  0. Option A's step 1-2 first (typed `Call`).
  1. *Shadow mode*: the reader runs next to the rules in the audit and the app log; nothing changes for the user.
  2. For one skill at a time, the reader's value is used when the rules fail or when both agree; the rules still win on a conflict.
  3. Delete a rule block only after the reader beats it on its own rows (the English cleanup is net +11/−0 today, so it must be beaten, not assumed bad). One block per commit.
  4. Drop the Gemma agree rule when the reader replaces the second opinion.
- **Risk.** Medium-high: (a) latency, because every request with arguments needs a decode (about 12-25 tokens; **not measured cleanly**); mitigate with early start on a typing pause and the MiniLM ≥0.95 fast path for argument-free skills; (b) 270M may not hold on messy typing; (c) small-model, no-fit detection is weak in the literature; keep MiniLM's vote for "none".
- **One-day experiment** (Colab T4 about 20 min to train + Docker to score). Fine-tune Gemma 270M on the typed-call format, score on e2e, heldout and messy. **Pass line, all of: tool accuracy on English e2e tool requests ≥ 90% (MiniLM today); value match ≥ 85% on the 43 English value-checked e2e requests (engine 74%, raw Gemma 81%); zero new wrong actions when combined with the grounding check; warm p50 ≤ 600 ms for a 25-token reply on 2 CPUs.** Kill line: value match < 74% or tool accuracy < 87%. A zero-cost pre-check is done: raw Gemma already reaches 81% on values.

### Option C (rejected): one model, no MiniLM
Fewest parts, but loses the 8 ms confident path and a second vote for "none", and puts about a second on every request. The notes' evidence (FunctionGemma irrelevance 73.7, CLINC) says no-fit detection needs the second reader.

## 6. Recommendation

**Do A now, run B's experiment in parallel, and take B's deletions only when it passes.**
A is the part that is wrong for *any* reader, costs days, and can be tested without a model. B is the only option that removes the hand-written rule layer; it is worth doing only if the reader beats the rules on exact values, and the pre-check (81% vs 74%) says that is plausible, not proven.

What would change my mind:
- If A's one-day test fixes fewer than 8 of 29 rows, the cause is the readers, not the contract: go to B first.
- If B's reader gets value match under 74%, or p50 over 1 s on 2 cores, keep the rules and spend the effort on typed parsers and data only (A plus typo-trained MiniLM).
- If the owner's own typing (not yet collected) shows tool choice, not values, as the main failure, B matters less and MiniLM data matters more.

## 7. Where the planning session was wrong or too soft

- It keeps "two readers with one agree rule" as right. Measured (English): net −11 right answers, −10 wrong actions. It is a safety trade, not an accuracy gain, and should be described that way.
- It puts typed values (S2.2) after the agree-rule and typo-MiniLM work. The data say values after the right tool are the largest class (47% of English engine faults).
- It spends sprint effort on Hinglish data and rules while plain and typo English still fails 19% and 28%. English first is right.
- Its e2e "right" can pass with a wrong value in rows that check only the tool; my sample puts this at 2-6% (small).
- The sprint list never removes anything. Every sprint adds a layer or a rule; nothing in it lowers the line count.

## 8. Not done / not verified

- Clean Gemma latency on 2 cores (the PC was shared; only loaded numbers: MiniLM p50 8 ms, Gemma 0.5-1.6 s). Docker stopped before I could rerun.
- The reader table (MiniLM vs Gemma, English) is complete only for **e2e** (every request has a Gemma reading); other sets have Gemma readings for all failing rows and only some passing rows, so I did not report them.
- No kNN-catalog test (a skill catalog that needs no retraining).
- Whether the app really excludes `stub.send`; whether the owner's PC has the NER model; the app itself was never run (Smart App Control).
- Class counts are heuristic (±10%). Line-count deletions for option B are estimates from file sizes.
- The outside research notes were read, not checked.
