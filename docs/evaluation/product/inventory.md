# Can a photo check work without the proposed answer?

**Decision · reject all four two-turn strategies.** Removing the proposed answer changes which mistakes survive. The strongest apparent fraction, five supported phrases out of five, came entirely from the eggplant recording. It discarded four supported descriptions and left only four useful exact results for 31 visible actions. Stop prompt experiments on this material.

The [registered protocol](inventory-protocol.md) and [lock](inventory-lock.json) were committed at `5eb62b0` before inference. [Previous property runs](vision.md) produced 12 and 14 proposals for 20 distinct JPEGs. Each verifier saw only one photo at a time and the fixed list of possible visual properties. It could withhold a proposed description. It could never add words or move a photo. Three development recordings, 41 provisional AI-assisted reference actions, 24 detection misses, 17 matched requests, 16 of them visible. No independent ground truth.

## What changed

Each row uses all 17 requests. The original pair used a second yes/no question about the proposed property. Lost columns count supported descriptions withheld relative to the original and to that yes/no check. The last column requires a relevant photo, a fully supported property and an exact time across all 31 visible actions. Both-model intersections are diagnostics requiring a third turn, outside the operating limit.

| Original | Check | Supported / displayed | Errors kept | Errors blocked | Lost vs original | Lost vs yes/no | Useful exact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4B | None | 7/12 | 5 | 0 | 0 | — | 6/31 |
| 4B | Yes/no | 7/10 | 3 | 2 | 0 | 0 | 6/31 |
| 4B | 4B photo | 5/6 | 1 | 4 | 2 | 2 | 4/31 |
| 4B | 8B photo | 7/11 | 4 | 1 | 0 | 0 | 6/31 |
| 4B | Both verifiers | 5/6 | 1 | 4 | 2 | 2 | 4/31 |
| 8B | None | 9/14 | 5 | 0 | 0 | — | 7/31 |
| 8B | Yes/no | 8/11 | 3 | 2 | 1 | 0 | 6/31 |
| 8B | 4B photo | 5/5 | 0 | 5 | 4 | 3 | 4/31 |
| 8B | 8B photo | 8/11 | 3 | 2 | 1 | 0 | 6/31 |
| 8B | Both verifiers | 5/5 | 0 | 5 | 4 | 3 | 4/31 |

* Of the two-turn policies, only 4B proposals checked by 8B preserved every supported phrase. It retained four errors against three for the corresponding yes/no check. Three involved contact and one a liquid pool. The 4B check on an 8B proposal omitted every caption for both pasta and noodles. Omitting eggplant leaves zero displayed captions in that arm, so its support fraction there is undefined.
* No policy changed selection. Both models kept 14 images and abstained on three of 17. For 4B and 8B respectively, 11/14 and 12/14 picks were relevant, 11/16 and 9/16 were exact and 13/16 each were within two seconds. The check cannot rescue the 24 missed references or a missing candidate. Agreement between related models offers no independent certification of contact or substance.
* [Every arm](inventory-results.json) includes retained request indices, counts per source and sensitivity to omitting one source. Indices are zero-based in the [original case order](vision-results.json). The six policies reuse the same 40 calls. They are correlated comparisons.

## Execution evidence

[AWS Strands Agents](../../../scripts/product/adapter.py) invoked the local Ollama models with the hashes in the lock. [Scoring](../../../scripts/product/inventory.py) checked each ordered JPEG identity, configuration, fixed question, agent, adapter, one completed cycle and recorded usage. There were 40 fresh calls, 40 successes, zero repairs and zero paid requests.

| Verifier | SDK turns | Input / output tokens | Median SDK ms | SDK / wall ms | GPU start / peak MiB | Python peak RSS KiB |
| --- | --- | --- | --- | --- | --- | --- |
| [4B](inventory-4b.json) | [20](../../../evidence/e1a1a7ff6ca5b0dd235d04ce395e148dba49b245b82440b88d6aad4e42e5941f.txt) | 26,780 / 281 | 763.5 | 24,408 / 25,748 | 0 / 4,475 | 93,956 |
| [8B](inventory-8b.json) | [20](../../../evidence/bb0fb5b1ffa324a61f0b66d96e270e4fffbeb495553c6129e93321da0e3ddcb0.txt) | 26,780 / 434 | 1,723.5 | 49,257 / 50,392 | 4,475 / 6,545 | 93,768 |

Whole-device samples every 500 ms can miss peaks. Model load state differed. Client RSS excludes Ollama. A single sequential run cannot estimate typical latency. Additional service spend was zero. Power consumption was unmeasured.

* `make product-inventory-score` [recounts the redacted records](../../../evidence/9ba184524bff2697206b54cd2577a4e2cd11b1ed136f1ae3dad91c829d82171e.txt) offline. It can verify recorded metadata and recompute the decisions. It cannot reconstruct raw answers.
* With the local development inputs and private records, `make product-inventory-verify` [verified all 40 cached turns](../../../evidence/3f12db7ba06e7e009ba5f5e5bfd53ef0e807e81d55a928fb18bb568b546cf0ba.txt) without inference. Both commands produced SHA-256 `7508ef22c16faea721b8f98b5b5cfe457eca13ed511824008c04e7c0ca1cffcf`.
* [Regression tests](../../../evidence/1d8ffad0923de5090d49e3a0c4a0f4b335ba9be952f2fa07d733934811fce836.txt) check recount, response bounds, displaced identities, cycle count and suppression-only behavior.
