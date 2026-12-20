# Cross-language retrieval · explicit exploration only

[Registration at 77431bb](meaning-protocol.md) · [frozen files](meaning-freeze.json) · [all ranked rows](meaning-results.json) · [new calls](../../../evidence/3f9d61a258dac4105a4280273506c663acdd34fc937a03b4d7bb5445adc8d53c.txt) · [zero-call replay](../../../evidence/871fbe8520c8d53d7011e619b492c35017c3eab7286da137aa1517f73331a26a.txt)

The local [multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small) model retrieved speech locations beyond the current vocabulary. All 12 absent requests also got suggestions. The reader must keep explicit related-line navigation separate from exact search and answers. The same intent was expressed in four languages by the developer with AI assistance. Treat these as 15 groups, with no independent judgment.

| Target in top five | Searched recording only | All three recordings |
|---|---:|---:|
| Old probes, existing concept search | 55/56 | 53/56 |
| Old probes, dense only | 39/56 | 31/56 |
| Old probes, concepts first then fill | 55/56 | 53/56 |
| New paraphrases, concepts only | 0/60 | 0/60 |
| New paraphrases, dense or fill | 46/60 | 28/60 |
| New paraphrases at rank one, fill | 23/60 | 12/60 |
| English / Tamil / Hindi / mixed, fill | 12 / 9 / 12 / 13 of 15 each | 12 / 3 / 6 / 7 of 15 each |
| Pasta / eggplant / noodles, fill | 20 / 12 / 14 of 20 each | 6 / 12 / 10 of 20 each |
| Absent requests with suggestions | Not attempted | concepts 0/12, fill 12/12 |

The grouped 95% bootstrap intervals for absolute paraphrase recovery gains are 61.67–90.00 percentage points in a single recording and 33.33–61.67 across the archive. No prior positive was lost under fill. The five-line pasta recording fits entirely inside five slots, making its within-recording top-five result trivial. The archive is a more revealing comparison. Tamil first hits were 1/15 and 0/15 respectively. Other lines may also be relevant. Precision cannot be calculated from these nonexhaustive targets.

## Parallel reference check

[Google FLEURS](https://huggingface.co/datasets/google/fleurs) development, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), original text deduplicated by sentence ID. Each column counts the same-language query against the entire target-language reference corpus. Columns show retrieved ID at five. Source and target reversed are correlated tests.

| Direction | Eligible clean IDs | Jaccard | E5 | ASR subset, clean | Small speech | Large-v3 speech |
|---|---:|---:|---:|---:|---:|---:|
| EN → TA | 150/150 | 19 | 150 | 32/32 | 32 | 32 |
| EN → HI | 126/150 | 16 | 126 | 24/24 | 24 | 24 |
| TA → EN | 150/150 | 19 | 150 | 32/32 | 30 | 31 |
| TA → HI | 126/150 | 10 | 126 | 28/28 | 27 | 28 |
| HI → EN | 126/126 | 16 | 126 | 32/32 | 31 | 31 |
| HI → TA | 126/126 | 10 | 126 | 32/32 | 31 | 32 |
| All | 804/852 | 90 | 804 | 180/180 | 175 | 178 |

Twelve of 192 directional speech queries had no matching reference. All unavailable IDs and all attempted rankings are retained. The clean texts are translations of the same sentences and may have occurred in pretraining. Do not extrapolate the 804/804 to cooking, translation fidelity, ASR accuracy or independent generalization.

The verified ONNX model ran on CPU in 184 batches. The cold load took 1,878,350 µs, indexing 45 lines took 209,635 µs and warm single-query p95 was 5,003 µs over 103 distinct kitchen queries. Measured process wall 8.143 s, CPU 26.731 s, peak 1,473,612 KiB. The report hash reproduced with zero model calls. Use `make meaning-replay` with the registered assets and local cache. Before the freeze, a [broken Node module import](../../../evidence/ff736533593e529f4762048018221351dd39f4ccaa875f2bb2d5e02d833cf345.txt) was [repaired](../../../evidence/df9d21a4adac6a302d77fb5b70321cfaf08f51805f4456b2ebbc1dff3382e1dc.txt). Public acquisition first refused a 1,067,415-byte registry response containing duplicate evaluation metadata. The reviewed metadata bound was set to 1.2 MB. Both file digests and the completed registry scan were verified before local model use.
