# ANDAAZ checkpoint · 2026-12-20 UTC

**Phase 1 verified locally.** Started at clean 0215117. Code through b62e8c4.
Codex assisted with implementation, testing and review. No new spend, cloud
inference, push, publication or deployment. Hosted CI and Bedrock unverified.

## Resume

Run `make view` from this workspace. The lesson is in `frontend/public/lesson/`.
A fresh checkout needs `make setup`, `make source`, `make replay`, then
`make view`. Replay uses the [recorded result](evaluation/phase1-result.json)
and rechecks hashes without models. [README](../README.md) covers live runs.
Keep the original, model weights and generated lesson local.

- [Shaai Sattar's Mugu Bondibai](../data/sources/mugu-bondibai.json), CC BY 3.0.
  We used 0–64 seconds because the video ends at 67.949 s and audio continues
  to 86.601 s. The excerpt omits the finish. No imported subtitles or human
  changes. The heading follows the title card. The automatic transcript retains
  its own spelling. See [rights and source checks](evaluation/source-review.md).
- FFmpeg 6.1.1, Python 3.12.16, uv 0.13.17, Node 24.24.0, RTX 4070.
  Local faster-whisper 1.2.1 produced 11 utterances. Seven cue cards reference
  21 candidates. Four cues have no identified measure. Six have a visual
  match. The model abstained on mixing. Boiling and thickening stills show
  objects but cannot establish texture.
- AWS Strands Agents 1.70.0 sent the image and text blocks through Ollama
  0.40.23 to qwen3-vl:4b-instruct, digest 84f7ed8042fa. Bounded read-only
  GET /api/tags on localhost:11434 matched that digest after resuming.
  [Development evidence](evaluation/development.md) includes the reversed
  image check, cache and clean replay. All 25 lesson files matched locally.

## Verification

Prefixes identify raw files in [evidence](../evidence/) and the commands
in the [ledger](execution-ledger.jsonl). [Task registry](tasks.json) records
dependencies, acceptance criteria and the next task.

| Check | Observed result | Receipt |
| --- | --- | --- |
| Local inventory | Vision available, 8 s outer bound | 76beda94165f |
| make process | 7 live Strands calls, no provider failures | 22363179c6a7 |
| make replay | Result SHA-256 starts 505b99bdafa5 | 687cf24599bd |
| make verify | 119 Python and 16 frontend tests passed, all offline gates passed | 90a0edf4885d |
| make coverage | 99.01% including branches | afe88297a8c7 |
| make smoke | 6 Chromium tests passed, all 6 frame presentation times matched | 8b6f3c432ca3 |
| uv build --offline | Wheel and source distribution built | d6dd1ff89598 |
| make security-audit | No known findings for audited packages, local andaaz skipped by pip-audit | 471de1346f36 |

## Competition build

[Windows playback](windows.md), [mandatory Strands evidence](evaluation/aws-execution.md) and [one provisional Jollof trial](evaluation/report.md) verified. Keep the blind freeze at 595e761. Never rerun the held-out inference. The technical view and both lessons use the recorded outputs. From a clean checkout run `make setup`, `make sources`, `make archive`, then `make view` or `make view-windows`. The local archive is read-only. [Owner corrections](decisions/0005-owner-review.md), real earlier/selected inspection and [private intake](private.md) verified. The extra trial stays out of the submission. Private files and logs remain ignored. Offline candidate passed 182 Python tests, 23 frontend tests, 12 Chromium flows and 98.27% Python coverage. The release check independently matches all 47 lesson files and requires 3 app assets. At product freeze, hosted CI and publication were unverified. No cloud inference or new spend.

**Product freeze** `3757d7a4b056c287fd01bc181eb74f601c170e53`. [Manifest](release/candidate.json) covers the SDK proof, 50 source inputs and all 50 site files. [Clean-checkout receipt](../evidence/0a0ce3e2b0c83d9875524ae9729c1cf7d3191afe74d6a06b10a0239dd70578de.txt) confirms identical bytes. Only verified media, documentation and submission packaging follow. Keep the development recording probe separate from the held-out trial.

**Demo master** `artifacts/submission/ANDAAZ.mp4` is a 173.2 s local film. [Film proof](release/film.md) includes two fresh development calls, confirmed visible in the master. Complete decode, 37 captions, thumbnail and Windows Edge playback passed. A second render matched the movie, captions and thumbnail byte for byte. The 186 Python and 23 frontend tests passed with the new media gates. Keep captures and media outside Git. Public URL checks, owner eligibility and submission remain pending.

**Handoff** The [judging map and owner checklist](submission/README.md) cover all five criteria. [Release receipts](release/README.md) include the clean rebuild and extraction test at `0823445`. Source paths were removed only in derivative ZIP logs. The final local tag `winter-hacks-2026-rc1` identifies the handoff SHA and archive digest. Run `make kit`, `make kit-check`, then `make kit-movie` on Windows with WSL. Run `make clean-check` separately because browser suites share port 4172. The strict independent acceptance gate still returns 2. No cloud calls, uploads or submissions are part of these commands.

Commit `ccaeddf` records an earlier hosted run. The public repository and workflow returned 404 while signed out. Confirm the final SHA, review original history for local paths and obtain owner authorization before any public action. No signed-in actions or submissions were performed by this review.

## RC2 research · experiment/rc2-quality

**Decision · retain RC1.** [Quality matrix and judging evidence](evaluation/rc2/report.md). No RC2 tag, product or film update. [Fallback guard](../evidence/6425bf0cf82cd1c55ea84d16e31eff463dcd8fc7f4e3a57f03875c5624cd6906.txt) passed for tag `winter-hacks-2026-rc1` at `2534408bcac706f5cac11abee1b6c70fe765fca6`. Keep the original kit, film and Jollof study intact. Use the original release checkout for the [owner handoff](submission/README.md). No paid services, push or submission.

[Protocol](evaluation/rc2/protocol.md) and provisional development references fixed at `b6a284e`. The media wrapper exited 143, independent byte and frame verification succeeded (ab414b47). The [protected trial](evaluation/rc2/timing.md) preserved all seven Mugu and 11 baseline requests. Detection improved from 11/41 to 17/41 on development. Candidate coverage fell from 10/11 to 14/16. Only 3/13 descriptions were fully supported. The [second check](evaluation/rc2/observations.md) retained six and lacked vocabulary for four of six Mugu picks. [Intake](evaluation/rc2/private-intake.md) documents a rejected Ogg, verified common-stream derivative, zero-call retry and keyboard checks. Offline receipts are under `artifacts/rc2/`. Do not rerun the models.

**Blocked** · Preserve the [reserved source](evaluation/rc2/blind.json). Reviewer expected. Worksheet absent at check. The current candidate failed development promotion. Require an eligible candidate and human gates in the protocol before any holdout inference. No automatic retry.

## Ultimate product · product/ultimate

[Plan](plans/product.md) · [Evidence](evaluation/product/) · Preserve RC1 at 2534408 and research at e573f43. Do not use branch changes with the RC1 kit. No publication without approval.

Owner reported no spoken instructions. [Screening](evaluation/product/pumpkin-intake.json) recorded separately. No holdout inference, human attestation or eligibility claim. The original independent gate remains blocked.

[Visual study](evaluation/product/vision.md) · 77 bounded local calls, 77 verified offline. Checked 4B supported 7/10 captions, all on one clip. 8B lost exact hits. Keep both experimental. [Guard](../evidence/e104ba3fcfbc99b0e7fb1a5d4f452deeca9c185e17051fecbabebfb977428d05.txt) preserved RC1 and research.

[Word retrieval](evaluation/product/retrieval.md) · 37/51 literal pointers covering 37/41 reference quotes. Keep search distinct from inference. [Window trial](evaluation/product/window-results.json) rejected after 32 additional local calls and successful offline replay. Wider sampling violated the original clock on 6/15 selections. [Language study](evaluation/product/language.md) finished 134 CPU decodes, 134 offline replays. Tamil forced word edits fell from 358 to 249 of 489, with 1/32 exact sentences. Keep English-only intake.

[Private intake](decisions/0007-private-recovery.md) verified original Ogg, 1,419 decoded times, pause and resume across four Strands turns. Completed status and rerun added no calls. [Player checks](evaluation/product/player.md) fixed stale cue evidence and narrow search overflow. 17/17 browser tests plus private file playback passed. No new release.

[Contextual indexing](evaluation/product/anchors.md) · 12 local text calls, 3 incomplete. Grouping reduced extras from 12 to 5 at 39/41 provisionally matched operations. Keep full word search. [Control audio](evaluation/product/quiet.md) uses additional music and quiet recordings only, with no reserved cases.

[No-speech test](evaluation/product/quiet.md) · Two missing track durations recovered. Energy alone admitted 8 apparently unsupported lines, zero cues. Silero rejected both controls and preserved 35/35 spoken cases. New private jobs only. Two red review-storage tests reproduced ancestor-link and directory permission defects.

[Private storage](decisions/0008-owner-boundary.md) · ancestor redirection, shared journal and unsafe metadata regressions passed. 24 targeted checks and a real completed-job replay verified. Next isolate opt-in private review snapshots.

[Private confirmation](evaluation/product/review.md) · a test-only edit, withdrawal, tamper rejection and plain export invariance passed on two widths. No real journal edits. [Source measure protocol](evaluation/product/measures.md) · compare full-line retrieval with the old parser, including ranges and qualifiers.

19 December · [Source finder](evaluation/product/measures.md) · six of nine literal matches, nine of nine with digit equivalence vs four in the all-lines control. Accepted for private lookup only. Browser exercised all three matches including an uncued line. No change to the original measure count.

[Order stress test](evaluation/product/order-protocol.md) · 17 permutations registered before inference. An import failed under the harness. Scoped the repository path to each test, then all three passed. The original property arm remains frozen. The dependency audit found no known issues among audited packages. Local andaaz excluded by pip-audit.

[Position study](evaluation/product/order.md) · 17 local one-turn SDK calls, 17 reconciled without inference. Only 8/14 pairs kept the same photograph and 2/6 repeated descriptions had support. Reject the filter. Next check subword boundaries in private speech indexes.

[Word boundary](evaluation/product/retrieval.md) · 7 reproduced errors corrected, 17 targeted passes and unchanged development results. Preserve the unredacted failing log privately. Next block accidental home paths in new receipts.

[Receipts](decisions/0009-receipts.md) · rejected unsafe arguments and output, checked links and serialized chain updates under concurrent commands. 42 targeted passes. Next verify product status and original release protection.

[Audio clock](decisions/0010-audio-clock.md) · the new appam source reproduced shortened PCM. Kept the failed output privately, preserved identical video, restored two intervals and passed 24 checks. [Speech study](evaluation/product/speech-screen.md) fixes 39 cases and the advisory criteria before the new probes.

[Screen](evaluation/product/speech-screen.md) · 39 cases, five fresh probes, 39 checked offline. Background talk missed, no promoted language support. [Hosted RC1 evidence](evaluation/product/rc1-hosted.json) · GitHub main resolved to 2534408 and all 18 job steps succeeded in run 50310212995. Private at 03:55 UTC, public later the same day. This supersedes the missing CI confirmation for RC1 only. No push or submission.

[Build](evaluation/product/build.md) · 666c96d, 326 Python / 29 UI / 17 browser, 96.80% software coverage, two approved lessons rebuilt with identical bytes for all 50 files. Preview ZIP passed extracted 360/1280 browser checks after fixing a test selector. RC1 kit unchanged.

[Private film](evaluation/product/film.md) · 173.2 s 1080p25, 38 captions, all 4 SDK and 8 browser frame checks matched. Full decode, Windows Edge 20 seeks and 4× playback to the end. This uses the 666c96d private player and the recorded RC1 SDK proof. No promotion.

[Second blind source](evaluation/product/reserve.md) · metadata only. An 84 s voice-over candidate under CC BY 4.0 reserved before any playback or content screening. Keep both reserves sealed. No independent claims.

[Reserve ready](evaluation/product/reserve.md#preparation-and-status-after-registration) · 2,016 timestamps, offline UI checked at two widths with media disabled, independent file absent. Screening is explicitly excluded. No predictions on reserved sources.

[Inventory protocol](evaluation/product/inventory-protocol.md) · freeze the 20 pregraded photos proposed by either primary model, 40 local image-only calls maximum. Test whether removing the proposed answer suppresses mistakes without losing supported descriptions. Development only.

[Photo-only verification](evaluation/product/inventory.md) · 40 fresh local Strands turns, 40 cached on replay. All four eligible designs failed the fixed rule. The only error-free subset lost 4/9 supported claims and came from one recording. End prompt work on this material. No model promotion.

[Error attribution](evaluation/product/losses.md) · Only 12/31 visible actions had any candidate that was both exact and relevant, so selection alone cannot recover 19. Keep the nine-card inference limit separate from uncapped source search.

[Owner review](evaluation/product/report.md#owner-review-page) · open `artifacts/product/ANDAAZ-review.html` in Edge. Five RC1 chapter seeks, 37 captions, four study views and 33 linked decisions verified. Private preview stays separate. [Release decision and architecture](evaluation/product/report.md) · [Quality matrix](evaluation/product/quality.md).

[Disclosure review](evaluation/product/disclosure.md) · 5 further RC1 commits, zero Gitleaks flags. 221 subsequent research flags matched recomputed data identities through 140a0ea. RC1 Git still exposes home-directory names in 11 receipts. The packaged source ZIP has sanitized copies. Owner decision remains open on the exposed paths. No changed history. The earlier local review linked 54 paths.

[Final decision](evaluation/product/report.md) · retain the immutable RC1 submission. No RC2. The local preview, its film and experimental analysis are not a release. [Offline gate](../evidence/19893a7787c1372f1493168aaf69ff07631f50aea77b715109150974966c8970.txt) passed 344 Python and 29 UI tests. `make product-recount` reproduced four study summaries byte for byte with no raw media or inference. Independent review and an eligible candidate remain absent. Do not infer on reserved cases. Review the exposed paths privately. No new spending, visibility changes, push or submission.

[Navigation study](evaluation/product/navigation.md) · the same 51 available positions gave 12/31 → 18/31 exact development intervals with one earlier hit lost. Reject redistribution. Full lines reached 27/31 versus 26/31 from the word. Keep both controls. All 12 word and nine line starts and stops passed in Chromium. Frame callbacks reached 38 ms before and 17 ms beyond the requested boundary. No product change or new inference. [Recount at c3fb6bb](../evidence/3928341191d8c53dbb1cf525de955bdddbcaf53c6c152d010da37322bccd0323.txt) matched all five hashes and confirmed RC1 kit protection.

[Historical privacy review](evaluation/product/disclosure.md#older-files-and-metadata) · all 680 RC1 objects checked locally. 183 earlier files, no new path or email pattern matches beyond the 11 known receipts and GitHub noreply headers. Public visibility confirmed below.

[SDK request audit](evaluation/product/transport.md) · observed Strands agent, stream, adapter formatter and local client in order. Checks covered all seven approved inputs and the reversed film cue, 24 serialized JPEG positions and two deliberate swaps. HTTP transport was interrupted in every case, with zero model answers or retry. Live execution comes only from the retained receipts. No paid call, new inference, publication or deployment.

[Public RC1](evaluation/product/publication.md) · Anonymous checks on 19 December at 09:24 UTC found main and tag on 2534408 with successful hosted CI. All 241 tracked files matched both GitHub tree IDs and tag archive bytes. Both remote media prefixes and credited titles matched. No visibility change or push is needed. Review local directory names in the 11 public receipts. Keep this branch private.

[Owner page](evaluation/product/report.md#owner-review-page) · In Edge open `artifacts/product/ANDAAZ-review.html` and choose **Prepare submission**. Keyboard selection preserves the four RC1 fields. 62 local links, 33 decisions, four widths, 37 Edge captions and five chapter seeks verified. [Offline gate](../evidence/e64e0ebd6876b626f5f94acf38d94a12629e4f305dbc13781fa1e8e9de8a3ecb.txt) passed 364 Python and 29 UI tests, AWS, grading map and fallback protection. No YouTube URL supplied. No upload or form submission. Check event participation, student eligibility and history, then use only the RC1 film and original writeup.

[Film legibility](evaluation/product/report.md#owner-review-page) · Native captions covered part of the paused command on the local review page. Use **Captions below video**, either recorded answer and the two verified 1920 × 900 captures. [Browser checks](../evidence/74970a6d80a09e5a4356df5b2f1c6962e8023f2b0d6e38c541f8e7c4a84cab56.txt) confirmed 37/37 caption midpoints in Edge at each width and 64 local links at all four widths. [Offline verification](../evidence/8ee2b4e4be2eb21582c5b81b5c23b8567bf7e197a372429c58c15f75e5020272.txt) passed 366 Python and 29 UI tests. No film changes. Check YouTube separately after upload.

[Event study](evaluation/product/event-protocol.md) · Start at 240e384. Isolate private discovery, compare clock and actual frame availability on the three development excerpts. Preserve the protected release and both sealed recordings. No new public actions.

[Candidate study](evaluation/product/events.md) · Paging recovered 15 operations. Joint coverage was 20/31 after separate provisional frame review. [Next protocol](evaluation/product/operation-protocol.md) addresses qualifiers and editorial context. The first unadjusted FFmpeg read failed the PTS check. All 136 reviewed frames matched after preserving timestamps.

[Operation ablation](evaluation/product/operation-scores.json) · 41/43 provisional precision and 41/41 recall on word mentions. No independent score. [Sequence trial](evaluation/product/sequence-protocol.md) · [All 258 grades](evaluation/product/sequence-grades.json) sealed after [input freeze](evaluation/product/sequence-inputs.json). Run once, then score through the verified local cache. Use only the three development recordings.

[Six-view trial](evaluation/product/sequence.md) · Reject learned picks and descriptions. All 43 turns preserved despite incomplete GPU sampling. Carry forward original words and browsable frames only.

[Requirement map](requirements.jsonl) · Run `make requirements`. The map checks the supplied inventory, links, dependency graphs and receipt digests. Forty missing scenario or decision texts stay blocked. Passing graph checks do not establish semantic quality.

[Library evidence protocol](evaluation/product/lookup-protocol.md) · [32 retrieval and 28 answer probes](evaluation/product/lookup-cases.json), SHA-256 `23825f9a6d64762b88285b2cc1b07f32833bb988e0448a18881f03504f08fe51`. Provisional developer-authored probes only.

[Initial retrieval](evaluation/product/lookup-scores.json) · [Predeclared boundary correction](evaluation/product/lookup-revision.md). Keep all 60 probes. Portable UI in progress.

[Boundary evaluation](evaluation/product/lookup-boundary.json) · Preserve the missed habitually used can of paste and the mismatched boil/simmer label. No independent claim.

[Offline library](library.md) · Desktop and 360 px checks verified development and private job paths. Fixed early frame callback and scroll tracking. The final combined browser output is [preserved](../evidence/450a9c9a5313f54c20179dbbc6df0ecf558947e966d44afa2b03707e4c3b41f4.txt) across a session break without inferring its exit code. The [development](../evidence/12085a4d67bb9b27870cd8a8b79914a292e9849e014f6da09308e858038d23ee.txt) and [private checks](../evidence/9630f40677a2de2a00957b639b65aad3c15a3ec982ea07a005aef298e0103e3e.txt) ran individually with exit zero.

[Transfer study](evaluation/product/transfer-protocol.md) · [Frozen inputs](evaluation/product/transfer-lock.json) at `22ca5110483a092dfe4d7beb7c4c7214d5b396501a40a58a730f9ec5ba4059bf`. Run the three processes sequentially. Before resuming inspect `artifacts/ultimate/transfer-*.status` and the corresponding outputs. Never retry a reserved model call.

[Speech and owner time revisions](editions.md) · Timed replacements retain exact words and speaker labels. Silent or soundless recordings get owner notes only. Tested offline replay and withdrawal using temporary fixtures. Separate [language series](evaluation/product/transfer-protocol.md) in progress.

The first integration check rejected a proposed change to the study-pinned media probe. Restored its exact bytes from the existing commit. Kept picture-only inspection in the private input path and reran [41 targeted and 3 media checks](../evidence/31e9b62a3c20e3eda0ba8c5f6d5ec9d29cec96b4c688695cee6fa862227d29c4.txt). The freeze and its integrity check are unchanged.

[Speech transfer results](evaluation/product/transfer.md) · All 160 local turns replayed. Preserve the English default. [Opt-in transcription](dictation.md) with a [single approved intake run](../evidence/a0d1e4997ad12840a29f2d3066aa573d6a11bd65ba386e58c886fbcbe30935ba.txt), specific replay and edit history. No new evaluation material used.

[Cross-script actions and references](evaluation/product/indic.md) · Local offline Chromium check at 360 px verified two development citations. The English score and all prior clocks are unchanged. Font files and their OFL notices are pinned. No signed-off multilingual kitchen claims.

[Verified playback snapshots](vault.md) · Packed, checked and restored a development copy without access to the working job. [Offline tests](../evidence/b561971006e082cfae2574d02c3127f63861c82c62eb06bc3e71556b320b96a0.txt). Keep the application and private materials on authorized devices.

[Scoped withdrawal](private.md#withdraw-managed-derivatives) · [Disposable run](../evidence/afccc3103296d56d91e4a2600c741aa657e54117e8f1803d0353aa3ea920bc20.txt) verified absence of 42 outputs across private job, draft, review, editions and playback formats. Owner inputs retained. No removal of real owner files. Keep both evaluation reservations sealed.

[Motion study](evaluation/product/motion.md) · 2,104 source ticks, 43 mentions. Offer activity only for optional inspection. Retain original replay. [Provisional paired outcomes](evaluation/product/motion-scores.json). No inference or held-out evidence added.

[Private comparison](decisions/0015-temporal-views.md) · [Offline browser](../evidence/96114f25abdb9f21b6a7913a9e33246c0be8deb31f3d7a4d4668c362a1073822.txt) checked time, activity and neighboring positions. A transient decoder failure and a lost keyboard selection led to regression tests. [Branch coverage](../evidence/6e52e6adfba93cc9402edb91ac92b0558d63d8d64783e08626b9239ba32d2033.txt) is 761/854, below target. No new model or held-out claims.

[Attributed measures](evaluation/product/bindings.md) · Conditional speech remains unknown. All 12 secondary jumps reached the correct parent transcript in both browser sizes. Keep the new private reader. Next use only approved development material in a separate job sandbox.

[Mixed collection test](../scripts/product/mixed.py) · First source reuses the pasta development job. The second source is a verified 0–84 s licensed development derivative with digest `138ec65a98530451a81b0f9db7af4a308d0d2fd8bedcdfcad407a4a198b86da5`. One multilingual small Whisper draft using the local CPU. Check the persisted reservation and use `make mixed-check` after success. No new vision turn.

[Mixed source restore](vault.md) · [Before](../evidence/d02f5101c2da6a1080b7f26b503a29d1554f4ce8b19043e9886e9b1883c85189.txt) and [after](../evidence/a49deaf0ef5040db26ea8b453440e5bbccfbe2232a3f1c1bbdca0df4246a3384.txt) late selection changes. [One draft](../evidence/9818b58d428b81e7a07927e949a0f21082ee9183b74679717628f26800a08df8.txt) confirmed. [Offline restore](../evidence/2ee19df98d56ae7925e038fe187e6ac30007ad06307dffa019051c9e15185a23.txt) reached both recordings after workspace removal in the disposable test. Replay only.

[Receipt regression](../evidence/ad64f69769b9a0e5aba5c1e19f54ce48cd164806b5cecc79a176e4e498601911.txt) · [15 passing cases](../evidence/c2b8487e19f89a236f11c19df884052bb8f264acf3992e1db4a7b9d2624ce9b7.txt). Check both direct and command-line writes before creating evidence. Raw diagnostic paths stay private.

[Encoder study](../scripts/product/dual_assets.py) · Reviewed public base 75de2d55 and conversion dedd1e35. Local opt-in assets only, 412,354,647 bytes. Check hashes before local CPU use. The acquisition target reuses an existing file only on exact identity. No model outputs yet.

[Retrieval freeze](evaluation/product/dual-lock.json) · 9a66678c. [Protocol](evaluation/product/dual-protocol.md) and four scripts bound to 43 operations, 246 distinct views and the original graded controls before encoding. [7 tests](../evidence/b7135d025275ea01999e4b2c7fce7b7963ec7b7aa4e7e174c03e64e867ae7335.txt) and [freeze](../evidence/482f5d8e47827aad97b197d90b7697797ced59e20832dc4d2dd1792689408f19.txt). Run once, then replay only.

[Discriminative retrieval](evaluation/product/dual.md) · All nine candidate policies rejected. Keep existing learner views. Next quantify the available visual evidence across the full set of in-interval timestamps. No model calls for that audit.

[Development grid review](evaluation/product/grid-review.json) · Provisional grades 2fee0cde for 421 new pairs in [the inventory](evaluation/product/grid-cells.json) 839137a8, before comparing positions. Reuse earlier 309 decisions. No independent annotations.

[Full visible-interval review](evaluation/product/grid.md) · 730/730 graded development pairs, 24/31 reachable at the current review resolution. All 24 are available across the two manual replay modes. Keep both. Further sampling on this material has a limited ceiling.

[Private job recovery](private.md#pause-and-recovery-on-the-product-branch) · [47 tests](../evidence/a5fdac414807ccdd96b53f85f7a6d540b24b384477f92e9ee45fdd7541add699.txt) and [four interrupted processes](../evidence/3bdc6e38c26e420991a35b776b8477e88398d54bc1593de7730bc9e88148ca71.txt). Validate and resume intact work only. No new model calls.

[Import protocol](evaluation/product/import-protocol.md) · 997dcb8f. Reuse the authorized pasta waveform and automatic draft. Register a single small English hint and check the original ten provisional terms separately from WER.

[Language-bound import](dictation.md#add-a-file-directly) · Verified mobile offline playback. Both automatic and explicit English had a missing “mix” and an extra “add”. Check operation portability on all available development ASR variants.

[ASR and actions](evaluation/product/anchor-transfer.md) · 41/41 control pointers vs 40 and 36 on the same references. Keep the original decoder. All six missed terms across the two alternatives remain in the recognized audio text.

[Clause and continuation protocol](evaluation/product/link-protocol.md) · f4075109. Freeze comparison against 6e4e70ca and all nine existing transcripts before assigning candidate effects.

[Split speech](evaluation/product/links.md) · All three development decodes reached 41/41 pointers with different precision. New context adds six recovered mentions across decodes and one additional reachable visual target. No new model calls.

[Owner comparisons](editions.md#save-a-visual-comparison) · Versioned private views and explicit uncertainty. CLI, withdrawal, grounded lookup and offline restore verified with disposable test choices. Keep all model claims unchanged.

[Sound inputs](evaluation/product/acoustic-inputs.json) · dabcd531. Fixed CC0 development population. AudioSet mapping checked against upstream, local ONNX input and output contract inspected. No sound scores yet. Fetch only matching files with `make acoustic-clips`.

[Acoustic study freeze](evaluation/product/acoustic-lock.json) · b8b1acd3. [Policy](evaluation/product/acoustic-protocol.md), 156 individual CC0 WAVs checked, 10 tests. One CPU pass with `make acoustic-run`, then `make acoustic-replay` only. No clips or weights committed.

[Acoustic results](evaluation/product/acoustic-results.md) · 156 calls, 156 cached replay hits, identical score file 5544c211. Automatic tags rejected. [Classifier protocol](evaluation/product/sound-linear-protocol.md) frozen at 2cb74a88 before any ridge fit.

[Different-recordist scoring](evaluation/product/sound-linear.md) · Four extra policies rejected, no new calls. [Private listening trial](evaluation/product/listen-protocol.md) locked before scoring the pasta source. No fitting on cooking recordings.

Owner sound inspection · 13 synthetic tests before the licensed trial. Use `make listen-trial` once. Only `make listen-check` replays the sound profile. No learner labels.

[Listening results](decisions/0017-private-listening.md) · One licensed development source. Three weak searches, one interval. Verified replay of exact audio on desktop and phone widths. CLI and disposal verified in a temporary copy.

[Cross-language registration](evaluation/product/meaning-freeze.json) · SHA-256 3e12f48d. Cross-language matches, cold costs, absent queries and retained results are registered before scoring. `make meaning-run` once, then `make meaning-replay`.

[Cross-language results](evaluation/product/meaning.md) · The 184 batches reproduced offline. Related results are unsuitable for automatic answers. [Exact status and metric distances](evaluation/product/ultimate-distances.md).

[Local related phrases](decisions/0018-related-navigation.md) · Exact lexical matches stay first. Returned 25/25 verified source positions on both layouts, including the registered absent query, with no new assertions.

[Source connections](decisions/0019-culinary-connections.md) · 100/100 occurrence spans preserved through filtering and export. All 52 indexed terms browsed on both layouts.

[Recording guides](decisions/0020-recording-guide.md) · Private guide, JSON and print kept all timed lines and indexed ingredients. The transcript and each action are independently navigable. Preserve all 28 previous QA cases for paired comparison.

[Source question protocol](evaluation/product/questions-protocol.md) · Registered 60 additional developer probes, input SHA-256 4e616501. Retain the original 28 scores separately.

[Grounded questions](evaluation/product/questions.md) · 58/60 additional, prior 27/28 retained. Browser results matched all 88 recorded replies. Preserve misses. Reconcile the supplied missing definitions on this branch.

[Source reconciliation](evaluation/product/recovery.md) · 269 entries retained. Exact D26–39 and TM01–32 with 40 prior definition gaps closed, no approval inferred. [All 35 distances](evaluation/product/ultimate-distances.md). Local partial withdrawals report residual counts. Check the remaining interchange contracts separately.

[Offline v1 interchange](evaluation/product/interchange.md) · label and translation validation only. [Passage search protocol](evaluation/product/passages-protocol.md) registered before computing new representations. No reserved labels or user queries.

[Short passage search](evaluation/product/passages.md) · 45/60 archive recall at five, 53/60 single. All 196 rankings reproduced by the local search index. All absent queries suggested unrelated lines. Keep exploration separate from supported answers.

2026-12-20 UTC · [Source-linked quantities](evaluation/product/statements.md) verified. [All 35 distances](evaluation/product/ultimate-distances.md) refreshed. The cloud experiment remains separate and live calls are disabled.

20 December UTC · [Private frame candidates](evaluation/product/frames.md) verified on the licensed development proxy and disposable owner clips. No inference or public changes.

20 December UTC · [Private cue cards](evaluation/product/cards.md) now quarantine damaged claims and refuse missing source identity. The cited trials remain development evidence.

20 December UTC · [Visual evidence per view](evaluation/product/visibility.md) reached 16/31 joint and 8/10 hidden abstentions in the same reranking arm. Keep manual inspection. No promotion.

20 December UTC · [Signed-out nested reader](evaluation/product/mounted.md) passed at two widths. The zero-cue fixture retained transcript navigation. Historical product previews still require their recorded revision.

20 December UTC · [Source selection for search](evaluation/product/pointers.md) refused 12/12 absent queries only at 32/60 archive recall. Preserve the shipping passage method and grounded QA.

20 December UTC · [Language-specific speech](evaluation/product/ctc.md) replayed 64 paired cases. Both word error rates improved on read speech. Keep the existing default.

20 December UTC · [Tamil and Hindi draft reader](evaluation/product/indic-draft.md) verified on six composed read-speech regions. Explicit opt-in, no word alignment, no measured amounts.

20 December UTC · [Silence evidence](evaluation/product/audibility.md) added to new private speech. Replayed all 45 English development intervals. Manual fallback and terminal refusal reuse tested.

20 December UTC · [Timed kitchen sounds](evaluation/product/kitchen-protocol.md) frozen at `05453e680c9d`. Continue with `make kitchen-run` then `make kitchen-replay`. Reuse the private receipts.

20 December UTC · [Kitchen event timing](evaluation/product/kitchen.md) replayed 92/92 mixtures. All detectors missed the 90% event F1 criterion. Keep the listening workflow.

20 December UTC · [Motion context](evaluation/product/brackets-protocol.md) locked at `7f2d8a9c0525`. Resume with `make brackets-run` and `make brackets-replay`. Retain failed reservations.

20 December UTC · [Motion context](evaluation/product/brackets.md) rejected after all 43 turns replayed twice. [Private cue review](evaluation/product/card-reader.md) isolates damaged claims, supports mobile keyboard navigation and respects withdrawal.

20 December UTC · [Acoustic continuity](evaluation/product/continuity-protocol.md) frozen at `0450bb3c91d1`. Resume with `make continuity-replay` using only the earlier 92 recordings and receipts.

20 December UTC · [Continuity](evaluation/product/continuity.md) improved synthetic sound F1 to 24.49%. Rejected for automatic use. Next test source-side indexing for multilingual search.

20 December UTC · [Multilingual indexing](evaluation/product/expansion-protocol.md) frozen at `c3b9c5a25f5e`. Use `make expansion-run` once and `make expansion-replay` for checks. Reuse all completed turns.

20 December UTC · [Source-side expansion](evaluation/product/expansion.md) rejected after the online and cached scores matched. Preserve the existing 45/60 archive result. Next, add durable local run accounting.

20 December UTC · [Private execution allowance](evaluation/product/allowance.md) verified against disposable owners. `make local-budget` reads counts. Preserve unknown outcomes and earlier lessons. Next, bind the separate candidate workflow.

20 December UTC · [Run documents](evaluation/product/run-documents.md) passed the offline contract checks. The local selector and per-run replay remain separate acceptance work.

20 December UTC · [Private local selection](evaluation/product/selection.md) passed the offline workflow checks. Use `make inspect-manual` to preview. No automatic selection or quality promotion. Next, assess the new six-image transport on the earlier licensed development set.

20 December UTC · [Activity selection](evaluation/product/activity-protocol.md) registered at `da8f44561ad1`. Use `make activity-run` for missing local turns and `make activity-replay` to verify all prior turns without inference.

20 December UTC · Initial activity requests failed. [Diagnostics and revised freeze](evaluation/product/activity.md) at `ffccfa79849e`. Use `make activity-context-run` only for missing requests and `make activity-context-replay` for verification. `make activity-replay` checks the original failures.

20 December UTC · [Activity comparison](evaluation/product/activity.md) replayed exactly. All three rules failed promotion. Leave automatic selection off. Complete the remaining offline v1 document checks.

20 December UTC · [Offline interchange](evaluation/product/interchange.md) passed 210 checks. All 20 contract names are available. Two still depend on separate quality and evaluation work. Next, verify the proxy clock with synthetic media.

20 December UTC · [Clock and replay](evaluation/product/proxy-clock.md) passed for generated rotated media. Optional `make manual-proxy` precedes first manual intake. New checks also restored source wording in print. Next, verify paired evaluation outputs without sealed examples.

20 December UTC · [Paired development comparison](evaluation/product/comparison.md) verified with synthetic records. No independent metric changes. Next, test cached recognizer agreement without new model calls.

20 December UTC · [Recognizer agreement](evaluation/product/agreement-protocol.md) registered for 64 paired speech cases. Use `make agreement-score` then `make agreement-replay`. No model calls.

20 December UTC · [Speech agreement](evaluation/product/agreement.md) failed the primary criterion and replayed exactly. Retain the original decoder. Next, check whether presence detection can reduce acoustic false alarms.

20 December UTC · [Sound presence](evaluation/product/presence-protocol.md) enrolled with prior intervals fixed. Use `make presence-score` then `make presence-replay` for the offline comparison.

20 December UTC · [Recording-level detection](evaluation/product/presence.md) reduced false alarms and lost correct events. Retain private listening. Next, exercise all word and action links offline.

20 December UTC · [Complete keyboard replay](evaluation/product/word-links.md) passed on both layouts after fixing page focus. Fresh Python branch coverage was 1771/1970. Next, check uncovered failure paths.

20 December UTC · [Guard checks](evaluation/product/guards.md) found two integrity gaps and reached 93.00% Python package branch coverage. Next, bind actual selection stage timings and cover more recovery paths.

20 December UTC · [Selection timing and chapter validation](evaluation/product/trace-guards.md) passed. Package coverage reached 95.94%. Next, exercise a clean checkout with disposable inputs.

20 December UTC · [Offline rebuild check](evaluation/product/rebuild.md) ready. Run `make clean-product-check` on the committed revision before assigning results.

20 December UTC · The [rebuild](evaluation/product/rebuild.md) detected and isolated two harness failures. [Background retrieval controls](evaluation/product/background-protocol.md) are frozen from cache. Run the clean rebuild and score the frozen policy.

20 December UTC · [Reference-based retrieval](evaluation/product/background.md) failed promotion on the 60 archive paraphrases. Keep the existing short passages and retain all losses.

20 December UTC · [Clean product comparison](evaluation/product/rebuild.md) reproduced all nine outputs at 801bbf7. Both clones passed. Next, compare combined visual and acoustic evidence across the development recordings.

20 December UTC · [Visual and acoustic ranking](evaluation/product/fusion-protocol.md) registered all three folds after reproducing the 43 per-view decisions. Score and replay the frozen policy.

20 December UTC · [Sound and timing comparison](evaluation/product/fusion.md) reproduced from 7af81af. Three lost joint hits preclude promotion. Next, test shareable log boundaries with synthetic private markers.

20 December UTC · [Private log controls](evaluation/product/receipt-scope.md) covered 516 receipts. Historical pattern matches remain. Next, isolate offline derivative approval checks from owner intake.

20 December UTC · [Submission recheck](evaluation/product/entry-check.md) verified anonymous RC1 access and the local handoff. YouTube upload, eligibility and final submission remain with the owner.

20 December UTC · [Private media limits](evaluation/product/process-limits.md) passed 107 checks. [Task links](evaluation/product/traceability.md) now cover all original groups. Approval rehearsal passed in temporary storage and the [cue comparison](evaluation/product/proposals-protocol.md) is frozen. Finish local export and score proposals.

20 December UTC · [Action proposals](evaluation/product/proposals.md) gained one reference over the lexical control. Both models made false additions. Continue with the approved offline export.

20 December UTC · [Reviewed offline lesson](evaluation/product/demo-scope.md) passed 112 keyboard jumps. All 27 local routes returned 404 after withdrawal. No publication. Next, finish bounds on reader construction.

20 December UTC · [Bounded reader checks](evaluation/product/process-limits.md) passed. 1533 Python tests covered 1963/2046 branches. Next, connect private stage timings to the verified owner workflow.

20 December UTC · [Private stage reports](evaluation/product/selection.md) distinguish the original work from playback and retain unavailable values on earlier jobs. Next, address the remaining cited question misses.

**Next task** — up-qa-language. See [registry](tasks.json).
