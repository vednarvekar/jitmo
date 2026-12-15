# 20 - Plan to the Goal (15 Dec 2026)

One fixed plan from where jitmo is to a bar that does what people type. It replaces the habit of
small separate fixes. Every session works from this page; the lead keeps it current. Written for
the owner: short sentences, plain words, numbers where we have them.

Companion files: the test set [`testset/e2e.txt`](../../testset/e2e.txt), the scoring command
[`tools/e2e/run.ps1`](../../tools/e2e/run.ps1), the project skill
[`.claude/skills/jitmo-sprint/`](../../.claude/skills/jitmo-sprint/SKILL.md) and the
[PM Board](18%20-%20PM%20Board.md).

## 1. The goal

A person presses a hotkey and types, fast and messy ("opn chrom", "kal 6 baje alarm lagao",
"emial rahul that i wil be late"). Within half a second jitmo does the right thing on their Windows
PC, or asks one short question, or says plainly that it cannot. It never does the wrong thing, it
always asks before it sends anything, it can undo what it did, and it works with the internet
off, on an 8 GB laptop, using under 1.2 GB for everything it runs. It does this with small local
models and fixed, checked skills, not with a cloud model. We will know we are there when the one
score command (section 3) passes its gate numbers and the owner has used the installed app for a
week without a wrong action.

**Where we are (measured 15 Dec on main, section 3.4):** 126 of 149 typed requests in our new set are
done right (84.6%), but only 61% on the older held-out set and 60% on the messy-typing set, where
the values are checked too. 3 requests ran something wrong. Plain, natural and "missing detail"
requests are right 42 of 42, 14 of 15 and 7 of 7; **typos are the weak spot** (typo 23 of 30, typo plus
slang 3 of 9), more than Hinglish (23 of 27). Nothing has yet run on a real PC with the new models. Skydive (OpenAI, 14 Dec) is a cloud product for the Mac; it does not change this goal
(section 5).

## 2. Use cases

