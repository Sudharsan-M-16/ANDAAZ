# Listen and verify a multilingual draft

Use the [private intake](private.md) with a current owner or licence record. The experimental path works on this checkout with the [reviewed multilingual Whisper files](evaluation/product/language.md). It needs no study data, GPU, Ollama, public endpoint or account. Install no code from a model repository. Files are read only from the exact `artifacts/product/language/whisper` or `large-v3` folder with the sizes and revisions in [the local asset allowlist](../scripts/product/language_assets.py). Unavailable files stop decoding. [Timed human entry](editions.md) works independently.

## Add a file directly

Run `make add-clip` and enter the recording path, a separate [permission JSON](private.md) including the title, and a language hint. Keep both files in owner-controlled directories. The command copies the authorized source into an empty intake, verifies the existing copy on a repeat, runs the small multilingual decoder if needed and builds a private offline reader. It refuses to switch an active recording. Preserve the whole prior intake privately before changing sources. The reader shows a speech draft with replay markers. Use [local processing](private.md) for the separate English visual model.

For noninteractive use run `timeout 15m .venv/bin/python -m scripts.add_clip --recording "$CLIP" --permission "$PERMISSION" --language auto` with both environment variables set to real files. Add `--check-only` to validate without copying or decoding, or `--cached-only` to require the selected draft already exists. The latter still admits the authorized recording into the workspace. Use `--model large-v3` only when its reviewed weights are available.

[Input checks](../evidence/81c512c33421c7fe7284d76b8d6cf64fbc607293721e64b74c923ebbaf81871f.txt) · [Paired run](../evidence/56b01ad7109a786474858f2d521151bbcd0f3720cb23bf26aa96c05f5efae793.txt) · [Offline replay](../evidence/8502eeb38989ee8e3048548ccaf21f52e7bc0dee6e111d7c86f27604deb25903.txt) · [Protocol](evaluation/product/import-protocol.md). On the identical 59,125 ms pasta input the supplied English hint and automatic language detection gave identical words and timings, nine lines and 145/146 linked tokens. Both located 9/10 provisional references among ten pointers. Both omitted “mix” and had one extra “add”. One setup plus decode took 6.112 s with the hint, the earlier default took 6.283 s. This single run establishes no speed or accuracy advantage. Keep automatic mode as the default.

## Work with the current intake

1. Select one decoder and language mode. Run `make dictate-small-auto`. Use `ta`, `hi` or `en` in place of `auto` for a known language. To request a larger decoder explicitly, use a target such as `make dictate-large-v3-hi`. Automatic mode accepts only a detected English, Hindi or Tamil track. A forced mode records the supplied language. No claim of automatic code-switch support.
2. Run `make draft-read-small-auto` with the same suffix. Open the printed local file. Hear the audio, select any timed line or linked word and verify the transcription. The reader labels drafts and withholds measurements. A draft is unreviewed even when a sentence looks correct.
3. To correct a draft, use `.venv/bin/python -m scripts.editions status --draft small auto` and the [edition workflow](editions.md) with the same two options on apply, replay, withdraw and read. An attributed transcript replacement keeps the original draft unchanged. For a collection, set `"edition":"draft","reviews":false,"draft":{"variant":"small","hint":"auto"}` on the current permit entry.

The decoder loads only pinned local assets. It validates the mono waveform, checks for speech with verified Silero weights, runs VAD with time restoration, disables previous-text conditioning and uses int8 CPU inference with six threads, temperature zero, beam five and word timestamps. A marker is durable before each invocation. The request digest includes source, permission, audio, normalized video, decoder, software, settings and hint. Reopening a matching request replays its saved result. Partial files, alien files, changed permissions, invalid clocks and unsupported languages fail closed. A failed or interrupted first turn allows one explicit retry using `timeout 12m .venv/bin/python -m scripts.dictate small auto --retry`. A structurally stored response that fails playback validation stays unrenderable. Use human input if the line times or voice overlap cannot be verified. Keep the private directory and cached raw response out of public exports.

## Tamil and Hindi line drafts

