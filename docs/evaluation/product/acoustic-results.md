# Development sound recognition

**Reject automatic sound labels.** A boiling peak was precise on six clips but missed 28 of 34. Taking either the direct model or a neighbor majority retained all 23 directly detected published positives and gained 16, at a cost of six new false positives. Rain, for instance, could be tagged as frying or boiling. A sound does not certify that food is ready.

[Protocol and licensing](acoustic-protocol.md) · [SHA-256 freeze](acoustic-lock.json) at 0093a0d · [All files](acoustic-inputs.json) · [Per-clip predictions and exact counts](acoustic-scores.json) · [Original CPU run](../../../evidence/605a22b9aecfab1cdd6df2bcc380b121525930657c294e0d88c82d50f27a87c1.txt) · [Replay](../../../evidence/c90d8ee50af5583b7d5257183d5eb24d999ceef1c8d88bb7105efa3de499b140.txt)

## Comparable labels

The primary analysis includes frying and boiling, 312 binary decisions on 156 clips with 57 positive labels. The set is deliberately enriched with related sounds. The last column counts the 84 designated comparison recordings that triggered either label. Intervals describe resampling the 132 recordist groups with fixed predictions. The case file includes results on the two original development strata. All methods used the full development pool, excluding the query's recordist for neighbor retrieval.

| Policy | Precision | Recall | Micro F1 | 95% interval for F1 | Control alarms |
| --- | --- | --- | --- | --- | --- |
| No tag | N/A | 0/57 | 0/57 | 0–0 | 0/84 |
| Direct | 23/27 | 23/57 | 46/84 | .394–.680 | 1/84 |
| Sensitive | 40/77 | 40/57 | 80/134 | .487–.685 | 12/84 |
| Related | 23/27 | 23/57 | 46/84 | .394–.680 | 1/84 |
| Neighbors | 29/38 | 29/57 | 58/95 | .457–.741 | 4/84 |
| Agreement | 28/38 | 28/57 | 56/95 | .456–.710 | 1/84 |
| Union | 39/49 | 39/57 | 78/106 | .622–.840 | 5/84 |

Per class, direct found 17/23 frying with four extra predictions and 6/34 boiling with none extra. Union found 18/23 frying with four extra and 21/34 boiling with six extra. Food chopping relies on the earlier collection labels. Direct found 2/16, with one extra. Union found 6/16, with six extra, including wood, cutlery and fire. This exploratory class has only nine positive recordists. No candidate meets the predeclared requirements. Incomplete annotation may count real sounds as false positives.

## Reproduce

Use the existing environment on Linux. `make acoustic-test` needs no models. `make acoustic-assets acoustic-clips` explicitly obtains the pinned public model, metadata and eligible recordings. `make acoustic-verify acoustic-lock` checks identities. `make acoustic-run` fills missing private CPU outputs. `make acoustic-replay` requires them and never invokes the model. Preserve the original FFmpeg, NumPy and ONNX Runtime versions. Cache timings are separate from deterministic scores. No inference API or GPU is involved.

The first pass analyzed 27,323,758 resampled samples in 3,480 overlapping windows across 156 files. Model calls took 2.711 s total including output checks, p95 41.264 ms per file. Full wall time was 11.390 s, worker and child CPU 14.940 and 8.372 s, peak worker RSS 241,884 KiB. The cache replay used zero calls in 8.413 s, peak 150,776 KiB. Both produced SHA-256 `5544c211f1e74171f5e96def5cfd7db0e85b03f15d882e799666f0fe1225a30e`. There is no independent onset or narrated cooking evaluation here.
