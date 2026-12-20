# Individually labeled activity images

[Initial protocol](activity-protocol.md) · [Inputs](activity-inputs.json) · [Errors](activity-turns.json) · [All initial cases](activity-scores.json)

The [initial execution](../../../evidence/f0e91ca13a414235258ed2c7061483e05310152ee9b49e3928cfa1474edafb03.txt) recorded 43 generic errors, zero valid answers and zero valid abstentions. The [offline replay](../../../evidence/6cd3ff5a5deeb13505ddb5de0566ee11ac67d5dc4b3da57d3df59558f41e4b42.txt) reproduced every failure. The evaluation command exited successfully because it captured and counted all failures. It provides no positive selection evidence.

A [six-image diagnostic](../../../evidence/2c5c32fa3035ae21c45ea05a21e6c559ed48763806ba1e312d9701e3458c1f23.txt) reproduced an input overflow at 4495 requested tokens against 4096. The initial sanitized errors alone do not identify the cause for each individual case. Enlarging the context exposed a second problem on the synthetic image. An [unclear reply](../../../evidence/13699ef05efd8641d8efc2e32706e9dfd89fa1cf57503d9326fbbe0f6af85e78.txt) still included a frame ID. The validator rejected this with V10. The selector now offers separate response shapes for an abstention, a state and a gesture. With 8192 context, the same model [declined both sizes](../../../evidence/8f9d49435d8bb1942e6ea670919f08a006d4a992be416cf0113a69356a285b16.txt) of six blank panels at 6604 input and 48 output tokens. The frozen three-image route is unchanged.

The [new protocol](activity-context-protocol.md) and [registration](activity-context-inputs.json) preserve the test material under a separate prompt and context digest. [117 tests and registration](../../../evidence/0b10c70922b9d31b5f5969b1465316fd2979f69e0fd295452587eec9ea4b355d.txt) checked the prior 43 reservations, responses and request identities. The new runner stops on any transport error. The original configuration is closed to further dispatch.

## Portability

The first enrollment used absolute paths as two source keys. Its [portable copy](activity-inputs.json) uses relative keys. Original receipts keep the original registration identity `da8f44561ad1`. The separately verified portable copy begins `93a03a1774d8`. The [bracket study](brackets.md) similarly uses relative keys and records its original manifest identity. Its [cached replay](../../../evidence/9d8b3a2edebbad6515da3397563c25b6a84e3b1d9a3b221f1148df3ee8f54778.txt) preserved the earlier output digest. Prior Git history retains the path strings. Review history separately before sharing.

## Revised context results

[Local run](../../../evidence/7114fa5c5af8529a8eba585e3f7eea9692a47e69bf90cf84919c1a874cd51f3f.txt) · [Offline replay](../../../evidence/4fc89be09ab1a313c6c2db62363723825aa75bad98744a9e65389eb95371f754.txt) · [Turn inventory](activity-context-turns.json) · [Paired results](activity-context-scores.json)

The revised configuration produced 43 valid replies with no invalid references. All 43 came from separate local calls. Replay gave identical turn and score hashes without new inference. The 200.714 second loop used 285,050 input and 2,558 output tokens. Median turn time was 4,700 ms and p95 was 4,873 ms. The 412 device samples peaked at the starting 5,055 MiB, which includes other device use.

| Rule | Selections | Relevant among selections | Exact time | Within 2 s | Relevant and exact | Hidden refused | Extra selected | Gains / losses vs earlier reranking |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Earlier reranking](visibility.md) | 33 | 20 | 18 | 25 | 16 | 8 | 1 | 0 / 0 |
| Direct | 31 | 15–23 | 15 | 23 | 12 | 10 | 2 | 2 / 6 |
| Agreement | 14 | 12 | 11 | 12 | 11 | 10 | 1 | 0 / 5 |
| Extend | 35 | 20–21 | 18 | 25 | 16 | 8 | 2 | 0 / 0 |

All 31 visible actions remain in each timing denominator. The relevance ranges allow for eight ungraded off-interval selections in direct and one in extend. These cannot receive joint credit. Direct joint hits were 1/7 on pasta, 9/14 on eggplant and 2/10 on noodles. The ten hidden cases include the shared language exclusions. The two extra proposals have no reference. A refusal on the hidden set alone cannot demonstrate reliable rejection of unsupported actions. Neither captions nor state changes were scored from the time match.

All three alternatives failed the registered gate. Direct missed six previously grounded actions and selected both extra proposals. Agreement lost five earlier successes. Extend added selections without adding a joint hit. Keep manual review and preserve the earlier reference figures. These are provisional judgments on the same three development excerpts.
