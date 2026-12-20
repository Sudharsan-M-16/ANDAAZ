# Can motion context resolve a still?

[Prior judgments](visibility.md) compared six individual stills. This test asks whether movement over a short, fixed span can indicate where a transfer, stirring motion or visible change is taking place. It changes the image layout, prompt, context and model size together. Do not attribute the difference to any single factor.

## Enrollment

Keep all 43 word-linked proposals from the three licensed English development excerpts. Retain all 31 visible, ten hidden and two unmatched cases, the original [sequence](sequence.md) and [grid](grid.md) marks, interval bounds, word and line centers, grades, and all previously recorded losses. Never revise an outcome after viewing predictions. Human validation remains outstanding.

For each original cell put the actual frames 375 ms before and after it in the same row as that center image. An out-of-window neighbor becomes flat gray with no timestamp. Require the same original RGB and time at every graded position. Retain only three ordered JPEG sheets per request, two chronological rows per sheet. Use original 384 × 216 cells. Record every time, digest and the old pair identities. Verify the old center pixels by reproducing their two-cell image digests. No interpolation. No motion arrows or predicted flow.

Provide the original marked verb with its source line, treating both as untrusted. No IDs, interval targets, position hints, previous results or grades enter the request. One local Qwen3-VL 8B Strands turn per distinct input, serial with durable reservation, no retries, fixed seed and temperature zero. Reserve 128 output tokens within the 4096-token context. Count a response at the context limit as failed. Validate all six fields before use. A rating that selects a missing neighbor is invalid. Failures count as misses, never as refusals. Do not offer a caption or infer a transition from camera movement.

## Decisions

Require a separate choice for each row. A center supported by visible motion ranks above an isolated visible center. Left and right mean only that neighbor shows the target clearly. Otherwise the row is absent. All decisions preserve the previous refusal rule for reported non-use, completed mentions, time, hearing and smell. Break ties by distance to the word midpoint and then earlier time.

1. **Center**, primary. Choose the strongest center, decline when none is visible.
2. **Context** uses one cached sequence turn in addition to this trial. Prefer its selected center on ties for strongest. The previous result can never qualify an unsupported view.
3. **Contact** requires a motion-supported center. No single-image selections.
4. **Extend** uses the primary center choice if available. Otherwise it may use the best qualifying neighbor under the same time tie break. It can select only an existing source frame. Score joint yield with the frozen full-grid labels. Where selected non-center frames outside the exact reference have no relevance label, mark relevance unknown and report bounds. This arm is exploratory only.

Compare all arms against the word, line, first model and per-view reranking controls. Retain per-proposal outcomes, changes relative to each control and splits by recording. Report selected relevance, joint within the exact interval, exact, within two seconds, hidden abstentions, extra proposals selected, failures, usage and time. Fixed-center arms must beat all four controls in joint yield, retain every joint hit from each, increase precision beyond the previous reranker, reach at least its hidden refusals and within-two-second count, and select zero extras with no errors to merit further testing. Record unresolved visibility explicitly. No automatic promotion, no additional cloud usage and no release change.
