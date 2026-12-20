# Search for an action inside a longer transcript line

**Decision** · Offer short passages for explicit related-line searches. Keep exact matches first, the entire source line available and the older whole-line method accessible. Every method suggested an unrelated passage for 12/12 absent controls. Keep suggestions separate from answers, citations and extracted facts.

Use `make passages-current`, `make passages-reviewed` or `make passages-collection` on approved local sources. Follow the [private search instructions](../../decisions/0018-related-navigation.md). Enter 0 to search all recordings. A suggested line can be irrelevant. The experiment uses only the three development recordings. No inference on reserved media, no external model service or added cost.

## Results

[Plan](passages-protocol.md) · [Frozen split](passages-freeze.json) · [All lists and failures](passages-results.json) · [Run](../../../evidence/d20d9b160423e40257f7e03f963364bc17b6455fb63d7a0657670cb832226dcb.txt) · [Replay](../../../evidence/980d8ae53c6240195d4e32c7a143777df13a43accd4e30bf718b8753211a0bf2.txt)

| Policy | Archive top 5 /60 | First /60 | Single top 5 /60 | Prior archive /56 | Prior single /56 | Change in archive recall, grouped 95% interval |
|---|---:|---:|---:|---:|---:|---:|
| [Earlier ordered fill](meaning.md) | 28 | 12 | 46 | 53 | 55 | reference |
| Symmetric whole | 37 | 22 | 51 | 53 | 55 | 0 to +30 pp |
| **Short passages** | **45** | **26** | **53** | **53** | **55** | **+13.33 to +43.33 pp** |
| Adjusted | 44 | 19 | 49 | 53 | 55 | +13.33 to +40 pp |
| Combined | 41 | 20 | 53 | 53 | 55 | +10 to +33.33 pp |

Short passages recovered 18 archive targets and displaced Q10-ta, a net gain of 17 (+28.33 percentage points). Single-recording lookup gained eight and lost Q10-ta-en. No earlier concept prefix changed. Across the archive, English held at 12/15, Hindi went from 6 to 13, Tamil from 3 to 8 and mixed Tamil-English from 7 to 12. Pasta, eggplant and noodles improved from 6, 12 and 10 hits to 17, 13 and 15 respectively. At least 59/60 are needed for 98%. The observed 75% falls short by 23 points.

The 60 paraphrases share 15 known intents. The paired bootstrap resampled intents. These are developer AI judgments about 45 English ASR lines. The intervals describe those intents and omit uncertainty from policy selection, author bias and transcription errors. They cannot establish performance on unseen recordings or genuine code-switched audio.

## Reproduction and limitations

The CPU run checked all 196 previous rankings from cache before encoding 242 distinct passages in 31 new batches. Model initialization took 1.923 s and indexing took 0.976 s. Warm p95 of 5.191 ms combines saved single-query encoding durations with fresh scoring of all four alternatives in the applicable scopes. It excludes lexical lookup, process startup, permission checks and reader interaction. Wall 3.136 s, process CPU 7.293 s, peak RSS 1,476,264 KiB. The freeze used basenames, so the two files named `passages.py` share a key. It binds the ranking code only. The [product check](../../../scripts/product/related_check.py) additionally pins the driver and output after the trial. The plan and ranking inputs remain unchanged.

`make passages-replay` uses saved vectors only. [Unit tests](../../../evidence/8b92a588e81fa24a2a7e7207aee144cf61cbf087e824847c5d1434642b9d3322.txt) check bounds, missing spans, scope, lexical priority and permission handling. [Product verification](../../../evidence/7aa582ab08821755d6a00316bd951e0c60deae9ea983581cac468b64c683a333.txt) reproduced 196/196 lists using the shipping index and cached vectors. Five actual searches gave five expected source codes. Offline Chromium at 360 and 1280 px showed 25/25 expected quotes and sought to all five first positions at each width, returned keyboard focus, rejected a foreign code and passed the scoped axe checks. `make passages-ui-replay` uses cached vectors and codes. `make passages-check` repeats the five local CLI probes.
