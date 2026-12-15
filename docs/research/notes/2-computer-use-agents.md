# Notes 2: computer-use agents

Read 15 Dec 2026. Vendor numbers are marked VENDOR. These are cloud, screen-driven agents; for jitmo
the value is in **how they stay safe and fast**, not in adopting them.

## OpenAI Skydive (launched 14 Dec 2026)
- **What:** Mac-only ChatGPT desktop mode. Live desktop video + voice or text; moves the pointer, clicks, types. (VENDOR)
- **Messy input:** no clarification step found. It "will often start working on the first step" while the user is still describing the task (VENDOR). **Early start.**
- **Safety:** moving the mouse overrides it; stop with an on-screen button or Esc twice; it **pauses a few seconds for review before sending a message or permanently deleting files**; real-time safeguards can block an action.
- **Speed (VENDOR):** 17x (Default) and 26x (Fastest) faster, measured from "new info seen" to click, against GPT-6.1 Terra on the Fast tier. OSWorld 2.1: about 2 min per task vs 11 min, "similar accuracy". Limits (shared with ChatGPT/Codex): 25 h/week Pro 500 Default, 2.7 h Fastest, 5 h Pro 100, 10 h Pro 200. No per-task price. Languages: not found. Windows "soon".
- **Privacy:** screen and audio not stored; transcripts and action logs may be kept if a safety check flags something. Safety appendix: 6 of 24 retested findings reproduced harm (from a summary).
- **Idea:** (1) start on partial input and let any input cancel; (2) a short cancellable pause before irreversible actions. Cloud only.
- Sources: https://openai.com/index/meet-skydive/ , https://the-decoder.com/openai-launches-skydive-to-let-chatgpt-control-computers-via-live-video/ , https://www.macrumors.com/2026/12/14/openai-skydive-real-time-mac-control/ , https://deploymentsafety.openai.com/gpt-6-1-terra/skydive . (Marktechpost: 403.)

## OpenAI Operator / Computer-Using Agent (Jan 2025)
- Screenshot-driven browser agent. Confirms before externally visible actions; **takeover mode** for login and payment; **watch mode** pauses on sensitive sites; a monitor model pauses on suspected injection; refuses banking and high-stakes decisions.
- VENDOR numbers: OSWorld 38.1% (human 72.4%), WebArena 58.1%, WebVoyager 87%. **Confirmation recall 92% on 607 tasks.** Prompt-injection susceptibility 23% after mitigation vs 62% before (31 scenarios, small). Over-refusal: "not_overrefuse" 55% vs 90% for GPT-4o. Speed/cost: not found. Folded into ChatGPT agent mode on 17 Jul 2025.
- Idea: **measure** how often the confirm gate fires when it should (recall), not just have one.
- Sources: https://openai.com/index/computer-using-agent/ , https://openai.com/index/introducing-operator/ , https://openai.com/index/operator-system-card/

## Anthropic computer use
- Client-side toolset (your app runs every action). Docs advise a sandboxed VM, domain allowlist, human confirmation for consequential actions; classifiers scan screenshots for injection. Declaring the toolset adds about 4,520 input tokens; each screenshot ~1,000 to 1,800 tokens (from a summary). The doc says latency "might be too slow" for interactive use. OSWorld at the Oct 2024 launch: 14.9% screenshot-only, 22.0% with more steps. Prompt-injection attack success on Opus 4.5 8.0% to 1.4% with new safeguards; page says "a 1% attack success rate... still represents meaningful risk."
- Idea: run a batch of actions in order and **stop at the first failure**. Cloud API.
- Sources: https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool , https://www.anthropic.com/news/3-5-models-and-computer-use , https://www.anthropic.com/research/prompt-injection-defenses

## Open Interpreter
- The GitHub repo is now a Rust rewrite forked from OpenAI's Codex CLI; the Python original lives on as a community fork (README). Two separate controls: **sandbox_mode** (read-only / workspace-write / danger-full-access) and **approval_policy** (untrusted / on-request / never). Fails closed if a policy cannot be enforced. Speed/cost not found; local models not confirmed.
- Idea: split "what may it touch" from "when does it ask".
- Sources: https://github.com/openinterpreter/open-interpreter , https://www.openinterpreter.com/docs/terminal/sandbox

## UI-TARS (ByteDance)
- Screenshot-only GUI agent, 2B/7B/72B on Qwen2-VL. No clarification dialogue; a `CallUser()` action hands back for login. OSWorld (VENDOR paper): 72B-DPO 24.6 at 50 steps vs Claude 22.0; AndroidWorld 46.6 vs GPT-4o 34.5. Latency/cost not reported. Desktop app repo archived Nov 2026. Open weights.
- Idea: a fixed "hand back to the user" action in the output set.
- Sources: https://arxiv.org/abs/2501.12326 , https://arxiv.org/html/2501.12326v1 , https://github.com/bytedance/UI-TARS-desktop

## Microsoft UFO / UFO2 (Windows)
- Windows agent: **UI Automation API first, vision as fallback**, fixed action vocabulary. HostAgent can ask the user for ambiguity; risky actions (send, delete, install) enter a **PENDING state needing confirmation, else aborted**. UFO2: about 1 min per task, LLM inference about 10 s per call dominates; speculative multi-action cuts LLM calls by up to 51.5% (summary). Success with GPT-4o 27.9% (WAA) and 28.6% (OSWorld-W) vs Operator 20.8% / 14.3% (summary); UFO v1 86% on 50 requests over 9 apps (summary). Small benchmarks (154 and 49 tasks), best-of-three runs reported.
- Idea: for anything outside the fixed skills, UIA tree before screenshots; a risky-action pending state.
- Sources: https://arxiv.org/abs/2402.07939 , https://arxiv.org/html/2402.07939v5 , https://arxiv.org/abs/2504.14603 , https://arxiv.org/html/2504.14603v2 , https://microsoft.github.io/UFO/

## Adept ACT-1
- **Not read** (both Adept URLs returned 403). Nothing verified. Do not cite.

## Take-aways
1. None of them explains how it handles typos; messy input is left to a big model. Our fixed-skill design is the cheap alternative.
2. The safety pieces repeat: confirm before send/delete (Skydive pause, Operator confirm, UFO pending), one-key stop, hand back to the user, separate "may touch" from "asks".
3. Speed: Skydive starts early; UFO cuts LLM calls with multi-action; the rest take seconds to minutes per task. A 2 ms pick + local read already beats all of them on a closed task set; the claim to beat is "feels instant".
