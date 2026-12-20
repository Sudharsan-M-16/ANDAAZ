# Language transfer diagnostic

Predeclared on 18 December 2026 before any additional ASR. Keep the current English model for private production unless performance, language scope, rights, workflow, human confirmation and independent checks justify a change. Never feed the test or reserved recordings.

* [Systran multilingual Whisper small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120), MIT, CTranslate2 weights originally converted from OpenAI Whisper. [FLEURS](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/ta_in) by Google, Conneau et al., [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Tamil, India development audio and accompanying text. Credit the [dataset paper](https://arxiv.org/abs/2205.12446). No rehosting, voice extraction for identification or public transcripts.
* [Local hashes](../../../evidence/1df66a661f07d40223affbaf6fe9a1f065cf7bf9855d71f05511bafafb7fa3d7.txt). [Downloader](../../../scripts/product/language_assets.py) pins HTTPS origins, commits, sizes and verified Git blob IDs or LFS SHA-256. First request stopped on an unfamiliar redirect. Added only the exact [documented US CDN](https://huggingface.co/docs/hub/models-downloading). A distributor's download endpoint is not an ANDAAZ cloud integration. No credentials or token, install, repository code, pickle or custom model loader. Inspect only exact audio members in memory. No tar extraction to disk.
* Fix the first 32 distinct sentence IDs in order of SHA-256 of the WAV filename. Keep every selected case. Compare the multilingual model with forced Tamil and automatic detection on the same examples. Use 16 kHz audio, CPU int8, six threads, beam 5, temperature 0, words on, conditioning on previous text. Use TSV normalized transcription, Unicode NFC, lowercase, punctuation folded to spaces, whitespace collapsed. Measure pooled edit distance over whitespace tokens and separately non-whitespace Unicode code points including combining marks. Record empty, error, exact, language-detection counts, elapsed time, sample seconds, peak memory and hashes. No manual editing of recognized output. Missing results count as full deletions. This sample of read speech cannot establish accuracy on recipes, spontaneous Tamil or code-switching.
* On the original three English development excerpts, compare fixed English-language multilingual ASR with the cached English-only decode using the existing literal and diagnostic token overlap and phrase measures. Keep diagnosis separate from any WER claim. Paired material and all outcomes including failures remain visible. No change to frozen labels, grammar, model selection or source material. Development only.

## Second model decision, before its first decode

The 32 small-model forced-language turns required 358 edits over 489 words. That error rate motivates an explicit capacity comparison. Repeat exactly the same protocol and all 67 cases once on [Systran large-v3](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) (MIT, CTranslate2 data converted from OpenAI Whisper). Keep all decoding settings including int8 CPU fixed. The 4070 works for Ollama, but local CTranslate2 lacks the required cuBLAS and cuDNN shared libraries. No system changes. Compare pooled edit counts, resource use and English coverage before any recommendation. Do not promote on this diagnostic.

## Results · development speech only

[Small](language-results.json) · [large-v3](large-results.json) · [paired recount](../../../evidence/25ccbc701256c190e9bf1a12e1ab80fb3d4baa63f4c145d20d17b263ea82ff71.txt)

| Model · language | Word edits / 489 | Character edits / 3,959 | Exact / 32 | Decoder seconds |
| --- | --- | --- | --- | --- |
| Small · Tamil | 358 | 1,169 | 0 | 117.900 |
| Small · automatic | 359 | 1,346 | 0 | 197.193 |
| Large-v3 · Tamil | 249 | 545 | 1 | 530.903 |
| Large-v3 · automatic | 252 | 753 | 1 | 728.072 |

All four passes used the same 396.020 s. Zero empty or failed decodes. Both automatic passes identified Tamil on 30/32 sentences. The forced language setting is supplied by the operator. Character counts are Unicode code points after normalization. For forced Tamil the pooled word error rate fell from 73.2% to 50.9%. Large-v3 improved 27, tied 4 and worsened 1. Dropping each sentence once gave a 19.33 to 23.72 percentage point reduction. Under automatic detection these counts were 27, 3 and 2 with a reduction of 18.91 to 23.29 points. These retrospective sensitivity ranges describe this sample. They give no confidence bound on other speakers or settings.

| English development model | Transcript overlap / 408 | Whole phrases / 41 | Unusable word times | ASR segments | Decoder seconds |
| --- | --- | --- | --- | --- | --- |
| Cached small.en | 402 | 34 | 3/645 | 45 | Separate run |
| Small | 401 | 34 | 3/645 | 62 | 32.838 |
| Large-v3 | 400 | 33 | 19/657 | 51 | 167.236 |

The three recordings are paired by exact audio and baseline results. All three models recovered 6/9 measures literally, 9/9 allowing number spellings. This diagnostic does not measure correct ingredient association. Both multilingual models removed the single long segment, with no phrase gain. Keep small.en. Reject replacing it or claiming conversational Tamil, Tanglish or Hindi support. Investigate human-timed transcript import with contributor consent before automatic translation. Test natural speech with code switching, ingredient terms and masked units before considering a change.

The [first run](../../../evidence/150cfba05c94220d23b1a11dca8cd7df453154b3561e8252967c507867ae44c5.txt) and [second run](large-run.txt) made 67 new decodes each and used 990,960 and 5,110,384 KiB peak Python RSS respectively. CPU contention, different cache states and one order of execution limit timing comparisons. An interrupted session lost the large-run wrapper exit status. Its console labeled the challenger column small even in large mode. The pinned revision and manifest identify large-v3, and the console label is now corrected.

Use `make product-language-score` without models or private inputs to check the pairs and aggregates. With the original private inputs and cached turns, `make product-language-check product-large-check` verifies the raw data, configuration and report bytes. [Small replay](../../../evidence/b8c47088e63230feddd77303c3fa450127d5b33b73002d0163ad5a40cf573a02.txt) and [large replay](../../../evidence/25c827a88c7ec29227279fb5059734b52f0e5e1a06e92fe2dc9a2a4ff4d6e43d.txt) each completed with 67 cached and zero fresh turns. The separate asset and run commands require the source terms, disk and time described above. Do not overwrite historical results.
