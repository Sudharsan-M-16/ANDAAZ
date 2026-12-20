# Tamil and Hindi speech on CPU

The [registered comparison](ctc-protocol.md) used 32 Tamil and 32 Hindi FLEURS development recordings. [All paired results](ctc-results.json) include sentence-level errors and digests. The language was supplied to each recognizer. The primary IndicConformer CTC decoder reduced word edits by 100 in Tamil and 119 in Hindi. Both word error targets remain open.

| Language and decoder | Word edits | WER | Code point error | Exact sentences | Fewer / equal / more errors than control | Paired 95% change in WER, pp |
|---|---|---|---|---|---|---|
| Tamil large-v3 | 249/489 | 50.92% | 13.77% | 1 | — | — |
| Tamil greedy | 149/489 | 30.47% | 12.40% | 1 | 24 / 5 / 3 | −28.46 to −11.74 |
| Tamil beam | 142/489 | 29.04% | 12.07% | 3 | 24 / 5 / 3 | −30.13 to −13.15 |
| Hindi large-v3 | 207/746 | 27.75% | 14.05% | 0 | — | — |
| Hindi greedy | 88/746 | 11.80% | 5.73% | 9 | 30 / 2 / 0 | −19.65 to −12.63 |
| Hindi beam | 91/746 | 12.20% | 5.86% | 8 | 30 / 2 / 0 | −19.40 to −11.97 |

Both decoders passed the criterion for further investigation. All 64 calls returned usable hypotheses. Neither decoder meets 15% Tamil or 10% Hindi WER. Keep the declared primary for tracking. The beam search saved seven word edits in Tamil and added three in Hindi on the same logits. Choosing decoders after seeing these results would need fresh validation.

| CPU execution | Duration of audio | Elapsed incl. initialization and both decoders | Model calls | Worker peak RSS |
|---|---|---|---|---|
| Tamil | 396.020 s | 13.934 s | 11.020 s | 1,617,576 KiB |
| Hindi | 372.720 s | 13.074 s | 10.498 s | 1,605,488 KiB |

Client CPU time was 1.121 s and 0.918 s respectively. The child counter observed the sandbox wrapper, so model CPU time is unavailable. Elapsed times are from this machine. The controls were cached and their timings are from different runs.

## Reproduction

Use the [recorded acquisition](../../../evidence/163c23e03e00fe81d1bf0518765def21a1f0985f4d54b55e2241d10bcb78aec6.txt) and reviewed revision in the protocol. Check with `make ctc-verify`. [Tests and freeze](../../../evidence/1df3ff75ed75ca6399f13352435bb3244c6697aa6f2d44f1291b92b4dfa70eb2.txt) bound the [inputs](ctc-inputs.json), prior controls, worker, decoder and configuration. The [original run](../../../evidence/1531736bd22abd4c74ae18d72359ee0c106361e9a26d841b6200ddcb1ab11428.txt) used one isolated forward pass per sentence. [Cache replay](../../../evidence/620add01353470fc17b34e3f94d2b8b33c1a9e70271107437b26c99fb6899602.txt) with `make ctc-replay` matched the original result digest with zero new calls. Raw audio, references, weights, hypotheses and frame scores remain outside Git.

The intervals describe small paired read-speech samples. Training overlap is unknown. No clock accuracy, spontaneous cooking speech, mixed-language reliability, translation or quantity acceptance follows from these counts. Retain the current default and offer separate listening and review before any use as an attributed source.
