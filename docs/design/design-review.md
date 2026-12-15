# Design review: why jitmo's understanding path keeps failing

Written 15 Dec 2026 on main `a63ca44`. Documents only, no app code changed. Everything ran in Docker.
**Status: partial.** The usage limit hit before I finished. Sections marked *not done* are not done. Raw tables and scripts are in `docs/design/evidence/`.

## 1. The short answer

The engine turns a typed request into **a sentence, again and again**. Every layer reads a sentence and writes a sentence. A typed value (an app, a time, a person) is never handed on as a value. So each connector must read English again, and every fix is one more rule.

Measured on 1,371 requests (heldout 262, vision 119, audit corpus 712, messy 129, e2e 149):

| | right | wrong action ran |
|---|---:|---:|
| rules + MiniLM | 1,022 (74.5%) | 73 |
| the app as it runs (+ Gemma agree rule) | 1,012 (73.8%) | 62 |

Gemma costs 10 right answers and saves 11 wrong actions. It trades answers for questions. It did not add right answers overall.
Per set (rules → with Gemma): heldout 166→159, vision 76→75, audit 575→572, messy 82→80, e2e 123→126. Table: `evidence/failure-classes.md`.

## 2. The request path (every place a decision is made)

```mermaid
flowchart TD
  T[typed text] --> F[follow-up rewrite - rule]
  F --> H[Hinglish to English - rule, hinglish.rs]
  H --> N[normalize: fillers, first-verb typo, slang - rule, normalize.rs]
  N --> S{10 special cases: help, greeting, several apps, saved plan,\nsequence, timers, bare command, learned cache - rules}
  S --> K{keyword rule direct_skill - 260 of 1,371 fire}
  K -->|no| M[MiniLM tool encoder + example matcher + extractor rules]
  M --> D{decide: 5 hand-set thresholds}
  D --> G[Gemma second opinion, unless MiniLM >= 0.95]
  G --> A{agree rule}
  A --> P[post-fixes and keyword guards - rules]
  P --> R[resolve slots - resolver]
  R --> Y[policy, confirm]
  Y --> X[connector.execute with the SENTENCE; connector parses it again]
  X -->|error text = a question| Q[ask user] --> RE[self.run of a new sentence] --> F
```

About 29 decision points in `Flow::run` (`crates/core/src/flow.rs:757-1596`, 840 lines). About 22 are rules, 1 is MiniLM, 1 is Gemma, and each of the 38 sentence-taking skills has its own connector parser. 20 recursive `self.run(...)` calls re-enter the whole pipeline (flow.rs lines 210, 220, 705, 734, 812, 850, 858, 871, 972, 1081, 1232, 1361-1470).

Corrections to the brief: `flow.rs` is 4,320 lines but only **2,387** are code; 1,932 are tests. The extractor model (NER) is **absent** from the sandbox, so every number here uses rules-only extraction (`rules.rs` + `refine.rs`, 2,686 lines).

## 3. Failure classes (359 failing requests, first layer that went wrong)

Heuristic blame from `evidence/classify.py` using a stage trace of each layer, plus Gemma's own reply for each failing request. I read about 150 rows by hand; the heuristic has errors, so treat counts as ±10%.

| first wrong layer | count | example |
|---|---:|---|
| slot / value | 61 | "emial vikram that im running late" → "I'm missing the contact" (10); "move report.pdf to invoces" (8); keyword guard blocks a right pick: "mov my 3pm meting to 5", "declne the 4pm invite" (5) |
| out of scope handled badly | 57 | no skill fits; app asks "Did you mean…?" instead of declining |
| MiniLM wrong tool | 51 | "opn chrom" → music.control 0.53; "can you pull up spotify" → music.play. In 24 of them Gemma was right but the agree rule could only ask |
| connector parses the sentence | 40 | "add 349 and 782", "divide 900 by 36", "push my 3pm to 4", "reschedule the review to friday morning" fail with plain wording |
| audit world (no network) | 40 | web answers cannot work offline; not an engine fault |
| missing skill / capability | 24 | "empty the recycle bin", "rename report.pdf" |
| Gemma overrules a right MiniLM | 21 | "how does my week look" → morning brief; agree rule asks |
| output-rule only (G*) | 19 | wording checks |
| protocol: connector called to find a value is missing | 16 | "remind me at 6pm" runs the connector, gets an error string, then asks |
| keyword rule | 12 | "any emails i should look at first" → mail.inbox |
| agree / threshold | 9 | right tool, score too low |
| test expectation wrong | 9 | bare "open" expected *decline*; asking is better |
| text cleanup | 0 | |

