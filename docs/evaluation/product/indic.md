# Exact speech navigation across scripts

[Registered software cases](indic-protocol.md) · [Baseline](../../../evidence/b51452b2174374fd629dc06aaa49de7f94bfc64ee607646bc8bd274780e9fdb2.txt) · [Verification](../../../evidence/5cf993b9f5f11873dc613aca979b97800940d9195af58af13f838158243d41e2.txt)

Tests only. The test module constructs 30 sentences with artificial clocks and 40 questions for validation. No human labels, models or cooking WER. A matching action row must reproduce the entire ordered term list, including when no mention is appropriate. The 25 query lookups check cross-script matching on a single eligible source. They cannot estimate ranking in a natural archive.

| Script group | Exact action rows | Retrieved | Exact phrase and ingredient | Unsupported queries refused |
|---|---|---|---|---|
| Tamil | 3 → 11 of 11 | 9 → 9 of 9 | 0 → 5 of 5 | 6 → 6 of 6 |
| Hindi and romanized Hindi | 2 → 13 of 13 | 8 → 11 of 11 | 0 → 6 of 6 | 8 → 8 of 8 |
| Mixed Tamil and English | 3 → 6 of 6 | 4 → 5 of 5 | 1 → 4 of 4 | 9 → 11 of 11 |

The earlier parser accepted optional phrasing and a trailing comma as confirmed quantities. Both now abstain. Return verbatim units only when the whole line, ingredient, affirmative form and role agree. The new forms require an explicit human transcript tagged Tamil, Hindi or ta-en. The lookup rules leave unreviewed drafts and owner notes ineligible for spoken amount answers. None of the 80 alternate-role cases emitted an answer. Do not turn the Tamil fraction அரை into a grinding action.

New terms use an exact Unicode span in a single timed token. For recognized multiword predicates only the first token receives a jump. Unverified or split clocks leave the entire line in the transcript. Each extra mention is qualified and has a separate proposal window. This leaves English evidence in place. Index version 2 binds the language vocabulary when used. Continue to show the recorded line with any negative or conditional context. A pointer establishes no affirmative visual fact.

The [original 60 queries](lookup-boundary.json) on three licensed English development recordings retained the missed boil/simmer lookup and the withheld habitual can of paste. The reader exposed 43 actions and 45 lines, with 258 desktop and 36 sampled mobile frame callbacks. Tamil and Hindi searches on the actual collection located the same line in the Maldivian eggplant recording. Both answers cited the original English measurement. No automatic translation.

## Offline type

System Chromium displayed one identical glyph for six Tamil and Hindi test characters. The bundled fonts rendered six distinct shapes on the same offline device. This checks missing glyphs. Native-speaker review of typography and language is outstanding.

Unmodified variable TTF files from [Google Fonts Tamil](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notosanstamil) and [Devanagari](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notosansdevanagari). Copyright 2022 The Noto Project Authors. Each family remains under SIL Open Font License 1.1. The [notices](../../../frontend/src/books/fonts) preserve both texts with trailing spaces removed. The standalone reader embeds them under **Font credits and licenses**. No system fonts were copied. The [bundler](../../../scripts/library.mjs) checks all four asset hashes. The reader allows only embedded font data. No external requests were made.

Run `make operation-test indic-probes library-language-test` with local tooling. Use `make library-score indic-browser library-development-check draft-check` with authorized sources and the saved private development draft. No decoder rerun is needed.
