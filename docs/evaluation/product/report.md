# ANDAAZ · evidence and release decision

**Use the original RC1 film, writeup and repository revision together for Winter Hacks.** Keep the separate product preview private. No RC2 qualifies. A learner can find more of the original speech, but additional multimodal decisions still contain unsupported wording. The independent acceptance study cannot proceed.

[33 decisions](quality.md) · [Error analysis](losses.md) · [Model comparisons](vision.md) · [Player verification](build.md) · [Private film](film.md) · [Public RC1 and remaining steps](publication.md)

## What to use

| Purpose | Revision | Local artifact | State |
| --- | --- | --- | --- |
| Winter Hacks | `winter-hacks-2026-rc1` at `2534408bcac706f5cac11abee1b6c70fe765fca6` | `artifacts/submission/ANDAAZ-Winter-Hacks-2534408bcac7.zip` and `artifacts/submission/ANDAAZ.mp4` | [Public repository checked](publication.md). Verified local film. No YouTube link or submission receipt. |
| Frozen research | `e573f43c08611d3489d14953a1501ded4e131055` | [RC2 findings](../rc2/report.md) | Preserved experimental checkpoint. |
| Private product review | Player at `666c96d530db4402560817bf3df64b0a185123b8` | `artifacts/product/ANDAAZ-private-preview.zip` and `artifacts/product/ANDAAZ-product.mp4` | Local preview only. Later research and reporting do not change this player. |

For playback, extract the selected player ZIP, run `node play.mjs` in the directory containing that file with Node 24, then open `http://127.0.0.1:5174/`. Run one player at a time. In the private preview, search for “lentil pudding”, replay the full line, then compare the pour at 30.750 seconds. On the mixing cue compare two photos while the model's abstention remains visible. The recordings are excerpts from credited creators, not family interviews.

**Review the public history.** [Eleven original receipts](disclosure.md) include 62 references to local home directories. The source ZIP in the private kit redacts them. The public Git history and GitHub tag download retain them. These checks did not change access or history.

## Owner review page

Open `artifacts/product/ANDAAZ-review.html` directly in Edge. Keep the checkout and both installed kits in place. Select **1:36 AWS** for the original command. Under **Research**, switch recordings to inspect the same denominator throughout each comparison. Under **Decisions**, select **Blocked** to see the four open evidence or authorization issues. Choose **Prepare submission** to access the four verified text fields and film assets. Use **Open RC1 handoff** for the original package. The experimental film is linked separately at the bottom.

**Reading the filmed evidence.** Choose **Captions below video** to follow the original SRT without covering the picture. Select it again to restore the previous native caption setting. At **Two letters, one pour**, choose **Pause film at 1:47.8** or **Pause film at 1:55.3**. The panels quote the recorded model response and display the letter, source time, invocation duration, token counts and stopping reason. The full-size links open the original command captures in separate tabs. They remain available on this workstation when the browser lacks H.264 support.

| Local check | Observed result |
| --- | --- |
| [Original Edge inspection](../../../evidence/a133c862488ea71e76a59724acf78814d5872973084a160e749c15a6edd454d5.txt) | With CC showing on a paused frame at 360 px, the native overlay covered command output. At 1366 px it covered the timing on the final line. This was a visual review at the four sampled times. |
| [Trace binding](../../../evidence/fa4a9a82967353cefdeab95317b1b7614e623061babc255833d883911886d20a.txt) | Altered response time, different command, wrong playback positions, replaced files and linked or damaged captures were rejected. Missing images are labelled unavailable. |
| [Edge and Chromium](../../../evidence/74970a6d80a09e5a4356df5b2f1c6962e8023f2b0d6e38c541f8e7c4a84cab56.txt) | In Edge at 360 and 1366 px, all 37 caption midpoints matched the SRT below the player and both response jumps focused the paused film. Turning captions back on in the player closed the alternative display. Five chapter seeks and SDK playback passed. |
| Same browser check | At 320, 360, 1280 and 1366 px, the two original 1920 × 900 captures opened by keyboard. All 64 local links resolved. Four study views, 33 decisions and all four RC1 text selections passed. No overflow, network requests or axe WCAG 2.0/2.1 A/AA findings in the tested states. Linux Chromium showed the media fallback. |

Run `make product-review` locally to rebuild the reading copy. Run `make product-review-check product-review-edge` for the browser checks with the installed workstation assets. The optional full-size links require `artifacts/film/probe/first.png` and `exit.png` from the original production archive. The page [verifies the recorded turns](../../../scripts/product/desk.py) against the [actual command](../../release/film-proof.json) and verifies the captures against the [film manifest](../../release/film.json). The approval fields use verified bytes from the original kit.

