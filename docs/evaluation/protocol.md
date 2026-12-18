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
