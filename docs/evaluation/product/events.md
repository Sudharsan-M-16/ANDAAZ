# From speech into adjacent shots

[Protocol](event-protocol.md) · [All positions and matches](events.json) · [Frame digests](event-frames.json) · [AI-assisted review](event-review.json) · [Case scores](event-scores.json)

Three previously seen English development excerpts, 645 original tokens and 41 provisional operations. Earliest graded word with overlapping speech. A qualified statement still counts as a mention. No model calls. **Speech pointers are not complete instructions.** The earlier 17/41 utterance result has a different matcher.

| Excerpt | First nine matched / proposed | All matched / proposed | References | Three local, exact and relevant | Six fixed | Six adaptive |
|---|---|---|---|---|---|---|
| Pasta | 8/9 | 10/11 | 10 | 3/7 | 5/7 | 4/7 |
| Eggplant | 8/9 | 15/17 | 15 | 11/14 | 12/14 | 12/14 |
| Noodles | 8/9 | 14/16 | 16 | 3/10 | 3/10 | 4/10 |
| Total | 24/27 | 39/44 | 41 | 17/31 | 20/31 | 20/31 |

The complete index preserved every prior pointer and raised recall from 24/41 to 39/41. F1 rose from 48/68 to 78/85. Precision changed from 24/27 to 39/44 with two added false positives. The raw lexical control gave 39/51 precision. Retain pages for navigation, keep separate visual review and the original budget. The index never creates ingredient or motion claims. One word straddling its parent clock is omitted without erasing a valid later marker.

| Policy | Positions / distinct | Reachable / 31 | Exact / 31 | Within 2 s / 31 | Joint / 31 |
|---|---|---|---|---|---|
| First page | 80/80 | 16 | 16 | 19 | 13 |
| All, three local | 131/131 | 22 | 22 | 28 | 17 |
| All, six local | 249/249 | 22 | 22 | 28 | 17 |
| All, fixed | 264/253 | 29 | 26 | 30 | 20 |
| All, adaptive | 264/253 | 31 | 28 | 31 | 20 |

The extensions preserved every exact, tolerant and joint local success. Reject doubling the local density alone. Retain the adaptive window for seeking because all visible targets are reachable and tolerance improved. Its 78 positions outside the parent line are marked separately. Fixed got paste and simmer context where adaptive missed them. Adaptive found the lid and the strainer under water. The same timestamp can serve different operations and is graded separately. Neither wins on image relevance. No inference was run. Ten hidden references remain separate, eight indexed, with no abstention credit. Selection accuracy remains unknown.

Grade all 137 distinct operation/time pairs inside targets, including 11 retained prior judgments. One timestamp appears for two operations, so 136 frames were decoded. Review by the AI developer used the known actions and source pixels. It is subjective, with incomplete visibility and hindsight. A covered pot obscured texture. A broad kitchen view did not show the transfer. A hand at a dial can illustrate an adjustment without establishing temperature. A separate holdout with independent grades is still needed.

[Events](../../../evidence/31f73bfedd595f522236c32038450c2f0dfcae9ae315a8246e32cd6d77a07530.txt) used 49,772 KiB peak process RSS, 561–1,073 µs for discovery per excerpt and 101–243 µs for the adaptive schedule on cached data. Clock checks reuse the prior decoded grid only after rechecking media hashes. [Sheets](../../../evidence/c25e045ca64344cf717f0b0e23895106fdd6f2b60b2347f843f231a7a1b904fa.txt) preserve proxy timestamps with FFmpeg copyts. The initial attempt exposed a 7 ms preroll offset and was rejected. [Score](../../../evidence/80b47a8dc59e4d379303115a1cd8b7bd3cc94f1011cd203e882145c0d6cfa63f.txt) replays offline with `make event-score`. [Tests](../../../evidence/1d88a2ca0e1f1789612cd524cbb5ea192fb57d59abb7bef6b5e829e24deb406b.txt) use `make events-test`. Full reconstruction with authorized local development caches uses `make events event-sheets event-score`. No images or words are exported in the analysis files.
