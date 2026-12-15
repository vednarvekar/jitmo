# Out of scope, and why

Anything here needs a line in the plan (and the lead's yes) before a session touches it.

| Not now | Why |
|---|---|
| Growing `hinglish.rs` or the keyword guards in `normalize.rs` | Each new phrase fixes one request and leaves the long tail (spelling variants like nahi, nahin, nai). Teach the models with data instead. Existing rules stay until a model beats them on the e2e Hinglish rows; then they are deleted, one block at a time. |
| Whole-sentence spell cleanup before routing | Tried on 14 Dec: it broke about 75 good words ("five" to "file"). Spell-aware matching is allowed only against a closed list of names (apps, contacts, sites). |
| New keyword lists for routing | The low-memory brief (doc 15, point 5): new rules only for exact parsing of dates, numbers, units, maths, URLs. |
| New skills and new UI looks | The existing skills still fail on messy typing (e2e: typo plus slang 3 of 9). Reliability first. |
| Voice, speech models | Real, but unbuilt and unmeasured; the owner said English typing first. It is an epic after sprint 4. |
| A cloud model at run time | The product is local and offline. |
| Models over the memory budget (1.2 GB for the whole tree) | The owner's hard rule. Qwen 1.7B and larger are out. |
| Screen-watching "computer use" (Skydive style) | Cloud, Mac, slow for known tasks. We win by being fast, offline and checked. Revisit as a fallback, not before the core is reliable. |
| Mac or Linux builds | Windows only. |
| Free-form code execution (Open Interpreter style) | Unsafe and unchecked. Skills are fixed, validated, confirmed and undoable. |
| Tuning on `heldout.txt` or `e2e.txt` | Destroys the yardstick. |
| Reading the news about rivals instead of measuring | One research pass is in the plan; update it only when a story needs it. |
