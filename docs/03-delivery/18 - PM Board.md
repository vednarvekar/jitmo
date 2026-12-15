# 18 PM Board

The working plan for building jitmo end to end. The lead session keeps it up to date; work sessions take one item each. Phases are defined in [8 - Development Phases](8%20-%20Development%20Phases.md).

## How work runs

- At most 3 sessions at once (they share one PC for builds and training).
- Build and test in Docker. Smart App Control blocks native builds on the owner's PC.
- A change is merged and pushed only when its tests pass and it does not add wrong actions. CI on `main` must stay green.

## The plan

One fixed plan to the goal: [20 - Plan to the Goal](20%20-%20Plan%20to%20the%20Goal.md) (15 Dec). It has the use
cases, the success numbers, the architecture decision, the sprints and what only the owner can do.
This board is the live view of the current sprint only. Every session works under the
`jitmo-sprint` skill (`.claude/skills/jitmo-sprint/`); progress is one number, from
`powershell -File tools\e2e\run.ps1 -Check` on `testset/e2e.txt`.

## Now: sprint 1 (a known baseline, and nothing runs the wrong thing)

| Story | Done when | Type |
|---|---|---|
| S1.1 Baseline and failure map | baselines committed; every failing e2e line has a cause | test |
| S1.2 Harden the agree rule (look-alike tools, "don't") | e2e wrong ran at most 1, none silent; gates | engine |
| S1.3 Ship the typo MiniLM | e2e right +2 over baseline; gates | training |
| S1.4 Two steps in one request | e2e UC11 at least 7 of 8 | engine |
| S1.5 Time and memory in the audit | p50 and p95 printed | test |
| S1.6 Owner's real typing (50 requests) | `testset/e2e_real.txt` scored | owner + test |

How the three running items fit: the Hinglish alarm-time work is the last Hinglish rule change
(merge it, then `hinglish.rs` is frozen); the Gemma value filling is story S2.1 (committed as `9d32100`; finish the test fix
and the re-audit under the gates); the typo MiniLM is S1.3 and its experiment is S2.5.

"Gates" = no new wrong action on the e2e set and on `heldout`, `vision_corpus`, `audit_corpus`
and `messy_typo`, and e2e "right" not lower.

## Next, in this order

Sprint 2 to 4 are in the plan, section 8. Items from the older list now live there:
the wrong results seen in messy testing (S1.2, S1.4, S2.2), privacy screens (S4.4), the installer
(S4.1), running the real models (S3.4 and S4.2), and updating the README and design docs (the lead
does this at the end of each sprint, one line in the sprint review).

## Needs the owner

| Item | Why only the owner |
|---|---|
| A PC or VM that can run unsigned builds, or a code-signing certificate | The app has never been run with the new models (a Windows CI job, S3.4, gives native numbers sooner) |
| Decisions listed in the plan, section 11 | 12 yes or no choices, each with a recommendation |
| 50 requests in your own words, then 20 a week | The real test set (S1.6); ours is written by the assistant |
| Microsoft 365 and Google app registration ([8.2](8.2%20-%20Microsoft%20365%20Setup.md), [8.3](8.3%20-%20Google%20Setup.md)) | Needs the owner's accounts; email and calendar are only tested against fakes |
| 8 GB laptop test runs | A phase is signed off only on that laptop |
| Legal checks (WhatsApp) and user interviews | Outside the code |
