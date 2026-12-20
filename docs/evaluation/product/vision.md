# Can a better description contract fix the visual errors?

**Decision · keep both changes experimental.** Smaller, concrete propositions improved supported yield here. A larger model did not reliably fix keyframe timing or meaning. A second same-model check sometimes endorses the same mistake. Never treat the model as an independent reviewer. The product should let a learner inspect the frame while keeping any interpretation clearly attributed and separate.

The [protocol](protocol.md) and [51 image grades](grades.json) were fixed at `df85063` before additional calls. These are AI-assisted development judgments by the same developer who saw previous model outputs. The [earlier trial](../rc2/timing.md) includes three recordings, 41 annotated actions, 31 visible and 10 hidden. The detector matched 17, of which 16 were visible. All 24 missed references are in the [recount](vision-results.json) and [prior cases](../rc2/trial-results.json). All arms share the same pictures, text and order. None used the pumpkin or Jollof recordings.

## Paired comparison

Exact and ±2 s include every matched visible action. Relevance uses all picks. Phrase support uses all displayed descriptions, including wrong answers. Useful means both relevant and supported. The final column further requires exact timing over *all* visible references, including misses. Dashes mean no such prediction.

| Arm | Exact | ±2 s | Relevant | Supported | Wrong words | Useful | Useful and exact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Transcript only | — | — | — | — | — | — | — |
| First image | 11/16 | 13/16 | 10/17 | — | — | — | — |
| Nearest | 8/16 | 15/16 | 10/17 | — | — | — | — |
| Original words, 4B, retained | 10/16 | 12/16 | 10/13 | 3/13 | 10 | 2/17 | 2/31 |
| Original words, 8B | 10/16 | 14/16 | 12/15 | 1/15 | 14 | 1/17 | 1/31 |
| Property, 4B | 11/16 | 13/16 | 11/14 | 7/12 | 5 | 7/17 | 6/31 |
| Property, 4B with second check | 11/16 | 13/16 | 11/14 | 7/10 | 3 | 7/17 | 6/31 |
| Property, 8B | 9/16 | 13/16 | 12/14 | 9/14 | 5 | 9/17 | 7/31 |
| Property, 8B with second check | 9/16 | 13/16 | 12/14 | 8/11 | 3 | 8/17 | 6/31 |

* Original 4B and 8B abstained on 4 and 2 of 17. Property arms abstained on 3/17 each. Each model abstained on the one matched hidden reference, only 1/10 overall. Hidden abstention precision was 1/4, 1/2, 1/3 and 1/3 respectively. No model earns credit for a missed cue. A separate five sets lacked any provisionally relevant image for the full quote. Respective abstentions there were 2/5, 2/5, 2/5 and 3/5. A time match alone can point to the wrong action.
* 4B withheld two unsupported captions in addition to two uncertain picks and preserved seven supported. 8B withheld two unsupported and one supported caption, missing the prespecified second-check requirement. The remaining errors were overconfident contact judgments (pasta 0, 1 and noodles 3 for 4B, pasta 1 and noodles 3 for 8B) and an unsupported liquid pool (8B pasta 0). Other correlations matter. All seven supported 4B captions come from eggplant. Leaving it out gives 0/3 for checked 4B and 1/4 for checked 8B. No defensible general improvement or calibration claim.
* Hypothesis check after seeing answers, exploratory only. Requiring both checked models to agree on the same photo and property would keep five of 17, all from eggplant. This sacrifices coverage and doubles the model footprint. Reject it. Keep the visible record available when an interpretation is doubtful. No numeric or ingredient fields in the new vocabulary.
* The original vocabulary, closed properties and review questions change prompts and schemas together. They do not isolate a pure prompt effect. No result reaches all three visual targets. The nearest control still wins on tolerance. Word indexing and candidate retrieval need their own measurements.

## Reproducible, local execution

