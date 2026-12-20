# How accurately can a kitchen sound be located?

[Protocol](kitchen-protocol.md) · [Training mixtures and attribution](kitchen-set.json) · [Frozen inputs](kitchen-lock.json) · [Predictions, training exclusions, assignments and scores](kitchen-scores.json)

The best direct detector matched eight of 144 events. The learned method increased the number of matches to twelve, but also returned 263 unmatched intervals. Keep the private listening tool. There is no basis for automatically adding these labels to a recipe.

## Findings

Mixture-level development resampling holds predictions fixed. Some recordings share sources, so these intervals are descriptive. Precision, recall and F1 below require the same class and at least 50% temporal intersection over union under one-to-one matching. The final column counts false alarms among the 258 absent class and recording pairs.

| Method | Hits / proposals | Recall | F1 | 95% interval for F1 | Absent alarms |
|---|---:|---:|---:|---:|---:|
| Direct | 8/55 | 5.56% | 8.04% | 3.16–13.46% | 11 |
| Dense | 5/138 | 3.47% | 3.55% | 0.76–7.01% | 16 |
| Learned, primary | 12/275 | 8.33% | 5.73% | 2.89–9.00% | 43 |
| Union | 14/302 | 9.72% | 6.28% | 3.44–9.72% | 47 |

| Method | Frying / 14 | Dishes / 77 | Blender / 28 | Water / 25 | Gained / lost vs direct | Median absolute start and end errors, matched only | Matches by onset and offset tolerance / 144 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Direct | 4 | 1 | 0 | 3 | 0 / 0 | 419 and 9.5 ms | 1 |
| Dense | 1 | 3 | 0 | 1 | 3 / 6 | 250 and 23 ms | 2 |
| Learned | 4 | 2 | 2 | 4 | 8 / 4 | 223.5 and 316.5 ms | 3 |
| Union | 4 | 4 | 2 | 4 | 10 / 4 | 178.5 and 167.5 ms | 5 |

The onset and offset test allows 200 ms at the start and the larger of 200 ms or 20% of the reference duration at the end. Nine frying events span an entire mixture. Very short dish sounds can be substantially shorter than one 975 ms model window. The separately reported medians condition on different, small sets of matches. They cannot establish accurate boundaries in general.

Ignoring time entirely gives 30/110, 36/110, 52/110 and 62/110 present class pairs detected respectively. The learned arm produced 275 intervals for just 95 positive class and recording pairs. This fragmentation warrants a separate test of temporal continuity. None of these results qualifies under the registered 90% event F1, precision, recall and absent-class controls. The earlier [two-class clip result](sound-linear.md) used different source audio, a different question and no temporal scoring.

## Reproduction

The [registration and tests](../../../evidence/3ac643e058f9891baa4696bfa7506b76d6429b3021c5cb882b0cd0e2080d1639.txt) at `6f4a8b2` bound the resampled audio, source metadata, targets, grouping, runtime and code before dispatch. There were 51–90 eligible training mixtures per query after excluding shared foreground sources, contributors and background files. This protects the development comparison against direct reuse. It does not establish independence from pretraining or real narrated kitchens.

[Local execution](../../../evidence/cec074d848e077b6f1e62ba6af93f282eec16efe62a3e6c44c60a9d5e83f9c82.txt) completed 92/92 serial CPU calls in 6.985 s of model work, 24.858 s total wall, 27.454 s process CPU and 5.645 s child CPU, with a 532,936 KiB peak parent RSS. The [offline replay](../../../evidence/9cee5c79f686543f0d810b6e54f7fba88f59eb95816f31d4a9ca6a7932a9b1af.txt) rebuilt the scores in 17.095 s with zero model calls. Both produced SHA-256 `268466c18c5113fec4012bd82a5292ed1ee7b1b788e4d5202ba3b38f71b6f3da`. Run `make kitchen-replay` with the registered local cache. No holdouts, audio redistribution, paid requests or deployment changes.