Caveats found while checking: 15 of the 51 MiniLM rows are the test skill `stub.send`. Its example "send {text} to {contact}" scores 0.90 in the example matcher and steals real "send X to Y" requests in the audit. The app loads a fixed `include_str!` skill list (`app/src-tauri/src/registry.rs:76`), so I believe the app does not have this problem, but I did not confirm it. Those 15 are an audit artefact. Also, "pass" overstates: in a random sample of 50 passing requests that ran something, I found 1 clearly wrong value ("remind me to call mom && make it 7pm instead" saved the text "Make it instead"). Others: "open the most recent video from kurzgesagt" searched "most", and "open mkbhds latest vidoe" searched "mkbhds"; both count as passing.

## 4. Design flaws, ranked

1. **The contract is a sentence; typed values are lost.** 38 of 57 skills pass `{request}`; 31 pass only the sentence (`evidence/skill-contract.txt`). Only 16 have a typed `tool:` block, and they use it as a fallback: `reminders.rs:823-834` parses the sentence first and builds "remind me to {what} {when}" only if that fails. With the shipped structured Gemma, `fill()` returns nothing (`crates/llm/src/lib.rs:542`) and `route()` returns `Nothing` (line 499), so the typed-value path is **dead**: in all 1,371 audit runs no connector call carried a model-filled value. Gemma writes `what` and `details` and the engine throws them away. For "go to youtub" Gemma says `open website / youtube`; the engine searches Google for "youtub". For "mov invoice_march.pdf to teh invoices folder" Gemma gives the file and the folder; the engine says "I'm missing the folder". Doc 16 already named this on 14 Nov ("Not fixed"); a month later it is still open.
2. **Errors are questions in disguise.** Control flow depends on exact English error strings: `flow.rs:1366-1473` (10 `message.starts_with`), and `clarify.rs::question_for` matches "Do you want it on or off?". The engine calls a connector, learns a value is missing from its error text, asks, then re-runs the whole pipeline on a new sentence (re-clean, re-route, re-ask Gemma).
3. **Two judges for one decision, plus rules over both.** Keyword rule, example matcher, MiniLM, Gemma, agree rule, 5+ thresholds. Evidence: Gemma net −10 right answers. The keyword rule fired 260 times, right 248; it rescued 16 and overruled a right MiniLM 10 times (net +6 for about 350 lines). MiniLM's score is well calibrated: score ≥0.95 on 693 requests, right 98%; 0.8-0.95: 87%; 0.5-0.8: 76%; below 0.5: ~50% (`evidence/cleanup-effect.txt`).
4. **The same job is done in many places.** Time and date words are read in about 10 files (hinglish, rules, refine, reminders, repeat, ms365_cal, web_lookup, local_calc, clarify, followup, flow). Slot values come from five mechanisms: example patterns, `rules.rs`, `refine.rs`, NER (not present), Gemma `what` (unused).
5. **Rules patch weak models, and only grow.** The cleanup layer does help tool choice: of 178 changed requests it helped 31 and hurt 1. So it works, but it is the Hinglish/typo model written by hand. `hinglish.rs` went from 371 to 977 lines in two days (14-15 Dec). `flow.rs` history is +4,703 / −383 lines over 37 commits; `clarify.rs` +962/−16; `reminders.rs` +1,482/−52. Hand-written phrase lists in the code I counted: 297 lists, 2,040 entries, at least (`evidence/structure-counts.md`).
6. **A closed catalog baked into three places.** Adding a skill touches: its YAML, a connector with its own parser, registration, `structured.rs` ACTIONS (and a Gemma retrain: 4,263 rows, action names are in the trained prompt), the MiniLM class list and training data (`gendata.rs` has 67 skill-id literals), `normalize.rs` (36), `flow.rs` guards (18), `clarify.rs`, `plan.rs`, test corpora. 6 places always, up to 10. A new language also needs `hinglish.rs`, connector words, and data for both models; MiniLM is an English model.
7. **Hard to test one part alone.** 578 unit tests, none of which touch a model. Whether a change helps shows only in a 10-minute integrated Docker audit, and Gemma varies a little between runs. The tests are written by the same author as the training templates; the owner's real typing is not in any set yet.
8. **Cost is not in the rules, it is in Gemma.** Rule layers take about 40 µs together. MiniLM took p50 8 ms, p95 20 ms on 2 CPUs (machine shared with other jobs, so noisy). Gemma took 0.5-1.6 s for 12-22 generated tokens in my loaded runs. Gemma's `what`/`details` tokens are generated and then discarded.

