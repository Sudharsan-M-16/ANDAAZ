# The winter table · product preview

**Owner review only.** The 173.2 s preview shows the [private product build](build.md). Keep the [original RC1 handoff](../../submission/README.md) and its video together. No new competition entry, YouTube upload or cloud run.

The outputs under `artifacts/product/` are `ANDAAZ-product.mp4`, `ANDAAZ-product.en.srt` and `product-thumbnail.jpg`. The [media inventory](film.json) identifies the exact input revision, recordings, browser events, proof, production scripts and file hashes.

| Time | Look for | Evidence |
| --- | --- | --- |
| 0:00–0:27 | The cook says to add sugar. An earlier list gives a quantity. The spoken line leaves it open. A new host wants to reproduce a familiar dish for friends this winter. | [Shaai Sattar, excerpt and credits](../../../data/sources/mugu-bondibai.json) |
| 0:27–0:47 | Search for “lentil pudding”, follow a transcript line, listen to the name of the dish and stop at the end of the line. | [Browser actions and actual player positions](../../../evidence/6b6cf37beef3e43f5642bd0ffb3a94c82bb3baae749923fab5cc0159c7ff84c4.txt) |
| 0:47–1:31 | Hear the measures, seek the pour, compare B and C, revisit the unspoken amount and choose A and C manually when the model abstains. | [Recording controls](player.md) · [tested extracted build](../../../evidence/a7573d977a1dd1d76e6216d5d3f7cdbf1d26be995eef8ba76fc4adbb56a4277e.txt) |
| 1:31–2:05 | Strands Agents runs locally. At 1:36.48 the original command recording shows both real requests. The server returned C, then A, for the same photograph. At 1:58.64 the viewer shows an earlier recorded probe. | [Filmed SDK output](../../../evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt) · [filmed turns](../../release/film-proof.json) · [viewer turns](../strands-proof.json) |
| 2:05–2:30 | One Jollof study, the nearest-frame result, a bad description at the right time, and mobile inspection. | [Provisional study](../report.md) · [africaricecenter, excerpt and credits](../../../data/sources/jollof.json) |
| 2:30–2:53.2 | Follow the spoon, revisit the winter table and read the source and AI disclosures. | [Source licenses](../../../THIRD_PARTY_NOTICES.md) |

## How it was made

The [capture](../../../scripts/product/capture.mjs) drives a real Chromium session on the unpacked player ZIP. It asserts positions and no-selection behavior. There are 43.88 s of browser motion and 14 captured views, including two phone layouts. The [edit](../../../scripts/product/cut.json) identifies the seconds used. Motion includes deliberate holds for reading. Chapter timings use decoded motion. Browser event markers also include page scheduling delay.

The opening, seasonal setup, command recording and closing artwork are reused from the verified RC1 master. The command excerpt is the original filmed execution on 18 December. SDK elapsed times were 10,184 and 2,459 ms. The saved Evidence page has separate 9,761 and 2,369 ms observations. No inference was run to render this preview. The original score and speech bed are reused with one additional source line from 4.94–7.86 s of the same approved recording, aligned to the new browser shot. No synthetic voice, simulated controls, generated cooking images or private research clips. The frame comparison is a source inspection, with no claim that a model established a physical transition.

Use [Shaai Sattar’s original](https://www.youtube.com/watch?v=XDcVASDh8WI) and [africaricecenter’s original](https://www.youtube.com/watch?v=hqjQBRiLnhU) under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Excerpts were edited, resized, captioned, transcribed and annotated. Neither creator is presented as family or an endorser. Retain these credits, source links and [third-party notices](../../../THIRD_PARTY_NOTICES.md). The organizer’s “Andaaz Se” prompt inspired the project. ChatGPT assisted planning. Codex assisted implementation, provisional labels, tests, filming, captions, editing and music code.

## Recheck on the production machine

After [product reconstruction](build.md), use `make product-film-check` with the local recorded take, RC1 command images, original master and product files. Use `make product-film-edge` from WSL with Windows Node and Edge available. To re-render the exact edit in the working output directory, use `make product-film-render` with the private take, original source and same toolchain. Compare the resulting digests to the manifest. The verifier refuses to replace differing sealed files. A new capture with `node scripts/product/capture.mjs take2` has its own timing and requires review before a different cut. Git alone does not carry the originals, raw screen captures or finished films.

- [Render](../../../evidence/a04ecc81456f3d229c01c8dcfd71fab09f37db561f2bcc27db89ee5a57ae7673.txt) · 22 plates, 38 caption cues. Review corrected a temporary mismatch between the pair caption and visible pair, a card occlusion at the closing spoon shot and one 21.38 characters/s caption. Final captions are at most 18 characters/s.
- [Decode and verification](../../../evidence/6ba21326ce0ce60510ddbbe989f82993c9c0872930f0538231e52d6d855cdf42.txt) · 4,330 frames at 25 fps, 1920 × 1080 H.264, 48 kHz stereo AAC, −19.6 LUFS, −2.3 dB true peak. Four recorded command checkpoints and eight player samples were compared with the film. These checks verify sampled frames and file integrity. They do not independently validate model semantics.
- [Windows Edge](../../../evidence/f595e77883237556cc6e130ea2897a20a46165102e41935a32c8aa5ec9a85b69.txt) · 20 seeks followed by playback to the end at 4× across all 35 five-second windows. Full decoding and representative frame review supplement this automated, muted browser test. Human listening and pacing review remain open.
- [Negative tests](../../../evidence/a86fbc1eaf8fe3346837ab279229e9eb1b6170e862c47dae08b324a37c72100c.txt) include altered stream samples, dense captions, links, overwrite attempts and stale package inputs.
