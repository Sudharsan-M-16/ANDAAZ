# Detect sound presence separately from timing

The [previous timing comparison](continuity.md) fired on 75 of 258 recording and sound pairs without that sound. Test whether a classifier trained to identify entire recordings can reject these alarms. Preserve accepted timestamps unchanged. A positive presence score alone cannot establish an interval.

## Population and inputs

Use all [92 eligible DESED training mixes](kitchen-protocol.md), 144 released intervals and all four classes. The original provenance, annotation limitations and licensing apply. Recheck the cached features, composition table, PCM hashes, receipts, original training exclusions and the previous event report. Verify its proposals against the saved counts and assignments. Enroll the earlier result digest, feature digests, configuration and implementation before scoring. No other recordings, model calls or training data.

## Classifier

Pool the 62 existing YAMNet windows for one recording. For the unit hidden vectors take the elementwise mean, population standard deviation and maximum and normalize each of these three groups to unit length. Leave zero groups zero. Append the ten sound probabilities pooled by the same three statistics without rescaling. Normalize the resulting recording vector to unit length. None of these operations use labels or other recordings.

Use a kernel with value 0.1 + x + x² where x is the dot product of two normalized recording vectors. Fit all four binary occurrence targets together using kernel ridge with penalty 0.25. Round scores to six decimals. These numbers are ranks with a decision threshold, without a probability interpretation.

1. Reuse the exact per-class timing predictions as the ungated control. Verify the direct, learned and per-class counts at both IoU and the original boundary tolerances.
2. Fixed gate keeps a recording's intervals of a class only when its occurrence score reaches 0.50.
3. Primary gate chooses a threshold per class by the highest recording-level F1 on inner validation recordings. Compare 0.80, 0.70, 0.60, 0.50, 0.40, 0.30, 0.20 and 0.10 in order, with earlier thresholds winning ties and undefined F1 counting as zero. The only operation on the interval list is removing every interval of a rejected class.

For each query exclude its source IDs, contributors and background file from training and calibration. For each validation mixture also exclude its neighbors from fitting. Hold back the query labels through both steps. Reuse symmetric fits and retain training identities, scores, thresholds and inner counts. All controls were known before design. The aim is to measure whether the independent task helps with missing classes. It cannot recover an interval that the prior decoder missed.

## Reporting

Score standalone occurrence decisions against all 368 pairs. For each gate report full [original interval measures](kitchen-protocol.md), including precision, recall, descriptive bootstrap, matches lost and gained against ungated and direct, false alarms, class counts and boundary agreement. Require fewer absent alarms with no loss of matched events and better IoU F1 than the per-class control to retain a gate for further investigation. The release standard remains ≥90% IoU event F1 with no precision or recall regression and no new absent-class alarms against direct. Require reproducible results. Synthetic training mixtures cannot establish narrated kitchen reliability.