These results cover a local player and emulated widths. Paused controls can still mask the bottom of a small video. The captions below it and the separate full-size capture address that case locally. Physical device, assistive technology and YouTube playback require separate review. This change leaves both films and the submission kit intact.

## Architecture and authority

```mermaid
flowchart TD
    Source["Owner permission and local original"] --> Media["FFmpeg proxy, audio timeline and image hashes"]
    Media --> Speech["Local faster-whisper · English"]
    Speech --> Index["Transcript and optional word index"]
    Speech --> Cue["Bounded cue and source measure rules"]
    Media --> Frames["Three decoded JPEGs per cue"]
    Cue --> Request["Exact utterance and image labels"]
    Frames --> Request
    Request --> Agent["AWS Strands Agents 1.70.0 · local agent and OllamaModel"]
    Agent --> Model["Ollama on loopback · Qwen3-VL 4B"]
    Model --> Agent
    Agent --> Check["Closed answer, timing, identity and abstention checks"]
    Check --> Evidence["Immutable cue decisions and run receipts"]
    Index --> Private["Offline private learner view"]
    Evidence --> Private
    Review["Optional separate owner journal"] --> Projection["Revision-bound private copy"]
    Private --> Projection
    Approved["Only two approved lesson manifests and saved runs"] --> Catalog["Read-only cookbook and technical evidence"]
```

[New-recording operation](../../private.md) requires local permission. Run `make local-check` first. In this branch `make local-prepare` stops after indexing, `make local-step` adds one visual cue, and `make local-resume` finishes eligible work. `make local-status` checks the journal. A pending model turn stops automatic replay. A clean pause occurs between cues. `make local-viewer` excludes decisions and `make local-reviewed-viewer` includes the latest verified private correction. These are local files with media. They must never enter the public archive.

**AWS execution gate · met for the technical route.** [StrandsLocal](../../../src/andaaz/strands_local.py) gives a tool-free Strands agent the actual quote and ordered JPEG bytes. The SDK builds and executes the multimodal turn, streams the local model response and records completion and usage. Ollama provides perception. ANDAAZ owns the time mapping, candidate identities, validation, attempt limits and qualified language. Only an invalid answer permits a second attempt. A transport failure or timeout stops. No additional AWS service or cloud account operation is claimed.

| Evidence on screen | First order | Reversed | How to check |
| --- | --- | --- | --- |
| Recorded command, 1:36.48–1:58.64 | C, 10,184 ms | A, 2,459 ms | [Fresh command](../../../evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt) · [Film trace](../../release/film-proof.json) |
| Earlier probe in viewer | C, 9,761 ms | A, 2,369 ms | [Saved trace](../strands-proof.json) · [SDK responsibilities](../aws-execution.md) |

All four turns chose the same source image at 30.750 s. One order reversal on one development example is an execution check. The broader [position study](order.md) kept the same image in only 8/14 pairs. The films contain recorded real execution. The archive uses saved decisions and makes no live model call. The [private Ogg run](private-intake.txt) completed one turn before pause, three after resume and zero on completed replay.

The [offline transport check](transport.md) exercised seven original development inputs and the filmed reverse order. It observed the Strands agent, streaming adapter, request formatter and Ollama client in that order for all eight. All 24 serialized image positions matched. The test blocked transport deliberately. Its eight induced failures had no retry, answer or cache write. Only the original receipts above document completed inference.

## What improved and what failed

The [frozen Jollof trial](../report.md) remains unchanged. Detection was 6/14, exact candidate coverage 3/6 and exact model picks 2/6 versus 3/6 nearest. Both methods hit 4/6 with two seconds of slack. All 18 image references were valid. The model called a paste grains. Independent semantic quality is unknown.

**All comparisons below use separate development material.** Three licensed English recordings, 41 provisional AI-assisted reference actions, 31 visible and ten hidden. Preserve the [matching procedure](../rc2/protocol.md), including half-open targets, unmatched references and the fixed two-second comparison. Effects on this set do not establish accuracy on another recording.

