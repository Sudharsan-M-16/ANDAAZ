# Keep the original sequence and offer activity views

[Rules before scoring](motion-protocol.md) · [Schedules](motion-schedule.json) · [New views](motion-inventory.json) · [Provisional grades](motion-review.json) · [Paired results](motion-scores.json)

The existing six positions retrieved a relevant image within the annotated interval on 20 of 31 visible actions. Preferring moderate image changes in the three supplemental positions reached 22, improving only on pasta. Every earlier jointly correct action and every earlier exact interval was retained. This meets the development criterion for an optional still selector. A clear view with little movement sometimes matters more, as the simmer example shows. Keep the original time bins for playback.

| Policy | Pasta / 7 | Eggplant / 14 | Noodles / 10 | Joint / 31 | Exact / 31 | Within 2 s / 31 | Positions / distinct |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 4 | 12 | 4 | 20 | 28 | 31 | 258 / 246 |
| Detail | 4 | 11 | 4 | 19 | 27 | 31 | 258 / 217 |
| Activity | 6 | 12 | 4 | 22 | 29 | 31 | 258 / 222 |
| Original with neighbors | 6 | 13 | 4 | 23 | 31 | 31 | 747 / 645 |
| Detail with neighbors | 5 | 12 | 4 | 21 | 29 | 31 | 716 / 553 |
| Activity with neighbors | 7 | 12 | 4 | 23 | 29 | 31 | 735 / 574 |

**Losses drive the decision.** Detail missed the lid. With neighbors it missed both pasta's pale addition and the simmer. Activity with neighbors lost the simmer and gained a view of stirring. Reject these replacements. The original positions with ±375 ms neighbors retain six anchors and make three more relevant moments available across two recordings. This is a reason to enable manual step-through pending browser checks. It costs more views and is outside the still-frame comparison. No automatic labeling or invocation-budget changes.

Noodles has six unresolved cases even with neighbors, including a distant transfer, strands already in the pot and a heat control outside the frame. The other unresolved original replay cases were a stirring view and tenderness. A spoon or camera cut can dominate pixel differences. Brightness and spatial detail are image properties. They cannot identify ingredients, temperature, cooking safety or smell.

All 43 mentions remained, including ten hidden and two extras. Zero invalid timing references. Reused every matching earlier in-interval grade. The AI developer checked 172 additional reference/time pairs on 167 distinct timestamps without policy assignments. These are correlated, provisional judgments on three known English examples. Treat the results as candidate availability only. Accuracy of any selected image, abstention, generalization and semantic interpretation remain separate. The [prior learned selection failure](sequence.md) stands. No holdout opened.

[Offline preparation](../../../evidence/663b96e1736f9a2abb1de3c78c3d70e3d2e1ae5c9b4e54beecde2e1db010fbad.txt) scanned 472, 672 and 960 exact decoded gray frames. Scan times were 1.283, 2.108 and 1.928 seconds. The client used 0.313 CPU seconds in the measured sections, completed children 8.786 CPU seconds through scan preparation. Peak RSS was 77,552 KiB for the client and 74,332 KiB for the largest child before rendering review sheets. No model or GPU inference, no additional spend. Rebuild with the permitted development cache via `make motion-prepare`. [Recount](../../../evidence/b63094842defd5289fbe1a3137a29c6f7f0e637b78495052949aea7c99156d1c.txt) uses `make motion-score` offline. [Regression checks](../../../evidence/32479e29658a1c7bf6037973457e43b510fdb161ae1d2b29aa3287a5a6580418.txt) include timeouts and concurrent limits on both subprocess streams, clipped endpoint brackets, non-source times, missing frames, exact replays, prior losses, synthetic media and owner transcript fallback.
