# 18 PM Board

The working plan for building jitmo end to end. The lead session keeps it up to date; work sessions take one item each. Phases are defined in [8 - Development Phases](8%20-%20Development%20Phases.md).

## How work runs

- At most 3 sessions at once (they share one PC for builds and training).
- Build and test in Docker. Smart App Control blocks native builds on the owner's PC.
- A change is merged and pushed only when its tests pass and it does not add wrong actions. CI on `main` must stay green.

## Now

| Work | Done when |
|---|---|
| Hinglish alarm time, then other Hinglish rewrites | No new failures in the four test sets |
| Fill missing details from the structured Gemma | Wrong actions not up, passes not down |
| Typo-trained MiniLM ([19](19%20-%20Messy%20Requests%20%2814%20Dec%29.md)): full-engine check, then fewer wrong actions when no tool fits | No more wrong actions than the current model |

## Next, in this order

1. Wrong results seen in messy testing: "open notepad and type hello world" opens an app called "type hello world"; "what did i note about the client" runs the calendar; calendar block and invite ignore a said clock time.
2. Privacy screens (Phase 5): view and clear the action log, view and delete learned defaults.
3. Installer: CI builds it and keeps it as a download (bundling is off today).
4. Planner for chains that have no saved plan (Phase 3, track B).
5. Run the 100 tests with the real models and close the failures.
6. Update the README and design docs to match the code.

## Needs the owner

| Item | Why only the owner |
|---|---|
| A PC or VM that can run unsigned builds, or a code-signing certificate | The app has never been run with the new models |
| Microsoft 365 and Google app registration ([8.2](8.2%20-%20Microsoft%20365%20Setup.md), [8.3](8.3%20-%20Google%20Setup.md)) | Needs the owner's accounts; email and calendar are only tested against fakes |
| 8 GB laptop test runs | A phase is signed off only on that laptop |
| Legal checks (WhatsApp) and user interviews | Outside the code |
