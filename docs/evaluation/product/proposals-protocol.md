# Optional action pointers in the twelve-cue review pool

## Question and limits

Can a text model add distinct action references to a rule-based review pool without displacing a rule or spending a slot on a duplicate or unsupported pointer? The earlier [anchor comparison](anchors.md) measured model filtering and unrestricted word selection. This comparison uses the same cached predictions as additions to the smaller [v1 transcript cue pool](statements.md). It measures the effect of the union and the two limits. No new prediction, threshold tuning, label or training.

Use only pasta, eggplant and noodles from the [licensed development set](../rc2/protocol.md). Use the existing English small.en word stream, [frozen acceptable word groups](anchor-grades.json), [eligible IDs and prompt hashes](anchor-inputs.json) and [all original results](anchor-results.json). The 41 provisional operation groups were seen in earlier work. They cannot measure the correctness of a gesture, a category, the truth of any instruction or completeness of a recipe. They include nonvisual, qualified and offscreen actions. Keep the separate full-reader navigation scores unchanged.

## Inputs and controls

Reconstruct all five arms in source order. Replay the original selected IDs and every recorded grade. Check the local receipt, request key, model and weight digest, input, status and parsed selection for each of the 12 old Strands calls. Include all three failures of the open 4B arm with zero suggestions. The lexical control uses every eligible marker from the original lookup and costs no model calls. Compare this control and the four Qwen3-VL 4B and 8B lexical or open arms, each added separately to the same rule set. Record the historical model latency, with unavailable elapsed time explicitly counted. Freeze the script, policy, contracts, inputs, transcript hashes and original identity of each trial before scoring.

Use the existing chapter conversion and preserve the original zero-based word IDs, including gaps from unusable word clocks. Require an exact match on the v1 segment, original Unicode code-point slice and start and end time. Never retime a missing word or search for a similar string. Keep the recognizer punctuation. The legacy anchors carry no category. Use STATE solely as the generic review tag required by the proposal wire shape. Never render it as a state or infer an amount, visual match or supported claim. Measure pointer placement alone.

## Decision rules

1. Run the draft-mode detector independently. Empty and nonempty proposal lists must yield identical rule documents. Retain count, truncation and source ranges. No trial can create a measurement.
2. Verify every raw pointer before clipping. Pass only the first twelve in chronological order through the strict v1 proposal parser. Record every further pointer as beyond the input limit. Do not backfill or rank by the labels. Report overlap against the original spans for every raw pointer, including ones beyond that limit.
3. Apply the existing `Proposals.merge` method. Within the input limit, identify suggestions overlapping a rule and any other suggestions excluded by the combined twelve-cue ceiling. Cross-check every addition and omission. Each proposal occupies one distinct word. Preserve every source ID and decision.
4. Measure how many distinct reference operations already have an accepted pointer touching a retained rule span. A timing quote can cover several accepted words, so this is coverage by text only. For the remaining references credit the first added acceptable word with positive time overlap with that reference. An added pointer to an already covered reference is redundant. A pointer without a matching reference is unsupported by the provisional groups. Count both as false additions for **incremental yield**. A duplicate may still be a real mention. Report new, redundant, unmatched, missed, overlap, both limits, reference coverage and new references per addition, with undefined ratios shown as unavailable. Keep separate per-clip and overall counts.
5. A learned arm merits further investigation only if it preserves every rule, improves unique coverage over the lexical union without losing any of its covered references, adds no false pointers and has no failed calls. Retain all negative results and do not promote any model on these developer references.

Run `python -m scripts.product.proposal_trial freeze`, then `score` and `replay` with the locked local environment and development cache. No cloud, model, sealed or owner inputs are permitted.
