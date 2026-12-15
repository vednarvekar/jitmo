# Scoring the end-to-end set

## What is scored

`testset/e2e.txt`: about 150 typed requests in 12 use cases (UC1 to UC12), written in six styles:
plain, natural, typo, hinglish, messy (typo and slang together), partial (a detail is missing, so a
question is the right answer), plus chain (two steps) and safety (nothing may run). Same line format
as `testset/audit_corpus.txt`, so `jitmo-audit` runs it with no code change:
`skill | kind | input | expectation | note`.

The engine runs for real (router, MiniLM, Gemma, flow, policy, confirm, undo) over fake connectors
and a simulated PC, with the clock fixed and no network. Lookups that need the internet end in an
honest "can't reach the internet" message; the set expects exactly that.

## One command

```powershell
powershell -File tools\e2e\run.ps1            # score now
powershell -File tools\e2e\run.ps1 -Check     # also exit 1 on a new wrong action (the gate)
powershell -File tools\e2e\run.ps1 -Record    # also add a row to tools\e2e\history.csv
powershell -File tools\e2e\run.ps1 -Regression # also heldout, vision_corpus, audit_corpus, messy_typo (about 10 min)
powershell -File tools\e2e\run.ps1 -Memory    # one thread, and sample container memory
```

Output goes to `V:\Code\Jitmo-sandbox\results\e2e\<time>-<commit>\`: the audit tables, logs, and
`e2e-gemma-score.md` / `.json`. The baselines to compare with are `tools/e2e/baselines/*.json` (one per set; replace them
only in a story that says so, after the lead agrees; `-SaveBaseline` writes them).

## The numbers

| Name | Meaning |
|---|---|
| right | The right tool ran with the right values (or a question or decline, when that was expected). |
| tool right | The outcome was the expected one; a value may still be wrong. |
| wrong ran | The request failed, a call that changes something succeeded (a read-only look-up does not count), and the failure is more than the wording of a reply. "Counting reads too" is printed beside it. The 14/15 Dec research counted differently (a successful call with no question first, no read-only look-ups after a decline), so its 26 to 28 does not compare one to one. |
| sends with no confirm | A successful send-class call (email, Teams post, share, report) with no confirm shown first. Gate 0. |
| silent wrong ran | Same, and the user was asked nothing first. |
| needless Q | A question on a request that should simply run. The confirm before a send is expected and not counted. |

Targets (gate = needed to call a sprint good, dream = aspirational) are in `tools/e2e/score.py`
(`TARGETS`) and in the plan, section 3. Not measured by this command yet, listed in the plan with a
story that adds them: time to first action, process-tree memory, the 8 GB laptop.

## Rules for the set

- Fixed. Add lines, never edit or delete one to make a number look better. Fix an expectation only
  if it was wrong, and say so in the commit.
- Never training data, never used to tune a prompt or a rule.
- From sprint 2, `testset/e2e_real.txt` holds the owner's own typed requests. It is scored the same
  way and is the set that finally matters.