| Question | Observation | Decision |
| --- | --- | --- |
| Are the words available? | [402/408 reference tokens](retrieval.md) occurred within comparison windows. Only 34/41 short quotes matched contiguously. Three of 645 word intervals were ineligible as precise anchors. | Keep the line accessible. These counts cannot establish word error rate. |
| Does splitting fix missed actions? | [Long lines and protected segments](../rc2/timing.md) raised matches from 11/41 to 17/41. Conditional candidate hits fell from 10/11 to 14/16. The detector can emit at most 27/41 here. | Keep the bounded card budget and separate it from speech lookup. |
| Can a new model fix the remaining misses? | [Only 12/31 visible actions](losses.md) had an exact relevant option. First and nearest found 9 and 8 of these. Checked properties found 10 at 4B and 9 at 8B. Only 6/31 resulted in a useful exact description for either checked model. | Investigate detection and candidate construction before another model. |
| Are the descriptions safe to inherit? | [Original 4B wording](vision.md) had support on 3/13 selections. The checked property vocabulary gave 7/10 supported, all from eggplant. [Wider windows](retrieval.md) lost useful evidence. [Photo-only checks](inventory.md) either kept errors or lost supported descriptions. | Reject promotion. No automatic rewrite, calibration or user-confirmation claim. |
| What about speech-only methods? | The [text control](../rc2/timing.md) cannot pick images. Five of seven generated measures exceeded the protected grammar. The product emitted zero out-of-grammar measures among three, with only 1/9 reference strings recovered. [Literal lookup](measures.md) found 6/9 and left the measurements untouched. | Accept private navigation only. Phrase matches do not bind an ingredient to an amount. |
| Do contextual models improve lookup? | Of [12 local text turns](anchors.md), three were incomplete. The 4B lexical filter found 39/41 with 48 pointers. A post hoc first-per-clause rule found 39/41 with 44. | No automatic instruction claim. Keep search, including ordinary commentary and uncued lines. |
| Can word jumps replace the full line? | [Timing study](navigation.md) found 27/31 visible intervals reached by the whole line and 26/31 from the word. At the same 51-position budget, spreading samples gave 18/31 exact versus 12/31 with early triples, losing one prior hit. | Keep both playback controls. Reject redistribution. The recorded video clock can cross a playback boundary by a frame. |
| Do language and sound generalize? | [Tamil read speech](language.md) improved with large-v3 but only one of 32 sentences matched. [Voice screening](speech-screen.md) missed distant voices. An English commentary yielded nine lines and no detected cues. | Keep intake English only. Screening a track cannot certify spoken instructions. |

The [model resource table](vision.md), [language timings](language.md) and [40-turn cost and memory profile](inventory.md) distinguish SDK time, wall time, CPU ASR and sampled GPU peaks. The separate 59.125 s [intake run](../../decisions/0007-private-recovery.md) took 72.693 s for preparation, 13.988 s for transcription and indexing, and 18.789 s in Strands. These stages exclude the manual pause and other work. No additional API, infrastructure or subscription spend was incurred. No electricity or account billing audit was performed.

## Verification and internal challenge

The following is internal critique by the development assistant. No independent human endorsement is implied.

| Perspective | Objection and evidence | Disposition |
| --- | --- | --- |
| AI research | Five correct captions can conceal nine suppressed picks and dependence on one clip. [Case omissions](inventory-results.json) expose this. | No promotion or new holdout run. |
| Software engineering | A normalized file may have fewer audio samples than the clock demands. [Gap tests](../../decisions/0010-audio-clock.md) verify the repaired two intervals. | Accept private recovery within tested bounds. |
| Security | A local journal needs trustworthy parents, and logs can expose paths. [Directory checks](../../decisions/0008-owner-boundary.md) and [ledger checks](../../decisions/0009-receipts.md) strengthen this branch. | RC1 is for the read-only lessons. Use a trusted private workspace. Review the 11 receipts now visible on GitHub. |
| Accessibility | Keyboard tests cannot stand in for human use. [Browser checks](player.md) cover navigation, overflow and selected axe rules. | Physical assistive-technology review outstanding. |
| First-time learner | A missed cue once exposed another line's claim. [Regression test](../../../frontend/e2e/product.spec.ts) checks the actual speech owner. | Keep search and stale-card repair in the preview. |
| Traditional cooking contributor | A family correction can be mistaken for the cook's words. [Separate review](review.md) preserves the original unknown after an edit. | No fabricated family attribution. No private export by default. |
| AWS technical judge | A logo would not demonstrate orchestration. [Real inputs, streamed answer and source](../../release/film.md) appear in the recording. | Technical integration evidenced. Personal eligibility remains separate. |
| Hackathon judge | A larger number of checked tests does not repair the failed baseline. [Original video map](../../submission/README.md) points to the actual failure. | Pair the honest film with its matching revision. |

The [clean checkout](build.md) reconstructed 50/50 site files offline from verified originals and saved runs. Fresh model answers may differ. With local dependencies in place, `make verify` runs the deterministic engineering gate. `make product-score product-inventory-score product-losses` recounts the fixed records. The production workstation can also run `make product-protect product-film-check` against the local media. Keep the ignored media, raw recordings, private labels and credentials outside Git.

### Recount without owner data

