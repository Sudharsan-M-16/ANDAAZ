# Timing sounds across short gaps

**Decision** · Keep the [listening tool](listen-protocol.md). Class-specific timing improved event F1 from 5.73% to 24.49% on the same 92 synthetic mixtures, far below 90%. It raised alarms for 75 of 258 absent class and recording pairs. No automatic sound claims qualify.

[Protocol](continuity-protocol.md) · [Input digests](continuity-lock.json) · [All choices, intervals and matches](continuity-scores.json) · [Earlier study and provenance](kitchen.md)

All 144 released references count, including short dish sounds and full-length frying. Hits require maximum one-to-one same-class assignment at intersection over union ≥0.50. The interval is the descriptive 95% mixture bootstrap from the original study with predictions held fixed.

| Decoder | Hits / predictions | Precision | Recall | F1 | Interval | Absent alarms | Gained / lost vs learned |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original direct | 8/55 | 14.55% | 5.56% | 8.04% | 3.16–13.46% | 11 | 4 / 8 |
| Original learned | 12/275 | 4.36% | 8.33% | 5.73% | 2.89–9.00% | 43 | 0 / 0 |
| Continuity | 28/110 | 25.45% | 19.44% | 22.05% | 15.49–29.23% | 34 | 16 / 0 |
| Fixed, finer acoustic features | 33/152 | 21.71% | 22.92% | 22.30% | 16.27–28.68% | 51 | 22 / 1 |
| Primary, per class | 42/199 | 21.11% | 29.17% | 24.49% | 18.40–30.95% | 75 | 33 / 3 |

| Decoder | Frying /14 | Dishes /77 | Blender /28 | Water /25 | Matched median start / end error (ms) | Hits on separate boundary test /144 |
|---|---:|---:|---:|---:|---:|---:|
| Direct | 4 | 1 | 0 | 3 | 419 / 9.5 | 1 |
| Learned | 4 | 2 | 2 | 4 | 223.5 / 316.5 | 3 |
| Continuity | 8 | 3 | 9 | 8 | 152 / 45.5 | 16 |
| Fixed | 8 | 6 | 9 | 10 | 200 / 130 | 16 |
| Primary | 7 | 15 | 12 | 8 | 170 / 80 | 24 |

Continuity preserved every prior learned hit and cut 165 intervals, including nine fewer absent alarms. Both the operating point and the penalty changed. Adding spectral features, projecting the hidden representation and changing the time grid together lost one previous learned hit. Calibrating separately improved dish recovery but produced 157 unmatched predictions overall and missed 102 events. The primary policy gained 36 hits against direct and lost two. It raised 67 new absent alarms against that control. All alternatives failed the release criteria.

The boundary test uses 200 ms onset tolerance and the larger of 200 ms and 20% duration at offset. Error medians cover matched events only. Inner training sets excluded both the outer query's and validation recording's source, contributor and background neighbors. This yielded 6,926 validation pairs and 2,715 distinct fits, with at least 28 training mixtures per fit. Prior inspection, shared sources between test mixtures, possible pretraining overlap and synthetic boundaries limit generalization. A future comparison should separately test sound presence before placing boundaries. A held-out narrated kitchen evaluation still requires independent labels.

## Reproduction

[17 tests and registration](../../../evidence/8bcf3bd64bddcb095c787bba75ee65474b7ec5a99f052b23e8dea2efa6373811.txt) at `8c924b9` bound the feature bytes and code. Run `make continuity-replay` with the frozen local cache. The [first reconstruction](../../../evidence/363a37d8267ecfd9f450e1ffbdf5fa26f14d0ac8bc958879a2d346386d360204.txt) took 33.970 s wall, 29.060 s process CPU, 5.667 s child CPU and 302,352 KiB peak parent RSS. The [second](../../../evidence/5fa8ce5b8fecb18495ace0e86fd0899e5be780b4fc0bb0ee73216ac87f4f88fd.txt) took 33.775 s wall. Both reproduced the direct and learned controls and SHA-256 `69723b0542eb18f2fe3098234d9a71ebdc008d8b44bae06eb61267951a28bd96`. Zero new model calls, uploads, holdout use or additional expenditure.
