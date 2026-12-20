# Private learning library

Use [authorized intake](private.md) and finish a local job first. Run these commands at the repository root with the existing locked environment. They render local HTML. They never publish, fetch weights or invoke a model.

| Command | Input and outcome |
|---|---|
| `make local-library` | Rechecks the current intake and the completed local job. Prints the owner-only HTML path in `data/jobs/books`. |
| `make local-library-reviewed` | Requires the reviewed job. Include the latest owner amount decisions, withdrawals, checksums and revision numbers. Reviewer identifiers and reasons stay private. |
| `make local-library-collection` | Select up to eight existing, independently permitted jobs. |
| `make local-library-check` | Test the current job in offline Chromium. No photos or transcripts saved in test receipts. |
| `make library-development` | Render only the three locally available [development sources](evaluation/rc2/sources.json). |
| `make library-development-check` | Check the working development archive at two widths. |
| `make clocks-check` | Exercise [every timed word, action and line](evaluation/product/word-links.md) by keyboard on those three development recordings. |
| `make activity-check` | Check the alternate views and nearby positions against the [development schedules](evaluation/product/motion.md). Includes interrupted and stale decoder checks. |
| `make library-score` | Measure the [registered questions](evaluation/product/lookup-protocol.md) against the same transcripts. |

For a collection, put a private JSON object in `data/jobs/collection.json` with `version` equal to `private-collection-1` and an `include` array. Each member must have exactly `permit` (a complete copy of the current valid permission object for a saved job) and `reviews` (a boolean). Enabling reviews requires an existing decision. The selected permit must agree with the job. Never include withdrawn or unapproved recordings. The maximum combined proxy size is 120 MB. Split larger sets into collections. Rebuilding refuses to overwrite an earlier file.

Open the file directly in a browser with local Web Crypto, VP9, Opus and video frame callbacks. Keep the full HTML on an authorized device. Search the library, open a result, and select an action for two seconds of context. For an exact speech jump, open **Jump to a word**. Unverified word clocks fall back to the original line. Pick two or three thumbnails to compare in time order. Check the “Outside line” label for actions separated from speech. A frame alone cannot establish what happened. **Follow along** lets you pause, replay and step through the mentions in order.

**Compare recipes** links techniques and ingredients mentioned together. Follow a time to read the full line. The small vocabulary maps terms across English, Tamil, Tanglish and Hindi. The private reader embeds Tamil and Devanagari fonts and their licenses. [Script support and limits](evaluation/product/indic.md) cover contributor measurements, action pointers and cross-language lookup. [Opt-in ASR drafts](dictation.md) require checking the audio. The reader preserves the original words. Ask where a term was mentioned or how much of one ingredient the cook stated. Only simple unambiguous measures can be quoted separately. Ambiguous or repeated amounts stay unknown. JSON includes the transcript, code-point offsets, source identifiers and timestamps. Print includes the entire excerpt, including lines outside the action index. Neither is a complete recipe or a safety assessment.

Choose **By time** for the original positions. On new recordings with indexed actions, **By image change** offers alternatives where pixels changed nearby. A pan across the room or an edit can also change the picture. Pick one view to step 375 ms back or forward inside its window. Each time opens the player. An interrupted decoder gets one retry. If it cannot verify the requested presentation time, use the player to inspect that moment directly. Older playback snapshots retain their original choices.

Use **Next →** and **← Previous** to browse actions and transcript lines in groups of nine. Focus moves to the first entry on the new page. Open **Jump to a word** to seek to a timed word. Its accessible name includes the timestamp so repeated words are distinct. Text without a valid clock stays visible and can be replayed with the whole line.

Select a **Spoken phrase** to hear the measurement at its verified first word or at the line start if word timing is unavailable. Separate complete commands can each carry their own ingredient and source. The reader keeps ambiguous amounts unknown and links up to six relevant lines for review. The JSON keeps `transcript-extract-1` for single phrases. For an excerpt with at least one multi-measure line, version `transcript-extract-2` puts the complete list in that line’s `multiple` field and leaves the singular `stated` value null. Print lists every accepted phrase beside its original line. See the [evaluation and limits](evaluation/product/bindings.md).

When a phrase continues across a verified speech break, the reader includes the preceding line and a replay link. A warning or negative remains visible. Exports with preceding citations use `transcript-extract-3`. See [split phrases](evaluation/product/links.md).

Use [playback backup and restore](vault.md) to rebuild a selected reader without a working job cache. These files contain unencrypted speech and video. Keep the full SHA-256 in the filename separately. Recompute it before opening a backup. A verified copy binds media and the reader to those original bytes. An attacker who replaces both a file and the expected checksum can defeat local integrity checks.