`make product-recount` reads the committed analysis at HEAD. It extracts the analysis code, supporting schemas in code, scoring data and selected development records into a temporary tree. It omits the generated summaries, including the [navigation comparison](navigation-results.json), and regenerates each before checking the original digest. It uses the already installed Python environment. No private recordings, jobs, model weights, generated site, blind labels or inference calls enter this recount.

The [earlier offline gate](../../../evidence/19893a7787c1372f1493168aaf69ff07631f50aea77b715109150974966c8970.txt) ran against the analysis through `ea78af9` with the new [recount command](../../../scripts/product/recount.sh). All four outputs matched byte for byte. The [vision table](vision-results.json), [position comparisons](order-results.json), [photo-only trial](inventory-results.json) and [loss breakdown](losses.json) depend on the recorded provisional grades. Reconstructing their arithmetic cannot independently verify the labels or the unpublished raw responses. The same check paired the Tamil speech records and passed 344 Python tests, 29 UI tests, the AWS and film receipts, the five judging mappings and RC1 protection checks. The public receipt replaces one local checkout prefix and retains the original digest. The separate browser counts are in [build verification](build.md) and [owner review](#owner-review-page).

The [five-summary check at c3fb6bb](../../../evidence/3928341191d8c53dbb1cf525de955bdddbcaf53c6c152d010da37322bccd0323.txt) also rebuilt the word navigation analysis. All five SHA-256 digests matched. It verified the competition tag, comparison against the protected study, release ZIP, MP4, English captions and thumbnail. A [test collection failure](../../../evidence/b97a8ce7f686caca8daa5b8f01c593f9de7918892edf920e25c43da0f091bd84.txt) under the pytest console launcher exposed a checkout import dependency. The navigation tests scope the import path to the test module. Both the console launcher and the full repository gate then passed.

## Winter Hacks decision

[Organizer brief](https://www.wemakedevs.org/aws/winter) and [rules](https://www.wemakedevs.org/aws/winter/rules) checked 19 December. The [five-criterion crosswalk](../../submission/README.md) remains the release reference. There is no live presentation or invented weighting.

| Official criterion | Original film | Claim within the evidence |
| --- | --- | --- |
| Idea and impact | 0:00–0:38 and 2:30–2:44 | Someone hosting a winter gathering for the first time can replay how a traditional dish is made. Learner benefit has no independent estimate. |
| Built on AWS | 1:30–2:05 | Local Strands Agents executes the image and text request in the recorded command. |
| Design and usability | 0:27–1:12 | Actual mobile layout, replay, selected photograph and comparison. |
| The execution | 0:38–1:30 and 2:05–2:30 | Working lesson, unknown, abstention, baseline and semantic failure. |
| The demo video | Entire 2:53.2 | [Verified MP4](../../release/film.md), captions, credits and disclosure. External playback link pending. |

The 32 commits reachable from the RC1 tag have committer dates between 17 December 18:24:17 UTC and 18 December 13:46:51 UTC. Dates are consistent with the event window. They cannot prove authorship or the absence of earlier implementation. Planning and AI assistance must remain disclosed.

[Hosted RC1 run](https://github.com/Sudharsan-M-16/ANDAAZ/actions/runs/50310212995/job/155186277465) passed at the exact RC1 commit. The [signed-out comparison](publication.md) confirmed a public main and release tag on 19 December at 14:54 IST. All 241 public file identities matched. No push or visibility change is needed. Retain RC1 and keep this experimental branch local.

The [remaining owner steps](publication.md#finish-the-entry) cover entrant eligibility and check-in, review of historical paths, licenses and the full film, an unlisted or public YouTube upload, signed-out playback and one form submission. Aim for 18:00 IST on 20 December. The last full minute before Sunday midnight is 23:59 IST. The actual entry form controls.

## Research priorities after the deadline

1. Separate the search for a visible action from the speech clock. In the [bounded scheduling study](navigation.md) even exhaustive in-window sampling could reach only 21/31 visible references. Keep wider navigation distinct from visual claims, which require a verified frame.
2. Test candidate recall at the level of the action, including partially visible, overlapping, negative and off-camera examples. Separate speech and visual search windows explicitly before any wider sampling.
3. Collect permissioned, independently marked cooking sessions from distinct speakers. Cover Tamil and Tanglish with native review. Keep [pumpkin screening](pumpkin-intake.json) and the [additional reserve](reserve.md) sealed until development, owner and independent review gates are met. Never use an AI attestation.
4. Compare future visual strategies only on eligible fresh evidence. Measure selection, unsupported details, abstentions, study-level uncertainty and latency. Prioritize unassisted learner and contributor tasks before expanding to generated answers.
