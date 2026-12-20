# Where useful visual evidence is lost

**Twelve of the 31 visible instructions had a candidate that was both on time and relevant to the supplied utterance.** A different selector limited to those photos cannot recover the other 19. The next study should first address how an instruction gets into the working set and which frames accompany it.

This is a post hoc diagnosis of the [three development recordings](../rc2/development.json), with provisional AI-assisted labels. No predictions, regrading or threshold changes. [All 41 rows and eight policies](losses.json) · [offline recount](../../../evidence/e25c8a98ed384237569cd93868c39ec98b468e763d78eeb2dacea3b0b8ccde3b.txt) · [tests](../../../evidence/7910c4bc2f96d85dac2302aa9be0ebcc503449d857d4a908140cf5d9d7e2319c.txt).

## Which inputs can a selector use?

| Development source | All actions | At most nine cards | Visible actions | Visible detected | An exact photo | The same photo is relevant |
| --- | --- | --- | --- | --- | --- | --- |
| Pasta | 10 | 9 | 7 | 3 | 3 | 3 |
| Eggplant | 15 | 9 | 14 | 9 | 9 | 8 |
| Noodles | 16 | 9 | 10 | 4 | 2 | 1 |
| Total | 41 | 27 | 31 | 16 | 14 | 12 |

The current [nine-card bound](../../../src/andaaz/evidence.py) and one-to-one matching permit at most 27/41 instruction matches across these three clips. Even a perfect detector operating within those limits cannot reach 39/41, the minimum to meet 95%. This ceiling is a separate constraint. It does not mean the cap caused all 24 misses. Keep the limit on inference work. Let a learner find the original line even when it has no card. The [word lookup experiment](retrieval.md) found a literal anchor on 37/41 at the cost of 51 pointers. An anchor is weaker than a correctly extracted instruction.

[Two noodle windows](../rc2/timing.md) missed the target on the allowed sampling clock. Another two requests, eggplant index 8 and noodles index 3, each contained a photo inside a reference interval with no relevant photo at that time. A half-open interval excludes its end. A time match and a relevance judgment on different photos cannot count as joint success. Relevance concerns the full supplied utterance, which can contain other actions. This is a sample-specific limit on the existing detector and three photos, not a general limit on visual inference.

## What happens on the twelve possible cases?

| Selector | Exact, relevant choice | Different choice | Abstained | Unsupported phrase on that choice | Withheld wording on that choice | Useful, exact, supported / all visible |
| --- | --- | --- | --- | --- | --- | --- |
| First image | 9 | 3 | 0 | N/A | N/A | N/A |
| Nearest time | 8 | 4 | 0 | N/A | N/A | N/A |
| Original vocabulary, 4B | 9 | 1 | 2 | 7 | 0 | 2/31 |
| Original vocabulary, 8B | 10 | 2 | 0 | 9 | 0 | 1/31 |
| Property, 4B | 10 | 1 | 1 | 4 | 0 | 6/31 |
| Property, 4B checked | 10 | 1 | 1 | 2 | 2 | 6/31 |
| Property, 8B | 9 | 3 | 0 | 2 | 0 | 7/31 |
| Property, 8B checked | 9 | 3 | 0 | 1 | 2 | 6/31 |

The [recount](../../../scripts/product/losses.py) assigns each action its first unmet condition to avoid double-counting losses. The wording columns cover only the exact relevant selections. Always pair them with the [all-prediction error counts](vision.md), which include mistakes on other frames. For example the checked 4B policy retained three unsupported descriptions across all ten displayed, two on exact relevant choices. A text-only method has no visual choices or captions to grade.

All ten hidden instructions remain in the record. Nine received no detected cue. Each model withheld the photo on the one it received. First and nearest still chose a photo for that hidden case. Correct hidden abstention was therefore 1/10 end to end for each model. The wide variation across recordings and correlated decisions preclude a population accuracy or confidence claim.

Run `make product-losses` with the pinned local Python environment. It checks the frozen input hashes and joins by recording, reference, request and ordered photo times. No raw recording, model, account or internet is required.
