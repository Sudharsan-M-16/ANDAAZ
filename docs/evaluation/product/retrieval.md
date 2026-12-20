# Retrieving missed speech without inventing steps

Protocol before scoring · 18 December 2026. Development only. The developer saw the English speech and the reference categories while designing the index. This experiment measures navigation, separately from a model's authority to assert a step. No additional captions, measurements, model calls, or manual labels in this test.

1. Check the three existing English decodes and every provisional row against the [development freeze](../rc2/protocol.md). Do not access reserved recordings. Count clipped multiset token overlap inside each reference window widened by two seconds. Exact measures are contiguous word sequences after case, whitespace and punctuation normalization. Report digit/number-word equivalence separately. The abbreviated references cannot support a word error rate. Keep hedges and conditional wording. No conversions for display.
2. Retain all 41 rows including the ten without targets. Use the unchanged greedy one-to-one matcher. Count unmatched pointers. Add a stricter diagnostic that also requires the literal anchor term in the matched reference quote. Inspect wrong matches. Do not count a time coincidence as a complete instruction. Compare first nine and full free search, plus an ablation with source-segment timing only. Require preserved exact term, clock and parent utterance for every hit. One reference can earn at most one hit. Unsupported instructions, quantities or observations must never be introduced by the index.
3. Compare on identical matched speech, without selecting a frame by hand. Anchor at the verified word clock. Stop the search interval at the next anchor, or four seconds after the word begins, whichever comes first, keeping at least the whole word and a half second where possible. Keep all times inside the excerpt. For protected cues use the original speech interval and paired original candidates. Compare three uniform temporal bins, three wider bins (one second before speech through two seconds after), and three motion-sensitive picks within that same extended interval. Also test six samples with and without motion. Keep the original candidate identities untouched. Use decoded 125 ms ticks only. Archive the actual times and costs per case. Report exact and ±2 s oracle candidate recall for all visible and matched visible. A wider window can retrieve another action and confers no permission to move a model's original choice.
4. Retain only source navigation if it recovers additional literal matches without false claims. Sampling will stay experimental pending a semantic alignment trial. Do not increase deployed model budgets or change the release for a proxy score. Performance targets and original acceptance rules remain unchanged.

## Results at 7f633e0

[All records](retrieval.json) · [offline execution](../../../evidence/ede08db5bc6cc42a04217ac427b6acffc8e248a64503c942f7c747ce7bce86c7.txt) · [scorer](../../../scripts/product/speech.py)

45 unmerged ASR lines, 645 words. Two empty word intervals and one beginning outside its line were excluded as precision anchors. The single line longer than 12 s yielded three pointers. 402/408 reference tokens appeared with multiplicity in the comparison windows and 34/41 short quotes matched contiguously. Six of nine complete measures matched literally, nine with digit equivalence. This is source availability only. The protected pipeline recovered 1/9 as claims. Keep source phrases intact, including ranges and negatives.

| Search variant | Temporal pairs | Literal pairs / pointers | Literal pairs / references | Literal F1 | Unmatched pointers |
| --- | --- | --- | --- | --- | --- |
| Parent segment clock | 38 | 34/51 | 34/41 | 68/92 | 13 |
| First nine anchors per recording | 23 | 23/27 | 23/41 | 46/68 | 4 |
| Exact word clock | 39 | 37/51 | 37/41 | 74/92 | 12 |

The word-clock temporal precision, recall and F1 are 39/51, 39/41 and 78/92. These are navigation proxies. The 17/41 protected instructions and their actual selections are a separate task. Two timing assignments confused adjacent actions in the noodles recording. Other errors included repetitions, brand names and ordinary nouns which can be verbs. The two misses were a description of rinsed food and a negative instruction. Full text stays available. Require the source line for context and keep every label neutral.

| Speech set | Original three | Inside three | Wide three | Motion three | Wide six | Motion six |
| --- | --- | --- | --- | --- | --- | --- |
| Protected, exact out of 16 | 14 | 13 | 15 | 13 | 16 | 16 |
| Protected, ±2 s out of 16 | 15 | 16 | 16 | 16 | 16 | 16 |
| Index, exact out of 31 | — | 22 | 25 | 23 | 27 | 27 |
| Index, ±2 s out of 31 | — | 27 | 29 | 29 | 30 | 30 |

