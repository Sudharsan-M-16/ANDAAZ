# Do the neighboring frames clarify a gesture?

[Plan](brackets-protocol.md) · [Frozen inputs](brackets-inputs.json) · [Model receipts](brackets-turns.json) · [All paired outcomes](brackets-scores.json) · [Earlier study](visibility.md)

**No replacement.** The best new policy reached 15/31 relevant selections at the right time, one fewer than the earlier reranker, and declined only five of the ten hidden actions. Motion context alone produced exactly the same set of joint hits as choosing the frame nearest the marked word. For 258 rows across 43 actions, the model had 645 distinct real positions to inspect. It could consider an earlier and later view around each original center. The exploratory fallback never selected a side image, so its lower and upper precision bounds coincide.

| Policy | Relevant / selected | In interval / 31 | Within 2 s / 31 | Both relevant and in interval / 31 | Pasta, eggplant, noodles | Hidden refusals / 10 | Extras selected / 2 |
|---|---:|---:|---:|---:|---|---:|---:|
| Word | 15/43 | 16 | 22 | 13 | 1, 9, 3 | 0 | 2 |
| Line | 16/43 | 16 | 23 | 13 | 2, 8, 3 | 0 | 2 |
| Earlier sequence model | 19/40 | 20 | 25 | 15 | 3, 10, 2 | 3 | 2 |
| Earlier reranking | 20/33 | 18 | 25 | 16 | 3, 11, 2 | 8 | 1 |
| Center, primary | 15/38 | 17 | 22 | 13 | 1, 9, 3 | 5 | 2 |
| Context with earlier choice | 19/38 | 20 | 25 | 15 | 3, 10, 2 | 5 | 2 |
| Contact | 15/36 | 17 | 22 | 13 | 1, 9, 3 | 6 | 1 |
| Extend | 15/38 | 17 | 22 | 13 | 1, 9, 3 | 5 | 2 |

Center gained three and lost six joint hits against the earlier reranker. The context variant lost one with no gains. It lost four word and three line hits. All arms selected at least one unmatched proposal. All responses parsed and referenced actual positions. No captions or transitions were inferred for product use. These results use the original provisional development judgments. The 43 cases share just three recordings. Multiple input and model factors changed together. No independent or held-out score follows.

## Execution and recovery

At `b9c6c6b`, [33 checks and input registration](../../../evidence/7abccad68b49763826491bc42df53eb7e780778afd2799c7f40e05df6e4d08ac.txt) preceded the first local Strands call. The 8B model took about 53 s per request. The [first process](../../../evidence/1cd30e8942579a517972ebf5836dfb15760703cd9649a9843a56d8a925e55aa4.txt) was stopped at the first recording boundary after 11 durable responses and before reserving the next turn. Only the outer process allowance changed from 20 to 60 minutes. Retain its nonzero exit. The second invocation reused those 11 and produced the other 32. The terminal output stopped before the last completion line, so its overall exit and timing remain unverified. The partial local log has SHA-256 `5466e7aacf3386d3919ce6349e9b553d0de4bd20b1eac6ccc6de6fd06aa7aab8`.

The 43 unique receipts account for 152,473 input and 2,013 output tokens. Recorded model elapsed times sum to 2,287.532 s with a 52.591 s median and 59.719 s maximum. Local whole-device samples peaked at 5,451 MiB over 1,215 and 3,433 samples respectively. This includes other device use. [Cache-only validation and scoring](../../../evidence/d8a87d320d9d14e040601c679028679ba5413d79a1e044467bf3b3f18436d370.txt) read all 43 reservations, responses, timestamps and source hashes with zero new calls. Run `make brackets-replay` with the original private caches. No AWS inference or additional expenditure.
