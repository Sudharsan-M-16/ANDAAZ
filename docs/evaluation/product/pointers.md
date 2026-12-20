# A transcript-wide check for unsupported searches

**Decision** · Keep [passage search](passages.md) for opt-in navigation. The stricter policy refused every absent control and declined 26 of 60 genuine archive queries. The primary policy improved first place, displaced 13 former top-five hits and gained ten. All checked policies exceeded the 500 ms p95 target. None qualifies for product use or factual answers.

[Registered comparison](pointers-protocol.md) · [Request digests](pointers-inputs.json) · [Redacted receipts](pointers-turns.json) · [All ranked lists, gains and losses](pointers-scores.json)

The original 196 lists reproduced using the private cache. We retained 67 lists with concept hits and sent 129 distinct empty-concept lookups to the local model. Each query saw only its in-scope ASR lines. The model could return only source positions. An empty list was an explicit refusal. All 129 replies parsed and fit the supplied context. The 12 absent controls are distinct from the unanswered-question tests in [grounded QA](questions.md).

| Policy | Archive top five /60 | First /60 | Single /60 | Prior archive /56 | Prior single /56 | Absent declined /12 | Archive change, descriptive 95% interval (pp) |
|---|---:|---:|---:|---:|---:|---:|---|
| Short passages | 45 | 26 | 53 | 53 | 55 | 0 | Reference |
| Pointers | 41 | 36 | 48 | 53 | 55 | 11 | −25.00 to +11.67 |
| Supported fill | 42 | 36 | 53 | 53 | 55 | 11 | −21.67 to +11.67 |
| Preserve three | 43 | 20 | 53 | 53 | 55 | 11 | −20.00 to +13.33 |
| Overlap | 32 | 26 | 45 | 53 | 55 | 12 | −33.33 to −10.00 |

Supported fill reached 14/15 English, 12/15 Hindi, 11/15 Tamil and 5/15 mixed Tamil and English. The previous method had 12, 13, 8 and 12 respectively. The 15 shared intentions and three English development recordings limit interpretation. The intervals resample intentions. Additional relevant lines may be missing from the labels.

**Reproduction.** [32 tests and enrollment](../../../evidence/bc97178b4ced752e494dcd0f8419ba49320e01f6ebb4de5c4d3001f8a6fc2613.txt). [129 fresh local turns](../../../evidence/6d3e4424e19be5f9a434b464dd88700ae20f6a60b64d4136d898afa1e062229d.txt) through Strands and Ollama with the reviewed [8B model](models.md). They used 110,280 input and 1,008 output tokens, with a maximum input of 1,178 tokens. Observed model p95 was 749 ms, 745 ms excluding the first invocation and approximately 754 ms including the earlier ranking times. No reader launch, consent recheck or book load in that estimate. Wall 69.152 s, client CPU 3.115 s and peak client RSS 99,160 KiB. [136 whole-device samples](pointers-gpu.csv) peaked at 6,455 MiB. No additional expenditure. [Offline scoring](../../../evidence/410b0888c7dcc6726da42fabb640d241b516189bb15b18c805de500d40c50984.txt) reproduced every response without inference. Use `make pointers-test pointers-check pointers-score` with the development cache. No owner input or held-out evaluation.
