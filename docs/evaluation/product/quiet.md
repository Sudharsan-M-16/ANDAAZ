# Does an audio track contain speech?

Development protocol, 18 December 2026. No reserved examples. The owner report on the pumpkin worksheet raised a separate failure mode. A nonempty waveform can be music or kitchen noise. A speech model can also generate text when no words were spoken. Avoid showing a learner unsupported instructions in either case.

## Screening and permissions before scoring

The two additional full recordings are development negatives. Codex screened the sound before recognition in overlapping, level-adjusted excerpts at increased speed. No intelligible spoken instructions were heard. This is a provisional AI-assisted screen. There is no independent human label. Use the original audio without level changes for the experiment. Never infer a dish, measurement or instruction from this screen.

| File and credit | Download | Source SHA-256 | Screen |
| --- | --- | --- | --- |
| [Curry Chicken · Aocarrington](https://commons.wikimedia.org/w/index.php?title=File:Curry_Chicken.webmhd.webm&oldid=872113855) | [curry.webm](https://upload.wikimedia.org/wikipedia/commons/a/a0/Curry_Chicken.webmhd.webm) | `9caa56391d4b208d1052c8ac7f47744ca276dbe18d823623c119d3b04885826f` | Very quiet with a brief kitchen sound |
| [Quesadilla · rosatrieu](https://commons.wikimedia.org/w/index.php?title=File:Quesadilla.webm&oldid=1285737414) | [quesadilla.webm](https://upload.wikimedia.org/wikipedia/commons/5/5a/Quesadilla.webm) | `d69854a9e3f4d23a73b5218d17b2f9885545fc88f8dd4f11ab00d3356417330d` | Instrumental music |

Both list [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Original SHA-1 matched the Commons API for both files. No external distribution of the recordings, music or adaptations. For local replication, store the linked bytes only in `artifacts/product/transfer/`, using the names in the table. Verify the identities and local-only permit before any conversion. Apply the existing private proxy, trimming to complete frames on the shared timeline. Controls are the same [three English cooking excerpts](../rc2/protocol.md) and the [32 FLEURS Tamil development utterances](language.md), which test the presence of speech only. Do not run the English recognizer on Tamil.

## Bounded comparison

1. Test the existing mean power floor of 1e-8. Run the pinned CPU small.en recognizer once on each above-floor negative, preserving raw timed responses privately even for gibberish or empty results. Record detections and failure stages without issuing visual requests. The already verified control decodes need no repeat.
2. Compare the same floor plus the [Silero](https://github.com/snakers4/silero-vad) voice activity model included with [faster-whisper 1.2.1](https://github.com/SYSTRAN/faster-whisper/blob/v1.2.1/faster_whisper/vad.py). Verify the bundled v6 ONNX SHA-256 before execution. CPU only, 16 kHz, probability threshold 0.5, minimum speech 250 ms, minimum silence 500 ms, no padding. Require at least one accepted interval to admit the original recording in full. Do not filter or re-time individual words.
3. Count all 37 cases at recording level. Require 2/2 negatives rejected, 3/3 English and 32/32 Tamil admitted, no broken source clocks, and a real safety or processing benefit over the floor alone before introducing a private gate. Report whole-clip false accepts, false rejects, timing and resource use. Do not tune on failures, alter any already completed job, infer intelligibility from voice activity or generalize from two negatives.

## Observed results

[Protocol at c6fe5df](quiet.md) · [proxy receipts](../../../evidence/34055e092b0720a5a129e0b6d3265735baeaeef45f0651c7d520cf8465282047.txt) · [37 cases](quiet-results.json) · [execution](../../../evidence/da9d77ab5b3c19f2149958d76583d708c87c795ded75921ff095eebc14abe936.txt) · [offline reconstruction](../../../evidence/91f76f40993d7754916be561c44bbf592679ed27478aa2bbbaf355bc48e3f937.txt) · [application check](../../../evidence/b007670b59eb8f5db75b97ec10040b36296b82d2425292ec364950c693a48349.txt) · [tests](../../../evidence/2ded6a14604a3e8e29c9ba7da3851485fbfa7bcf0ac894bc226fd5e7e74c7f0a.txt)

**Media defect found before inference.** First preparation stopped on Curry Chicken with a media duration mismatch, exit 2. The failure log is private (SHA-256 `8e450c0ddcedef085ebf688ba6eb0f842ea8ab1d0d0b2b3c34cfa8e9954762f0`). The control harness also floored an already aligned cutoff twice, which would have dropped a frame on Quesadilla. Removed that second conversion before reaching this clip. Both untagged WebM containers overstate the common interval. Bound the end by the smaller of the two latest packet ends and the container. Reject invalid or incomplete scans. Reuse the full decoded timeline check. The audio and video now refer to the same usable prefix. No added silence.

| Recording | Container ms | Video / audio packet ends ms | Shared proxy ms | Verified decoded timestamps |
| --- | --- | --- | --- | --- |
| Curry Chicken | 123,128 | 122,355 / 122,150 | 122,125 | 2,931 |
| Quesadilla | 69,051 | 68,051 / 68,073 | 68,041 | 1,633 |

| Provisional screen | Admitted by energy | Admitted by energy + voice | Voice check elapsed ms |
| --- | --- | --- | --- |
| Quiet / instrumental | 2/2 | 0/2 | 508 |
| English cooking | 3/3 | 3/3 | 328 |
| Tamil read speech | 32/32 | 32/32 | 505 |

Both negatives produced structurally valid automatic transcripts under the energy-only rule. They contained five and three lines respectively and zero detected cooking cues in both. Those lines lack support under our screen. The new guard stopped both before transcription. The 508 ms included the first detector load. The two baseline decoder calls used 9,248 ms total, including loads. Process peak RSS was 1,141,540 KiB for the whole recording experiment. No visual calls. Positive controls retained all 35 recordings with original sample hashes intact. The Tamil controls test only acoustic detection.

**Decision** · Accept a whole-clip voice check for new private recordings. Keep the original audio intact. Both negatives are provisional, share a small development pool and cannot establish production error rates. Voice activity can occur during background speech, songs, or unrelated commentary. It can miss quiet words and cannot rule out hallucination within a narrated clip. No transfer claim about pumpkin, independent supervision or Tamil cooking.

Reproduction with local source and [language assets](language.md) uses `make product-controls`, then `make product-quiet` once. First execution reserves each observation before inference. `make product-quiet-check` validates and replays saved times and receipts without decoding new words. `make product-quiet-integration` executes the actual private speech entry point on the two negatives. The original transcripts, PCM, VAD spans, model data and adapted video remain local.
