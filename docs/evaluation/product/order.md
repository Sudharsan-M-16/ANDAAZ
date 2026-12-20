# Frame order changed six of fourteen choices

**Reject agreement as a confidence test.** When every photograph changed position, the local model picked the same photograph in eight of fourteen selections. Four of the six descriptions it repeated were unsupported. The criterion for retaining this filter in the [precommitted protocol](order-protocol.md) at `efea9bb` failed. Keep the original media and frame inspection available regardless of AI wording. No product inference setting changed.

## Same speech and pixels, different positions

[BCA requests](order-lock.json) · [SDK receipts](order-turns.json) · [All outcomes](order-results.json) · [Original study](vision.md)

All 17 pairs completed. Both abstained on three, including the only matched hidden action. Both chose images on fourteen. Eight choices referred to the same original photo, three picked the same letter with different pixels, three changed both. No case switched between abstention and selection. The controlled change combines ordering and slot assignment. A single paired pass cannot distinguish those effects from serving variability.

| Strategy | Exact | Within 2 s | Relevant | Supported descriptions | Wrong descriptions | Useful and exact |
| --- | --- | --- | --- | --- | --- | --- |
| Original ABC | 11/16 | 13/16 | 11/14 | 7/12 | 5 | 6/31 |
| Moved BCA | 10/16 | 13/16 | 11/14 | 7/11 | 4 | 6/31 |
| Both pick same photo, caption must agree | 6/16 | 7/16 | 6/8 | 2/6 | 4 | 2/31 |
| Original plus single-photo check | 11/16 | 13/16 | 11/14 | 7/10 | 3 | 6/31 |

The agreement filter abstained on 9/17. One was hidden, eight were visible. It withheld three of the five sets without any relevant candidate. Only one of ten hidden references received a correct abstention across the entire dataset. All 24 detector misses stay in the 41 references. Accuracy on selected frames and full instruction coverage have different denominators. The provisional labels are AI-assisted. There was no new independent review.

All four repeated errors asserted utensil contact, including two in pasta, one in eggplant and one in noodles. The only repeated supported properties were a stream and a lid on eggplant. With eggplant omitted there were zero supported descriptions out of three. Removing contact after looking at these results would also suppress two supported captions in the original arm. The current system keeps unverified language secondary to a person's inspection of the recording.

## Execution boundary

[Fresh local run](../../../evidence/32a13cc9a491564c9f13ffba1169f8eaf12981a87c4ee93ff5a9f08bdabbe117.txt) · 17 new one-turn calls via AWS Strands Agents 1.70.0 and Ollama Qwen3-VL 4B. Zero failures, retries or tool calls. 58,777 input and 295 output tokens. 42,093 ms in the SDK, 1,962 ms median. 43,078 ms for the loop. Sampled whole GPU peak 4,477 MiB from 0 over 84 samples. Python RSS 93,420 KiB excludes Ollama. No metered calls or additional expenditure.

[Offline reconciliation](../../../evidence/a255a8c54f9ac1d1fb9135188567dc470a3b78b6f7a7cc2dc6d03584c5cd37c7.txt) · `make product-order-check` verified all 17 private replies with zero fresh calls. `make product-order-count` recomputes the counts using the redacted records, source identities, prompt settings and pregrades alone. Only `make product-order` permits fresh local inference. Preserve existing receipts and locks. See [scorer](../../../scripts/product/ordering.py).
