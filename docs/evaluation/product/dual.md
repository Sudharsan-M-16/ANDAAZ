# A second model did not justify automatic evidence selection

The [frozen protocol](dual-protocol.md) and [manifest](dual-lock.json) were committed at `a1126d7` before inference. [Raw similarities](dual-similarities.json) · [All 43 cases and losses](dual-scores.json) · [Live local CPU run](../../../evidence/025eaba2bcdadc7db3f3dbb08ec74926a614b0b8b9b12aa313c16e659f48c4df.txt) · [Replay and comparison](../../../evidence/e9575e01b92e7149cf55e172e682f63e6ce2ac3452c0d10eb571e4add252a1f0.txt). Three development recordings with provisional AI judgments. No independent accuracy claim.

## What the learner could see

Joint success requires relevance and the exact reference interval in the same image. The [original six positions](sequence.md) have a joint hit available for 20/31 visible actions. Pairs spend two display positions per action, singles at most one. The 10 off-screen references and two extra proposals remain in the workload. Every nonselective option picked all ten hidden and both extras. There were no invalid references. No encoder output can supply an ingredient amount.

| View selection | Pasta /7 | Eggplant /14 | Noodles /10 | Joint /31 | In interval /31 | ±2 s /31 | Relevant /selected actions |
|---|---:|---:|---:|---:|---:|---:|---:|
| Transcript alone | 0 | 0 | 0 | 0 | 0 | 0 | N/A |
| Nearest word | 1 | 9 | 3 | 13 | 16 | 22 | 15/43 |
| Nearest line | 2 | 8 | 3 | 13 | 16 | 23 | 16/43 |
| Existing Qwen | 3 | 10 | 2 | 15 | 20 | 25 | 19/40 |
| Whole line embedding | 2 | 5 | 3 | 10 | 15 | 22 | 15/43 |
| Action embedding | 2 | 6 | 3 | 11 | 16 | 23 | 15/43 |
| Action with time penalty | 1 | 7 | 2 | 10 | 14 | 22 | 14/43 |
| Hybrid rerank | 2 | 9 | 3 | 14 | 18 | 24 | 19/40 |
| Require matching picks | 0 | 3 | 1 | 4 | 5 | 6 | 5/10 |
| Two closest to word | 1 | 11 | 3 | 15 | 18 | 22 | 17/43 |
| Word plus line | 3 | 10 | 3 | 16 | 22 | 24 | 18/43 |
| Word plus Qwen | 4 | 12 | 3 | 19 | 23 | 26 | 20/43 |
| Word plus action | 2 | 11 | 4 | 17 | 23 | 27 | 20/43 |

**Reject all replacements.** The action query improved aggregate joint selection by one over the full sentence but missed eight earlier Qwen successes. Hybrid reranking still lost two. Qwen and hybrid abstained on 3/10 hidden actions. Requiring agreement abstained on 7/10 hidden actions but returned only ten picks across all 43 proposals. Action pairs gained one noodle case over the word-plus-Qwen control and lost three, including two pasta cases. Paired inspection is a separate task from asserting a prediction. All four pairs contain 86 views across 43 proposals.

## Can the second model verify descriptions?

Keep Qwen's 40 selected positions fixed. Each property names an observable part of the image. Joint with support requires that same property to be grounded at a relevant, correctly timed selection.

| Description policy | Supported pasta | Eggplant | Noodles | All supported | Joint with support /31 | Prior useful cases lost |
|---|---:|---:|---:|---:|---:|---:|
| Qwen | 1/3 | 9/9 | 3/7 | 13/19 | 9 | — |
| Best property | 4/10 | 12/14 | 3/16 | 19/40 | 10 | 2 |
| Require margin | 0/0 | 7/7 | 0/3 | 7/10 | 5 | 5 |
| Confirm Qwen | 1/1 | 4/4 | 2/2 | 7/7 | 3 | 6 |

All three fail the joint acceptance rule. Agreement left 33/40 choices undescribed. The apparent support fraction on those seven examples cannot justify an automatic description. The margin rule passed no descriptions on pasta and three unsupported ones on noodles. These clips share actions and correlated frames. Per-recording variation is more informative here than an interval assuming 258 independent frames.

## Reproduce

Use the locked dependencies and licensed local development files. `make dual-test` uses synthetic inputs. `make dual-acquire` is the explicit public model download. `make dual-verify` checks the pinned files offline. `make dual-freeze` verifies the pre-recorded input bytes. The original clean run used `make dual-run` once before committing the output. It refuses to overwrite a saved observation. With the private vectors, use `make dual-replay dual-score` for full comparison. With the shareable similarities and local development sources, `make dual-score` requires no weights. Never supply independent or private clips to this study.

The CPU run used a Core i7-13620H with four inference threads. 80 distinct text and 246 image calls, 15.203 s wall, 40.022 worker CPU seconds plus 6.880 completed child CPU seconds. Peak worker RSS 1,224,004 KiB, peak child 149,852 KiB. No GPU inference, no new Strands turns, no additional expenditure. Replay used 326 cached vectors in 4.449 s and reproduced the exact similarity digest. Earlier Qwen results cost a separate [43 Strands turns](sequence.md). Neither latency reflects a complete new ingestion.
