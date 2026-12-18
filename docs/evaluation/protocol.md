# Frozen comparison protocol · 18 December 2026

**Question.** For one held-out cooking excerpt, do the most relevant times
selected from photographs differ from a timestamp rule? Count all results,
including misses. This is a small comparison, with no statistical inference.

## Separation

[Development](../../data/sources/mugu-bondibai.json) is the only tuning sample.
[Holdout](../../data/sources/jollof.json) is the predetermined 119–239 s
AfricaRice Jollof rice excerpt, independently recorded and licensed under
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Keep model responses,
names and labels local. Hash the reviewed manifest, clip, private annotation,
source files, prompt, configuration and dependency locks **before** taking any
predictions on the holdout. Do not choose a different interval after seeing
results. Report the original run, including failures. If a bug requires a
second pass, identify it separately. Use a different recording for future tuning
or evaluation. No revisions to a frozen benchmark for higher scores.

`make worksheet` verifies the original and prepares a playback copy and
`artifacts/blind/index.html` without any prediction. Review the actual
recording before consulting any predicted utterance or frame. Mark every
spoken cooking instruction, using the full utterance (one row per action
or group of actions spoken together). Record the excerpt-relative speech
interval and the best visible interval(s), in integer ms. Use the narrowest
useful interval, generally 1–6 seconds. Distinguish partially visible, hidden,
and speech-only instructions. Record exact spoken measures, including hedges
and durations, and flag a relevant missing or vague measure. Don't infer
quantities from the scene. Save anonymous labels under `evals/annotations/`.
An AI-assisted blind pass based solely on the original sound and pictures
is provisional and never counts as independent human verification.

## Locked scoring

- Convert all times to the excerpt clock. Match actionable instructions
  one-to-one on speech overlap or start distance ≤2,000 ms, greedily by
  start distance, descending overlap, label index then prediction index.
  This measures timing coverage at utterance level. Report matched / predicted
  and matched / labelled, F1, unmatched predictions and missed labels.
- Use identical ASR, cue boundaries and images for all systems. Text-only
  gets the same utterances and no visual input. It can cite the original words,
  abstain on a measure and has no frame metric. Report the exact implementation
  of any text-generation baseline. Nearest selects the supplied candidate
  closest to each utterance midpoint (earlier tie). ANDAAZ uses the frozen
  Strands model, bounds and validation. No reward for missing cues.
- For matched visible cues, report whether a candidate or selection falls in
  a target interval. Use strict inclusion for the main result. Also report a
  sensitivity analysis with 2,000 ms slack to allow for cut and narration
  offsets. Precision counts **all** selected frames, including unmatched
  predictions. Report distance to the closest interval for selected matches.
  A time hit cannot certify that a description is accurate.
- Correct abstention counts matched explicit abstentions / all labels with
  no visible target. Misses remain in the denominator. Show false selections.
  Separate provider failures. Unknown recovery counts matched abstentions on
  missing measures / all reference rows marked missing. Report numeric claims
  without exact support, checked references and unknowns as counts.
- Report every denominator, render undefined values as N/A, and retain all
  cases including failures. Independent frame relevance, semantic factuality,
  WER and usability stay unmeasured until independently labelled. A recording,
  not each candidate, is the independent sample. Never use code coverage as
  a measure of model quality.
- Record wall time, process resources and cache status for the actual run.
  Local-only inference has no metered service charge. Hardware, electricity
  and existing subscriptions are outside that accounting. No credit balance
  or cloud invoice is inferred.

## Implementation fixed before annotation

- English faster-whisper small.en on CPU. Up to nine detected cues in time
  order, with the number truncated reported separately. Each reviewed proxy
  runs at 24 fps. Verify every decoded picture, then check all samples have
  real presentation timestamps. Candidate times use thirds and five sixths
  rounded down on a 125 ms grid. Intervals are half-open to the millisecond.
- The text-only baseline uses a separate Strands agent on the same Qwen
  digest for each detected quote. It returns exact measure phrases with no
  photos. Nearest shares the deterministic amount extractor with ANDAAZ.
  The model never populates measurements in the product. Count unquoted
  phrases separately from those rejected by the stricter syntax rules
  (including lost hedges, duplicates and unsupported units). A syntax
  rejection alone does not establish that a measure was invented. Compare
  against reference phrases on matched rows by case and whitespace
  normalization only. Missing reference rows stay in the recall denominator.
- A missing ingredient amount is preserved if the corresponding cue has no
  quantitative phrase except durations or temperatures. A baseline failure
  does not earn abstention credit. This coarse cue-level metric can penalize
  a correct amount when another ingredient is left unspecified in one quote.
- No holdout frames or predictions change the detector, vocabulary, prompt,
  excerpt or scoring. The worksheet encoder runs before the measured trial.
  The time boundary includes media verification, ASR, extraction, independent
  text comparison, vision and assembly. CPU time and peak RSS are for the
  Python process only. No inference loops run on verification or replay.

Run `make freeze-holdout` once on a clean commit with the local reference
file. Commit the manifest before `make run-holdout`. The lock prevents blind
repeats. `make score` needs the private labels and generates public aggregate
counts and a per-case table without reference quotes. The
[schema files](../../schemas/) reflect the strict Pydantic models.
Use `make study-check` for offline run validation and `make archive` to
rebuild both lessons from their respective verified licensed originals.
