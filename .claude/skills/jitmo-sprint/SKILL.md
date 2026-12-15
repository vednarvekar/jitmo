---
name: jitmo-sprint
description: Keeps every jitmo work session on one fixed plan. Picks one story from the sprint backlog, changes the engine, scores it on the end-to-end typed-request set, and merges only if nothing got worse. Use when starting, planning, reviewing, reporting or finishing any jitmo task, when asked "what next", "next story", "sprint", "is this done", "score the e2e set", "report", or before touching typed-input understanding (hinglish.rs, normalize.rs, the router, MiniLM or Gemma training and prompts). Also says what is out of scope, so work is not sidetracked.
---

# jitmo sprint

jitmo is a Windows command bar. The user types a messy request (typos, Hinglish); small local
models and fixed, checked skills do it on the PC, with a confirm before any send and an Undo.
The fixed plan is `docs/03-delivery/20 - Plan to the Goal.md`. This skill is how you work
inside it. Read the plan's section "Sprint backlog" first; it names the current sprint.

## The loop (every task, no exceptions)

1. **Pick one story** from the current sprint in the plan. Not in the plan? Do not start it:
   write one line in your report and ask the lead. (`references/sprint-loop.md`)
2. **Measure first.** Run the score command (below) on a clean checkout and keep the numbers.
   No "before" number, no story.
3. **Change one thing.** Smallest change that moves the story's acceptance test. Teach the
   models with data. Do not add a keyword or phrase rule for understanding typed input.
4. **Measure again.** Same command, same models. Compare per request, not just totals.
5. **Gate** (definition of done below). Fails the gate: fix it or drop it; never lower the gate.
6. **Commit on your own branch, report, stop.** The lead merges. (`references/report-template.md`)

## The one score command

```powershell
powershell -File tools\e2e\run.ps1 -Check
```

Runs `testset/e2e.txt` through the real engine in Docker, prints the table (right, wrong
actions that ran, needless questions, per use case) and exits 1 on a new wrong action.
Add `-Regression` to run the four regression sets too (about 10 minutes); do it before you report.
Details, targets and what each number means: `references/scoring.md`.
The held-out set (`testset/heldout.txt`), `vision_corpus.txt`, `audit_corpus.txt` and
`messy_typo.txt` are regression checks: no new wrong actions on any of them.

## Definition of done

All of these, or the story is not done (`references/definition-of-done.md`):

- Unit tests pass for the crates you touched (in Docker).
- No new wrong action that ran on `testset/e2e.txt`, and none on the four regression sets.
  "Right" on e2e did not go down.
- The story's own acceptance test passes and the before and after numbers are in the report.
- CI is green on the branch (`.github/workflows/ci.yml`), and main stays green.
- Merged by the lead and pushed. Until then it is not done, however good it looks.

## Rules already in force

- **Docker only.** Smart App Control blocks native builds on the owner's PC. Use the images
  `jitmo-rust` and `jitmo-train`. Do not run unsigned programs on the host.
- **Own branch, own worktree.** Commit there. Do not push, do not merge, do not touch main;
  the lead does that. Git has no identity set: copy author name and email from
  `git log -1`, pass them with `git -c user.name=... -c user.email=...`.
- At most three sessions at once (they share one PC for builds and training).
- Never train or tune on `testset/e2e.txt` or `testset/heldout.txt`.
- Never print or store the owner's personal data; keep it out of web requests.
- Read before you claim: say "measured" only for what you ran, "claimed" for vendor numbers.

Full list and the Docker recipes: `references/session-rules.md`.

## Out of scope (until the plan says otherwise)

New skills or new UI looks; voice; Hinglish rule growth in `hinglish.rs`; whole-sentence spell
cleanup; keyword lists for routing; models larger than the memory budget (1.2 GB for the whole
process tree); any cloud model at run time; Mac. List with reasons: `references/out-of-scope.md`.

## When you are stuck or the plan is wrong

Send the lead one short question, or write the problem in your report with a number.
Do not widen the story. A real follow-up goes in the report as one line with its reason.
