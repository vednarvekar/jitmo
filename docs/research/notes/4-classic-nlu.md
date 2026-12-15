# Notes 4: classic language understanding for commands

Read 15 Dec 2026. author = paper's own claim; VENDOR = company claim; [summary] = taken from a
fetch-tool summary of a part the reader could not see verbatim.

## Rasa DIET and fallback
- DIET = Dual Intent and Entity Transformer: sparse one-hot token features **plus multi-hot char n-grams (n<=5)**, optionally dense embeddings (ConveRT/BERT), 2-layer transformer, CRF for entities, dot-product ranker for intents. NLU-Benchmark (64 intents, 10 folds): sparse+ConveRT intent F1 90.18, entity F1 86.04; fine-tuned BERT 89.67 / 85.73 but 60 h vs 10 h training. About 80 ms per utterance (hardware not stated). No typo or out-of-domain evaluation in the paper. 
- Fallback docs redirected to a "legacy" host and were not read: thresholds are **unverified**.
- Idea: **char n-gram features make a classifier typo-tolerant at no model cost** (the paper says this is the point of the sparse features; typo tests absent). Source: https://arxiv.org/abs/2004.09936 , https://arxiv.org/html/2004.09936v3

## Snips NLU (on-device) and Rustling
- Deterministic regex parser first; a probabilistic parser (logistic regression for intent, one CRF per intent) only if the first extracts nothing [summary]. **Built-in entities (numbers, dates, durations) come from Rustling**, a Rust port of Duckling, so they need no training data. Inference 1.26 ms on a MacBook Pro, 60.32 ms on a Raspberry Pi 3, models a few hundred KB to a few MB [summary]. Average F1 intent+slot in the authors' Jan 2018 comparison: Luis 0.916, Snips 0.877, Rasa 0.861 [summary].
- Rustling repo (now under sonos): kinds Integer, Float, Ordinal, Temperature, Time, TimeInterval, AmountOfMoney, Duration; benchmark languages en, fr, ko, de; **no Hindi**; Apache-2.0/MIT.
- Idea: **exact typed parsers for numbers and times, deterministic first.** Sources: https://arxiv.org/abs/1805.10190 , https://github.com/snipsco/rustling-ontology

## Picovoice Rhino
- On-device **speech**-to-intent from a context grammar (`$slot:label`, `( )` optional, `[ ]` alternatives); returns `isUnderstood: null` when no match. Footprint "under 2.5 MB" (VENDOR). No Rust SDK. VENDOR benchmark: average command acceptance 97.3% vs Lex 84.3% and Dialogflow 77.3% (50 speakers, 10 to 15 commands each; typos and out-of-context not stated). Paid licence with an access key.
- Idea: **closed grammar + explicit "not understood" contract**. Audio part irrelevant. Sources: https://picovoice.ai/docs/rhino/ , https://picovoice.ai/docs/benchmark/nlu/

## Duckling (Meta)
- Rules = name + regex pattern + token predicates + production; typed outputs (dim, value, grain). Dimensions: AmountOfMoney, CreditCardNumber, Distance, Duration, Email, Numeral, Ordinal, PhoneNumber, Quantity, Temperature, Time, Url, Volume. A `HI.hs` file exists in Dimensions (coverage not checked). Tests use a **fixed reference time**; positive and negative corpora. Ambiguity ("next friday"): not found. No typo handling. Haskell; port available as Rustling.
- Idea: **corpus-based regression tests with a fixed reference time** for the time parser. Source: https://github.com/facebook/duckling (redirects to meta/duckling)

## Joint intent and slots, dialogue state
- **JointBERT**: intent from [CLS], slots from first sub-tokens, joint loss. Snips intent 98.6 / slot F1 97.0 / sentence acc 92.8; ATIS 97.5 / 96.1 / 88.2; without joint training 98.0 / 95.8 (author). Clean English only. https://arxiv.org/abs/1902.10909
- **SGD** (schema-guided dialogue): intents and slots described in words and encoded, **per-slot status none / dontcare / active**; unseen services score very low (e.g. 0.086 joint goal on one) [summary]. https://arxiv.org/abs/1909.05855
- **TRADE**: slot gate (ptr / none / dontcare); MultiWOZ joint goal 48.62%; zero-shot taxi 60.58%. https://arxiv.org/abs/1905.08743
- Relevance for a one-line bar: DST's gain is carrying slot values across a clarification turn ("make it 5pm") with a status per slot. A small per-session dict gets most of this; no neural DST needed.

## Open-source offline voice stacks
- **hassil (Home Assistant)**: templates `(a|b)`, `[the]`, `{list}`, `<rule>`, ranges `{0..100:x}` expanded and matched; no ML; Apache-2.0. Gaps: `{10..100,10:seconds}` does not match "11 seconds". Ambiguity and no-match handling not found; **no LLM-fallback text found** (the 2024.6 blog was a 404). https://github.com/home-assistant/hassil , https://contributors.home-assistant.io/translate/voice/how-assist-understands/
- **Padatious (Mycroft)**: a small neural parser over examples, `{query}` placeholders; needs FANN + swig (hard on Windows). https://github.com/MycroftAI/padatious
- Idea (mine, not the source's): a **template layer with typed slots in front of MiniLM** for the 20 most frequent plain forms: deterministic, auditable, instant.

## NER and names
- **GLiNER**: deBERTa-v3 encoder, entity-type labels in the input, span scores, threshold 0.5. S 50M / M 90M / L 0.3B; out-of-domain average F1 52.7 / 55.4 / 60.9 vs ChatGPT 47.5 [author]. Python/PyTorch; CPU latency not found. It does **not** link to a closed list; that needs a separate fuzzy-match step. https://arxiv.org/abs/2311.08526
- spaCy: a fast statistical NER; entity linking needs a custom knowledge base. https://spacy.io/usage/linguistic-features
- Contact-resolution docs from Apple/Google: not searched.

## Take-aways
1. Every classic stack does **deterministic first, statistical second** (Snips, hassil, Rhino). Same as our "EXACT, PICK, READ" order.
2. Typed built-ins (time, number) are solved **outside the model** by rule libraries with corpus tests (Duckling/Rustling). No Hindi in Rustling.
3. Char n-gram features (Rasa) and typo-augmented training are the standard fix for messy spelling; none of the stacks has a published typo evaluation.
4. A closed-list entity match (contacts, apps) is a lookup problem, not an NER problem.