For the protected set every numerator also has the broader denominator 31 if missed visible references are included. For both six-picture index variants only 26/31 also matched the anchor word. Bin centers use the earlier tick on ties. Motion uses the maximum absolute pixel difference from the previous 64×36 grey preview in each bin. Verified 2,104 decoded ticks. The motion proxy gained no overall recall over uniform bins. Median change in scene brightness would not establish any culinary condition. Python peak RSS 67,632 KiB, maximum child RSS 61,828 KiB, decode and difference 12,320 ms, three diagnostics including search 3.02 ms. One local pass, no inference.

## Follow-up paired window trial

Before invoking a new model on these pictures, the developer marked the [actual 51 images](window.json) in source order using the earlier [provisional rubric](protocol.md), preserving identical image judgments within the same cue. Only picture times change. Keep the exact 17 quotes, three JPEGs each, the reviewed 4B property model plus the single-photo check, and compare with the same nearest control. Attempt at most one SDK turn per stage. No new holdout. Compare relevance, whole-phrase support, useful yield, abstention and timings. Do not promote a window that reduces supported yield, harms exact timing, or violates the original contract that a released picture must be inside the utterance. The six-picture experiment is an oracle bound only. No six-image deployment or public export.

**Decision after inference · reject wider selection.** [All cases](window-results.json) · [fresh calls](../../../evidence/53bef554de4ce54e4c3670a7d82a1ffee0769009281ba91775683dacc53e12a4.txt) · [offline replay](../../../evidence/ad8c07dd71f5a2ae48a0f4977f4e5f7238330560d77671fc338cc04ddc3b30a4.txt). Protocol and grades at `8bfa62c`. Use `make product-window-prepare` and `make product-window-check` with retained private evidence. Only `make product-window` allows fresh turns. 17 selection turns plus 15 checks, 32/32 successful, 76,090 input and 438 output tokens, 54,427 ms in the SDK and 1,972 ms median. All were local and tool-free.

| Word window on the same 17 requests | Exact / 16 | ±2 s / 16 | Relevant | Supported captions | Useful and exact / 31 |
| --- | --- | --- | --- | --- | --- |
| Nearest, wider window | 10 | 14 | 10/17 | — | — |
| Original 4B property, checked | 11 | 13 | 11/14 | 7/10 | 6 |
| Wider 4B property, before check | 12 | 14 | 11/15 | 8/15 | 5 |
| Wider 4B property, checked | 12 | 14 | 11/15 | 7/10 | 5 |

Two abstentions including one hidden action. Only 1/10 hidden references recovered, 1/2 abstentions on a hidden reference. The second check removed four unsupported and one supported caption. Six of 15 wider picks fell outside the quoted interval, including water at 52,125 ms. The product contract forbids substituting them. The apparent extra exact match comes with worse useful exact yield. This is a development ablation after seeing the timing oracle.

## Word boundary regression · 19 December

A split ASR word could produce an invalid timestamp shortcut. A token such as “Stir” followed immediately by “ring” passed a left boundary check. With no full occurrence of “Stir”, the private browser rejected the index. When a later true occurrence existed, deduplication could leave the earlier fragment's clock. These were constructed regression cases, outside the research counts.

Require a right boundary in the exact reassembled line. Standalone closing punctuation is allowed. Keep complete words and their original clocks. [Seven previously failing cases](../../../evidence/544d801d3d25ca75347ce8346d77e88a7e75774b8a45bc1a99ca0509fd9c3b6b.txt) · [17 targeted passes](../../../evidence/70e2fde983e6c77304072a431785ef41f35c169a1796879290ccec488c8f8911.txt) · [unchanged development retrieval, four saved live decisions, 12 markers and two browser widths](../../../evidence/d5e0f0b07aa45ed260d639aa7122b8294dcd93eedec3695436ed654d230483b2.txt). No new inference. A pre-fix private job containing a bad hit fails closed on newer validation. Keep the old job intact and review before a separate rebuild. No older job was rewritten.

The failing console printed its host home path. The linked version replaces that prefix and trims trailing spaces. Original bytes, SHA-256 996c10653b1f8ab59347e2c3d4dc60c878261a79aa755f9e8401ac6707f1c3b7, and the private command log are retained under `artifacts/product/split-raw/`. Committed history is unchanged.