## 5. Challenge to the design (partly done)

- *Tool encoder + LM + agree + rewrite rules, right shape?* MiniLM alone is right about 92% on requests that should run a tool (865 of 936 on cleaned text). The shape is not the main cost; the **contract** (flaw 1-2) and the **out-of-scope handling** (57) are. Gemma 270M as a second *chooser* does not pay (−10 net); as a *reader of values* it was never used.
- *Sentence contract the root?* Slot + connector + protocol rows are 117 of 359 (33%), all after the right tool was chosen. Plus the 24 "Gemma right, app could only ask" rows. So yes, the largest single cause, but not the only one.
- *Closed catalog of 57?* Fine as the unit of **safe action**. Bad as the unit of **understanding**, because three components must learn each skill. *Not tested:* a kNN over skill examples as a catalog that needs no retrain.
- *One structured parse (tool + typed values) with exact validators and confirm?* Evidence for: Gemma's reply already holds tool and value in the cases above, and the resolver (`resolver.rs`, spans by kind → SlotValue) is already a typed boundary. Evidence against: Gemma 270M picked a wrong tool alone in the 21 + more rows; MiniLM is 98% right when sure. *Reader accuracy table (MiniLM vs Gemma vs agree) and the e2e value check were scripted (`readers.py`, `values_check.py`) but not run to completion.*

## 6. Options (sketch; not fully costed)

**A. Typed contract, same readers** (smallest). Add `Call{skill, args}`; connectors take typed args; one parser per kind (time, number, person) used by every skill; connector errors become typed `NeedsInput{slot}`; delete the recursion and error-string branches, and the dead typed path. Keeps MiniLM, rules, agree. Day-one experiment: convert the 3 worst connectors (reminders, calendar.move, calc.math), run the five sets; kill if connector+slot+protocol rows (117) do not fall by a third.

**B. MiniLM shortlists, Gemma fills the form.** A, plus: MiniLM top-3 → Gemma (fine-tuned to emit tool + typed args under a grammar) → code validators (closed-list fuzzy for apps, people, sites; grounding check) → confirm. Deletes the agree rule, the keyword rule (~350 lines), most of `hinglish.rs`/`normalize.rs` only after the model beats them row by row. Experiment: fine-tune on Colab T4 using the existing 4,263 + 960 arg rows; measure value-exact-match on e2e `arg=` rows vs today. *Not run.*

**C. One model only (no MiniLM).** Fewest parts, but loses the 8 ms confident path and the "none" signal; Gemma latency makes every request about a second. Not recommended on current data.

## 7. Recommendation

Do **A now**, then **B** as a measured experiment on top of A. A fixes the part that is wrong for any reader (the contract) and is testable without a model; B only proceeds if Gemma's typed fill beats the rules on exact value match. I would change my mind if A's day-one test moves fewer than a third of the 117 post-tool failures (then the cause is the readers, go to B first), or if Gemma's value exact match is below the rules' on e2e.

## 8. What the plan (doc 20) got wrong

- It keeps "two readers + agree" as right ("keep it"). Measured here: net −10 right, −11 wrong actions; it is a safety trade, not an accuracy gain.
- It schedules typed values (S2.2) after agree-rule and typo-MiniLM work, though this is the root cause and was named on 14 Nov.
- It says "freeze `hinglish.rs`" but the cleanup layer is net-useful (+31/−1 on tool choice). Freeze is fine; deleting it before a model beats it is not.
- Its e2e "right" can pass with a wrong value in rows without value checks; sampled false-pass rate about 2-6% (small sample).

## 9. Not done / not verified

- Clean Gemma latency on 2 cores (machine shared with other sessions' jobs; only loaded numbers, one 15-22 token reply ≈ 0.5-1.6 s).
- Reader accuracy table, e2e value check, raw-vs-cleaned Gemma test on Hinglish rows, kNN catalog test: scripted or planned, not finished. Gemma replies for most passing rows were only partly collected.
- Whether the shipped app really excludes `stub.send`; the NER model on the owner's PC; the app was never run (Smart App Control).
- Class counts are heuristic; ±10%.
