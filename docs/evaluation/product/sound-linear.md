# Different-recordist sound probe

**Keep automatic labels disabled.** Adding a supervised rule to the direct model found 41/57 published positives instead of 23/57, with seven new false positives. Preserving all previous hits did not preserve accuracy. An additional frame of analysis cannot turn a whole-clip annotation into sound timing evidence.

[Protocol frozen at ca87675](sound-linear-protocol.md) · [Original study and rights](acoustic-results.md) · [Separation and weighting tests](../../../evidence/bace10309dfb5a607114af4723966d5b9b076d42cc84a5eb0cc4ac6038932b24.txt) · [Offline execution](../../../evidence/7899b004aeb458745987de72cf1ce929764c18f5bef3b2dc93344844070d391d.txt) · [All 156 files, group exclusions, counts, errors and intervals](sound-linear-scores.json)

| Policy | Precision | Recall | F1 | 95% F1 interval | Lost positive / added false vs direct |
|---|---|---|---|---|---|
| Direct | 23/27 | 23/57 | 46/84 | .394–.680 | 0 / 0 |
| Neighbors or direct | 39/49 | 39/57 | 78/106 | .622–.840 | 0 / 6 |
| Linear | 30/39 | 30/57 | 60/96 | .491–.748 | 11 / 7 |
| Linear or direct | 41/52 | 41/57 | 82/109 | .652–.842 | 0 / 7 |
| Squared | 32/43 | 32/57 | 64/100 | .512–.759 | 9 / 8 |
| Squared or direct | 41/53 | 41/57 | 82/110 | .640–.836 | 0 / 8 |

The same 156 development sounds appear in each comparison. The rows pool frying and boiling only. Linear or direct found 17/23 frying with four false positives and 24/34 boiling with seven. Four of 84 comparison files raised an alarm for either event. The collection-only chopping labels reached 4/16 hits with two extra predictions under the same rule. No individual method passed the predeclared gates. The resampling intervals hold the fitted predictions fixed. They cannot estimate transfer to new domains.

`make sound-linear-test` checks that each scored recordist is excluded and an entire duplicated provider keeps its weight. `make sound-linear` used the verified development cache with no model calls, 8.415 s wall, 1.049 worker and 8.157 child CPU seconds and 150,716 KiB peak RSS. Keep all four variants experimental. No further fitting on this pool.