For a known language you can select a separate local [IndicConformer decoder](evaluation/product/ctc.md). It uses the [reviewed AI4Bharat export and vocabulary by Sulabh Katiyar](evaluation/product/ctc-protocol.md). The default stays on Whisper. For the alternate decoder, `make ctc-verify` checks existing weights. If needed, `make ctc-acquire` is a separate network download of approximately 986 MB of public model files. The decoder runs on CPU under Linux with `bwrap`, `prlimit` and user namespaces available. Decoding never downloads a missing model.

| Language | Decode the current intake | Open the cached result | Export the private transcript |
|---|---|---|---|
| Tamil | `make dictate-indic-ta` | `make draft-read-indic-ta` | `make statements-indic-ta` |
| Hindi | `make dictate-indic-hi` | `make draft-read-indic-hi` | `make statements-indic-hi` |

For direct file entry select `--model indic --language ta` or `--model indic --language hi`. No automatic or mixed-language mode is available for these models. The same suffixes work with `make cards-indic-ta` and `make cards-indic-hi`. Inspect or correct a draft through `scripts.editions` with `--draft indic ta` or `--draft indic hi`.

Each line covers a detected stretch of voice. Continuous stretches over 12 seconds are split evenly and may cut words. A detector can miss speech and can also pick up unrelated voices. Silent and blank windows contribute no text. Replaying the line is the only timing claim. Word times are absent and the exported confidence fields are null. Listen before making corrections. Measurements remain withheld. Each model and hint uses its own draft and revision history. Retirement of the recording includes those records.

New attempts also record [per-line silence checks](evaluation/product/audibility.md) in the private response. Reopening the draft recomputes each decision from its audio. Prior receipts retain their original checks. A recording below the volume threshold needs human review.

## What was tested

[Protocol](evaluation/product/dictation-protocol.md) · [Fresh development intake](../evidence/a0d1e4997ad12840a29f2d3066aa573d6a11bd65ba386e58c886fbcbe30935ba.txt) · [Cached build and browser](../evidence/9845d2f2a73f1b90fafab33c00747867127d4d76802780cf4657ee06ec871c6a.txt) · [Retrieval regression](../evidence/a2e22549c51b9882ea7172cd1f877b02d799e468db08c425d89df74426e6478e.txt)

A single authorized 59.125 s English pasta recording gave nine lines, 145/146 usable word clocks and ten action mentions in the small multilingual draft. Original English job on the same proxy had nine lines, 150 usable clocks and eleven mentions. The new path did not replace it. Setup and decode took 6.283 s and peak process RSS was 1,066,888 KiB. The older four vision calls are replayed as part of checking the original job. The draft path made no vision calls. A second invocation with recognition disabled verified the receipt. Two identical builds and an offline Chromium check at 360 px verified the warning, keyboard word seek, quantity refusal and no HTTP requests.

[Clock inspection](../evidence/8857e94b4776f9c10c20cde24a44b7107ddcdeb3f0d19c4c684b3333c4c52f9c.txt) · `make speech-clocks` reads only explicit cached development results. Across 32 examples per row, counts compare recognizer tokens that have exact clocks with complete whitespace-separated terms covered by a single clock. Neither denominator is a transcription accuracy score. There were zero rejected line clocks in this diagnostic.

| Language and model | Linked tokens | Complete terms | Terms spanning multiple tokens |
|---|---|---|---|
| English small.en | 728/729 | 722/726 | 3 |
| English small | 727/728 | 723/726 | 2 |
| English large-v3 | 722/723 | 716/720 | 3 |
| Hindi small | 738/772 | 736/771 | 1 |
| Hindi large-v3 | 741/749 | 731/744 | 5 |
| Tamil small | 533/537 | 533/537 | 0 |
| Tamil large-v3 | 498/498 | 489/493 | 4 |

[Actual language error measurements](evaluation/product/transfer.md) use a different fixed research configuration and read-speech corpus. No independently labelled natural multilingual kitchen clip was available. Do not report these numbers as end-to-end cooking accuracy.
