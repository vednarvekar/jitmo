# 19. Rewrite-first probe (7 Dec 2026)

Idea (owner): a small language model first turns what the user typed into a plain command, then the tool encoder picks the tool from that. The encoder is good at matching meanings, bad at reading typos, Hinglish and odd phrasing.

## Setup

- `tools/rewrite_probe/rewrite.py`: one prompt (~1,300 tokens), built only from the skills' titles and examples plus seven hand-written examples that are not in the held-out set. The model answers one line: a command, or `none`.
- Models untuned, on jitmo-runtime `engine = "inproc"`, CPU.
- The rewritten held-out set goes through `jitmo-audit --verbose`, the encoder only (no value model). `tools/rewrite_probe/score.py` counts routing; `none` counts as a decline.
- "Only when unsure": keep the encoder's answer when it is sure (RUN); use the rewrite for the rest (70 of 262 requests).

## Results, held-out (225 tool cases, 37 decline cases)

| | Right tool, sure | Wrong tool run without asking | Declined right | Extra time |
|---|---|---|---|---|
| Encoder alone | 174 | 11 | 17 | — |
| Granite 4.0-H Micro, always | 170 | 18 | 29 | 1.1 s p50, every request |
| Granite, only when unsure | 196 | 15 | 26 | 1.1 s on 27% |
| Gemma 3n E2B, always | 175 | 15 | 29 | 0.7 s p50, every request |
| **Gemma 3n, only when unsure** | **199** | 14 | 27 | 0.7 s on 27% |

End-to-end passes (rewritten text also used for values): 173 → 189 (Granite), 185 (Gemma 3n).

## What it does

- **Fixes:** typos and Hinglish ("fnd my invoise" → find invoice, "dubai mein abhi kitne baje hain" → what time is it in dubai, "aaj mausam kaisa hai" → what's the weather today), and catches chat and writing requests as `none`.
- **Breaks (untuned):** `none` far too often (35 to 46 of 262, including "next track please", "who invented the telephone"); meaning changes (invite → accept, draft → send, shut down → lock, "awaaz kam karo" → focus time); copies prompt examples too literally (every search became "search YouTube for …").

## Conclusion

- **Rewrite only when the encoder is unsure**: +25 right and sure, +10 right declines, no cost on the 73% of requests the encoder is sure of. Rewriting every request is worse than the encoder alone.
- **Untuned models are not good enough** (+3 wrong actions). Needed: a fine-tune on messy → plain pairs (the data generator already makes them), and a confirm ("Did you mean …?") whenever the tool came from a rewrite, so a meaning change never runs silently.
- Values still come from the user's own words (grounding check), never from the rewrite.