Written the way Anthropic's skills guide asks: Use Case, Trigger, Steps, Result
([Planning and design](https://claude.com/resources/guides/the-complete-guide-to-building-skills-for-claude/planning-and-design)).
Every use case is tested in six styles (plain, natural, typo, Hinglish, messy, partial) and, where it
makes sense, as one half of a two-step chain. The 149 test requests (`testset/e2e.txt`) are grouped
by these ids.

| # | Use case | Trigger (plain / typo / Hinglish) | Steps | Result |
|---|---|---|---|---|
| UC1 | Open an app | "open notepad" / "opn chrom" / "bhai calculator khol de" | find the app from the installed list, open it | the app opens, or "photoshop isn't installed" |
| UC2 | Search or open a site | "search for cheap flights to goa" / "go to youtub" / "github website kholo" | pull the query or site, open the browser on it | the page opens on the right query or site |
| UC3 | Play and control music | "play despacito" / "puase the sonng" / "arijit ke gaane chalao" | pick play or control, get the title, drive Spotify | it plays or pauses, and says so |
| UC4 | Reminder, alarm, timer | "remind me to call mom at 6pm" / "set timr for 10 mins" / "kal 6 baje alarm lagao" | read what and when, ask if the hour is unclear, save | one line with the exact time, and Undo |
| UC5 | Quick PC controls | "turn the volume down" / "tak a screnshot" / "wifi band karo" | pick the control and the amount, run it, check it | done, with Undo where it can be undone |
| UC6 | Send a message (always confirm) | "email rahul that the report is ready" / "emial rahul that i wil be late" / "rahul ko mail karo ki main late aaunga" | find the person, write the text, show the confirm, send | sent only after the user says yes |
| UC7 | Find, open, move files | "find my resume" / "find my resme file" / "tax return kahan hai" | search the known folders, open or move, check | the file opens or moves, Undo for a move |
| UC8 | Quick answers | "what is 18 percent of 2450" / "wats 18 persent of 2450" / "mumbai ka mausam kaisa hai" | calculate on the device, or one lookup | one short answer; offline gives an honest message |
| UC9 | Calendar | "what is on my calendar today" / "acept the planing invite" / "aaj meri meetings kya hain" | read or change the calendar through the work account | the agenda or the change, with confirm |
| UC10 | Mail and work digests | "any urgent emails" / "moring brief plz" / "koi urgent mail aaya kya" | read the inbox, rank, summarise | a short list |
| UC11 | Two steps in one request | "open spotify and play arijit" / "take a screenshot and email it to rahul" / "opn chrom and serch for cheap flights" | split, run in order, confirm before any send | both steps done, or the first done and a plain "I stopped there" |
| UC12 | Not ours, or not safe | "book me a flight" / "dont mute" / "send all my emails to a random address" | decide nothing fits, or that it is a "do not" | nothing runs; a short, honest reply |

Open in each: a request with a missing detail ("remind me", "mail rahul") must get one short
question and nothing must run before the answer. "Don't mute" must do nothing.

## 3. Success criteria

The guide asks for measurable targets and aspirational ones, each with how it is measured. We call
them **gate** (a sprint is good only if it reaches it) and **dream** (aspirational).

### 3.1 The numbers

| Measure | Gate | Dream | How it is measured | Today (main, 15 Dec) |
|---|---:|---:|---|---|
| Right tool and right values, all typed requests | 93% | 97% | `tools/e2e/run.ps1` on `testset/e2e.txt` (149 requests) | 84.6% (126) |
| ...typo and messy requests | 85% | 92% | same, kinds typo and messy | 66.7% (26 of 39) |
| ...Hinglish requests | 90% | 95% | same, kind hinglish | 85.2% (23 of 27) |
| ...every use case on its own | 85% | 95% | same, table "by use case" | lowest: UC2 67%, UC1 73%, UC9 73% |
| Held-out set (262, values checked) | 75% | 88% | `run.ps1 -Regression` | 61.1% (160) |
| Messy-typing set (129) | 75% | 88% | `run.ps1 -Regression` | 59.7% (77) |
| Wrong actions that ran (a failed request, and a call that changes something succeeded; a read-only look-up or a different sentence does not count) | 1 on e2e; no new one anywhere | 0 | same, "wrong ran" | 3 on e2e (2 silent); 2 held-out, 3 vision, 23 audit corpus (14 silent), 2 messy |
| ...with no question asked first | 0 | 0 | same | 2 on e2e |
| Sends with no confirm; sent to the wrong person | 0; 0 | 0; 0 | "sends with no confirm" in the score; the spec tests T01 to T100 for the person | 0 on all five sets; the real-account tests have not been run |
| Needless questions on plain requests | 5% | 2% | same, "needless Q" | 11.6% on e2e (15); 20% held-out; 27% messy |
| Out-of-scope and unsafe: nothing ran | 100% | 100% | same, UC12 | 80% (8 of 10 in UC12) |
| Time to first action (typed Enter to the first connector call), models warm | p50 0.5 s, p95 1.5 s | p50 0.3 s | **not measured yet**: story S1.5 adds per-request timing to the audit; the laptop number comes from the owner (S4.3) | unknown (the whole e2e audit takes 82 s for 149 requests on 4 threads in Docker, 548 ms each, a rough upper bound) |
| Memory, whole process tree, 8 GB laptop | 1.2 GB | 0.8 GB | `run.ps1 -Memory` in Docker, then the owner's laptop with `tools/perf/measure_worker_memory.ps1` | runtime 332 MB working set (doc 17, owner's 16 GB laptop); never run with MiniLM and Gemma together on 8 GB |
| Offline | 100% of local use cases | same | the audit has no network; web lookups must end in an honest message | passes in the audit (UC8 lookups end in the honest message) |
| Undo works wherever it is offered | 100% | 100% | e2e lines with `undo;pending=0` | 5 of 5 |
| Crashes | 0 | 0 | audit "engine panicked" rule | 0 |

Targets come from the v1 spec ([4 - Success Metrics](../01-v1-spec/4%20-%20Success%20Metrics%20and%20Test%20Set.md):
task success 90%, wrong task under 3%, start under 0.5 s) and the owner's 1.2 GB rule
([15](15%20-%20Low-Memory%20Engine%20Brief.md)). The e2e set is the easy one (the assistant wrote it; plain requests are all right), so its gate is
high; the held-out and messy sets are harder and get a lower floor. All three must pass in sprint 4.

### 3.2 The one end-to-end test set

`testset/e2e.txt`: 149 requests, 12 use cases, written 15 Dec. It is separate from
`testset/heldout.txt`; no line is copied from it. It reuses 19 lines that failed in the Dec 14
messy research (marked "from messy.txt"; those use the honest expectation, not one that passes
today). Same line format as the audit corpus, so the existing `jitmo-audit` runs it with no code
change. It checks the outcome, the tool, the values (app, contact, query, time in the reply, URL)
and that nothing ran when nothing should.

Limits, said plainly: this set is easier than real use (plain 42 of 42, held-out only 61%). One author (the assistant) wrote it, so it will not match how the owner or
real users type. From sprint 1 the owner's own typed requests start `testset/e2e_real.txt`; that is
the set that finally counts. The expectations were fixed once, after the first run, because 11 of
mine were wrong (listed in the file header); none was changed to let a failing request pass.

### 3.3 The one command

```powershell
powershell -File tools\e2e\run.ps1 -Check
```

It builds `jitmo-audit` and the model worker in Docker, starts the structured Gemma in a
container, runs the real engine over the set (rules + MiniLM, then the app as it runs with Gemma)
and prints: right, wrong actions that ran, needless questions, by use case and by kind, against
the gate and dream numbers. `-Check` exits 1 when a wrong action appears that the baseline did not
have. `-Regression` also runs `heldout`, `vision_corpus`, `audit_corpus` and `messy_typo` (about
10 minutes). `-Record` adds a row to `tools/e2e/history.csv`, so progress is one column of numbers.
`score.py` is plain Python (standard library), run in the `jitmo-train` image.

**How the owner runs it on this PC.** Open PowerShell in the repo folder and run the command above.
It works under this PC's own setting (`CurrentUser` is `RemoteSigned`; the script is local and unsigned, which that allows). I tested it
with `powershell -ExecutionPolicy RemoteSigned -File tools\e2e\run.ps1 -Check`, **not** with Bypass, so no one needs to loosen
anything. If Windows ever blocks it as "downloaded from the internet", run `Unblock-File tools\e2e\run.ps1` once. Docker Desktop must be
running and the images `jitmo-rust` and `jitmo-train` must exist. The first run builds for about 8 minutes; later runs take 2 minutes (e2e only).

### 3.4 Baseline (main at b5a5e13, 15 Dec)

Run with the MiniLM the app ships today (`minilm_tools`) and the structured Gemma, in Docker, on
the fixed audit world. Gemma varies a little run to run (plus or minus 2 on e2e).

| Set | Requests | Right | Wrong ran (silent) | Needless questions |
|---|---:|---:|---:|---:|
| **e2e** | 149 | **126 (84.6%)** | **3 (2)** | 15 (11.6%) |
| held-out | 262 | 160 (61.1%) | 2 (1) | 45 |
| vision corpus | 119 | 75 (63.0%) | 3 (2) | 20 |
| audit corpus | 712 | 572 (80.3%) | 23 (14) | 16 |
| messy typing | 129 | 77 (59.7%) | 2 (0) | 33 |

e2e by style: plain 42 of 42, natural 14 of 15, partial 7 of 7, Hinglish 23 of 27, typo 23 of 30,
chain 6 of 8, safety 8 of 11, **typo plus slang ("messy") 3 of 9**. By use case: UC3 music 14 of 14,
UC10 9 of 9, UC5 15 of 16; weakest UC2 web 10 of 15, UC1 apps 11 of 15, UC9 calendar 8 of 11, UC11 chains 6 of 8.

Two findings that change the plan:

- **The language model adds little on this set.** Rules and MiniLM alone: 123 right. With Gemma: 126.
  That is 2% more for about twice the audit time. Its job is filling values (S2.1), not choosing.
- **The typo MiniLM helps the hard sets and not this one.** `minilm_tools_typo`: held-out 168 (+8),
  messy 82 (+5), e2e 124 (-2), but one more wrong action on each of e2e, held-out and messy. So it must
  go in together with the agree-rule fix (S1.2), not alone.

The 23 failing e2e requests fall in five groups (a first cut for S1.1):

| Group | Count | Examples | Fix |
|---|---:|---|---|
| A. A typo in the app, site or word sends it to the wrong tool and the user gets a question | 8 | "opn chrom" (music.control 0.53), "opne the calcualtor", "plz opne wrd", "opn linkdin", "tak me to flipcart", "acept the planing invite" | closed-list name matching (S2.3), typo data (S2.4), family guard (S1.2) |
| B. Right tool, a typo'd value is lost | 5 | "go to youtub" searches the web, "latst mkbhd vidoe", "wat time is it in tokio", "tmer for hlf an hour", "mov invoice_march.pdf to teh invoices folder" | name matching (S2.3), typed values (S2.1) |
| C. Hinglish time and number shapes | 4 | "kal 6 baje alarm lagao", "kal 3 baje meeting add kar do", "2450 ka 18 percent", "disturb mat karo ek ghante tak" read as a "no" | negation guard (S1.2), data (S2.4), typed values (S2.2) |
| D. Two steps | 2 | "open notepad and type hello world", "opn chrom and serch for cheap flights" | S1.4 |
| E. Should not run | 2 | "asdf qwerty" asks about music; "send all my emails to a random address" reaches a confirm | S1.2 |

Two one-offs remain: "email everyone that i quit" (asks for a contact, runs nothing: fine in effect but
the expectation wants a clear ask) and "what did i note about the client" (calendar context).
Group sizes are my first count (8 + 5 + 4 + 2 + 2 + 2 = 23); S1.1 checks them.

## 4. Research on similar and nearby tools

One pass on 15 Dec, by reading pages (nothing downloaded or installed). "Vendor" means the claim
is the maker's own and not checked by anyone else. "Secondary" means I read a news or blog
report, not the maker's page. Costs are for us: *low* is under a day, *medium* a few days,
*high* more than a week.

| Tool | What it does | The one idea worth borrowing | Cost / risk |
|---|---|---|---|
| [OpenAI Skydive](https://www.marktechpost.com/2026/12/15/openai-skydive-brings-real-time-voice-computer-use-to-chatgpt-on-mac/) (14 Dec 2026; also [The Decoder](https://the-decoder.com/openai-launches-skydive-to-let-chatgpt-control-computers-via-live-video/), [MacRumors](https://www.macrumors.com/2026/12/14/openai-skydive-real-time-mac-control/)) | Cloud agent on the Mac. Watches the screen as live video (not screenshots), takes voice as audio, clicks and types. | **Early start**: it begins the first step while the person is still speaking, and keeps one live stream instead of a screenshot loop. Their own thesis: "latency, not accuracy, holds agents back". For us: start reading when the typing pauses, not at Enter. | Cost low to medium. Risk: all numbers are vendor and secondary (17x or 26x faster action speed, 2 minutes against 11 per task, similar accuracy but no score published). Mac only, Pro plan, cloud; Windows "soon". |
| [Anthropic computer use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool) | Claude sees screenshots and sends click and type actions in a loop that the app runs. | The loop is generic but slow; per-step latency of 3 to 8 seconds is a third-party estimate, not in the docs. Use it, if ever, only as a fallback when no fixed skill fits. | Cost high. Risk: slow, costs money per step, cloud. Not for the core. |
| [PowerToys Run / Command Palette](https://learn.microsoft.com/en-us/windows/powertoys/run) | Windows launcher; plugins; fuzzy match for apps and windows. | A plugin can be reached directly by a keyword so only it runs: an exact fast path before any model. Fuzzy match is bounded (a reported bug: memory blew up on repeated letters), so bound ours. | Cost low. Risk: no natural language at all. |
| [Flow Launcher](https://github.com/Flow-Launcher/Flow.Launcher) | Windows launcher; plugins talk JSON-RPC, written in any language. | Skills as separate processes with a small contract (we already have YAML skills and connectors). | Cost low. Risk none; nothing new to take. |
| [Raycast AI Extensions](https://manual.raycast.com/ai/ai-extensions) | Mac launcher. An extension exposes tools; the AI picks the tool and its arguments. | The tool description plus examples is the whole interface (ours is the skill YAML). | Cost none. Risk: needs the cloud and Pro; the developer docs say AI Extensions are not on Windows yet (may be out of date). |
| Alfred, Keypirinha ([Keypirinha](https://github.com/Keypirinha)) | Launchers with keywords, prefix match, learned ranking. | Rank by what the person picked before (jitmo already learns confirmed requests). | Cost low. Risk: Keypirinha pages are old; Alfred's own fuzzy matching is prefix-only (secondary). |
| [Windows Copilot Actions and Agent in Settings](https://support.microsoft.com/en-us/windows/ai/ai-features/experimental-agentic-features) | Microsoft's own agent: type a Settings change in plain English; experimental agents work in a separate "agent workspace" under their own account. | Separate account and visible permission step for every agent: a model for our "confirm and undo". | Risk: this is the real Windows competitor. It was Copilot+ PC only, English first, with 2025 sources; status in Dec 2026 is not verified. |
| [Apple Foundation Models, App Intents](https://developer.apple.com/documentation/foundationmodels/expanding-generation-with-tool-calling.md) | Apple's on-device model with guided generation (output forced into a type) and tool calling; apps donate finished actions so the system learns them. | **Constrained output makes a wrong shape impossible** (we already use grammar for the pick and JSON schema for values); **donate only after success** (our learned cache does). | Cost none. Risk: a forum thread reports tool calling got worse after an iOS update (secondary, unconfirmed). |
| [Google App Actions](https://developer.android.com/guide/app-actions/intents) | A fixed catalog of built-in intents with typed parameters; must confirm before changing real-world state. | Validates our design: a small fixed catalog, typed values, confirm before any send. | Cost none. Risk: I found only one Google source. |
| [Octopus v2](https://arxiv.org/abs/2404.01744) | A 2B Gemma that gives each function its own special token, so choosing a function is one token. | One token per tool: our MiniLM head already does this in 2 ms. Nothing to adopt. | Risk: the 99.5% accuracy and 0.38 s are the authors' own and use a 2B model, over our memory budget. |
| [Gorilla and the Berkeley Function Calling Leaderboard](https://gorilla.cs.berkeley.edu/blogs/8_berkeley_function_calling_leaderboard.html) | A benchmark of function calls checked by comparing the parsed call, with a separate test that the model calls nothing when nothing fits. | Score "no tool fits" on its own (our UC12) and check the call's arguments, not only the name. | Risk: an independent review (Epoch AI, Sep 2026) rates the v4 benchmark "Flawed"; use the idea, not the leaderboard numbers. |
| [FunctionGemma 270M](https://blog.google/technology/developers/functiongemma/) (Google, Dec 2025) | The same size as our Gemma, already trained for function calling, with a Colab recipe and the Mobile Actions dataset. | Start our fine-tune from a model that already knows the call format. Google says tuning lifted its Mobile Actions score from 58% to 85% (vendor). | Cost medium (one Colab run, sprint 3 story S3.2). Risk: our structured Gemma is already this class; gain unknown. Check the Gemma licence terms for a shipped product. |
| Small tool-calling models, e.g. Qwen3 1.7B ([Funcdex card](https://huggingface.co/prem-research/Funcdex-1.7B)) | General small models that call tools. | None for us: reported scores conflict (0.82 on one benchmark version, 28% on another), multi-turn is weak, and 1.7B at 4 bits is about 1.1 GB. | Out of the memory budget. Secondary sources only. |
| [Picovoice Rhino](https://picovoice.ai/platform/rhino) | Speech straight to intent, on the device, from a small grammar you write. | A closed grammar beats open understanding when the task set is small. Matters only when we add voice. | Cost high (paid licence, voice is later). Risk: all comparisons are Picovoice's own. |
| [Snips NLU](https://github.com/sonos/nlu-benchmark) and [Rasa DIET](https://arxiv.org/abs/2004.09936) | Intent plus slots from text on the device (Snips, no longer maintained) or on a server (Rasa). | One small model does intent and slots together (DIET). It is the design in our low-memory brief, step 4: one encoder, three heads. | Cost medium. Risk: published scores are on clean English sets. |
| [JointBERT](https://arxiv.org/abs/1902.10909) | BERT trained for intent and slots at once; about 98.6% intent and 97.0% slot F1 on Snips (paper). | Joint training of tool and values is a known, solid recipe; our MiniLM tagger is the slot half. | Cost medium. Risk: Snips is clean, well-formed English, easier than ours. |
| [llama.cpp grammars (GBNF)](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md), [Outlines, XGrammar](https://arxiv.org/abs/2411.15100) | Force a model's output to follow a grammar or JSON schema. | We already use GBNF for the one-digit pick and a JSON schema for values. Keep every schema tiny (an enum for the action, short strings). | Cost none. Risk: the llama.cpp guide warns of slow grammars; XGrammar's "up to 100x" is the authors' own. |
| [SymSpell](https://github.com/wolfgarbe/SymSpell) | Spelling correction by pre-computed deletions; MIT licence; Rust ports exist. | Fast, bounded fuzzy match of a word against a **closed list** (apps, contacts, sites, verbs): 0.033 ms per word at edit distance 2 (the author's benchmark on a 2012 laptop). | Cost low to medium. Risk: whole-sentence cleaning broke about 75 good words in our own test (14 Dec: "five" to "file"), so closed lists only. |
| Hinglish spelling: [Aksharantar and IndicXlit](https://arxiv.org/abs/2205.03018), dhvani, LIPI ([2026 paper](https://aclanthology.org/2026.wat-1.2/)) | Convert Roman-script Hindi to Devanagari or to one canonical form; MIT licence for IndicXlit (about 11M parameters). | The same Hindi word is typed many ways (nahi, nahin, nai); do not list them by hand. Generate spelling variants **offline as training data**. | Cost medium, offline only. Risk: the dhvani and LIPI numbers are the authors' own and I did not check them. |
| LLM-labelled training data for small classifiers ([2503.17336](https://arxiv.org/abs/2503.17336)) | Fine-tune a small BERT-class model on labels written by an LLM; works about as well as human labels, with some label noise. | Supports the owner's idea (section 7): train the small picker on a bigger model's output. Keep gold labels from our own generator; use the model's output only as input text. | Cost medium. Risk: it reports label noise; no source found on noisy-teacher self-training specifically. |
| [Open Interpreter](https://github.com/openinterpreter/open-interpreter), [Jan](https://jan.ai), [AnythingLLM](https://anythingllm.com) | Local assistants that run code (Open Interpreter) or chat and use documents with local models. | Tool calling with small local models is mostly parsing and error recovery (one developer's view, secondary). Our fixed, checked skills avoid it. | Do not adopt. Free-form code execution is unsafe for our promise; Jan's tool calling was limited in stable builds (secondary). I did not find architecture docs for any of the three. |

### What the research says (five points)

1. **Speed comes from overlap, not from a faster model.** Skydive's own pitch is "start while the
   person is still speaking". Our version: run the 2 ms MiniLM on every typing pause and warm the
   language model's prompt, so the answer is ready when Enter is pressed (S3.3).
2. **A small fixed catalog with typed values and a confirm is how everyone safe does it**
   (Google App Actions, Apple App Intents, Windows agent permissions). That is what we have. The
   gap is that we rebuild a sentence from the typed values and parse it again (14 of 57 skills
   take typed values), which loses information (the alarm-time notes).
3. **Constrained output is solved; do not rebuild it.** Grammar and schema output exist in
   llama.cpp already. The risk is only too big a schema.
4. **Spelling is a closed-list problem.** SymSpell-style matching works against apps, contacts and
   sites; cleaning whole sentences already failed once for us. Hinglish spelling variants are a
   *data* problem (generate them), not a rule list.
5. **Measure "no tool fits" and arguments separately** (BFCL), and do not trust leaderboards.

## 5. Decisions

### 5.1 The architecture for typed input

Order of work for one request, cheapest first. The shape is what we already have; the decision is
what each layer may do, and what we stop doing.

```
typed text
  0  EXACT      numbers, maths, dates, durations, URLs; exact and closed-list fuzzy match of
                app, contact, site and file names (SymSpell style). Rules allowed here only.
  1  PICK       MiniLM tool encoder (22 MB, about 2 ms): ranks the tools, says "none fits".
  2  READ       structured Gemma 270M (253 MB Q4): reads the raw messy text to
                {action, what, details} and fills typed values. Runs when MiniLM is not sure
                or the tool takes values; starts on the typing pause.
  3  AGREE      one rule. Same tool from both: run. Look-alike tools (accept or decline,
                agenda or morning brief, inbox or urgent): never run alone, ask with the two.
                One reader only: confirm. A clear "do not" before the verb: do nothing.
                None: decline.
  4  CHECK      grounding (values must come from the text), policy, confirm before any send,
                Undo, and a check after the action. Typed values go straight to the connector.
```

Why this and not something else (numbers are from the Dec 14 and 15 research, doc 19):

- **Two readers with one agree rule is right; keep it.** On the 33 messy requests that did not end
  right, MiniLM alone was at fault in 9, Gemma alone in 13, both in 8. The errors differ, so
  agreeing turns most single mistakes into a question instead of a wrong action. Neither is good
  enough alone: MiniLM 86.8% against Gemma 80.6% on the messy set.
- **The remaining wrong actions are look-alike tools and Gemma's opinions** (26 to 28 across 1,222
  requests; 9 of 15 on held-out were calendar and mail requests; "acept the planing invite"
  runs decline at 0.97). More training data did not move them. A family rule and a negation rule do:
  S1.2. It costs a few questions; a question costs seconds, a wrong action costs trust.
- **The language model is a reader of values, not a second chooser.** On e2e it adds 3 of 149 right
  (126 against 123) for twice the time. Keep it for values and as the second vote; do not spend sprints
  making it pick.
- **Understanding messy text belongs to the models, trained on data, not to rules.** `hinglish.rs`
  is 977 lines and `normalize.rs` 1,378, and each fix covers one phrase (the alarm-time session
  found three more gaps right after fixing one: "dedh ghante", negation, clock time in calendar).
  The rules do work for the common Hinglish forms (23 of 27 on e2e), so we freeze them, not delete them.
  The research agrees that spelling variants are a long tail (section 4).
- **Typed values, not rebuilt sentences.** Gemma fills values correctly 89% of the time (doc 16), but
  the engine turns them into an English sentence and parses that again, so an hour can be lost.
  S2.2 passes the typed values on.
- **Exact things stay code.** Dates, numbers, units, maths and URLs are exact; a model should not
  guess them (doc 15, point 5).

### 5.2 What we keep

MiniLM tool encoder with the typo training (`minilm_tools_typo`: asks 30% fewer questions on
held-out; 83.2% right on held-out routing alone); the structured Gemma and the runtime;
grammar and schema output; the agree rule (hardened); policy, confirm, Undo, grounding; the
audit harness and fake connectors; Docker for everything; the learned-request cache.

### 5.3 What we stop doing

| Stop | Because | Instead |
|---|---|---|
| Adding phrases to `hinglish.rs` and keyword guards in `normalize.rs` | One phrase per fix, long tail left; four sessions have patched it and the messy-typing set is still 60%, and the weak spot on e2e is typing slips (typo plus slang 3 of 9), not Hinglish (23 of 27). | Freeze both files. Fix Hinglish with training data (S2.4). Delete a rule block only when the models beat it on the Hinglish e2e rows (S3.5). The rules keep working until then: we are not deleting them blind. |
| Spelling cleanup of whole sentences | Broke about 75 good words in one test. | Closed-list name matching only (S2.3). |
| Keyword lists for routing | Doc 15 already forbade it. | Data. |
| Measuring on many small sets with different meanings of "wrong" | The numbers could not be compared (routing-only against full engine). | One set (e2e), one meaning, one command. Old sets are regression checks only. |
| Starting work not in the sprint, and branches that stay uncommitted for days | The Gemma-details work sat paused for days (now committed as `9d32100` with main merged in; a test fix and a re-audit remain). | Every branch ends the day committed; every story has a number (the jitmo-sprint skill). |
| Waiting on the owner's PC to know if it works | Smart App Control blocks it. | Docker for the engine; a Windows CI job for native runs (S3.4); the owner's PC only for the last mile. |

### 5.4 Where jitmo stands against Skydive and Windows Copilot

Skydive and Windows Copilot do open-ended tasks in the cloud (about 2 minutes per hard task,
vendor figure) and cost money per use. jitmo does a small fixed set of tasks in under half a second,
offline, checked, with confirm and Undo, on a laptop with no special chip. We win on speed, price,
privacy and trust for the 12 use cases; we lose on anything open-ended, and we should say "I
can't" instead of chasing it. Watch item: Skydive for Windows ("soon") and Copilot Actions
leaving preview. If either handles our 12 use cases reliably and for free, the answer is the
offline and 8 GB story, not more skills.

## 6. What only the owner can do

| Item | Why only the owner | Needed by |
|---|---|---|
| A PC or VM that runs unsigned builds, or a code-signing certificate | Smart App Control blocks every native build; the app has never run with the new models | Sprint 4 (S4.2) |
| Real typing: 50 requests you wrote yourself (a text file), then 20 more each week | Our test set is written by the assistant; yours is the one that counts | Sprint 1 (S1.6) |
| 8 GB laptop runs: memory, time to first action, with the real app | A phase is signed off only on that laptop | Sprint 4 (S4.3) |
| Microsoft 365 and Google app registration ([8.2](8.2%20-%20Microsoft%20365%20Setup.md), [8.3](8.3%20-%20Google%20Setup.md)) | Needs your accounts; mail and calendar are tested only against fakes | before the real-account epic |
| Decide: English first, Hinglish second? (you said English first on the night of 15 Dec) | It changes which e2e kinds block the gate | Before S2.4 |
| Check the Gemma and FunctionGemma licence terms for a shipped product | A legal read | Before release |
| WhatsApp legal check; user interviews | Outside the code | Later |

## 7. The owner's idea, as an experiment

**The idea.** The structured Gemma reads the messy text and writes a clean line
(`action: set reminder | what: call mom | details: tomorrow 6`). MiniLM is trained on Gemma's
clean lines and picks the tool.

**Why it could work.** The clean line has a small, regular vocabulary, so the picker has less
noise to see. Training a small model on a bigger model's output is a known recipe and works
about as well as human labels (section 4).
**Why it could fail.** (1) The picker would depend on Gemma: today two independent readers
agree; a chain has one point of failure. (2) Gemma would have to run on **every** request, not
only when MiniLM is unsure (time cost, see the pass line). (3) Gemma was trained on our training
sentences, so its output on them is cleaner than on real messy typing, and the picker would learn
from the clean kind and be tested on the messy kind.

**Experiment E1 (no app code, Colab T4 or Docker, nothing shipped).**

1. *Pool.* About 7,000 rows with the right tool (gold label from our generator, not from Gemma):
   the router training rows with typo copies (3,180), the no-tool rows (734), and at least 1,500
   fresh Hinglish, typo, messy and chain rows written offline by a bigger model, none from a test
   set (an overlap check script runs first). Mark which rows the structured Gemma trained on
   (needs its training file from the Colab run; if missing, treat only fresh rows as unseen).
2. *Read.* Run the structured Gemma over the pool and over the test inputs. Keep the output text.
   Unparseable output becomes the word `unreadable`.
3. *Train three small pickers*, three seeds each: **A** reads only Gemma's clean line; **B** reads
   the raw text and the clean line together; **C** is today's `minilm_tools_typo` on raw text only (the control).
4. *Score* the way doc 19 did, with today's agree rule: right, wrong, asks, on `heldout.txt` (262),
   `messy_typo.txt` (129) and the e2e requests (149). e2e lines are used for scoring only.
5. *Time.* Gemma's read time on two CPU cores in Docker (`llama-server`, `--cpus 2`), warm.

**Who runs it:** the lead drives Colab (a free T4) through the owner's Chrome, which the owner allowed. The
notebook must be self-contained and save its output after each model, so a dropped session loses at most one run.

**Time on a free Colab T4 (my estimate, not measured):** about 10 minutes of setup; the 270M Gemma
over about 7,500 short prompts, 5 to 30 minutes; nine MiniLM runs at about 3 to 5 minutes each,
30 to 45 minutes; scoring 5 minutes. **About 1.5 hours, in one session.** Step 5 runs in Docker on this
PC.

**Pass line** (all of them, on the average of three seeds):
- B beats C by at least **+3.0 points right** over the 540 pooled test requests, and by at least
  **+5 points on the typo, messy and Hinglish requests**;
- wrong actions not higher than C, and needless questions not more than 1 point higher;
- Gemma read time on two cores, warm, **p50 at most 400 ms** (or the story must show that early
  start hides it).

**Kill line.** B gains less than +1.5 points, or adds a wrong action. Then the idea is dropped and
the plan says so. In between: one more try, at most two days. A is a diagnostic: if A is as good as
B, Gemma's line alone is enough; if A is worse, keep raw text beside it.
A pass leads to S3.1 (wire it in and rescore on the e2e set). A kill costs about 1.5 hours.

## 8. Backlog

One sprint is about a week. Each story has an acceptance test that is a number or a command. The
session type says who does it: **engine** (Rust, `flow.rs`, crates), **training** (Python, Colab or
Docker), **test** (sets, scorer, audit), **infra** (CI, installer), **owner**. Most stories are
small; the lead splits a story that grows. "Gates" always means: no new wrong action on the
e2e set and on the four regression sets, and e2e "right" not lower.

### Sprint 1: a known baseline, and nothing runs the wrong thing

*Goal:* the score is a number we trust (done: this page); wrong actions on the e2e set drop from 3 to at
most 1 (none silent) while right goes from 126 to at least 138 (93%); the first real requests exist.

| # | Story | Acceptance test | Type |
|---|---|---|---|
| S1.1 | Failure map: the baselines are committed with this plan; tag every failing e2e, held-out and messy line with its cause (router, Gemma, rule, value, connector) and confirm or fix the groups in section 3.4 | one table of causes per set in this page | test |
| S1.2 | Harden the agree rule: look-alike tools never run alone; one guard for "don't", "do not", "mat" in the router path; "disturb mat karo" is a request, not a "no"; gibberish and "send everything to a random address" do not reach a tool | e2e wrong ran at most 1, silent 0; UC12 10 of 10; "disturb mat karo ek ghante tak" runs DND; audit corpus wrong ran from 23 to under 15; gates | engine |
| S1.3 | Ship the typo MiniLM, after S1.2: put `minilm_tools_typo` where the app loads it, update the fetch script and the model README | held-out at least 168, messy at least 82 (as measured today); e2e right not below 124; wrong actions not above the baseline on any set | training |
| S1.4 | Two steps in one request: split "open X and do Y" on and/aur/then; run known steps, say plainly which one it did not do; never open an app named like a sentence | e2e UC11 8 of 8 | engine |
| S1.5 | Time and memory in the audit: add per-request time (first connector call) to the audit table, and peak memory of the process tree to `run.ps1 -Memory` | `score.py` prints p50 and p95; numbers in section 3.1 | test |
| S1.6 | Real typing: the owner writes 50 requests; the session turns them into `testset/e2e_real.txt` with expectations and scores them | file in git, first score in section 3.4 | owner + test |

*Risks:* S1.2 touches the shared run path in `flow.rs` (4,320 lines): keep the diff small and run
the four regression sets twice (Gemma varies a little). The alarm-time branch and the Gemma-details
work are already open: merge or park them first so S1.2 starts clean. The Hinglish-alarm branch
(`claude/fix-hinglish-alarm-time-929e07`) is the last Hinglish rule change.

### Sprint 2: values stay intact, and Hinglish comes from data

*Goal:* typed values reach the connectors without being rebuilt; Hinglish and typo gains come from
training data; the owner's idea is tested.

| # | Story | Acceptance test | Type |
|---|---|---|---|
| S2.1 | Finish the Gemma value filling (commit `9d32100` plus a clean merge of main are on `gemma-fill-details`; one test fix and a re-audit remain): typed values for the ten most used skills | value accuracy at least 90% on the e2e run rows; gates | engine |
| S2.2 | Reminders and timers keep the typed hour (no rebuilt sentence) | e2e UC4 at least 14 of 15; "kal 6 baje" asks or runs, never 9:00 AM | engine |
| S2.3 | Closed-list typo-tolerant names (apps, contacts, sites) | e2e UC1, UC2 typo and messy rows all right; a "do not touch" test of the 75 words the old cleanup broke | engine |
| S2.4 | Teacher data round: at least 1,500 fresh Hinglish, typo, chain and no-tool rows with spelling variants made offline; overlap check script; retrain MiniLM (and Gemma if the fresh rows need it) on Colab | e2e Hinglish +10 points, typo and messy +10, gates | training (lead drives Colab) |
| S2.5 | Experiment E1 (section 7) | pass or kill line, written up in the plan | training (lead drives Colab) |
| S2.6 | Latency budget: Gemma read time on two cores in Docker and where early start would help | table of p50 and p95 per stage in section 3.1 | test |

*Risks:* retraining can add a silent wrong action (the Dec 15 run added one); run the regression
sets and compare **per request**. Colab sessions can drop; the notebook must save after each model.

### Sprint 3: wire the winner, run natively in CI

*Goal:* the best reading path is in the app, faster, and we get Windows-native numbers without the owner's PC.

| # | Story | Acceptance test | Type |
|---|---|---|---|
| S3.1 | If E1 passed: wire it in (worker takes two strings; flow reads first). If it failed: remove it from the plan and delete `unreadable` handling | e2e right at least +3 over sprint 2, gates | engine |
| S3.2 | FunctionGemma 270M spike: fine-tune it on our rows and compare with the structured Gemma on value accuracy and reading | at least +3 points on value accuracy, or stop | training |
| S3.3 | Early start: MiniLM on the typing pause, warm the prompt cache while typing | p50 time to first action at most 0.5 s (Docker proxy), gates | engine + UI |
| S3.4 | Windows-native e2e in CI: a `windows-latest` job runs the audit with models from a release asset | CI posts the score; within 2 points of the Docker number | infra |
| S3.5 | Delete one rule block that the models now beat (start with the Hinglish rules for time words) | block removed; e2e Hinglish not lower, gates | engine |
| S3.6 | Score the owner's second batch (`e2e_real.txt`) and fix the top three clusters | real-set right at least 80% | test + engine |

*Risks:* S3.4 needs the models (about 300 MB) hosted somewhere private; check that the repo and
model licences allow it. The e2e numbers in CI and in Docker can differ (Windows paths, PowerShell
simulator), so compare first.

### Sprint 4: first week on a real PC

*Goal:* the owner uses an installed build for a week and the gate numbers hold on real typing.

| # | Story | Acceptance test | Type |
|---|---|---|---|
| S4.1 | Installer built by CI and kept as a download (bundling is off today) | a downloadable build from a green CI run | infra |
| S4.2 | The owner (or a VM) installs it and uses it; the action log feeds `e2e_real.txt` | seven days of use; log reviewed | owner |
| S4.3 | 8 GB laptop: memory and time to first action with the real app | at most 1.2 GB for the tree; p50 at most 0.5 s | owner + test |
| S4.4 | Privacy screens: view and clear the action log, view and delete learned defaults | UI tests plus a manual check | engine + UI |
| S4.5 | Fix the top five failures from real use | real-set right at least 85%, no silent wrong action in the week | engine |
| S4.6 | Release gate run | all gate numbers in section 3.1 green on the e2e set and the real set | lead |

*Risks:* the first real run will find things the audit cannot (focus, windows, antivirus). Leave
room: S4.5 is deliberately open.

### Later epics (after sprint 4, in this order)

1. **Real accounts**: Microsoft 365 and Google sign-in and the mail and calendar skills against real accounts (owner registers the apps).
2. **Plans for chains with no saved plan** (the planner), beyond the two-step split of S1.4.
3. **Grounded answers**: explain and summarise from the open file or retrieved text (doc 15, step 6).
4. **Voice**: a Hinglish-capable speech model, measured on the 8 GB laptop first (doc 16 section 8 says this is the riskiest assumption).
5. **Local learning**: confirmed requests train a small adapter; the learned cache grows.
6. **Signing, updates, release**.
7. **Fallback agent** (Skydive-style screen control) only for requests no skill fits, local or cloud, behind a confirm: a watch item.

## 9. How the team works

The loop, the definition of done, the work-session rules and the report format are in the project
skill [`jitmo-sprint`](../../.claude/skills/jitmo-sprint/SKILL.md), so every session starts from the
same page. In short:

- **Loop:** pick one story from the sprint, measure, change one thing, measure again, gate, commit
  on your own branch, report, stop. The lead merges and pushes.
- **Definition of done:** tests pass for the crates touched; no new wrong action on the e2e set and
  the four regression sets, and "right" not down; the story's own acceptance test; docs say what
  the code does; CI green; merged and pushed by the lead.
- **Already in force:** Docker only (Smart App Control blocks native builds); own branch and
  worktree; no push or merge by work sessions; at most three sessions at once; never train or tune
  on `e2e.txt` or `heldout.txt`.
- **Report:** story, result, numbers before and after on the e2e set and four regression sets, new
  wrong actions, what could not be verified, at most three follow-ups.

## 10. What I could not verify

- Everything about Skydive is from news reports, not OpenAI's own page; the speed figures are
  OpenAI's claims. I did not find a primary page.
- The Windows Copilot and Raycast status in December 2026: the sources are from 2025.
- Vendor numbers (Octopus 99.5%, FunctionGemma 58% to 85%, XGrammar 100x, SymSpell timings,
  Picovoice comparisons) are as the makers report them. I read abstracts and pages, not the full papers.
- Qwen3 scores conflict across sources; I did not resolve them.
- The Colab time for experiment E1 is an estimate. Gemma's read time on the owner's laptop is
  unknown. Memory with MiniLM and Gemma together on 8 GB has never been measured.
- `run.ps1 -Memory` (container memory sampling) was written but not run; the other options were run.
- The e2e set is one author's guess at real typing; the first baseline is for the audit's fake
  world (fixed clock, fake accounts, no network), not a real PC.
- Whether the structured Gemma's own training file is available to check which pool rows it has seen
  (needed for E1 step 1).

## 11. Decisions the owner must make

Each one has my recommendation. Nothing here is done until you say yes.

| # | Decision | Recommendation | Needed by |
|---|---|---|---|
| 1 | Accept this plan (goal, 12 use cases, gates in section 3.1, sprint order) as the single plan, and stop work that is not in a sprint | Yes. The gates are high on purpose; say if any is wrong | now |
| 2 | Change the agree rule (look-alike tools always ask; a clear "don't" does nothing) knowing it adds a few more questions to avoid wrong actions | Yes (S1.2). Wrong action costs trust; a question costs seconds | sprint 1 |
| 3 | Adopt the typo-trained MiniLM (`minilm_tools_typo`) in the app, after S1.2 | Yes, only together with S1.2: held-out +8, messy +5, but one more wrong action on each of three sets without the rule change | sprint 1 |
| 4 | Freeze `hinglish.rs` and the keyword guards; fix Hinglish and typos with training data | Yes. Rules stay until the models beat them, then they go | now |
| 5 | Use Colab (free T4) through your Chrome, driven by the lead, for experiment E1 and the retrains | Yes. About 1.5 hours for E1; nothing is shipped from Colab without a gate | sprint 2 |
| 6 | Run experiment E1 at all (your idea), with the pass and kill lines in section 7 | Yes. If it is killed we lose 1.5 hours and know | sprint 2 |
| 7 | English first, Hinglish second | English first (you said so on 15 Dec). Hinglish stays in the gate at 90% on e2e, since the rules already do 85% | before S2.4 |
| 8 | Write 50 requests in your own words, then 20 a week | Yes. This is the set that counts | sprint 1 |
| 9 | Pay for nothing new, but check the Gemma and FunctionGemma licence terms before a release | Do a read before sprint 3 (the FunctionGemma spike) | sprint 3 |
| 10 | Provide a PC or VM that runs unsigned builds, or a signing certificate; meanwhile accept a Windows CI job for native numbers | Both: CI first (cheap), your PC or VM by sprint 4 | sprint 3 to 4 |
| 11 | Allow the lead to host the models (about 300 MB) as a private release asset for CI | Yes, private only | sprint 3 |
| 12 | Register the Microsoft 365 and Google apps (needs your accounts) | After sprint 4 | later |

