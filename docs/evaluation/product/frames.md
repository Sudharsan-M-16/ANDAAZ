# Inspect a cue against its original images

**20 December 2026 UTC.** The owner can verify which images were available at each spoken cue. A view is a candidate for inspection. No selector runs, and a sharp image cannot establish that an action occurred or how much was used.

Use the same source as for [private statements](statements.md).

| Command | Existing input |
|---|---|
| `make frames-manual` | Timed human transcript |
| `make frames-edition` | Current English job or timed edition |
| `make frames-small-auto` | Existing small draft with automatic language selection. Replace the model and language components to match the saved draft. |
| `make frames-manual EXTEND=1` | A separate attempt with wider windows for cues with fewer than two eligible views. Also available for the other commands. |

The command first verifies local permission, original file, revision, proxy and paired statement records. Look in `data/jobs/frames/<recording hash>/` for the private ZIP. Its internal `private/<job>/<run>/` directory contains `candidates.json`, `inspection.json`, `display/` and `model/` entries as needed. A display asset ID resolves to `display/<id>.jpg` in the same directory. The model key is relative to the archive root. Both are sensitive. Do not upload or publish the archive. Managed withdrawal includes these files. The owner remains responsible for copies outside the workspace.

Re-running the command recomputes all frames, times, speech, JSON and archive bytes from verified inputs. It compares the existing file without extracting it. Different speech, processing options or source-run identities produce separate jobs. A conflicting or incomplete file stops processing. The stored bytes may differ after an encoder change. Keep the original evidence and document a version change before a new study.

## Method

- Read actual PTS from the existing 24 fps 960 by 540 proxy and check each selected decode against FFmpeg's frame log. Use the earlier timestamp on a tie. Preserve the entire padded image, including portrait sources.
- Start with the historical three seconds before and five seconds after the cue, limited to twelve seconds within the clip. Snap a 500 ms grid and the midpoint of the spoken cue to decoded PTS inside the half-open window. When extension is enabled, accept a wider window only if it increases usable views and stays within fifteen seconds.
- Measure full-frame grayscale luminance and the variance of the four-neighbor Laplacian at 512 by 288. Mark a view DARK below 25 luminance and LOW below the larger of 40 and half the median window variance. Reserve the midpoint. In the other temporal bins prefer usable, sharper, then earlier images. Suppress difference hashes within five bits. A poor midpoint cannot disqualify a usable match in another bin.
- Keep at most six chronological IDs. Store SHA-256 separately for the 960 by 540 display JPEG, 768 by 432 model JPEG and source proxy. Store the speech-run identity and only the eligible, checked labels. Empty, all-poor, low-confidence and text-only evidence have no eligible labels.

## Checks

[163 targeted checks](../../../evidence/3435a12dea02698f798ed903fcaad20336d19e5807282ed4124e114b746d8a1a.txt) cover time ties, distinctness, relative and absolute thresholds, complete file replay, hostile inventories, foreign frames, stage identity, failed permission rechecks and single-member corruption. [Owner and development replay](../../../evidence/9ec0931141220e5526c9bbc205d493280ead9ef4244d4602615ef13a51c6d6f7.txt) verified 30 display/model pairs on the five draft cues from the licensed pasta excerpt. The 1,806,767-byte temporary archive reproduced identically. All draft measurements were withheld.

A disposable, synthetic dark movie produced one retained DARK midpoint and no eligible image. Verified withdrawal removed managed copies, left its input intact and blocked re-entry. The private guide still exported spoon and teaspoon examples at both 360 and 1280 pixels. No held-out or other private recording, inference or additional expenditure was used. The [earlier candidate study](grid.md) and [selection accuracy](sequence.md) remain separate. No new relevance grades were inferred from sharpness.
