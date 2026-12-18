# What the demonstration shows

The local master is `artifacts/submission/ANDAAZ.mp4`, **2:53.200**. It is
a caption-led edit with the cook's recorded voice. It includes no synthetic
narrator. The [caption file](../submission/ANDAAZ.en.srt) matches the burned-in
text, with speaker labels for source speech. The visual record and
[checksums](film.json) describe this exact cut. A separate owner kit contains
the video, SRT and thumbnail. The media stays outside Git.

## From a real command to the screen

The [player](candidate.json) came from `3757d7a4b056c287fd01bc181eb74f601c170e53`.
The [film probe](film-proof.json) ran on `c991e67914ae6fb7d516a5cd5a847c9f6616b63b`
after the product freeze. The [original stdout](../../evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt)
and trace bind the input SHA-256 values, model revision, raw responses, token
counts, clock readings and exit. At 1:36.48, Playwright records the real
output of `make vision-check` on the **development** water cue. The capture
places the submitted images above stdout as each order arrives. It displays
the model configuration from the command, omits its long digests and holds
the completed responses for reading. No lines are typed or simulated.

| Film time | What appears | SDK evidence |
| --- | --- | --- |
| 1:39.4 | Original order, spoken line and three pictures | Strands 1.70.0 calls OllamaModel, which uses local qwen3-vl:4b-instruct |
| 1:47.8 | The first response chose C | 10,184 ms, 3,439 input and 38 output tokens, end_turn |
| 1:51.1 | The same quote with pictures in reverse order | Fresh second call with reversed image hashes |
| 1:55.3 | The second response chose A, exit 0 | 2,459 ms, 3,439 input and 38 output tokens, end_turn |

Both selected the frame at **30.750 s**. The timings measure the individual
SDK invocations. The two views of the same request do not establish selection
accuracy. The app at 1:58.64 replays the [earlier preserved run](../evaluation/aws-execution.md)
with its own times. Viewing the site never triggers inference. No AWS cloud
resource or subscription is involved.

## How the cut was made

- [Playwright](../../scripts/film/capture.mjs) exercised the local production
  site, taking 21 real screenshots and recording 14 actions with a pointer
  marker. [Command capture](../../scripts/film/probe.mjs) reads stdout while
  the agent runs. The [edit](../../scripts/film/edit.json) uses the actual
  capture timestamps. Browser recording times drifted slightly from the click
  clock. The 8-second water segment plays over 8.4 seconds to align it with
  the recorded words. Mobile views are Playwright emulations. The comparison
  is a crop of the actual dialog.
- The opening and closing use licensed source footage from Shaai Sattar.
  The ingredient graphic at 0:12.6 is a source still. The quantity seen on
  it is editorial context. The product checks spoken amounts and performs
  no OCR. The second lesson uses images from africaricecenter. Adaptations,
  links, licenses and dependencies are in [the notices](../../THIRD_PARTY_NOTICES.md).
- [Artwork](../../scripts/film/art.mjs) uses Chromium, local Ubuntu Sans,
  DejaVu Serif and DejaVu Sans Mono. No font files ship. Ubuntu Fonts use
  the [Ubuntu Font Licence](https://ubuntu.com/legal/font-licence).
  [DejaVu licensing](https://dejavu-fonts.github.io/License.html) covers
  the other installed typefaces. The [sound script](../../scripts/film/sound.mjs)
  generates an original instrumental score from notes and oscillators, mixing
  it between the licensed spoken excerpts. No sample packs or commercial
  music services were used. Codex assisted with capture, edits, music code,
  captions and verification. Only the recorded speaker is heard.
- FFmpeg encoded 4,330 frames at 25 fps, 1920×1080 H.264 with stereo
  48 kHz AAC. Integrated loudness measured −19.7 LUFS, true peak −2.2 dB.
  The [second render](../../evidence/ceb58d1d240f8a4a0620172a28fa78e42cb9a1483961cdd88a40cab56c75c657.txt)
  started without encoded scene files and matched all three hashes. Isolated
  [Windows Edge playback](../../evidence/1938529ccbfbb1337efd5a5a7c19e7df6fba5f5df506be75936b69e91a477112.txt)
  advanced after eight seeks and reached the end. Visual inspection covered
  the problem, mobile views, real playback, comparison, abstention, both
  calls, error case and credits. No independent usability result is asserted.

## Reproduce and inspect

After [source setup](../../README.md), run `make film-receipts` for the
offline trace and caption checks. With both rebuilt lessons run
`make build && make freeze-check`. To display the actual past stdout offline,
run `node scripts/film/probe.mjs --replay` with Playwright Chromium installed.
This writes explicitly labelled stills to `artifacts/review/command-replay/`.

Place the three finished assets under `artifacts/submission/` to run
`make film-check`. It verifies both streams, full decode, levels, duration,
caption text and thumbnail against the reviewed digests. For Windows and WSL,
`make film-playback` checks Edge without a network or a signed-in profile.

The optional local production archive expands to `artifacts/film/` at the
repository root. `make film-captures` compares the recorded command screens
with the upper 900 rows of the finished movie at all four times above. At
half resolution the mean absolute luma differences measured 1.788, 0.656,
1.872 and 0.805 on a 0–255 scale. The check rejects a mean above four or
more than 0.1% of pixels differing by over 36. Checksums detect changed bytes.
These are local evidence checks without third-party attestation.

For a fresh render, use a spare checkout with the same toolchain, fonts,
licensed originals and the recorded production archive. Run `make film-render`
after building the site. The renderer writes the three finished assets. It
never runs a model. Repeating the clicks or collecting a fresh local probe
creates different timestamps and requires a new edit. Neither can replace
this film's recordings. For a separate development check use `make vision-check`
from a Git checkout as described in [the SDK guide](../evaluation/aws-execution.md).
Do not rerun the held-out trial.
