# Can local selection decline a search without support?

**Exploratory protocol at 510283a.** Freeze before inference and scoring. Preserve [short passage search](passages.md), the shipped opt-in command and the separate [answer engine](questions.md). The old study fills every empty search with up to five nearest lines. The test here asks whether explicitly offering the alternative of no source and comparing the query to the full in-scope transcript helps a small shelf.

## Inputs

* Reproduce all 196 stored product rankings from cached embeddings. The same 45 English development ASR lines, 60 paraphrases of 15 intentions in four forms, 32 older queries covering 56 reference locations, 12 absent archive controls, and scope restrictions stay frozen. Keep every target and loss, including repeated locations. The older recording-only and archive search tasks share queries. Developer probes have incomplete judgments and are correlated.
* Preserve the entire previous list without inference whenever concept lookup finds a match. Record these separately. For each empty concept lookup, show only the in-scope lines in original order with one-based positions followed by the raw query as JSON. No command execution, scores, file names, group labels, parallel queries, domain-specific answer lists, prompt examples, target labels or metadata. Never compare a single-recording query against other recordings.
* Use the already reviewed local Qwen3-VL 8B instruct text capability through the research Strands adapter. Loopback only. No image, credentials or service beyond local Ollama. No paid calls. One turn per distinct input, fresh context, fixed temperature zero, seed zero, maximum 128 output tokens and 4096 context. Require one schema-conforming list of at most five unique, in-range sentence IDs or the empty list. Refuse unverifiable, oversized, truncated or out-of-range results, counting them as failures. No repair, repeats or tuned threshold. Reserve before dispatch. Keep model responses and text prompts private.

## Decisions fixed before scoring

1. **Pointers** uses only selected lines in the returned order when concept search is empty.
2. **Supported fill** is primary. If the model explicitly declines, return nothing. Otherwise rank its pointers first and fill any unoccupied places with distinct lines from the retained top five.
3. **Preserve three** has the same refusal rule. Keep the first three original suggestions before any pointers, then complete from the original list.
4. **Overlap** requires a returned pointer also present in the original top five. Prioritize those common pointers, then other returned pointers, then fill from the original ranking. Decline a disjoint pair.

All four withhold a failed model turn. Record it separately from a correct empty response. Never supply a recipe, new statement or citation through these decisions.

## Gates

Compare recall at five, first hits, identities of lost and gained locations, empty and invalid results by scope, recording and language. Record the fraction of the 12 absent controls explicitly declined. Use the original grouped bootstrap over 15 intentions and retain every output list. Record client wall, CPU, peak RSS, sampled device memory, token counts and nearest-rank p95 per model turn. Report warm search approximations separately from model time.

A policy can qualify for further product testing only with 12/12 correct absent refusals, no invalid response, no loss of previous hits in either scope, at least four additional archive successes across two recordings and two language groups, no reduction in archive first hits and measured p95 within the 500 ms search goal. Apply all gates to the same policy. This trial alone cannot justify a default, factual answer or generalization claim. A failed trial stays offline. Exclude owner data and all held-out material.
