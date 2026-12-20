# Can a second recognizer resolve ambiguous CTC readings?

The earlier [fixed language study](ctc.md) found fewer word errors with IndicConformer than with large-v3, with mixed effects from beam search. The new hypothesis is that independent recognizer outputs can break close ties when similar acoustic paths support several strings. Both controls are already scored. This is development work on the same 32 Tamil and 32 Hindi FLEURS sentences. [Sources, versions and licences](ctc-protocol.md) apply unchanged.

## Enrollment

Require both recorded receipts for each audio sample, including the forced language, matching audio digest and length, transcript and reference digests. Reproduce large-v3, IndicConformer greedy and width 12 for every sentence. Lock their scores, scripts, receipts and data before computing new hypotheses. Stop on mismatch. No downloads, training, new inference, kitchen recordings or sealed inputs. The decoder accepts only retained CTC frames, the enrolled vocabulary and the second recognizer's existing text. No reference, time code, source name or outcome reaches it.

## Four fixed readings

Keep up to 64 prefixes at each frame using the same blank and eight nonblank entries. Merge token paths in log space, grouping final strings under the original NFC, case, punctuation and whitespace rules. All four selections must be members of this set, including the possibility of an empty prediction. Count empty predictions in the denominator.

* Wide control maximizes pooled acoustic log weight. This isolates beam size and text grouping.
* Agreement is the primary comparison. Subtract 0.7 per code point insertion, deletion or substitution against the normalized large-v3 output, including spaces. Choose the highest adjusted score.
* Word risk minimizes expected whole-word edit count against the finite beam with probabilities normalized across its pooled acoustic weights.
* Agreement with word risk gives 85% weight to that expectation and 15% to whole-word distance from large-v3. It is a secondary diagnostic.

Resolve ties by higher original acoustic weight then Unicode string order. Generate all predictions before comparing to references. Report per-sentence hashes, counts including exact and empty predictions, primary measures, changes from the corresponding control and both previous decoders. Keep all losses. Intervals use the existing 2,000 paired sentence draws and seed 20261219. Report raw word edits and code point edits without spaces.

## Decision

For each language require the primary to reduce both edit totals against greedy, width 12 and wide, with the upper paired WER change below zero on each comparison, no errors and no empty outputs. Only consider further review if these pass. Secondary results cannot change the decision. No model, transcript, QA or product defaults change in this study. Results cannot establish accuracy on spontaneous or mixed speech. Report decoding effort separately from the earlier recognition costs.
