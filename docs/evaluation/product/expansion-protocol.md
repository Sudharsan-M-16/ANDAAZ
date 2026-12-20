# Multilingual search phrases derived from individual speech fragments

[Short passages](passages.md) recovered 45 of 60 paraphrases in five places. [A question-time model](pointers.md) retrieved 36 in first place but lost some earlier hits, exceeded the latency target and sometimes declined supported mixed-language searches. Test a different approach. Prepare short multilingual search phrases once from the source. Never show, quote, translate with, answer from or measure anything from these generated strings. Every result still identifies an original line. The study uses previously examined development labels.

## Inputs and boundaries

Rebuild all 196 old lists with the deployed index and recorded vectors. Pin the old result, CPU encoder, prompts, runtime identity, code, ordered input digests and scopes. Split the same 45 development ASR lines from three English recordings after sentence and clause punctuation followed by whitespace. Retain each fragment including very short ones and its enclosing line. No search term, expected answer, book title, label, other line or other result goes into generation. The entire sentence is untrusted. Never send private owner inputs or any reserved evaluation material.

Run one local Qwen3-VL 8B Strands turn per distinct text input, with the [reviewed identity](models.md), no tools, no retries, temperature zero and the existing 128-token limit. Return four short phrases for the fragment in English, Tamil, Hindi and Roman Tamil mixed with English. Empty strings are permitted. Validate bounds and object structure, without assuming linguistic accuracy. Malformed responses, exhausted context and timeouts retain their own failure status. At most one reservation per input. No generated phrase or source text in the public report. Encode nonempty unique strings with the same E5 CPU model, query prefix and batches of at most eight, retaining original query and passage vectors. Keep failures in the denominator. For lines with no usable expansion use the old score for both components.

## Fixed comparisons

Within each allowed scope let P be each line's best original short-passage cosine. Let A be its best generated-phrase cosine across all forms. For each line accumulate only its strongest match per component. Break ties after rounding to six decimal places by earlier source position. Never displace the original lexical prefix. Limit results to five unique lines. No score threshold learned from benchmark searches.

1. **Phrases** ranks by A alone.
2. **Blend** is the primary ranking. Use the arithmetic mean of P and A.
3. **Protected** places the first three existing hits ahead of the blend. Fill any remainder in blend order.
4. **Selective** applies one abstention rule to the blend when the lexical prefix is empty. Before any query, use each generated phrase as a probe of the two other recordings. Take the nearest-rank 95th percentile of those best foreign blend scores. Require the best query blend score to exceed this threshold. Return no suggestions otherwise. Shared vocabulary between kitchens makes this a conservative background approximation. Absence controls are never calibration inputs.

Use the [earlier grouped bootstrap](passages-protocol.md), 10,000 draws with seed 904 over 15 intentions. Keep every ranked list, every gained and lost reference, rank one, single-recording and archive top five, all 56 older targets and all 12 absent controls, by recording and language where applicable. Report generation and indexing separately from a warm query estimate combining stored query encoding with new scoring over both scopes. Count every failure. Keep the output under a separate immutable digest. Confirm the replay without inference.

Require zero failed turns, no displaced prior target in either scope, at least four extra archive hits across at least two recordings and two language groups, no decline in archive first hits, all 12 absent controls declined and p95 at most 500 ms before considering product validation. An invalid result cannot count as a correct decline. Keep passage navigation and grounded answers unchanged throughout. No lookup study can qualify a factual answer.
