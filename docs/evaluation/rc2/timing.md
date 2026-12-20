# When does a spoken action become visible?

Development only. Three recordings, [41 provisional instructions](development.json), 31 with visual targets. Only the timing comparison is automatic. The [protocol](protocol.md) predates processing. Preserve the earlier [Jollof trial](../report.md) as published. Never run this code on that excerpt.

## Word boundaries

RC1 skips speech lasting over 12 s. The development set includes a 15.24 s line with distinct operations and short, related clauses. An arbitrary cut could detach a negation, range or condition. Partition only when the exact text and all spoken measures round-trip to the same parent, each word has a positive ordered interval and each piece lasts at least one second. Unsafe parents are indivisible. Rejoin an immediate repeated clarification or a broken phrase only with an exact source map, a gap under one second, no new measure and total duration at most 12 s. A missing word or failed constraint retains the parent. The original nine slots remain a hard limit. Parents kept by RC1 take priority in the protected trial. Record spans as zero-based half-open Unicode offsets.

The [first sweep](ablations.csv) and [rows](timing-cases.csv), [second sweep](second-ablations.csv) and [rows](second-timing-cases.csv), [protected sweep](protected-ablations.csv) and [rows](protected-timing-cases.csv) compare the same ASR. Every reference has a row, including misses. Extra predictions have blank reference IDs. Joined rows can have offsets in the space-joined parent stream. [The trial](trial-inputs.json) records exact individual source spans. No extra VLM calls went into the sweeps.

| Change with the original grid | Temporal matches / predictions | Candidate hits / matched visible | What it costs |
| --- | ---: | ---: | --- |
| RC1 | 11/11 | 10/11 | Missed 30 references |
| Sentence boundaries in long lines | 13/13 | 11/12 | Missed short, nonstandard actions |
| Sentence boundaries everywhere | 15/15 | 11/13 | Changes existing actions |
| Also split on actions | 16/16 | 11/14 | Narrows evidence windows |
| Add action vocabulary and split everything | 19/20 | 13/16 | One false positive and displacement at the cap |
| Split missed parents, reserve old slots | 18/18 | 13/15 | Includes an incomplete clause |
| Join incomplete speech in missed parents and remove fragments | 16/16 | 13/15 | Removes an original parent |
| Allow joins and splits everywhere | 18/18 | 13/15 | Changes existing requests |
| Protect every old request from splitting, joining and eviction | 17/17 | 13/16 | One extra timing cue excluded at the cap |

## Sampling and selection

All grids have three decoded samples, on a 125 ms lattice inside speech. RC1 uses one third, two thirds and five sixths rounded down. The center grid uses a rounded middle and inset endpoints. The edges grid uses the first, middle and last valid sample. Replacing the entire grid changed old evidence and the protected nearest-within-two-seconds count fell from 15/16 to 13/16. The trial preserves old requests and the first two probes on new lines. Only the final new probe moves to the last tick. This tests whether an action was shown toward the end of narration. The late probe adds a pasta target at 40.375 s. The model abstains on that one.

| Development comparison | [Original](rc1-results.json) | [Protected + late probe](trial-results.json) |
| --- | ---: | ---: |
| Temporal precision, recall, F1 | 11/11, 11/41, 22/52 | 17/17, 17/41, 34/58 |
| Candidate exact / detected visible | 10/11 | 14/16 |
| Candidate exact / all visible | 10/31 | 14/31 |
| Candidate within two seconds / detected visible | 10/11 | 15/16 |
| Nearest exact, within two seconds | 5/11, 10/11 | 8/16, 15/16 |
| Model exact, within two seconds | 7/11, 9/11 | 10/16, 12/16 |
| Model exact / all selections | 7/10 | 10/13 |
| Correct abstentions / references without a visual target | 0/10 | 1/10 |
| Reference measures recovered, phrase match | 1/9 | 1/9 |
| Measures outside grammar or absent from speech | 0/3 | 0/3 |
| Missing amounts left unknown | 4/11 | 6/11 |
| Verified image references | 33/33 | 51/51 |
| Relevant selections, provisional | 7/10 | 10/13 |
| Fully supported descriptions, provisional | 3/10 | 3/13 |

Both endpoints used the same detector within each three-system comparison. The paired text control cannot select a frame. Its unquoted counts were 0/5 and 0/7, while 3/5 and 5/7 phrases failed the conservative grammar. [Original review](rc1-review.json) and [trial review](trial-review.json) are AI-assisted. The same judgments apply to the 11 unchanged requests. Three new selections reached the target, but none supported every detail in the model description. One hidden action was correctly left unselected and two visible references drew abstentions. All six additions and the original eleven count.

The two missed candidate windows are in the noodle excerpt. One narration ends at 61.420 s before the visible target starts at 62.000 s. The next matched line starts at 64.740 s, only 10 ms before the exclusive 64.750 s target boundary. The first permitted sample is 64.750 s. More samples on that lattice cannot recover either target. Shifting labels or violating the source bounds would invalidate the comparison. Some other matches point to grouped or interrupted speech. A temporal match alone cannot demonstrate that the correct operation was understood.

## Decision

Retain this variant for development. It preserves Mugu and all shared inputs, improves absolute yield and loses conditional coverage. Neither this result nor the three additional semantically weak observations justify release. The next question is whether less specific claims can retain supported facts while withholding misleading detail.

[Timing receipts](../../../evidence/f54620fa69fc011228d437401c3fc329f98385b08fe02a9dbf507f074fec9beb.txt) · [Original Mugu transcript](../../../evidence/6853f6671edad526d3249bc02172a33d194a98dc6b192aee6e007d0a6ac73b39.txt) · [Local execution](../../../evidence/2be6f58b234fd0d0943fa94c2ef7491c12a107abfab6df66c873161afb27e6a8.txt) · [Paired scoring](../../../evidence/73c25a1c3ce48cdcd25c7730ab009fe7328a411957f26371e1cb2b138b5faae0.txt)

The [original](rc1-lock.json) and [trial](trial-lock.json) batch digests bind the raw captures. The latter used six fresh vision and six fresh text turns, reusing eleven verified pairs. It took 37,013 ms across recordings including checks and extraction. The original took 50,046 ms for all fresh calls. Do not read a speedup into different amounts of caching. Both used local Strands Agents and Ollama with zero new metered expense.
