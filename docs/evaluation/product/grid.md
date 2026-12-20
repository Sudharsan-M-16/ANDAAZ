# What can a frame sampler recover?

[Protocol](grid-protocol.md) · [Inventory](grid-cells.json) · [Provisional AI judgments](grid-review.json) · [All cases](grid-scores.json) · [Decode and original hash comparison](../../../evidence/440058d50bd67cc43f4c99e7f33034df6120679442066a14d777327525124af2.txt) · [Tests and recount](../../../evidence/ee7ca816667704a23be359efdfacab7c46b4f7f8d6cec9a866eabc64f20acf87.txt)

Seven of the 31 targets previously labeled visible have no qualifying still on this 125 ms grid at 384 × 216. All 24 with a qualifying image fall inside the existing adaptive windows. This is a diagnostic upper bound using the reference intervals. A learner still has to find and interpret the evidence.

| Recording | Visible | Time six | Activity six | Time with neighbors | Activity with neighbors | Either with neighbors | All in window | All in interval |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pasta | 7 | 4 | 6 | 6 | 7 | 7 | 7 | 7 |
| Eggplant | 14 | 12 | 12 | 13 | 12 | 13 | 13 | 13 |
| Noodles | 10 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| **Total** | **31** | **20** | **22** | **23** | **23** | **24** | **24** | **24** |

Keep both inspection paths. Each six-view control offers 258 positions. With neighbors they cost 747 and 735 positions respectively including repeats. Exploring both allows more views. It is not an equal-budget replacement or a selection result. The remaining reachable gaps for six activity views are a very brief stirring contact in pasta (one relevant tick of six) and a simmer in eggplant (seven of eight). Changing time windows or running a larger model over the same stills cannot supply missing source evidence.

**Unresolved cases** include tenderness behind a fogged lid and later partly obscured by a tool, three transfers with distant or missing contact, a burner without a visible adjustment, and two stages without clear boiling. Keep them in all denominators. An unbroken full-resolution sequence might show more. A useful still is weaker evidence than confirmation of a physical property. There were 43 proposals, including ten hidden references and two unmatched proposals. No inference, automated claim or hidden abstention credit.

The study covered 730 reference/time pairs across 680 distinct images. It verified the earlier 309 image hashes and retained their grades. I checked all 421 other pairs against the existing rubric. These developer AI judgments are informed by earlier results and have no independent human validation. The interval labels and prior study remain unchanged. No held-out source was used. The first [recount failed](../../../evidence/ad22a70c7b6b2ab2fd8c7500188a6eb6bebfecbb5fb882a095abde4dee33f8e7.txt) when comparing a raw measurement with a report including loss lists. The scorer now reconstructs the lists and verifies the complete control records.

Use `make grid-prepare` only with the registered local development caches to check image identities and build numbered private sheets. That step took 8.964 s wall, 0.807 s process CPU and 12.589 s child CPU, with 165,992 KiB peak worker RSS. `make grid-test grid-score` replays the diagnostic on the saved development sources without inference. No additional expenditure.