The [AWS Strands Agents SDK](../../../scripts/product/adapter.py) creates the agent, binds each model schema, carries the quote plus ordered JPEGs through `Agent.invoke_async` to its Ollama adapter and returns the stop reason, cycle count, token counts and output. The [runner](../../../scripts/product/vision.py) owns the fixed sequence, input matching, durable attempt reservation, deadlines and independent validation. The property check asks about just one image without the transcript. Qwen3-VL performs perception locally. The agent has no tools, retries, cloud requests or credential requirement. No extra cloud service is claimed.

| New run | Turns | Input / output tokens | Median SDK ms | SDK / total ms | Peak device MiB | Python RSS KiB |
| --- | --- | --- | --- | --- | --- | --- |
| [Property 4B](property-4b.json) · [log](../../../evidence/0f8937483591b253ac02e7f6936fa907d414405177d401847e4ffedfbbcadc16.txt) | 17 + 12 | 72,626 / 414 | 2,063 | 55,922 / 57,527 | 4,477 | 94,044 |
| [Property 8B](property-8b.json) · [log](../../../evidence/f52e483d86ca6b73fc7b5cd32884480fd6e72906fa2466740753e09a017799ab.txt) | 17 + 14 | 74,937 / 429 | 3,889 | 108,664 / 111,975 | 6,547 | 93,856 |
| [Original 8B](classic-8b.json) · [log](../../../evidence/360cfd35f41027e1417f7a40a3caf184cd50eea006573569cff12d38a8c8620c.txt) | 17 | 58,284 / 619 | 4,909 | 84,277 / 86,382 | 6,547 | 93,828 |

77/77 new turns succeeded in one cycle with matching ordered source hashes, no repair. 34/34 checked primary selections across the two property arms include abstentions. The separate [original 4B receipts](../rc2/sdk-trace.json) were reused. The median mixes selection and shorter checks. GPU readings sample the whole device at 500 ms intervals. Starting readings were 0, 4,477 and 6,547 MiB. RSS excludes the model server. The execution order and warm weights preclude a controlled speed comparison. Additional spend incurred by these local calls was zero.

* `make product-score` recounts the committed redacted records, grades, model manifests, configurations and SDK metadata. No private media or model required. Redacted records alone cannot reconstruct original raw answers.
* With the original development files and local private receipts, `make product-replay product-score` verifies the hashes, raw answers, including second checks, and byte-identical public results. [Observed offline replay](../../../evidence/e2445f3a50bcbbe2fd1a99829d5c7383f1fb7ca751efc809f9ae384b44692e8c.txt) used zero new turns. [Negative tests](../../../evidence/262f6caaa89ac9295f215c0b1df3f9c1966be4e7a57bb380cab486abff7ab4b5.txt) cover malformed responses, interrupted reservations and cache isolation.
* Only in an isolated development checkout with [verified weights](models.md), the original 17 requests, same JPEG bytes and appropriate data permissions, `make product-property-4b`, `make product-property-8b`, `make product-classic-8b` authorize local inference on those inputs. Each skips verified calls. Timestamps and possibly predictions will differ on a new machine. The write-once exporter refuses to replace an existing trial. Use a separate empty output path for any future experiment. Never regenerate the study over committed evidence.

## Isolation correction

The first implementation added a reusable dispatcher to the frozen study adapter. The [integrity test](../../../evidence/2415b884b8581291222241e4a25031079d69818432f5eabb0811ffd74d27d602.txt) rejected that change. The research functions were moved unchanged to the separate adapter (AST comparison at extraction). The original file was restored byte for byte, SHA-256 `27e541ddc995dd23d90d59693267451b9edda394ac93c40a50109b69dfd1a981`. [Retained study and trial tests](../../../evidence/3999327c5c0aba663e6ef2e9cbb9fa3856aa2177e83c129e87c55d3d6b482f55.txt) then passed. No historical output or pinned digest was updated.
