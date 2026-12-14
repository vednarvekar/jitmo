# 18 - Messy requests: typos and Hinglish (14 Dec)

Why `opn chrom` asks instead of opening Chrome, how often that happens, and what fixes it.

## Recommendation

Ship the MiniLM retrained with misspelt examples (`minilm_tools_typo`). No app code changes:
it is a model folder swap, same size and speed. It asks 30% fewer questions on the held-out set.
It does **not** reduce wrong actions: each set gets one more.

## How it was measured

- New set: `testset/messy_typo.txt`, 129 typo, texting and Hinglish requests. Never trained on.
- Held-out set: `testset/heldout.txt`, 262 requests. Nothing was tuned on it.
- Both models and the app's agree rule (Gemma asked when MiniLM is below 0.95), run on the
  engine's own cleaned text. Checked against the real engine: same question behaviour on 128 of
  129 and 253 of 262 requests (the rest are the test stub tool and "which app?" questions).

"Right" = the right tool runs, or a request no tool fits is declined, with no question.
"Wrong" = a wrong tool would run. "Asks" = the app asks which tool, or "did you mean".

## Results

Held-out (262):

| Option | Right | Wrong | Asks |
|---|---|---|---|
| Current | 209 (79.8%) | 20 (7.6%) | 33 (12.6%) |
| Spelling cleanup | 210 (80.2%) | 22 (8.4%) | 30 (11.5%) |
| **Retrained with typos** | **218 (83.2%)** | **21 (8.0%)** | **23 (8.8%)** |
| Both | 218 (83.2%) | 21 (8.0%) | 23 (8.8%) |
| Plain retrain (control) | 210 (80.2%) | 20 (7.6%) | 32 (12.2%) |

New set (129):

| Option | Right | Wrong | Asks |
|---|---|---|---|
| Current | 96 (74.4%) | 4 (3.1%) | 29 (22.5%) |
| Spelling cleanup | 106 (82.2%) | 3 (2.3%) | 20 (15.5%) |
| **Retrained with typos** | **103 (79.8%)** | **5 (3.9%)** | **21 (16.3%)** |
| Both | 109 (84.5%) | 5 (3.9%) | 15 (11.6%) |
| Plain retrain (control) | 97 (75.2%) | 4 (3.1%) | 28 (21.7%) |

- The plain retrain is close to current, so the gain comes from the typo examples.
- The two new wrong actions are mild: "how does my week look" shows the morning brief, and
  "koi accha gaana bajao" controls the music instead of playing it.
- `opn chrom` now opens the app (MiniLM `apps.open` 0.97).
- Most held-out wrong actions are a general question sent to `web.fact` when no tool fits (7).
  Neither fix touches that.
- The full engine audit also checks tool values, so its pass counts are lower: 160 to 168 on
  held-out, 78 to 81 on the new set.

## Which part is at fault

Requests that did not end "right" today, by which model picked the wrong tool:

| | New set (33) | Held-out (53) |
|---|---|---|
| Only MiniLM | 9 | 18 |
| Only Gemma | 13 | 11 |
| Both | 8 | 14 |
| Neither (the rule itself asks) | 3 | 10 |

No single part. The three reported cases:

| Request | MiniLM | Gemma | At fault |
|---|---|---|---|
| `opn chrom` | music.control 0.53 | apps.open | MiniLM |
| `plz opne wrd for me` | browser.site 0.43 | apps.open | MiniLM |
| `yaar calculator chalu karo` | apps.open 0.947 | calc.math | Gemma (MiniLM just under 0.95) |

On the new set MiniLM alone is right more often than Gemma (86.8% against 80.6%). The agree
rule turns most single mistakes into a question rather than a wrong action.

## Options not taken

- **Spelling cleanup before routing.** It guesses words from the training data, with no English
  dictionary. It broke about 75 good words across the two sets ("five" to "file", "cab" to
  "can", "main" to "mail", "mera" to "meera"). It only changed what the models read, not names
  or message text that get sent, but it is too fragile.
- **Trusting MiniLM from 0.80 instead of 0.95**, or letting it win a disagreement: fewer
  questions, but with either change at 0.80 wrong actions on the new set go from 4 to 7.
- **Running when both agree but MiniLM is under 0.3** (today it asks "did you mean", a code
  change in `flow.rs`): with the retrained model, right goes 218 to 219 on held-out and 103 to
  105 on the new set, wrong stays 21 and 5. Small. Worth doing only if `flow.rs` is being
  changed anyway.

## Limits

- One person (the assistant) wrote the new set. Real users will type differently.
- One training seed per model.
- The typo examples are random letter slips. There is no new Hinglish training data.

## Where things are

- Models (outside the repo, existing ones untouched): `Jitmo-sandbox\models\minilm_tools_typo`
  and `minilm_tools_plain`.
- Training: `python tools/router/train_tool_encoder.py --typos 1 --out <new folder> --score-heldout`.
- Measuring scripts and per-request results: `Jitmo-sandbox\typo\`.
- To use the new model, put its three files where the app loads `models\tools`.
