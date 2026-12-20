# Action pointers across speech decoders

The same timed word can disappear from the index after an ASR boundary change. All six missed pointers across the alternatives still had a matching spoken-term token with a positive time overlap. The next intervention is clause detection and adjacent speech context. **Keep the original decoder on its verified route.**

[Predeclared matcher](anchor-transfer-protocol.md) · [Every proposal, target, timestamp, loss and receipt](anchor-transfer.json) · [Offline run](../../../evidence/670cd422f64a006c83e068b47d3a77af3124736e9a3049822e67d83bb5eef7c8.txt) · [Regression tests](../../../evidence/8de41309a4bccaefca5a254982e4a310501b6a7ad6b4bb03cb74d63f7d7ca5b5.txt)

All three use identical development excerpts with provisional AI-assisted reference groups created from the English-specific output. The projected matcher recovered every original pairing, which does not remove the control's vocabulary advantage. These are pointers into speech. No estimates of WER or visual selection accuracy follow. The separate [import trial](../../dictation.md) used a slightly longer pasta proxy and a different ASR configuration with VAD. Its missed term was different.

| Model | Pasta matches / proposals | Eggplant | Noodles | Precision | Recall | F1 | Hidden located |
|---|---|---|---|---|---|---|---|
| small.en | 10/11 | 15/15 | 16/17 | 41/43 | 41/41 | 82/84 | 10/10 |
| small | 9/9 | 15/16 | 16/19 | 40/44 | 40/41 | 80/85 | 9/10 |
| large-v3 | 9/9 | 15/15 | 12/13 | 36/37 | 36/41 | 72/78 | 6/10 |

| Model | Six timed positions, exact / near / relevant | Six activity positions | Both with nearby frames | Recorded ASR seconds |
|---|---|---|---|---|
| small.en | 28 / 31 / 20 | 29 / 31 / 22 | 31 / 31 / 24 | 30.072 |
| small | 26 / 31 / 19 | 29 / 31 / 22 | 31 / 31 / 24 | 32.838 |
| large-v3 | 25 / 30 / 19 | 29 / 30 / 20 | 30 / 30 / 23 | 167.236 |

Every visual denominator is 31. Near includes exact, within two seconds. Relevant requires a single exact frame with the prior positive grade. The wider replay mode requires extra manual inspection. Six timed candidates had relevant hits on pasta, eggplant and noodles of 4/7, 12/14, 4/10 for small.en, 3/7, 12/14, 4/10 for small, and 5/7, 11/14, 3/10 for large-v3. Both alternatives lost prior successes. Timers differ in initialization costs. No new inference. The three clips are the sampling units and are insufficient for population estimates.
