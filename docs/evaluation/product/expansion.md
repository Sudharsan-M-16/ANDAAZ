# Do multilingual search phrases improve retrieval?

Keep [short-passage search](passages.md). The new index helped within a recording but the primary blend lost seven previous archive targets and gained four. Preserving the first three positions tied the original archive count while trading two older successes for two new ones. Using other kitchens to estimate a rejection threshold suppressed 55 of the 60 supported searches. None of these policies met the [registered gates](expansion-protocol.md).

[Input digests](expansion-inputs.json) · [Redacted model records](expansion-turns.json) · [Every ranked list and displacement](expansion-scores.json)

| Ranking | Archive top five /60 | First /60 | Single top five /60 | Gained / lost in archive | Descriptive 95% change interval (pp) | Absent with no suggestion /12 |
|---|---:|---:|---:|---:|---:|---:|
| Existing | 45 | 26 | 53 | 0 / 0 | Reference | 0 |
| Phrases | 31 | 24 | 49 | 2 / 16 | −41.67 to −6.67 | 0 |
| Blend | 42 | 25 | 55 | 4 / 7 | −15 to +5 | 0 |
| Protected | 45 | 26 | 54 | 2 / 2 | −6.67 to +6.67 | 0 |
| Selective | 5 | 3 | 5 | 0 / 40 | −81.67 to −51.67 | 12 |

All five rankings retained the earlier 53/56 archive and 55/56 single-recording targets. Blend found 10/15 English, 14/15 Hindi, 9/15 Tamil and 9/15 mixed targets in the archive. Baseline totals were 12, 13, 8 and 12 respectively. The 60 paraphrases share 15 developer-authored intentions. Intervals resample those groups only. Incomplete labels and the limited set of three English recordings preclude claims about generalization.

One of 91 calls returned an incomplete turn. It produced no phrases and was never retried. The remaining 90 structurally valid responses supplied 240 distinct strings. Translation quality is unknown. The threshold 0.901251 came from 241 cross-recording probes. Every archive scope includes the failed input, so the 12 empty controls receive zero confirmed refusal credit. No generated string entered an answer, recipe or public file.

## Reproduction

[26 tests and registration](../../../evidence/323721eaace86d1736b607021d2afba2c527f4e6205d4279c76aa2ebd3a55908.txt) at `9c51c28` reproduced all 196 prior product lists. [Generation](../../../evidence/3b38b74760da82cee409c0d3cefca7cdedd12de10a3c585724391a9c561e4e1d.txt) used the existing local 8B model, 17,743 reported input and 6,872 reported output tokens across receipts with counts, 156.392 s in model turns and 30 E5 batches. Vector setup took 2.866 s and warm query p95 was an estimated 5.667 ms combining saved encodes with scoring. Total wall was 163.977 s, client CPU 9.867 s, peak client RSS 1,517,320 KiB and [device memory](expansion-gpu.csv) peaked at 5,345 MiB. The CPU runtime warned that it could not persist a telemetry identifier in the isolated home. [Offline replay](../../../evidence/fc26a09b6c37f50ba6699dac0389f60106f27d5795830a45ecf94e52e8c8ef72.txt) revalidated every receipt with zero fresh calls and reproduced score SHA-256 `9f08b1730e2d0d4b90fb07689236bf2052b5d763106b04cbc9b372a01699a842`. Use `make expansion-replay` with the frozen private cache. No reserved footage, remote inference or added spending.
