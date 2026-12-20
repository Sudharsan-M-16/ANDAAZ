# Development comparison and independent review protocol

18 December 2026 · Research branch only. Keep [RC1](../../release/README.md)
at `2534408bcac706f5cac11abee1b6c70fe765fca6`. Its catalog, demo, release
gate, source code, Jollof labels, predictions and scores stay frozen. All
new decisions are conditional on the checks below. Codex assisted with
review, engineering and provisional development annotation.

## Roles and source rights

The [register](sources.json) pins the original bytes, Commons SHA-1, local
SHA-256, credit, terms, source and interval in milliseconds. Use the local
copies only. No endorsement, family relationship or claim that the recording
was made in winter. Resize to 960 × 540 VP9 at 24 fps, preserve speech as
Opus, extract mono PCM from the same source interval on development data
and use real decoded frames. The research media, quotes, private references
and raw model responses stay out of Git and the submission.

| Partition | Source and evidence | Excerpt | Reason |
| --- | --- | ---: | --- |
| Development | [Bd7941a, How to make pasta sauce](https://commons.wikimedia.org/wiki/File:How_to_make_pasta_sauce.ogv), creator upload under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | 0–59 s | Narration, skipped amounts and optional steps. Keep adaptations private. ShareAlike applies to shared adaptations. |
| Development | [Shaai Sattar, Maldivian Healthy Eggplant Curry](https://commons.wikimedia.org/wiki/File:Maldivian_Healthy_Eggplant_Curry_-_Maldives_Recipes.webm), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), reviewed by Yahya on 25 August 2023 | 0–84 s | Another dish from the original development creator. Correlated with Mugu. |
| Development | [The Dr. Gundry Podcast, Miracle Noodles](https://commons.wikimedia.org/wiki/File:Miracle_Noodles_%28shirataki_noodles%29-_How_To_Cook_Them.webm), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), reviewed by Animalparty on 19 October 2024 | 52–172 s | A continuous two-minute middle excerpt with a different speaker. Exclude general commentary from the instruction inventory. |
| Regression | [Mugu Bondibai](../../../data/sources/mugu-bondibai.json) | 0–64 s | Keep the original seven steps, source references and corrections intact. No independent score. |
| Reserved | [USDA Multimedia, Lance Cheung, Pumpkin Curry Soup](https://www.flickr.com/photos/usdagov/31254019466), [Commons](https://commons.wikimedia.org/wiki/File:Pumpkin_Curry_Soup_%2820161021-AMS-LSC-9001%29.webm), [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/) on the original USDA page | 74–164 s | Last 90 complete seconds, chosen from duration before playback. A different recording and creator. The [worksheet identity](blind.json) binds 2,160 decoded frames. |

The USDA page displays a public domain mark. Commons flags its Flickr review
as pending. No redistribution is planned. The unreviewed Chef’s Roll and
pheasant leads were excluded at the license check before acquisition.

## Decisions fixed before prediction

- An action is a distinct spoken cooking operation or state, including a
  separately spoken timing direction, a conditional step or an off-camera
  action. A coordinated list added together counts once. Group repetitions
  and adjacent clarifications of the same operation. Exclude intros, general
  claims, serving suggestions and editing talk. Retain misses, ambiguous
  speech, truncation, provider failures and unmatched predictions.
- Before ASR on each new development excerpt, listen to the original speech
  in overlapping sections and inspect 1–2 fps source grids. Record provisional
  AI-assisted speech times, brief visible targets (partial allowed), hidden
  or speech-only status, exact spoken measures with hedges, and missing
  ingredient amounts. Approximate ranges and subjective quantities are never
  converted to precise values. Pictures cannot prove time, temperature or
  doneness. Reference windows are approximate. Keep the sheet hash and
  timestamp facts. Never pool development with independent results.
- RC1 is the unmodified catalog recognizer, join, detector, three samples,
  model and validators on the new inputs. Share one word-timed decode per
  excerpt with every ablation. Keep the nine-cue cap, duration limits,
  original words, actual decoded PTS, temperature, model digest, SDK bounds,
  local provider and spend unchanged. Compare a word splitter, action
  boundaries and equal-budget sampling alternatives one change at a time.
  Reject changes that depend on a particular dish, phrase in a test, or
  fabricated timestamps. Do not split negated or unsafe parents to rescue
  a step. No new numeric inference from vision.
- For each compared endpoint, run one text-only Strands control per distinct
  quote input as in RC1. Use the nearest midpoint (earlier tie) on that
  endpoint's exact candidates. Keep the same systems on identical shared
  inputs. Reuse an answer only after validating the exact request identity,
  raw bytes and recorded SDK turn. Log cold and cached work separately.
  Isolate new calls to explicit local runs. Never call the model in CI.
- Use [RC1 scoring](../../../src/andaaz/scoring.py) unchanged. Match
  one to one by overlapping speech or starts within 2 s, closest start first,
  then longer overlap and earlier indices. This is temporal detection.
  It can credit the wrong operation. Distinguish this from judgement of
  actual visual relevance. Report matched / predicted, matched / references,
  F1, exact candidate reach and exact selected hits / matched visible,
  both with 2 s slack, and selected hits / all picks. Also report hits /
  **all visible references** so missing a hard cue cannot improve coverage.
  Millisecond intervals are half-open. Missing cues earn no abstention credit.
  Score explicit abstentions on hidden or speech-only references separately
  from failures. Measure recovery requires the original wording on the
  matched row, allowing case and whitespace only. Report grammar and
  transcript violations separately from manual semantic assessment.
- A picture is relevant if the recorded action or its directly associated
  state can be seen. Grade the entire visual description against the selected
  pixels separately. An unverifiable material, vessel, action or ingredient
  is unsupported. Withholding a description earns no correct description.
  Show correct, unsupported and withheld counts and audit any correctly
  described observations lost. No model-confidence thresholds. Human
  relevance and semantic accuracy require direct human inspection.
- Report case counts per recording, pooled arithmetic and N/A for empty
  denominators. Three related collections of cues are not independent
  trials. Record time, Python CPU and peak RSS, model turns and token counts.
  Independent samples are recordings. No confidence or population claim.

## Promotion

Development changes need a real failure addressed, no new integrity,
permission, claim or numeric error, and no loss of an established supported
result. Compare both common rows and end-to-end yield. Report tradeoffs
including extra latency. A developmental win alone never changes the release.

The [blind worksheet](../../../scripts/rc2/worksheet.html) collects only
source annotations. Require the reviewer to confirm independence and the
owner to approve the dataset before a trial. Freeze its exact labels, source
and boundaries, all code, prompt, weights, thresholds and scoring before
opening predictions. No inference on this clip if the development candidate
fails, no tuning after holdout access, and no repeat after a failed trial.
Require improved useful correct evidence over RC1, with no material loss
in precision, supported observations or measures, zero invalid references
and zero unsupported numeric claims. Report misses against the aspirational
90% detection precision and recall, 95% candidate coverage and 90% independent
frame relevance. Require independent semantic review, all applicable release
checks and time to regenerate and inspect the entire submission before
promoting. Otherwise retain RC1. Only an explicit owner action can publish.
