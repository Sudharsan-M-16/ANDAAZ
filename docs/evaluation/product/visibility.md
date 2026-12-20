# Visual evidence per view

[Protocol](visibility-protocol.md) · [Enrollment](visibility-inputs.json) · [Redacted responses](visibility-turns.json) · [Cases and losses](visibility-scores.json) · [Original comparison](sequence.md)

Each of the 43 action proposals had six candidate views. The question contained only the action term. We checked all 258 ratings and compared the decisions to the same 31 visible actions, ten hidden actions and two unmatched proposals. A joint hit requires both visual relevance and a timestamp inside the target interval.

| Decision | Selected | Relevant / selected | Exact / 31 | Within 2 s / 31 | Joint / 31 | Hidden refusals / 10 | Extra selected / 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Previous model | 40 | 19/40 | 20 | 25 | 15 | 3 | 2 |
| Direct, primary | 33 | 18/33 | 16 | 23 | 15 | 8 | 1 |
| Clue | 33 | 18/33 | 16 | 23 | 15 | 8 | 1 |
| Confirm | 30 | 19/30 | 19 | 24 | 15 | 9 | 1 |
| Rerank | 33 | 20/33 | 18 | 25 | 16 | 8 | 1 |

**Keep manual inspection.** Direct gained three joint cases and lost three against the previous model. Clue gave the same decisions. Reranking preserved all 15 earlier joint hits and gained eggplant reference 3. It lost three relative to nearest word and two relative to nearest line. It selected an unmatched proposal and two hidden actions. Confirmation had the fewest false choices but missed a previously near case. All four fail promotion. No invalid reference, missing response or generated caption. Five of the ten hidden examples already met the shared rule for nonvisual or qualified terms. The gain combines the language filter and the model. Description accuracy remains untested here.

| Recording | Visible | Nearest word | Nearest line | Previous model | Direct | Clue | Confirm | Rerank |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pasta | 7 | 1 | 2 | 3 | 2 | 2 | 3 | 3 |
| Eggplant | 14 | 9 | 8 | 10 | 11 | 11 | 10 | 11 |
| Noodles | 10 | 3 | 3 | 2 | 2 | 2 | 2 | 2 |
| Joint total | 31 | 13 | 13 | 15 | 15 | 15 | 15 | 16 |

Only 20 of these 31 references have any jointly correct view among these six. The separate [timing grid](grid.md) puts 24 within reach using additional frames. The apparent increase of one joint hit comes entirely from a single recording. Prior inspection informed these provisional development grades. No independent or held-out claim follows.

[Registration and 23 tests](../../../evidence/8f77177fa6f1d5c25663a33047819eb08c712829ea20ed7039726a6c05abf4ec.txt) bound 43 distinct requests. [Local execution](../../../evidence/99de730a4fd15e8447cdc39ab1da4542ffe8ec7be9e5f6129f52e38cd4e98cbd.txt) used Strands and Qwen3-VL 4B with 147,672 input and 2,230 output tokens. Median model time was 2,460 ms, nearest-rank p95 2,568 ms, wall 115.904 s. Client CPU 1.623 s and peak RSS 100,324 KiB exclude Ollama. [Whole-device samples](visibility-gpu.csv) numbered 230 and peaked at 4,477 MiB. Additional spend was zero. [Offline replay and scoring](../../../evidence/110d82d5dd3c395c219de246393acce15a08ff8ce98617870f01d6aa150dfcb9.txt) reconstructed all 43 receipts. Use `make visibility-test visibility-check visibility-score` with the private development cache for offline verification.
