# Speech transfer results · 19 December 2026

[Protocol](transfer-protocol.md) · [Lock](transfer-lock.json) · [Paired calculations and individual changes](../../../evidence/e98fc469bf1bf333d184a2053d0dabde6e62015456f9cf484590f2d99bdaf853.txt) · [Offline replay](../../../evidence/17548c73e31da1050096c5cfc41e88aa974c18ffb26c0cccec58076fc23b9638.txt)

Development, read speech. Google FLEURS, Conneau et al., [CC BY 4.0](https://huggingface.co/datasets/google/fleurs). Two sets of 32 distinct sentence IDs, 300.94 s of American English and 372.72 s of Hindi. Language was supplied on every turn. No implied language detection. Results include every one of 160 new decodes and zero failures or empty outputs. The same five sets of counts were reproduced using 160 stored responses and no model calls.

| Language and model | Word edits | WER and descriptive 95% interval | Code point edits | Exact lines | Decode s |
|---|---|---|---|---|---|
| English [small.en](transfer-small.en.json) | 35/733 | 4.77% [2.89, 6.78] | 101/3,554 | 16/32 | 41.247 |
| English [small](transfer-small.json) | 45/733 | 6.14% [3.61, 8.87] | 106/3,554 | 15/32 | 41.466 |
| English [large-v3](transfer-large-v3.json) | 23/733 | 3.14% [1.75, 4.66] | 66/3,554 | 19/32 | 198.642 |
| Hindi small | 427/746 | 57.24% [49.40, 68.23] | 840/3,053 | 0/32 | 112.522 |
| Hindi large-v3 | 207/746 | 27.75% [21.96, 35.14] | 429/3,053 | 0/32 | 470.890 |

Paired word error rate changes resample the same sentence indices in each arm 2,000 times. Lower is better. The ranges describe these recordings only. Speaker clustering and natural kitchen noise remain unmeasured.

| Change | Better / tied / worse | WER change in percentage points | Paired 95% interval |
|---|---|---|---|
| English small.en → small | 4 / 21 / 7 | +1.36 | −0.13 to +3.03 |
| English small.en → large-v3 | 10 / 21 / 1 | −1.64 | −2.79 to −0.60 |
| English small → large-v3 | 11 / 21 / 0 | −3.00 | −4.76 to −1.46 |
| Hindi small → large-v3 | 32 / 0 / 0 | −29.49 | −34.65 to −25.10 |

In English, the large model lost one edit at frozen position 12 relative to small.en. All English point estimates cleared the 8% objective on this sample. The multilingual small interval reaches above it. Both Hindi models missed the 10% target. On the separate [Tamil read-speech diagnostic](language.md) the large model improved 27/32 sentences but still missed the 15% target with 249/489 edits. No Tanglish WER or broad cooking claim.

## Cost and decision

Local x86-64 CPU with 16 logical processors visible, six decoder threads, int8. No GPU decoding, paid endpoint or new subscription. Each process included corpus and asset verification. Decode time excludes model load. Startup, file verification and loading are bundled in the residual column. The multilingual processes each ran both languages. Peak memory cannot be attributed to individual language cases.

| Process | Wall s | CPU s | Residual s | Peak RSS KiB |
|---|---|---|---|---|
| [small.en](../../../evidence/86f01a7c6908e06627dc06a815cdd0effd4c206a96fb2569f97812d9023fba5b.txt) | 48.199 | 288.274 | 6.952 | 851,816 |
| [small](../../../evidence/6e48efd973aec10e2280b2590b6589710965a2ae687d5a5f1b97adca7fbd8117.txt) | 161.467 | 997.377 | 7.479 | 1,052,536 |
| [large-v3](../../../evidence/c4a775305baae302d785ae5ffe52d8f94c961b87d29623501f240e31379316a1.txt) | 681.490 | 4053.459 | 11.958 | 4,686,384 |

**Keep the English default.** The large model took 4.82 times the English decode time, lost one sentence and did not improve culinary phrase coverage in the separate paired [kitchen study](language.md). Keep both multilingual options restricted to explicitly requested drafts. Hindi users need to check the recording even on sentences with fewer errors. Keep human-supplied words available independently.

Use `make transfer-compare` against the checked-in hashes and per-sentence measurements. With the original approved local inputs and cached turns, `make transfer-replay` also validates inputs, model package, runtime versions, checksums and measured outputs. Each first-run target reserves turns. Do not rerun those targets on this checkpoint.
