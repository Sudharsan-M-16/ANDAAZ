# A guide follows one source

Open **Recipe guide** inside a private recording. Read the full excerpt, jump to a phrase, or select **Ingredients mentioned** to see where each term occurs. Choosing a line opens its beginning. Choosing a highlighted action opens the exact timed word. **Follow along** on a line without an indexed action walks the transcript from there. Choosing a timeline marker returns to action navigation with the original pre-roll.

A guide keeps all utterances, including negative, conditional and earlier references. It cannot supply missing steps. Ingredient names are search keys. A single amount requires a single occurrence and either an unambiguous measured phrase or a separate owner confirmation. Ambiguous, repeated, conflicting and withdrawn amounts stay unresolved. Local measurements remain visible on their own lines. No totals, substitutions, serving sizes or unspoken advice are generated.

The private `recording-guide-1` JSON adds source-level ingredient groups, exact action references and a transcript digest to the existing line export. Citations use Unicode code points with exclusive ends and proxy milliseconds. The guide carries current owner annotations and their revision references. The private history stays with the original job. Print and JSON include all lines even after filtering. Keep exports on approved devices.

## Development evidence

| Recording | Timed lines | Action words | Distinct ingredient terms | Occurrences | Single amounts |
|---|---:|---:|---:|---:|---:|
| Pasta sauce | 5 | 11 | 12 | 15 | 0 |
| Maldivian eggplant curry | 18 | 15 | 17 | 21 | 1 |
| Shirataki noodles | 22 | 17 | 5 | 10 | 0 |

[Replay and export](../../evidence/747c25e5fbedae2a99e6912fd644914de9a803c253a6254b4b9a8323dc85dd14.txt) at 360 and 1280 px reproduced identical JSON per source. Each width checked all 45 line jumps, 43 word jumps and 43 distinct ingredient-line jumps, PDF creation and axe. These are navigation and integrity checks on the recorded transcript. They do not establish ingredient recall or recipe completeness.

[Player compatibility](../../evidence/5b1073a1b0232c3bb537385a3a1dde77b2608f80cf4b503161bac55a61ae74e2.txt) includes the exact noodles continuation and marker pagination. A stale test expected a version 1 export even with a split qualifier. The check now binds exported context to the original catalog and requires the specific continuation. Fixed the transcript tab staying on the wrong page after selecting an action. [Unit tests](../../evidence/f91f40b3075fe95b8988b15980526cac57d3d426f9671e1fdb4b5b0fd9cdaada.txt) cover qualifiers, decisions, multiple amounts, scope and changed references.
