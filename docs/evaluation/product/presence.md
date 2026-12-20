# Does checking for the sound first improve its timing?

**Keep manual listening.** The primary filter removed 30 of 75 absent-class alarms on the 92 synthetic training mixtures, but it also removed five correct matches. A fixed threshold removed 50 alarms and nine matches. Neither qualifies for use. These filters can only suppress proposals. They cannot recover an event the timing model missed.

[Design](presence-protocol.md) · [Prior timing trial and released annotations](continuity.md) · [Input hashes](presence-inputs.json) · [All scores, assignments, proposals and losses](presence-results.json)

## Hearing the sound anywhere

There are 110 positive and 258 absent recording and class pairs. Only presence counts here. A pair can contain multiple separate sounds of the same class.

| Method | Hits | False alarms | Misses | Presence F1 |
|---|---:|---:|---:|---:|
| Any prior timed proposal | 74 | 75 | 36 | 57.14% |
| Fixed threshold, before checking times | 58 | 32 | 52 | 58.00% |
| Primary threshold, before checking times | 74 | 86 | 36 | 54.81% |

Of the 86 primary presence alarms, 42 were for blender. The fixed rule eliminated most of those, but missed 21 of 27 recordings with blender. Selecting a threshold for occurrence F1 did little to distinguish short events from confusable background.

## Timing after applying the filter

| Method | Hits / proposals | Precision | Recall | Event F1 | 95% interval | Absent alarms | Gains / losses vs direct |
|---|---:|---:|---:|---:|---:|---:|---:|
| Per-class timing | 42/199 | 21.11% | 29.17% | 24.49% | 18.40–30.95% | 75 | 36 / 2 |
| Fixed | 33/108 | 30.56% | 22.92% | 26.19% | 18.52–33.77% | 25 | 28 / 3 |
| Primary | 37/148 | 25.00% | 25.69% | 25.34% | 18.30–32.35% | 45 | 31 / 2 |

| Method | Frying /14 | Dishes /77 | Blender /28 | Water /25 | Median start / end error (ms) | Boundary matches /144 |
|---|---:|---:|---:|---:|---:|---:|
| Per-class timing | 7 | 15 | 12 | 8 | 170 / 80 | 24 |
| Fixed | 7 | 14 | 6 | 6 | 194 / 63 | 19 |
| Primary | 6 | 15 | 9 | 7 | 191 / 85 | 20 |

Each of the 144 references counts. The same one-to-one assignments at IoU ≥0.5, matched-only timing error and separate boundary tolerance apply. The 2,000 mixture resamples describe these synthetic data. The two gates raised respectively 19 and 37 absent alarms additional to direct. Both miss the 90% event F1 goal. A further trial would need better localization of brief transients, particularly dishes, before applying a recording-level veto. No claims about real kitchens follow.

## Audit

[23 tests and registration](../../../evidence/ed75dec5551903dee39c9e035c0b902f40d4f40d461000ce9de87a03662c215b.txt) at `31a003d`. [First score](../../../evidence/ee9b0c3556a7ad6d596221fc9ab64378618d2d94f955497ea6c09b4a8477a13a.txt) and [offline replay](../../../evidence/fb4027c0d8c55e469cd98022165537f55ee5ec9ac0abae6300b9731d77c6fc9e.txt) took 6.766 s and 6.790 s and returned SHA-256 `505b7379b7b5d6dda0e7fa107f4bb1ea0d4de37b6c8fe2e33d41a20005d32668`. Use `make presence-replay` with the registered local features. For each of the 6,926 query and validation pairs the training digest covers the ordered intersection of the two published outer training lists. The classifier used no new audio, recognizer calls, cloud requests or sealed inputs.
