# Find the measurement without rewriting the line

## Development protocol

The [protected trial](../rc2/report.md) recovered one of nine registered measure phrases. [Searching the existing English decodes](retrieval.md) found six literally and nine with digit equivalence. These findings are known. This follow-up measures access to source passages, separately from the authority to assign an ingredient value. All labels are provisional and known to the developer.

* Use all 45 original speech lines and the nine registered phrases from 41 operations on the same three [development sources](../rc2/protocol.md). No inference, labeling changes or data from reserved sources. No promotion based on these results.
* Compare the protected count, the original conservative parser on every unmerged speech line, and a local source finder on all lines. In the last two conditions count exact matches one to one. A hit must belong to an overlapping reference interval or be within two seconds of its speech start. Require either full verbatim phrase match after whitespace and case normalization, or report separately with digit/English number equivalence. No conversions in display. Count extra hits and misses. Report the conditional or ranged case even if it fails.
* Keep the exact contiguous text with its parent utterance and time. Keep qualifiers and alternatives intact. A numeric range or article is never a precise quantity. Do not collapse conditions, translate, create a new cue, associate a number with an ingredient, or change the existing support rules. Reject fragments of unsupported compounds, scripted instructions and ambiguous count or unit contexts. Keep literal transcript search available on failures.
* Accept for private navigation only if digit-equivalent coverage increases over the all-lines control, every hit points to a complete literal phrase, no provisional precision loss occurs, adversarial cases preserve qualifiers or decline to highlight, and the UI plays the unchanged parent including non-cue lines. Keep the old references and report denominator limitations. The 95% goals still require independent measurement. No modification to a public lesson or its scores.

## Results on the three development excerpts

[Full per-line pointers](measures.json) · [Scorer](../../../scripts/product/phrases.py) · [Execution](../../../evidence/f1282ce4f053c5316b520201fdb2991a206e869b35e9c23a2f6fc6e5759c0115.txt) · [Browser test](../../../evidence/ffbc0813ccea059374cacf333872a2064ad2d745a5925104a28670050b6366ee.txt)

| Source of the count | Literal hits / outputs | Literal hits / 9 references | Digit-equivalent hits / outputs | Digit-equivalent hits / 9 |
| --- | --- | --- | --- | --- |
| All lines, original grammar | 1/4 | 1/9 | 4/4 | 4/9 |
| All lines, source finder | 6/9 | 6/9 | 9/9 | 9/9 |

Both conditions used 45 unmerged transcript lines, 41 provisional operations and one-to-one matching. Three mismatches in each literal column reflect digit spelling. The all-lines control found 0/3, 4/4 and 0/2 after spelling normalization. The finder located 3/3, 4/4 and 2/2. Three of its lines needed context under the conservative rule. Neither condition measures ingredient association or what a person actually said beyond ASR. The original cue-constrained study's 1/9 count still stands.

**Decision** · Accept the [finder](../../../frontend/src/phrases.ts) for private source navigation. Play the complete line and keep it readable even when the user asks to see amounts. A range, condition or negation suppresses automatic phrase highlighting for that line. The finder never writes a numeric field, changes a cue or resolves an unknown. Use the full text for approximate or split phrases. The groups are small, the developer knew the references and the same phrases informed design. The counts support a development check only.

In the licensed development job, a Chromium test played all three matching lines at their stored start times, including an uncued line, checked exact transcript text, combined the filter with an empty search result and restored all lines. Tested by keyboard at 320 and 1366 pixels. `make product-phrases` requires the private development transcripts and runs the actual browser function using Node 24. `make product-owner-browser` uses an isolated copy of the development job. Neither command invokes a model.
