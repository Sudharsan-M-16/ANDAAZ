# Keeping a split action in context

**Accept the combined rule for private source navigation.** Keep the established ASR route. All nine [development controls](anchor-transfer.md) replayed exactly. The two changes each recovered three missing pointers across correlated decodes, six together. Each kept every existing match and candidate position with no new unmatched pointer. These are the same three English recordings throughout. Labels are provisional and AI-assisted. These results measure speech pointers, with no independent evidence of generalization.

[Protocol](link-protocol.md) · [Every case and ablation](link-scores.json) · [Replay](../../../evidence/6b2b7d9b584884bc2b7dc1ee0b753f78d3ec9b9a5062eadc482b830bdf646e7f.txt) · [Regression tests](../../../evidence/b177b83f8fd1f6e7881562afb176f22c3fc162833e0c4f2c7259bdc8fac54b6d.txt) · [Browser](../../../evidence/f332f09539a6212653643d6cac9cd3741be890ddf915de7f820c1de17c6ed446.txt)

| Decoder | Pasta hits / proposed | Eggplant | Noodles | Precision before → after | Recall before → after | F1 before → after |
|---|---|---|---|---|---|---|
| small.en | 10/11 | 15/15 | 16/17 | 41/43 → 41/43 | 41/41 → 41/41 | 82/84 → 82/84 |
| small | 10/10 | 15/16 | 16/19 | 40/44 → 41/45 | 40/41 → 41/41 | 80/85 → 82/86 |
| large-v3 | 10/10 | 15/15 | 16/17 | 36/37 → 41/42 | 36/41 → 41/41 | 72/78 → 82/83 |

Within-line restarts recovered one pasta pointer on both alternative decoders and one noodle pointer on large-v3. Adjacent speech recovered three additional noodle pointers on large-v3. A preceding qualifier like “you don't have to” remains visible and replayable. The reader displays qualified mentions and refuses unsupported amounts. The browser checked the actual noodle decode at 360 and 1280 px, including replay, JSON and paired citations.

| Decoder | Timed relevant /31 | Activity relevant /31 | Both with manual neighbors /31 | Hidden speech located /10 |
|---|---|---|---|---|
| small.en | 20 → 20 | 22 → 22 | 24 → 24 | 10 → 10 |
| small | 19 → 19 | 22 → 22 | 24 → 24 | 9 → 10 |
| large-v3 | 19 → 20 | 20 → 21 | 23 → 24 | 6 → 10 |

Only one extra visible reference became reachable, in noodles. All other gains were references without a visible target. Seven targets remain unavailable even with manual neighbors. Relevant means a previously graded, exact in-interval position was available to inspect. An accurate description is a separate task.

Run `make link-test`, `make link-score` and `make link-reader-check` using the archived development inputs. No new inference. Replay took 9.411 s wall time, 4.510 s worker and 8.813 s child CPU. Peak RSS was 82,280 KiB for the worker and 79,528 KiB for the largest child. The [original decode costs](anchor-transfer.md) are separate.
