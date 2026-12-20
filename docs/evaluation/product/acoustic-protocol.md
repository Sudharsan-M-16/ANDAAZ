# Sound retrieval before any prediction

## Question and sampling unit

Does a sound model add anything beyond a replay link with no sound tag? Test direct recognition of frying, boiling and food chopping, the effect of including acoustic relatives, and whether retrieval from different recordists helps. Keep explicit coverage and a false-alarm count on similar sounds.

Use the [156-file manifest](acoustic-inputs.json) from [FSD50K](https://zenodo.org/records/4060432), by Eduardo Fonseca and coauthors. [Mirror](https://huggingface.co/datasets/Fhrozen/FSD50k/tree/ccf1acaff12f3f4a4c10052dddafbb6d22152c9b) at ccf1acaf. Dataset metadata and annotations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Audio restricted to [CC0](https://creativecommons.org/publicdomain/zero/1.0/) by original per-clip licence. No redistribution of sounds. Preserve numeric Freesound IDs, license, hashes, group membership and split. Recordist names, descriptive text and raw audio stay local. All files are development material. No FSD evaluation files. No sealed ANDAAZ recordings.

Use every eligible development positive. Use final dev annotations for frying and boiling. Chopping (food) is available only as an earlier collection annotation, merged into a broader category in the published labels. Treat this as a separate, exploratory outcome. The 72 positives include one multi-label example. Sample 12 additional controls from each of seven confusing categories in the order recorded in [the sampling script](../../../scripts/product/acoustic_corpus.py). Use fixed hash order, skip speech, music and human voice labels, keep a single additional recording per uploader, and exclude the positive uploaders. No item may be replaced because of model output. Labels may be incomplete. Missing labels count negative for this analysis.

## Content processing

Use [Google YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) with this [ONNX conversion](https://huggingface.co/zeropointnine/yamnet-onnx/tree/ac2ca3bd45d12ec1f19f1144205ea529b4e9dedf), Apache 2.0. [AudioSet ontology](https://research.google.com/audioset/ontology/index.html) by Google, CC BY 4.0. Pin bytes and registry status before acquisition. Never execute conversion code, load custom operators, use a cloud inference endpoint or pass a model path to the runtime. Inspect the 521-class map against the [official mapping](https://github.com/tensorflow/models/blob/master/research/audioset/yamnet/yamnet_class_map.csv). Use the locked ONNX Runtime CPU provider once per file, two threads, deterministic mode.

Verify mono 44.1 kHz signed 16-bit PCM, use FFmpeg to resample to 16 kHz, then scale by 32768. No loudness adjustment or silence filtering. Use [one 975 ms analysis window every 480 ms](https://github.com/tensorflow/models/blob/master/research/audioset/yamnet/features.py), with the last interval clipped at the true duration. Round frame scores to the nearest millionth, report earliest maximum window per class. Compute a mean of 1024-dimensional window embeddings per file, normalize the mean to unit length and round each component to millionths. Keep these outputs private. Do not imply that clip-level labels verify event timing.

## Fixed policies

Use three separate binary decisions per file. Keep every file in every denominator. Candidate policies are fixed before inference. No threshold fitting.

* **None** is the existing no-event policy. Class-specific peaks for chopping food, frying food and boiling use indices 360, 361 and 450 respectively.
* **Direct** uses a 0.50 peak cutoff. **Sensitive** uses 0.10 instead.
* **Related** uses the larger of chopping food and generic chop (432), and the larger of frying food and sizzle (484), at 0.50. Keep boiling unchanged. This probes whether broader terms trade precision for recall.
* **Neighbors** ranks the other uploaders by the best dot product over their files with ties broken by lower numeric Freesound ID. Exclude all the query uploader's recordings. Take the best clip from each of the top five distinct providers. Require at least three of five for each label. **Agreement** needs two of five and direct peak at least 0.25. **Union** accepts either direct 0.50 or three of five, reported separately.
* Use the entire development pool in this leave-one-uploader-out analysis. Report original train and validation strata for transparency. Neither is an untouched final test. Keep both the 2-class summary and the exploratory third outcome. Include errors, every individual proposal and reference, true and false positives, misses, correct negatives, F1, coverage, and control recordings with any false alarm. No per-window accuracy, independent human review or claims about a kitchen microphone. Uncertainty by a fixed 2,000-resample uploader bootstrap with seed 156, including the uploader's whole set of files per draw. This estimates variation in these fixed predictions only.
* File errors invalidate promotion. Preserve failures separately and keep missing proposals as abstentions. Cache validated raw outputs and rerun scoring without invoking the model. Record hashes, timings, peak process RSS and runtime identity separately.

## Decision

A cooking label needs at least 12 positive uploaders, precision ≥0.95, recall ≥0.80, F1 ≥0.90, and no more than one control alarm for that class to justify a follow-up on real kitchen recordings. Require no loss of a previously correct direct positive and no new false positive for a replacement. Favor the lower-cost policy on ties. Food chopping stays exploratory regardless of its score. A clip-level pass alone cannot license automatic timestamped claims. Keep failed policies out of the default product. For development-only listening aids, expose the original audio interval, disclose uncertainty, permit explicit unverified review, and never derive a cooking state, temperature, ingredient, quantity or doneness from these scores.
