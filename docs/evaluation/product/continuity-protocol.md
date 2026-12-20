# Can continuous sound survive short gaps in detections?

The [first timed study](kitchen.md) produced 275 intervals in 95 recording and class pairs. Median learned intervals lasted 480 ms for frying and 320 ms for each other sound. Median reference durations were 10,000, 436, 2,041.5 and 4,552 ms for frying, dishes, blender and running water. The prior predictions, summary statistics and data composition informed this experiment. This is another development study.

## Fixed inputs and controls

Use the [same train partition and provenance](kitchen-protocol.md), all 92 mixtures, 144 references and 258 absent pairs. Use cached features only. Bind the original lock, score file, code and protocol before scoring. Verify the previous receipts, feature payloads and PCM. Reconstruct every direct and learned baseline proposal and training exclusion, with their original scoring. Stop on any change. No new inference, holdouts or downloads.

1. **Continuity control.** Decode the original learned 160 ms scores with a cost for each new run, including a run starting at zero. Maximize the sum of scores minus 0.35 for every occupied cell, less 0.4 for each run. Retain the original final cell extension. This tests continuity together with a lower operating point.
2. **Acoustic features, fixed.** Use the new features below and the same decoder on 100 ms cells. Changing cell size also changes the penalty relative to elapsed time.
3. **Primary, separate timing per class.** Use those same features. Choose the threshold from 0.50, 0.40, 0.30, 0.225, 0.15 and the run cost from 1.0, 0.4, 0.1 using the nested procedure below. Exact ties in the dynamic program favor continuing a positive run over starting another and ending on the earlier path over extending a tied run.

## Acoustic features

Use the locked ten-second, mono 16 kHz signed PCM. Compute 32 ms Hann spectra centered every 20 ms starting at 10 ms with zero padding. Sum power in 24 bands with edges uniformly spaced on a log(1 + Hz/700) scale from DC through Nyquist. Put the Nyquist bin in the final band. For each 100 ms cell take the mean log power with a floor of 1e-10, its deviation from the clip median for each band and the peak positive change in log power per band between successive spectra. Cell mean log power uses absolute level with the waveform divided by 32768. Divide by 10 and by the square root of 24.

Interpolate the original hidden unit vectors and ten sound scores at cell centers, holding the first and last outside their range. Apply a fixed Gaussian projection (NumPy default RNG seed 6026841, 1024 by 256, scale 1/16) only to the hidden dimensions for the nested solves. Append the three spectral groups and a constant. Fit the four center-occupancy targets jointly with the previous ridge penalty of two on every coefficient. Round decoder inputs to six decimals. No class labels enter feature construction.

## Nested selection

For query Q, train the outer model only on recordings sharing no foreground source, contributor or background with Q. For each eligible validation recording V, fit on the intersection of Q's and V's permitted sets. Reuse symmetric fits. Choose settings by maximum pooled event F1 within that validation set for each class separately. Missing labels or exact ties favor the first listed setting, comparing threshold first. Store training IDs, the number of separate validation fits, choices and counts. Predict Q before scoring it. Do not use predictions fitted on Q for calibration of Q.

Retain all original controls and apply the [original metrics](kitchen-protocol.md) including maximum one-to-one assignments at IoU ≥0.5, the separate onset/offset test, descriptive mixture intervals and false alarms. Report every proposal, gains and losses against direct and learned, class and pooled counts and runtime. As before, require ≥90% event F1, no loss of precision or recall against direct and no new absent-class alarms, all executions and deterministic replay before proposing independent validation. No automatic publication or product change.
