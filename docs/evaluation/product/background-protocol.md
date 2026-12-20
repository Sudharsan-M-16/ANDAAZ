# Can general-language examples distinguish a search hit from a common sentence?

The [short-passage index](passages.md) retrieves 45 of 60 targets across the development library. Every absent query receives suggestions. The earlier commonness penalty used neighboring transcript lines. [Phrase expansion](expansion.md) calibrated with generated phrases from other kitchens and suppressed 55 of 60 genuine queries. Here, estimate each line's response to unrelated general speech and remove a script-specific embedding mean, using no cooking questions for fitting or threshold selection.

## Inputs

Use the locked [multilingual E5 study](meaning.md) and [short-passage comparison](passages.md). Verify the recorded index, all 196 product lists and all existing vector records. Use only cached representations. The same three English development transcripts, 45 lines, up to twelve source views per line, 60 paraphrases across 15 intentions, earlier probes with 56 expected locations and 12 absent controls remain fixed. The benchmark author already knows prior results. Keep the per-case output without quotes or query text.

Use only the 126 shared development IDs from the English, Tamil and Hindi [FLEURS](https://huggingface.co/datasets/google/fleurs) reference text in the registered caches. The same [CC BY 4.0 attribution](meaning.md#parallel-reference-check) applies. Sort IDs numerically. Even positions starting at zero fit the background, odd positions calibrate rejection. The three renditions of each ID must remain together. Check for exact text overlap across these partitions and with the kitchen inputs. Exclude any such shared IDs from both background partitions and disclose counts. No translations, new model calls or audio reads.

## Locked ranking rules

1. Choose the reference alphabet by the most letters from Latin, Tamil or Devanagari in the input text. Ties prefer Latin, then Tamil. This is a script heuristic, so Latin transliterations use the English reference. Do not use recorded query metadata. Subtract the fit mean of that script from each source view and query, then normalize to length one. **Centered** ranks by maximum residual cosine per source line.
2. For each alphabet, score its fit examples against each line as above. Use the mean and population variance of those maxima per line. **Background** ranks by the centered score minus the line mean, divided by the square root of the average of that line's variance and the scope's average variance. This partially pools scale estimates across lines. Decline invalid or degenerate statistics.
3. **Selective** is the primary test. For each script and scope, use the 95th percentile (nearest rank) of the best background score for the separate calibration sentences. Return the background ranking only when its best score strictly exceeds that threshold. Keep concept matches in every policy. For a nonempty concept prefix retain the complete original short-passage ranking to avoid new fill on established searches.

Score only the requested scope. Round scores to six decimals for order and gating, with earlier source lines first on ties. Report gains and losses for all policies, group-bootstrap the archive difference by intent, count declines separately, and retain all failures. No manual exceptions. Record measured ranking time plus historical encoding latency as an estimate. This excludes startup. Long general sentences may be a poor proxy for short unsupported kitchen questions.

## Decision

Use the [existing pointer promotion criteria](pointers-protocol.md). A replacement needs no failures and no loss of a previous top-five target on either collection or scope. It must gain at least four archive paraphrases, improve at least two recordings and two language groups, preserve archive first place count, decline all twelve absent requests and stay within 500 ms p95. The other two arms are diagnostic. Navigation never supplies factual answers. No independent test claims.
