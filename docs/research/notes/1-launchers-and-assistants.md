# Notes 1: command bars, launchers and assistants

Read on 15 Dec 2026 by fetching the full pages. Tags: **VENDOR** = the maker's own claim, not checked
by anyone else. "Not found" = the page I read does not say it (I did not guess).
Cost = cost for us to adopt the idea in Rust/Windows.

## Launchers

### PowerToys Run and Command Palette
- **What:** Windows launcher (Alt+Space); Command Palette is the new extensible version.
- **Messy input to action:** plugin matching. A prefix routes straight to one plugin (`=` calc, `!!` history, `>` shell). A "Selected item weight" setting (default 5, 0 = off) lifts items you picked before. No AI step. Fuzzy matching is not described on the pages.
- **Idea to borrow:** a **recall lane** over past confirmed actions (`!!`), kept apart from fresh search.
- **Offline / hardware:** no model, fully offline.
- **Cost:** low. **Risk:** prefixes clash with normal words (the docs say so).
- Sources: https://learn.microsoft.com/en-us/windows/powertoys/run , https://learn.microsoft.com/en-us/windows/powertoys/command-palette/overview

### Flow Launcher
- **What:** open-source Windows launcher (C#, MIT, ~16.3k stars on the repo page).
- **How:** `StringMatcher.cs`: an acronym match (word-initial letters, capitals, digit runs) plus an in-order substring fuzzy match, scored by hand-set constants (`100*(q+1)/((1+firstIndex)+(matchLen+1))`, bonuses +20/+10/+10 per char). A missed substring is a hard fail: **no typo tolerance.** History ranking: not found.
- **Idea:** the acronym rule ("vsc" gets Visual Studio Code).
- **Offline:** yes, no model. **Cost:** low (portable to Rust). **Risk:** hand-tuned.
- Sources: https://github.com/Flow-Launcher/Flow.Launcher , https://raw.githubusercontent.com/Flow-Launcher/Flow.Launcher/dev/Flow.Launcher.Infrastructure/StringMatcher.cs . (Its docs site rendered only a title.)

### Raycast AI / AI Extensions
- **What:** Mac launcher (Windows version exists) where extension commands become tools; the model picks the tool and fills its arguments. Paid plan.
- **How:** typed tool input with descriptions; a tool can export a **confirmation function** built from its own input, and "if the user cancels, the tool is not executed". Modes: Ask, Auto (default on paid plans), Always Allow.
- **Idea:** the skill itself builds the confirmation text from the filled values (we do this).
- **Offline:** cloud models by default; local-model page not read. **Cost:** low for the pattern. **Risk:** in Auto mode the model decides what needs approval.
- Sources: https://manual.raycast.com/ai/ai-extensions , https://developers.raycast.com/ai/learn-core-concepts-of-ai-extensions

### Alfred
- Capital-letter initials ("gc" = Google Chrome) or fuzzy from any word start; ordering is on a KB page the agent did not read; "learns" not found. Idea: initials rule. Offline, low cost.
- Sources: https://www.alfredapp.com/help/features/ , https://www.alfredapp.com/help/features/default-results/

### Keypirinha
- History drives ranking: "implicitly associates a keyword with a particular item once this item is executed". Written at **execution**, clearable. No fuzzy or typo handling described. Idea: write the learned link only after a successful, confirmed run, and let Undo remove it. Low cost. Risk: a wrong link sticks until cleared.
- Sources: https://keypirinha.com/ , https://keypirinha.com/first.html

### macOS Spotlight
- Instant best match, Quick Actions on Tab; the new Siri AI part is an Apple Intelligence beta with some server-side models and daily limits. Idea: the action list shows only what fits the selected result. Ordering not documented.
- Source: https://support.apple.com/guide/mac-help/search-with-spotlight-mchlp1008/mac

### Talon Voice
- Grammar with captures and lists; **context headers (app, mode, title)** decide which commands are active. No did-you-mean; misrecognition fixed by user word-replacement lists. Idea: **scope the candidate skills by foreground app/mode** before the model picks (a smaller choice set is easier). Fully local. Cost medium.
- Sources: https://talon.wiki/ , https://talon.wiki/Customization/talon-files , https://talon.wiki/Resource%20Hub/Speech%20Recognition/troubleshooting

## Assistants

### Apple Siri and App Intents
- **Not verified.** The App Intents docs rendered only a title and one sub-page was a 404. I do not write from memory. The Apple tech report (below) says the Foundation Models framework offers "guided generation, constrained tool calling, and LoRA adapter fine-tuning".
- Retry later with a browser pane if needed.

### Apple on-device foundation model
- ~3B on-device model with 2-bit quantisation-aware training (VENDOR). Idea: **constrained output into a typed schema** so a wrong shape is impossible. Swift-only; we would use llama.cpp grammar instead. Source: https://machinelearning.apple.com/research/apple-foundation-models-tech-report-2025 (abstract only; full body is arXiv 2507.13575, not read).

### Google Assistant App Actions
- A built-in intent (BII) pattern is matched, parameters passed as extras; if a parameter does not identify one item the app sends the user to a search page to choose; **apps must confirm before changing real-world state.** Idea: hand an ambiguous value to a picker instead of guessing. Cloud; offline not stated.
- Sources: https://developer.android.com/guide/app-actions/overview , https://developer.android.com/guide/app-actions/intents

### Alexa Skills
- Dialog directives: Delegate, ElicitSlot, ConfirmSlot, ConfirmIntent. Entity resolution returns "ER_SUCCESS_MATCH" or "ER_SUCCESS_NO_MATCH". `AMAZON.FallbackIntent` catches utterances that match no intent. Docs say "use confirmations sparingly". Idea: ask only for required slots, one question at a time; an explicit fallback. Cloud.
- Sources: https://developer.amazon.com/en-US/docs/alexa/custom-skills/dialog-interface-reference.html , .../define-the-dialog-to-collect-and-confirm-required-information.html , .../standard-built-in-intents.html , .../entity-resolution.html (parts of these pages came through a summary).

### Windows "Agent in Settings" and the Mu model  (closest cousin to jitmo)
- **What:** Microsoft's 330M encoder-decoder (Mu) on the NPU maps a plain-English Settings request to a Settings action.
- **How:** fine-tuned on **3.6M synthetic samples** (1300x the baseline) with metadata prompts and **noise injection**; **short or partial-word queries skip the model** and go to lexical/semantic search (a length gate); ambiguity handled by preferring the most-used settings.
- **Numbers (VENDOR):** over 100 tokens/s, over 200 tokens/s on a Surface Laptop 7, response under 500 ms; 47% lower first-token latency and 4.7x decode speed vs a similar decoder-only model on an NPU; its own score 0.738 (Mu) vs 0.815 (fine-tuned Phi-3.5-mini); a 2x precision drop without fine-tuning. Scoring method and eval set are not published.
- **Idea:** same recipe as ours (small model, synthetic data with noise, a gate before the model). Evidence that **noise-injected synthetic data** is the main lever.
- **Offline:** NPU, on-device. **Cost:** medium (method is reproducible, weights are not public). 
- Source: https://blogs.windows.com/windowsexperience/2025/06/23/introducing-mu-language-model-and-how-it-enabled-the-agent-in-windows-settings/

### Windows agentic features, MCP, Agent Launchers
- Copilot Actions run in an **agent workspace** (separate session with its own agent account). "Users approve all queries for user data as well as actions taken." Per-capability file access: Allow Always / Ask every time / Never allow. Microsoft names cross-prompt injection (XPIA) as a risk. Click to Do page 404 (not read). Idea: per-capability permission with three levels. Cost medium; preview features.
- Sources: https://support.microsoft.com/en-us/windows/experimental-agentic-features-a25ede8a-e4c2-4841-85a8-44839191dfb3 , https://learn.microsoft.com/en-us/windows/ai/mcp/overview , https://learn.microsoft.com/en-us/windows/ai/agent-launchers/

## Take-aways from this group
1. Keep a **recall lane** for past confirmed actions, written at execution time, cleared by Undo (PowerToys `!!`, Keypirinha, Mozilla frecency in notes 6).
2. Confirmation text comes from the filled values (Raycast, App Actions).
3. **Scope candidates by context** before the model picks (Talon).
4. No launcher solves typos. Flow's matcher fails on a missed substring. We must not expect to copy this from launchers.
5. The only Windows peer with a tiny model (Mu) uses a gate + noise-injected synthetic data.
