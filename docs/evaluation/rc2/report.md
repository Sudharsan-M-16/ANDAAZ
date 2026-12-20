# ANDAAZ release decision · keep RC1

18 December 2026 · `experiment/rc2-quality` · Local development study

**Use `winter-hacks-2026-rc1` at `2534408bcac706f5cac11abee1b6c70fe765fca6` for owner review.** No RC2 tag, replacement film, publication or submission. The [fallback check](../../../evidence/6425bf0cf82cd1c55ea84d16e31eff463dcd8fc7f4e3a57f03875c5624cd6906.txt) verifies the annotated tag, commit, application, frozen study, prior evidence and SHA-256 of the original ZIP, film, captions and thumbnail.

The trial recovered six additional temporal matches and three additional exact selections. **None of the three new selections supported its entire description.** The more cautious second check improved wording on this development set but would leave most of the original pudding lesson without a representable observation. This fails the [promotion criteria](protocol.md#promotion) even before independent evaluation. The filmed product and submission copy stay together at RC1.

[Development evidence](comparison.json) · [All trials](timing.md) · [Quality matrix](#quality-matrix) · [Judging map](#winter-hacks-judging-map) · [Owner handoff](../../submission/README.md)

## What was measured

The [Jollof report](../report.md), [freeze](../freeze.json) and [scores](../../../evals/results/summary.json) remain unchanged. The original provisional study found 6/14 instructions, 3/6 candidate hits, 2/6 exact model hits versus 3/6 nearest, 4/6 within two seconds for both and 18/18 valid candidate references. The tomato paste was incorrectly described as grains. No rerun, relabelling or correction of that result took place.

**All comparisons below use three other licensed development excerpts.** The [source register](sources.json), [preprocessing and scoring protocol](protocol.md) and [reference hashes](development.json) were committed at `b6a284e` before the ASR and selection runs. Codex assisted with development, reference annotation and visual review. No independent human accuracy or generalization claim follows. One excerpt shares the Mugu creator. Actions within a recording are correlated, and the two noodle misses share a target interval.

We ran the RC1 method on these inputs, then tested a variant that preserves every existing request, splits or joins only missed speech with verified word offsets, and moves the last sample on new cues to the last eligible tick. The three systems for each variant share the same cue set. The nearest control uses exactly the same pictures. The transcript-only control gets no images. [Original cases](rc1-results.json) and [trial cases](trial-results.json) include misses and abstentions. There were no unmatched predictions or provider failures in either main comparison.

| Measure | RC1 on development | Protected trial | Interpretation |
| --- | ---: | ---: | --- |
| Temporal precision | 11/11 | 17/17 | Overlap or start within two seconds can credit the wrong operation. |
| Temporal recall | 11/41 | 17/41 | 30 → 24 missed. With nine slots per recording even 27/41 falls short of 90%. |
| Temporal F1 | 22/52 (0.423) | 34/58 (0.586) | Same one-to-one matching rule. |
| Exact candidate coverage, matched visible | 10/11 | 14/16 | 90.9% → 87.5%. Both fall short of 95%. |
| Candidate coverage, two seconds | 10/11 | 15/16 | Same matched denominator. |
| Exact candidates, all visible | 10/31 | 14/31 | Four additional targets reached. |
| Exact model / nearest, matched visible | 7/11 · 5/11 | 10/16 · 8/16 | Three more exact model hits. The conditional fraction fell slightly. |
| Model / nearest within two seconds | 9/11 · 10/11 | 12/16 · 15/16 | Nearest retains the lead with slack. |
| Exact model hits / all picks | 7/10 | 10/13 | Median distance 0 ms for 10 and 13 selections. These two measures exclude abstentions. |
| Correct abstentions / all hidden or speech-only references | 0/10 | 1/10 | One → four total abstentions. Missing a cue earns no credit. |
| Relevant selected pictures | 7/10 | 10/13 | Provisional visual review only. The 90% independent target remains unmeasured. |
| Fully supported descriptions | 3/10 | 3/13 | Correct timing and a valid image do not establish wording. |
| Original measure phrases recovered | 1/9 | 1/9 | Reference phrase match, including qualifiers. |
| Measures outside grammar · absent from speech | 0/3 · 0/3 | 0/3 · 0/3 | No violation observed in three claims. Ingredient association still needs review. |
| Missing amounts marked unknown | 4/11 | 6/11 | Five missed. |
| Image references verified | 33/33 | 51/51 | 33 reused. Each bound to source, decoded time and reconstructed image. |

The text-only control recovered 1/9 → 2/9 phrases and 3/11 → 4/11 unknowns. Of its emitted phrases, 0/5 → 0/7 were unquoted and 3/5 → 5/7 fell outside the conservative grammar. No text-only frame score applies. Full numerators, denominators and medians are in [comparison.json](comparison.json).

### Results by recording

Each cell runs from the original method to the trial. The three timing columns after detection use matched visible references. The two review columns use all selected pictures.

| Recording | Detected | Candidates | Model exact | Nearest exact | Relevant | Fully supported |
| --- | --- | --- | --- | --- | --- | --- |
| Pasta sauce | 1/10 → 4/10 | 1/1 → 3/3 | 1/1 → 2/3 | 1/1 → 2/3 | 1/1 → 2/2 | 1/1 → 1/2 |
| Eggplant curry | 7/15 → 9/15 | 7/7 → 9/9 | 5/7 → 7/9 | 4/7 → 6/9 | 6/7 → 8/9 | 2/7 → 2/9 |
| Shirataki noodles | 3/16 → 4/16 | 2/3 → 2/4 | 1/3 → 1/4 | 0/3 → 0/4 | 0/2 → 0/2 | 0/2 → 0/2 |

The noodle excerpt had one exact hit in each run and no relevant selection under [visual review](trial-review.json). That discrepancy is why timing alone cannot carry a release decision.

## Which changes survived the experiments?

| Deficiency and cause | Attempt and acceptance condition | Observation and decision |
| --- | --- | --- |
| RC1 excludes utterances over 12 seconds. Indiscriminate splitting can detach qualifiers or evict a working cue. | Evaluate [nine segmentation policies on three grids](timing.md). Require exact source text, unchanged measurements and preserved old requests. | Long sentences alone reached 13/41. The broader vocabulary reached 19/41 with a false positive. The protected variant reached 17/41, preserved all 11 original requests and [all seven Mugu requests](trial-inputs.json), and truncated one. Keep for research only. |
| Narration can precede the visual target. | Keep the first two probes and move the third later on new cues. Check every decoded time against the half-open interval. | 13/16 → 14/16 reachable on the protected rows. The extra picture at 40.375 s did not elicit a selection. Neither unreachable target has an eligible decoded frame. |
| A timestamp can be correct by accident. | Compare the nearest, first, second and last pictures, plus a policy requiring the model to agree with nearest. Preserve abstention and never copy a description to another picture. | [Position controls](reach.json) give 11/16, 8/16 and 8/16 exact for A, B, C. These always pick, even for the hidden action. [Agreement](diagnostic-cases.json) drops the trial to 2/16 with 15 abstentions, versus 1/11 at baseline. Reject both automatic replacement and compulsory agreement. |
| The closed vocabulary overstates vessel, ingredient or action. | Strip unsupported specificity and check the same property on the selected image without the quote. Preserve supported evidence and existing lesson coverage. | [Projection and verification](observations.md) moved from 3/13 supported to 6/9 displayed without a call, then 6/6 displayed after nine calls. Seven of 13 lost descriptions, only 5/6 retained facts were relevant, and only 2/6 Mugu observations fit the vocabulary. Reject replacement. |
| Unit rules miss count phrases in mixed statements. | [Locate verbatim counts](count-results.json) with exact parent offsets, word times and hashes. Require the original uncertainty to survive. | Two additional reference matches would take recovery to 3/9. Both are outside the frozen grammar. Replacing unknowns would wrongly clear one missing amount. Keep as a diagnostic only. |
| Other ways of joining speech may affect recall. | [Score the same unmerged decode](diagnostic-cases.json) without more calls. | 12/41 detected, 11/11 candidates but only 11/31 across all visible references, 7/11 exact nearest. No basis for substitution. |

### Why further sampling stopped

[Each visible reference](reach.json) has one first barrier to an exact hit. The trial's 31 cases divide into 15 undetected, one target outside speech, one with no decoded frame in the overlap, two abstentions with a reachable target, two wrong selections and ten exact hits. RC1 had 20 undetected, one with no decoded frame in the overlap, one reachable abstention, two wrong selections and seven exact hits.

Both trial misses at the candidate stage involve the same 62.000–64.750 s noodle interval. One utterance ended at 61.420 s. The next began at 64.740 s. Its first eligible decoded picture at 64.750 s is already outside the target. Even the full 24 fps timeline supplies no missing hit inside these utterances. Changing the time contract, using the labels to shift a picture or counting that boundary as correct would change the experiment. The position comparisons and loss breakdown are post hoc diagnostics. No confidence calibration or new transition claim is justified by three recordings.

## AWS execution and resource accounting

**The AWS component is the local Strands Agents Python SDK 1.70.0.** The [production adapter](../../../src/andaaz/strands_local.py) constructs a tool-free `Agent`, labels three JPEGs, supplies the quote and invokes `Agent.invoke_async`. The SDK's `OllamaModel` handles the multimodal exchange and reports completion, cycle count and usage. Ollama runs `qwen3-vl:4b-instruct` locally. Python does media decoding, local English transcription with faster-whisper, cue detection, [decision validation](../../../src/andaaz/alignment.py) and time resolution. The model cannot set the timestamp, output an amount through the visual channel or invoke a tool. The player displays retained decisions.

The [34-turn trace](sdk-trace.json) binds the full weights digest, prompt version, configuration, ordered image hashes, quote and response hashes, selected ID or abstention, timestamps and token counts. Each of 17 visual turns has a separate text control. Eleven pairs occur in both variants and count once. All 34 ended after one cycle. The adapter disables SDK retries and sets a 128-token output cap. The visual selector permits up to two attempts on bad output, a 75-second outer timeout per attempt and no retry on timeout or transport failure. [The filmed probe](../../release/film-proof.json) is a separate RC1 execution. These records support local open-source AWS use. No AWS cloud service, account balance or billing credit is claimed.

| Work | Fresh SDK turns | SDK time | Other measured resources |
| --- | ---: | ---: | --- |
| Shared ASR | 0 | N/A | 645 words, 30.072 s wall, 172.825 s process CPU, 1,238,408 KiB peak RSS |
| Original evaluation | 22 | 38.980 s | 50.046 s batch wall, 38,809 in / 540 out tokens, 95,484 KiB Python peak RSS |
| Protected trial | 12 | 24.055 s | 37.013 s batch wall, 21,098 in / 265 out tokens, 95,220 KiB Python peak RSS, 22 reused calls |
| [Image-only checks](camera-results.json) | 9 | 8.369 s | 10,386 in / 153 out tokens, no new selections |
| [Separate private intake](private-intake.md) | 3 | 15.877 s | Three cues, two picks, one abstention. Verified retry added zero calls. |

These rows account for 46 fresh SDK turns across the listed experiments. No chargeable provider operations. **$0 incremental service spend.** Different cache states preclude a speed claim. Process figures exclude the Ollama server, GPU memory and power. The [batch totals](comparison.json) exclude transcription and some preparation. No earlier production call is counted as new work.

## Quality matrix

| Dimension | Baseline | Attempt and observed change | Decision and remaining limit |
| --- | --- | --- | --- |
| Architecture and maintenance | [Frozen modules and contracts](../../release/candidate.json) | Isolated all new methods under [research scripts](../../../scripts/rc2/trial.py). No application, lockfile or frontend diff. | Preserve RC1. Integrating new windows or observation wording would require versioned contracts. |
| Evidence and reasoning | [Jollof](../report.md) showed an incorrect description despite valid references. | Word segmentation increased development coverage. Full support stayed at three. [Image checks](observations.md) narrowed claims too far. | Reject promotion. An exact frame cannot establish a material or a change of state by itself. |
| Originality | [Organizer inspiration](../../submission/credits.md) acknowledged. | [New recording](private-intake.md) exercised alternatives, source jumps and an abstention outside the two public examples. | Keep inspectable evidence and explicit uncertainty. No novelty or learner-gain claim. |
| Meaningful AWS integration | [SDK workflow](../aws-execution.md) and actual film capture | Bound 17 multimodal calls and 17 controls to [distinct receipts](sdk-trace.json), including reuse. | Technical route verified. Retain local provider. Organizers decide eligibility. |
| Functional completeness | Two lessons, [owner corrections](../../decisions/0005-owner-review.md), [local intake](../../private.md) | Original Ogg failed because audio outlasted video. A private CC BY-SA 4.0 derivative ending at the last whole common frame produced a 1,419-frame lesson. | Keep the safe refusal and documented private preparation. No automated recovery for all containers or resumption after every interruption. |
| Design and accessibility | [RC1 keyboard, captions and comparison coverage](../../../frontend/e2e/archive.spec.ts) | [Chromium](../../../evidence/8b0e35d8ff94cfc9348aa98a06ef93dc33fe4b6d2b296967013dd691568594b6.txt) confirmed 18 keyboard seeks and matching images at 360 and 1366 px, no HTTP. Both new selections were first so no earlier image existed. | Retain the player. Narrow header crowding remains. No independent usability study. |
| Independent evaluation | One provisional frozen trial | [Fresh 90-second source](blind.json) isolated. [Worksheet check](../../../evidence/71f55475add4010628dd9c403995877aaa2c8bbfa1a1ff52532191ac59fbab63.txt) returned 2. No labels received at check time. | Blocked. No inference on this source. A worksheet alone cannot authorize release. |
| Security and privacy | [RC1 checks and audit scope](../../release/README.md) | [Private tests](private-intake.md) rejected missing permission and changed viewer media. Trace checks reject altered identities. [Worksheet validation](../../../scripts/rc2/worksheet.py) rejects conflicting fields. | Keep sources, original quotes, labels and raw turns local. No new dependency. Review historical paths before visibility changes. |
| Reproducibility | [50-file rebuild](../../../evidence/0a0ce3e2b0c83d9875524ae9729c1cf7d3191afe74d6a06b10a0239dd70578de.txt) from retained decisions | [Reconciliation](../../../evidence/9e89d187423c58906837b1b45c7f7df27f8688e05ae649626e54ce597eca7082.txt) checks the fixed ASR, hashes, JPEG bytes, raw responses and metrics. | Keep the original build. New inference may differ. Hashes cannot reproduce private annotations. |
| Performance and resources | All 22 paired baseline turns were fresh. | 12 extra turns for six new pairs. Nine additional property checks. | Cache reused correctly. No speedup or cross-device claim. |
| Cultural and festive relevance | [Winter hosting story](../../submission/writeup.md) and Maldivian pudding | Checked original creator credit in the new workflow. Additional material is restricted to research. | Retain the original winter use case. No family or seasonal-origin claim. |
| Demonstration | [173.200 s film](../../release/film.md), 1080p with source speech and captions | [Rechecked](../../../evidence/6425bf0cf82cd1c55ea84d16e31eff463dcd8fc7f4e3a57f03875c5624cd6906.txt) film, subtitles and thumbnail against original hashes. | Keep RC1 cut. Check the hosted transcode after owner upload. |
| Submission readiness | [Kit and owner steps](../../submission/README.md) | Exact archive digest verified. Kept experimental results out of the submission. | Local candidate only. Student and entrant checks, external links, final hosted CI and submission remain unverified. |
| Zero additional spend | Existing local hardware and models | 46 fresh local turns across the listed runs. No cloud resources created. | $0 incremental provider spend. Existing hardware, internet, subscriptions and electricity are outside the accounting. |

## Winter Hacks judging map

The [organizer overview](https://www.wemakedevs.org/aws/winter) and [rules](https://www.wemakedevs.org/aws/winter/rules) govern the entry. The [existing scene map](../../submission/judging.json) stays authoritative for the film. No invented weights or research numbers appear in that cut.

| Criterion | RC1 footage | Submission evidence and limitation |
| --- | --- | --- |
| Idea and impact | 0:00–0:38 and 2:30–2:44 | [Writeup](../../submission/writeup.md) and [source](../../../data/sources/mugu-bondibai.json). A winter host checks a spoken omission against the recorded sugar slide. No claimed family connection or measured learning gain. |
| Built on AWS | 1:30–2:05 | [Architecture](../../submission/architecture.svg), [actual output](../../../evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt) and [capture](../../release/film-proof.json). From 1:36.48 two fresh Strands calls choose C then A in reversed order at 30.750 s. The later evidence page replays a different recorded run. |
| Design and usability | 0:27–1:12 | [Keyboard and mobile checks](../../../frontend/e2e/archive.spec.ts) and [Windows evidence](../../windows.md) support tap-to-replay, exact frame inspection and comparison. No accessibility certification. |
| The execution | 0:38–1:30 and 2:05–2:30 | [Working release](../../release/README.md) and [all Jollof cases](../../../evals/results/per_case.csv). Unknowns, abstention, the stronger nearest result and a visible error remain on screen. |
| The demo video | 0:00–2:53.2 | [Master checks](../../release/film.json), [English captions](../../submission/ANDAAZ.en.srt), [upload copy](../../submission/youtube.txt) and [attribution](../../submission/credits.md). Hosted playback awaits approval and upload. |

## Reproduce the decision

Use the research branch with the existing locked environment. Commands below do not run inference.

| Command | Input and interpretation |
| --- | --- |
| `.venv/bin/pytest -q tests/test_rc2.py -k public_reconciliation` | Recount the timing denominators and match each decision to its SDK trace from the tracked, redacted artifacts alone. This checks internal consistency only. |
| `.venv/bin/pytest -q tests/test_rc2.py` | [52 passing checks](../../../evidence/fb42c75450cceb6473f0d2f6413ffaf1563da926537e0f88e2eb77dcbf0ff577.txt), including 250 generated timing examples in one property test. |
| `make research-check` | Requires private `artifacts/rc2/` inputs and cached results from the [original](rc1-lock.json) and [trial](trial-lock.json) runs. [Recorded execution](../../../evidence/9e89d187423c58906837b1b45c7f7df27f8688e05ae649626e54ce597eca7082.txt) preceded the two public reconciliation tests. |
| `make research-player` | Requires the isolated private lesson and installed browser. Checks both widths using the actual private viewer. |
| `make research-fallback` | Requires the original annotated tag and unchanged files in `artifacts/submission/`. Checks RC1 separately from research. |
| `make research-worksheet` | Private source-only format and identity check. A missing or invalid file returns 2. Does not authorize any model run. |

Keep `artifacts/rc2/blind/pumpkin-labels.json` private if supplied. Require the reviewer's confirmation of independent annotation, owner approval, an eligible new candidate, a code and scoring freeze before viewing predictions, then a single trial and independent semantic review. The [strict release check](../../../evidence/ee9c4ce17b05d6978aa4c479627c50759ac57b17bab0a497821d9d2dc5d2fb44.txt) remains blocked. No automatic retry or submission.

For handoff, use the unchanged local `artifacts/submission/ANDAAZ-Winter-Hacks-2534408bcac7.zip` and `artifacts/submission/ANDAAZ.mp4`. The research branch is private. To follow the [owner checklist](../../submission/README.md#owner-checklist), first check that `git status --porcelain` is empty, switch to `main` with `git switch main` and confirm `git rev-parse HEAD` equals the RC1 SHA above. Review eligibility, event history, rights and public visibility, then verify the approved repository and YouTube links signed out before a single form submission. No push, visibility change, cloud operation or external submission was performed.
