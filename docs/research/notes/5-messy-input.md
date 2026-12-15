# Notes 5: messy-input handling from other fields

Read 15 Dec 2026. Gaps are stated; several PDFs (Brill and Moore, Whitelaw, Dakshina, Goodman full
text) came back as binary and were **not read**: their numbers are missing, not guessed.

## Spelling correction

### Norvig "How to Write a Spelling Corrector"  https://norvig.com/spell-correct.html
- Known word returned unchanged; else known words at edit distance 1; else distance 2; else give up. Pick the most frequent (flat error model: any ED1 beats any ED2). Dev set: 75% of 270 right; final test: 68% of 400 right; only 3 of 270 and 23 of 400 test typos lie beyond ED2. Fails on context ("where" to "were"). 2007, English, 32,192-word dictionary.
- Idea: **exact match first, then distance tiers.** Cost low.

### SymSpell  https://github.com/wolfgarbe/SymSpell , https://seekstorm.com/blog/1000x-spelling-correction/ , Rust port https://github.com/reneklacan/symspell
- Precompute **deletes** of every dictionary term up to max distance; at lookup generate deletes of the input and hash-match; verify with true Damerau-Levenshtein. Author: 0.033 ms/word at ED2, 0.180 ms at ED3 (2012 MacBook Pro); README "1 million times faster than Norvig" (VENDOR). Memory: about 1.5M delete entries for 100k words at ED2 (blog). LookupCompound/segmentation rewrite whole strings; per-token lookup does not.
- Rust crate API: `load_dictionary`, `lookup(term, Verbosity::Top, 2)`; needs Rust 1.85+; Windows build not checked. Cost low to medium.

### Query-log and web spelling (Google, Bing)
- Google says spelling correction "significantly improves results in over 30% of searches" (VENDOR); no threshold or rule is published. https://www.google.com/search/howsearchworks/how-search-works/ranking-results/ . Brill and Moore 2000 (noisy channel) and Whitelaw 2009 (web-trained, language independent) were **not readable**; Bing speller paper not retrieved.

### Algolia and Elasticsearch typo rules  https://www.algolia.com/doc/guides/managing-results/optimize-search-results/typo-tolerance/ , https://www.elastic.co/guide/en/elasticsearch/reference/current/common-options.html
- Algolia: 1 typo allowed for words of 4+ characters, 2 for 8+; typo count is the first ranking criterion (exact beats one typo beats two); a first-letter typo counts as two. Elasticsearch `AUTO`: 0-2 chars exact, 3-5 one edit, >5 two edits.
- Idea: **edit allowance grows with word length; exact always outranks fuzzy.** Note: a 4-character allowance lets "five" match "file", so exact-first ranking and a closed list are required (our own earlier failure).

### Phonetic and keyboard distance
- Metaphone (Philips 1990; Wikipedia fallback, marked) collapses spellings that sound alike; collapses many words. Goodman et al. (MSR-TR-2001-118, abstract only): combining the language model and a key-press model cuts soft-keyboard errors by a factor of 1.67 to 1.87. Gboard (2017 blog): one LSTM-CTC model replaced a Gaussian touch model and rule-based error model; negatives from reverted auto-corrections; VENDOR: "more than 10%" fewer words to correct, "about 15% reduction in bad autocorrects"; no threshold stated. https://research.google/blog/the-machine-intelligence-behind-gboard/ , https://www.microsoft.com/en-us/research/publication/language-modeling-for-soft-keyboards/
- Idea: **adjacent-key substitutions are cheaper than random ones**; "bad autocorrects" are learned from the user **reverting** a correction (our Undo/"not that" signal).
- T9: key groups filter a dictionary, ranked by frequency (Wikipedia). Mozc, SwiftKey: not read.

### Byte-level models  https://arxiv.org/abs/2105.13626 (abstract only)
- ByT5: "significantly more robust to noise"; no numbers read; trade-off in params and speed. Too slow for a ms budget (my inference).

## Hinglish and code-mixed text

- **IndicXlit** (https://arxiv.org/abs/2205.03018 , https://github.com/AI4Bharat/IndicXlit): word-level Roman-to-Devanagari transliteration, ~11M parameters, MIT. Top-1 accuracy (repo table, English to Indic) Hindi: Dakshina 60.56, Aksharantar native words 55.59, named entities 58.87; Indic to English 52.30. Words only (split sentences first). Checkpoint is fairseq; CPU/ONNX not documented. **Top-1 of about 60% is not enough to use as a hard normalizer**; it can only suggest.
- **Dakshina** (https://arxiv.org/abs/2007.01176): native-script text plus a lexicon of attested romanizations plus 10,000 manually romanized sentences per language. The per-word variant counts were **not extracted** (PDF unreadable). Use: a ground-truth table of how people actually spell Hindi in Roman letters.
- **MuRIL** (https://arxiv.org/abs/2103.10730): BERT-base 236M, trained with transliterated pairs. Transliterated test sets, MuRIL vs mBERT: PANX 69.8 vs 25.5, UDPOS 63.1 vs 25.0, XNLI 68.2 vs 39.6 (native Hindi XNLI 70.7). The transliterated tests are **machine-made**. IndicBERT v2 278M. Both are far over a 22 MB budget. Lesson: **training on transliterated data is what closes the gap.**
- **RomanSetu** (https://arxiv.org/abs/2401.14280): romanized input cuts token count 2x to 4x and "matches or outperforms" native script (abstract; Hindi not named; LLM scale). RomanLens (https://arxiv.org/abs/2502.07424): models represent words in romanized form in middle layers.
- **fastText lid.176**: has `hi` but no romanized-Hindi label; likely labels it English (inference, not tested) https://fasttext.cc/docs/en/language-identification.html
- **MASSIVE** (https://arxiv.org/abs/2204.08582): 1M utterances, 51 languages, 60 intents, 55 slots; native script. No romanized variant.
- **Not found/verified:** GLUECoS, LinCE, PHINC, Hinglish-TOP (links wrong or down); any Flipkart/Meesho/Google engineering post on Hinglish.

## Take-aways
1. For **closed lists**, SymSpell-style delete-index lookup is the standard, cheap, ms-fast answer; whole-sentence correction is not.
2. Everyone who ships (Algolia, Elastic, Google) uses **length-based edit allowance and exact-first ranking**.
3. Learn bad corrections from **reverts**.
4. For Hinglish the evidence says: **train on romanized/transliterated and noisy data** (MuRIL, Mu). Transliterating at run time with an 11M model at ~60% top-1 is weak. A **spelling-variant lexicon** (Dakshina style) used to augment training and to match verbs is the supported route. Nothing found that evaluates small models on typed Hinglish commands.
