# Is the audio usable for English cooking cues?

## Predeclared development check · 19 December

The [voice check](quiet.md) screens for speech. English ASR could still force a transcription of foreign speech. An English conversation might contain no spoken recipe. Test these separately on the previously screened controls and two additional full sources, with no holdout access. This is retrospective development on the original 37 cases and a provisional AI screen of the two new recordings. The developer saw the [previous language study](language.md). No independent or recipe-language accuracy claim.

| Work | Local file under `artifacts/product/indic` | Original identity | Terms and screen |
| --- | --- | --- | --- |
| [Making Appam](https://commons.wikimedia.org/w/index.php?title=File:Making_Appam.ogv&oldid=1251378952) · UY Scuti | [appam.ogv](https://upload.wikimedia.org/wikipedia/commons/1/1d/Making_Appam.ogv) | 5,491,789 bytes · `88b62d66afe6f7a216de3b21f5daf0e494b4e373ce7bdbbb16e185b08c534cd7` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Kitchen noise and distant voices. No clear English narration. Language and instructional content of background speech unresolved. |
| [COMREL Cooking Demonstration](https://commons.wikimedia.org/w/index.php?title=File:COMREL_Cooking_Demonstration_(1015886).webm&oldid=1250973324) · U.S. Navy, Petty Officer 2nd Class Eloise Johnson | [comrel.webm](https://upload.wikimedia.org/wikipedia/commons/3/39/COMREL_Cooking_Demonstration_%281015886%29.webm) | 17,588,217 bytes · `32e24c075d50baef74283815683a083379ac9f6b5f2d8fadcbfb1d5e5b93d290` | [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/). Accented English interview about a culinary event. Zero audible cooking directions in the developer screen. |

Original SHA-1 checked against the Commons image metadata. Resized, transcoded, limited to shared whole ticks. No public use of either recording or derivatives. No claim about personal relationships. The provisional screen used overlapping audio excerpts, faster playback and level adjustment for listening. No adjustment in the measured pipeline.

1. Reuse the protected word clocks, [energy and voice results](quiet-results.json) for 37 examples and [32 multilingual automatic language labels](language-results.json). Bind each pair by the exact PCM hash. Count all 32 non-English read-speech cases, both non-speech clips, three English cooking recordings, one English commentary and one uncertain kitchen recording separately. Do not run English ASR on the non-English or uncertain controls.
2. On the three English cooking clips and two additions use the verified local Whisper small multilingual model for top-language detection once per admitted clip on the first 30 seconds maximum. Do not cut or concatenate samples. No translation. Same single segment and automatic language decision as the earlier controls. CPU int8, six threads. A strict English policy would admit only voice with label en. Failure means no positive decision. Compare sensitivity and rejection against energy and voice alone. Record elapsed time, device-independent inputs, process memory and any errors. Never describe a language score as calibrated.
3. On the new English interview only, if admitted, use the actual private ASR once and count cue detections, structured measures and word pointers. Any cooking cue or amount counts as an error for this provisional control. Every ASR line, including errors, stays private. No visual calls. Fresh calls require explicit local execution with the pinned assets. Bounded one pass, no retries. Replays require all reserved receipts. A live attempt that fails must be reconciled before any other attempt.
4. To consider a new **advisory** check require all four English admissions, no Tamil or quiet admissions, a warning for uncertain background audio, no new downloads for existing jobs, and all successful probes. Do not change the default pipeline based on this small set. A top-language check cannot establish that anyone gave an instruction or that mixed-language speech is understandable.

## Outcome at c9d6c21

[39 records](speech-screen.json) · [five fresh observations](../../../evidence/e6f5f0f63183d48019bd0b4b3d7350cf25ef6554181f86c46b3b05c27006c52f.txt) · [39 retained and replayed](../../../evidence/af91d2f6b8e61c1aa938389130ac5a6912c053ec117f402dcad3db29760ab3cf.txt) · [private timeline correction](../../decisions/0010-audio-clock.md).

| Group | Above energy floor | Voice admitted | English signal | Further observation |
| --- | --- | --- | --- | --- |
| English cooking | 3/3 | 3/3 | 3/3 | One first-window language probe each |
| English commentary | 1/1 | 1/1 | 1/1 | 9 ASR lines, 0 cooking cues, 0 truncated cues, 0 structured measures, 0 timed action markers |
| FLEURS Tamil read speech | 32/32 | 32/32 | 0/32 | The original multilingual model classified 30 Tamil and two Sinhala |
| Music and quiet room | 2/2 | 0/2 | 0/2 | Language stage skipped by design |
| Distant talk and kitchen sounds | 1/1 | 0/1 | 0/1 | Missed audible background voices. No language probe or transcript. Unclear instructional content |

The five new observations used 1,523, 889 and 877 ms for cooking, 135 ms for background talk and 7,295 ms for commentary including English decoding. The first includes the multilingual model load. Peak process RSS 1,461,160 KiB. The 32 auto labels are reused ASR decisions on the same verified PCM, not 32 further language calls. Zero errors across the 39 decisions. No model billed or visual call made. The reported counts are a suitability screen. Voice admission missed one of the 37 recordings with audible speech. There is no independent measure of intelligibility.

**Decision** · Accept the distinction in operator guidance. Keep the multilingual check experimental. The English classification separated the observed groups, but a different weight set is required and many transcripts mix languages. Selecting English on an interview cannot establish instructional content. No prospective user-facing accuracy or multilingual product claim. The background case shows why an automatic absence of speech must remain a detector result.

Reproduction requires the licensed originals above, earlier local controls and pinned multilingual weights. Run `make product-speech-controls` then `make product-speech-check` with the existing private receipts. Only `make product-speech-screen` allows missing measurements to run locally. It refuses to overwrite a reserved input. Original SHA-1, matching the source API, was `99420243442b70b62599e0d4086a9036b640962b` for Appam and `421a3ba887de760a499bee536f31826c4745fe8d` for COMREL. The combined local report contains no quoted speech.
