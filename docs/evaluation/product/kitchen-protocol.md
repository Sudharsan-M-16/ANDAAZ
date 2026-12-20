# Kitchen sound timing on new source material

Register before running any model on these mixtures. Can a detector both identify a kitchen sound and find the correct interval? Compare a direct detector, denser sampling and a supervised interval detector on overlapping mixtures. Earlier [whole-clip controls](sound-linear.md) remain closed to new fitting.

## Rights and sampling

* Nicolas Turpault and Romain Serizel, [DESED synthetic v4.0](https://zenodo.org/records/6026841), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), DCASE 2021 synthetic training portion only. Retain the original mix and use a resampled working copy. No redistribution. No challenge evaluation or validation audio. No ANDAAZ sealed media.
* Use the indexed training TSV for released onset and offset values, in milliseconds rounded to the nearest integer. Do not replace these by the shorter isolated file lengths in the composition logs. Some short events are extended or grouped in the published labels. The intervals describe synthetic mixtures. They cannot establish when a cook starts or stops an action.
* Among the 381 mixtures whose target labels all fall in frying, dishes, blender and running water, require every foreground ID to be in the [FSD50K development metadata](https://zenodo.org/records/4060432) by Fonseca et al., under CC0 or [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), with a known contributor. Exclude all 156 previous IDs even as distractors. Keep only the foreground categories enumerated in [the selection code](../../../scripts/product/kitchen_set.py). This avoids annotated voices and music. Backgrounds from the released mixes can still contain other unlabelled activity. Keep uploader names and local audio private. Credit by Freesound source IDs in the manifest.
* Before inference, pin the train index, source log hashes, audio bytes, label table, resampler version, receipts, selection, model and scoring code. Require exactly 92 recordings with 14 frying, 77 dishes, 28 blender and 25 water events. These counts and composition metadata were visible when planning. No selection by predictions.

### Annotation audit before scoring

The 92 eligible mixes use 151 foreground sources from 98 contributors. Thirteen mixes have fewer released intervals than the composition logs, a difference of 16 events in total. Among the remaining 79, 17 short events have a matching onset and a later released end at 250 ms duration. Nine of 14 frying references span the entire file. Retain these cases, including the easy full-length intervals and the very short ones. Treat the released time boundaries as scoring conventions.

## Time model

Use the [previously checked YAMNet export and class map](acoustic-protocol.md) on CPU. Resample the original ten-second mono PCM using FFmpeg to 16 kHz signed 16-bit mono. Divide by 32768. Retain hashes, fail on format drift and never adjust level. Score each mixture once, batching four copies into a waveform with four blocks of twelve seconds separated by zero padding. One copy starts at zero for the unshifted baseline. Three more have start delays of 887.5, 727.5 and 567.5 ms. Use only windows with the planned centers. The analysis span is 975 ms with 480 ms hop. The three shifts give centers 80, 240, …, 9840 ms. No window used for scoring may see a neighboring copy. Each dense cell covers 160 ms, with the last extended through 10 s. Cache the selected scores, all dense hidden vectors and the raw output digests. Single call slot per mixture, no retries.

Round probabilities and normalized hidden vectors to six decimal places for local storage. Both the original measurement and the offline replay use these fixed-point features.

1. **Direct.** Use classes 361, 358, 363 and 364 respectively and threshold 0.50 on unshifted windows. Predict the union of their support, clipped to the true clip end.
2. **Dense.** Use the same threshold on the shifted cells. Join adjacent positive cells without further processing.
3. **Primary learned comparison.** Predict center occupancy by multi-output ridge regression. Input features are unit-length 1024-dimensional YAMNet hidden vectors, six extra nonnegative sound scores plus the four target scores, and a constant. All features refer only to the current cell. Extra scores are cutlery, sizzle, water, sink, tap and generic chop. Use ridge penalty 2 on all coefficients. Train on every eligible dense cell with equal weights and classify at 0.50. For each query mixture exclude every training mixture sharing any foreground contributor, any foreground ID or the same background file. No random window split. No fitting after inspection.
4. **Exploratory union.** Join adjacent dense cells when either learned or direct dense evidence is positive at 0.50. Report separately. Keep all policies even if one performs poorly.

## Scoring and decision

Score one-to-one by maximum cardinality within each class and recording. Primary success requires temporal intersection over union of at least 0.50. Include a second measure requiring onset error at most 200 ms and offset error at most the larger of 200 ms and 20% of reference duration. Compute pooled event precision, recall and F1, per-class and clip-level counts, lost hits, background false alarms, failed calls and matched boundary errors. A failed call has no proposals and counts all its references as misses. Retain every interval and assignment. Report descriptive 95% intervals by resampling the 92 complete mixtures 2,000 times with seed 6026841, holding predictions fixed. Files can share source audio, so these intervals cannot establish performance on independent recordings. A zero denominator remains undefined.

Require at least 90% event F1, no worse precision or recall than direct, no additional false alarms on absent classes, no missing executions and exact cached replay even to propose independent review. No product switch on synthetic audio. Retain the private listening workflow. A sound alone cannot establish ingredient, quantity, action completion or safety.
