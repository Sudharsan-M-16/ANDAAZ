# Can six separately labeled activity images improve temporal selection?

The [activity sampler](motion.md) has two more reachable joint hits than the old time bins. [Stacking nearby frames](brackets.md) did not improve the old result. Test a different representation and candidate set together. Use one photo per label and include the marked action with its original line. The new local transport accepts up to six individual images in a single call. No attribution to a specific change is possible.

## Enrollment and model budget

Use all 43 proposals on the three licensed English development excerpts in the original order. Preserve 31 visible actions, ten hidden actions, two unmatched proposals and every old miss. Freeze each six-point activity schedule from the earlier inventory and the 384 × 216 RGB digests at the exact proxy times. Convert to individual baseline JPEGs in time order. Use one constant local cue ID per independent question. Only the original marked text, word time, ordered labels and actual timestamps are supplied. No grade, reference interval, clip identity, original answer or support label enters a turn.

One serial turn per distinct request through the reviewed local Qwen3-VL 4B Strands adapter, 43 maximum. No repair, retry, tools, model download, cloud, new source or reserved evaluation data. Seed zero, temperature zero, 4096 context, 128 output tokens. Preserve the original private responses, bind all request and configuration digests, prevent replay of an interrupted reservation. A refusal needs a valid explicit answer. Count an overflow, violation or provider failure as an error. Do not infer the validity of a description from a time match.

## Rules fixed before inference

1. Direct is primary. Use the validated model choice. Apply the prior common exclusions for completed mentions, non-use, time, hearing and smell to all decisions.
2. Agreement is secondary. Retain the earlier reranked choice only when both select and the new view lies within 500 ms of that choice.
3. Extend is secondary. Keep the earlier reranked choice if present. Only a clear new choice can fill a previous abstention. A failed new call always counts as a failure.

Use the [same joint and timing measures](visibility.md). Compare to nearest word, nearest line, prior model and earlier reranking. Keep paired gains, losses, abstentions and errors per case. Use original judgments where available. For ungraded off-interval choices report conservative and best-case relevance with no joint credit. A candidate must beat every baseline in joint hits and preserve each of their hits, exceed the previous reranker's relevance fraction, preserve near coverage and hidden refusals, and have no extras selected, invalid references, failed or ungraded choices. Retain the current manual product path unless separately validated. All judgments are provisional and developer-assisted.
