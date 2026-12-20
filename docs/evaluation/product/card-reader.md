# Review one recording offline

After preparing an authorized [transcript](statements.md), choose the command that matches its source. The standard [card check](cards.md) still works without a browser build.

| Source | Private review command |
|---|---|
| Timed human transcript | `make read-cards-manual` |
| Current edition | `make read-cards-edition` |
| Existing automatic draft | `make read-cards-small-auto` |
| Existing Tamil or Hindi draft | `make read-cards-indic-ta` or `make read-cards-indic-hi` |

Use the same model, hint and optional `EXTEND=1` as the saved draft and candidate run. Open the printed local HTML file in your browser. Keep access restricted to approved readers. There is no upload or new model request.

Choose a spoken cue to seek the recording. On a small screen, use **Jump to cue** above the video. **Play excerpt** includes up to two seconds of lead-in and stops shortly after the cue. The highlighted phrase links to a word or line time. **Source references** shows the original segment ranges. Drafts can have surrounding whitespace omitted for display. Source offsets always count original Unicode code points. Frame buttons seek to candidate positions. The thumbnails are decoded from the verified recording and never count as proof of what happened.

A damaged card leaves a gap at its original number. The remaining cards are independently verified. Exit 6 signals withheld claims even when the command successfully writes the review. Inspect the [quarantine report](cards.md) and keep the original file unchanged. Source or run identity failures stop the export. A corrupted embedded row also stays hidden when opening the page. Failure of a shared index or video check blocks the whole review. Rebuild after changes and use the owner withdrawal preview to account for old managed copies. Copies outside the workspace require separate removal.

## Verification on 20 December UTC

* [120 Python and 39 frontend checks](../../../evidence/8e6b1d509f493a967db78652421222b06e9c89620a7f67b367dc20d58baeddd1.txt) cover the source boundaries, tampering, draft offsets and private catalog. The same command separately checks 33 visual research tests and frozen scores.
* [Chromium offline, 360 and 1280 px](../../../evidence/90c5b05f4c968345fa780bf76e5bdd3fad271d923e11d60d3ed7cc709159c72d.txt) checked all five draft cues, four survivors with cue two removed, three synthetic cases and the empty state. Both widths verified 36 candidate seeks in total. Cases include a damaged embedded row, incorrect index digest, mixed scripts, script-like text, keyboard operation and a bounded play check. The axe checks for applicable A and AA tags returned no violations in the tested initial states. This does not establish full conformance or physical phone usability.
* [Synthetic owner lifecycle](../../../evidence/4c749cdd7d37020ac63a539b27289afc625cd429b4ac2fa022d6456b2a91709d.txt) reproduced an identical file, withheld a corrupted span while preserving the second measurement, removed managed copies on withdrawal and refused re-entry.

The [design decision](../../decisions/0021-private-card-review.md) and [source conditions](frames.md) describe the trust limits. No independent speech, image or cooking accuracy claim.
