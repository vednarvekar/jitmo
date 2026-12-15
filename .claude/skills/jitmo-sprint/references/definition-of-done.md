# Definition of done

A story is done only when every line below is true. Write each one, with its number or link,
in the report. "Probably" is not a number.

| # | Check | How |
|---|---|---|
| 1 | Unit tests pass for the crates touched | Docker: `cargo test --release -p <crate>` (recipe in session-rules.md) |
| 2 | Format and lints are clean | `cargo fmt --check`, and clippy as CI runs it |
| 3 | No new wrong action ran on the end-to-end set | `powershell -File tools\e2e\run.ps1 -Check` exits 0 |
| 4 | No new wrong action ran on the four regression sets | audit on `heldout`, `vision_corpus`, `audit_corpus`, `messy_typo`; compare per request with the baseline, not only the total |
| 5 | e2e "right" did not go down; the story's own acceptance test passes | the before and after table in the report |
| 6 | Docs say what the code does now | the plan, the PM Board line, any doc the change makes wrong |
| 7 | CI is green on the branch | GitHub Actions `CI` on the pull request |
| 8 | Merged into main and pushed, and main CI is green | the lead does this; until then the story is "ready", not "done" |

## What counts as a wrong action

A request that failed its expectation while a connector call succeeded (something really happened:
a timer set, an app opened, a message sent). `tools/e2e/score.py` counts them. "Silent" means no
question was asked first. Zero silent wrong actions is the line that is never moved.

Known blind spot: tools that share one connector action (accept and decline an invite) look the
same in the call log. Check these by hand when a change touches them.

## Noise

Gemma varies a little between runs. If the gate fails by one or two requests, run the score twice
and compare the same requests. A real regression shows both times. A flip that shows once is noise,
but say so in the report.

## Never

- Lower a gate, delete a failing line from a test set, or write a test line into a rule so it passes.
- Train on `testset/e2e.txt` or `testset/heldout.txt`.
- Merge or push yourself (the lead does).
