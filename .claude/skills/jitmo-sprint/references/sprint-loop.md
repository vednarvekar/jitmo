# The sprint loop

One sprint is about one week. The lead (the PM session) runs it; work sessions take one story each.

## Roles

| Who | Does |
|---|---|
| Owner (Ved) | Sets the goal, does what only the owner can (see the plan, section "What needs the owner"), says yes or no to a sprint goal. |
| Lead (PM session) | Keeps the backlog, starts at most three work sessions, reads each report, checks the numbers, merges and pushes. |
| Work session | Takes ONE story, measures, changes, measures, commits on its own branch, reports. |

## Steps for a sprint

1. **Plan (day 1).** Lead reads the last sprint's numbers, confirms the sprint goal from the plan,
   splits it into stories (3 to 6). Each story has: one sentence, an acceptance test that is a
   number or a command, the session type, and its risk. A story with no acceptance test is not ready.
2. **Work (days 1 to 4).** One session per story, in parallel when they touch different files.
   Two sessions never edit the same file. Sessions that write code each use their own worktree.
3. **Score (day 4 or 5).** Lead runs `tools\e2e\run.ps1 -Check -Record` on the merged result.
   The row goes into `tools/e2e/history.csv`. That number is the sprint's result.
4. **Review (day 5).** Three questions: Did the e2e number go up? Did wrong actions stay at zero
   or fall? Did we do anything not in the plan? Write the answers in the PM Board in 5 lines.
5. **Next sprint.** Unfinished stories go back to the backlog, once. A story that slips twice is
   cut or split. A sprint never ends with "almost done".

## A story, written well

```
S2.3  Reminders keep the typed time
Why: the model's "when" is turned back into a sentence and the hour can be lost
     (alarm-time notes, 15 Dec).
Acceptance: e2e UC4 right from 6/8 to 8/8; no new wrong action on the four regression sets.
Type: engine (flow.rs). Risk: touches the one shared run path; keep the diff small.
```

## Rules for choosing what is next

1. Wrong actions that ran (trust) before anything else.
2. Then the use case with the lowest right-rate on e2e.
3. Then needless questions.
4. Then speed and memory.
5. New features only after the e2e gate for the current sprint is met.

## Anti-sidetrack checks (read before starting)

- Is this story in the sprint? If not, stop.
- Does it move a number on the e2e set? If not, it is not a story, it is a hobby.
- Am I adding a rule that reads words ("karo", "mat", "dedh")? Then train a model instead, or
  put it in the plan as a data story.
- Am I about to run something natively? Use Docker.
