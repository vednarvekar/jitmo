| group | non-test lines | test lines | phrase lists | list entries | `if` | `match` | `=>` arms |
|---|---:|---:|---:|---:|---:|---:|---:|
| text cleanup (core) | 1,934 | 588 | 41 | 474 | 176 | 34 | 170 |
| flow + routing (core) | 4,294 | 3,274 | 55 | 368 | 275 | 79 | 191 |
| slot values (core resolver) | 503 | 340 | 7 | 28 | 32 | 19 | 44 |
| slot extraction (worker) | 3,161 | 495 | 15 | 315 | 231 | 14 | 29 |
| tool encoder (worker) | 294 | 138 | 0 | 0 | 4 | 2 | 7 |
| language model client | 855 | 305 | 1 | 100 | 36 | 7 | 14 |
| connectors (all) | 12,855 | 6,685 | 178 | 755 | 568 | 192 | 707 |
| **all** | **23,896** | **11,825** | **297** | **2,040** | **1,322** | **347** | **1,162** |

| file | non-test lines | phrase lists | list entries | `if` | `match` | `=>` |
|---|---:|---:|---:|---:|---:|---:|
| crates/core/src/flow.rs | 2,387 | 8 | 69 | 166 | 59 | 142 |
| crates/model-worker/src/refine.rs | 1,687 | 4 | 113 | 160 | 3 | 10 |
| crates/connectors/src/ms365_cal.rs | 1,373 | 13 | 39 | 65 | 17 | 54 |
| crates/connectors/src/web_lookup.rs | 1,341 | 0 | 0 | 49 | 20 | 57 |
| crates/connectors/src/web_facts.rs | 1,165 | 42 | 96 | 58 | 26 | 122 |
| crates/core/src/normalize.rs | 1,063 | 25 | 269 | 87 | 7 | 33 |
| crates/model-worker/src/rules.rs | 999 | 8 | 179 | 54 | 3 | 2 |
| crates/connectors/src/reminders.rs | 915 | 2 | 95 | 88 | 15 | 45 |
| crates/connectors/src/google.rs | 875 | 0 | 0 | 20 | 6 | 14 |
| crates/connectors/src/ms365.rs | 864 | 11 | 54 | 32 | 5 | 23 |
| crates/connectors/src/local_calc.rs | 833 | 1 | 126 | 37 | 16 | 90 |
| crates/connectors/src/ms365_work.rs | 752 | 4 | 4 | 6 | 8 | 25 |
| crates/core/src/hinglish.rs | 746 | 15 | 193 | 78 | 27 | 137 |
| crates/core/src/clarify.rs | 735 | 39 | 229 | 39 | 5 | 17 |
| crates/connectors/src/system_controls.rs | 709 | 23 | 107 | 49 | 12 | 56 |
| crates/connectors/src/oauth.rs | 589 | 0 | 0 | 21 | 9 | 23 |
| crates/connectors/src/browser.rs | 562 | 54 | 149 | 26 | 7 | 23 |
| crates/llm/src/lib.rs | 555 | 0 | 0 | 22 | 5 | 10 |
| crates/core/src/resolver.rs | 503 | 7 | 28 | 32 | 19 | 44 |
| crates/core/src/plan.rs | 423 | 7 | 43 | 29 | 1 | 6 |
| crates/connectors/src/spotify.rs | 384 | 13 | 46 | 28 | 7 | 21 |
| crates/core/src/known.rs | 331 | 0 | 0 | 26 | 8 | 24 |
| crates/connectors/src/dnd.rs | 331 | 6 | 28 | 29 | 9 | 31 |
| crates/connectors/src/repeat.rs | 329 | 0 | 0 | 16 | 15 | 60 |
| crates/connectors/src/files.rs | 273 | 4 | 5 | 14 | 2 | 9 |
