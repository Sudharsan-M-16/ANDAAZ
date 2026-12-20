# Does an image-only second check improve the claim?

**Keep this method as an experiment.** All six phrases it retained were supported under the pre-recorded provisional rubric. Seven of thirteen selected pictures lost their descriptions, and one retained observation describes something other than the requested cooking operation. The tiny sample cannot support an accuracy claim.

## Comparison on identical pictures

The first selector suggested thirteen frames. All four additional abstentions stay in [the case record](camera-results.json). This test changes only the descriptions of those thirteen pictures. [The rubric](observation-protocol.md), input hashes, projection rules and [AI-assisted judgments](projection-review.json) were fixed at `ba4b89a` before the additional model calls. No additional annotations came from a person.

| Policy | Supported / all picks | Unsupported / displayed | Withheld / all picks | Extra turns |
| --- | ---: | ---: | ---: | ---: |
| Original sentence on each protected trial pick | 3/13 | 10/13 | 0/13 | 0 |
| Restrict to a stream or utensil contact, omit vessel and dish | 6/13 | 3/9 | 4/13 | 0 |
| Also require the same property in a single-image check | 6/13 | 0/6 | 7/13 | 9 |

Removing the unsupported vessel in three stream descriptions preserved something visible. A separate check removed a cropped handle and two cases where the camera was on the speaker. At 66.500 s of the eggplant clip, utensil contact is visible, but this does not show the requested heat change. Five of six retained facts were also judged topically relevant. All three previously supported descriptions retained their contact claim but lost specificity about the utensil. The camera check cannot prove meaning, smell, heat, quantities or doneness.

Nine [fresh Strands checks](../../../evidence/52902be47e08ea8bde3bc8e2195e9f17b1c861d37ba37f4997c859a4240189ec.txt) used one original selected image each, without the previous answer, speech or candidate order. Total 8,369 ms in the SDK, 10,386 input and 153 output tokens, zero failed checks and zero extra service spend. These were second turns with the same local weights. No first decision, selection, source, amount or abstention changed. [Offline reconciliation](../../../evidence/64fb71187976a5589d196ce50ec8cae08cc2dcd00675d722f6a30b1001d3935c.txt) verifies the per-image receipts.

The restriction can express only **2 of 6** original Mugu selections. Applying it universally would erase descriptions of other cues, including the actual bubbles on the surface. That is an unacceptable regression. Neither new calls nor label changes touched Mugu or Jollof. A broader observation vocabulary needs evidence from more than these two properties.
