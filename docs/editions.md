# Private owner corrections

Start with [local intake and permission](private.md). The owner alone can attest to words, rights and corrections. Files and command output contain private data. The public build, sealed studies and historic jobs never receive this history.

| Action | Completed English job | Manual fallback |
|---|---|---|
| Show line numbers, binding and revision | `make edition-status` | `make manual-status` |
| Apply a full timed text file | `make edition-apply` | `make manual-apply` |
| Recommend a playback position | `make edition-replay` | `make manual-replay` |
| Withdraw the last active decision | `make edition-withdraw` | `make manual-withdraw` |
| Build a new offline file | `make edition-read` | `make manual-read` |

Use the manual column when a recording has no verified job, speech recognition failed or you want to supply the words yourself. The first status request normalizes the authorized intake and checks decoded timestamps. It accepts a single video stream, with or without a single audio stream. No ASR, vision or network call occurs. Silent recordings can have owner notes only. Untagged picture-only WebM files with no verified picture end are rejected. Recordings with sound require owner judgment about whether that sound is speech.

For a new MP4 or MOV with one video and one audio track, run `make manual-proxy` before the first `make manual-status` to keep an additional private 30 fps H.264/AAC copy. This option supports square pixels, right-angle rotation, variable frame timing and up to two seconds of audio or video delay. It requires 2 GB of free space and at least 30 seconds of shared timeline. Existing recordings are checked and never converted in place. If a check fails, examine the track metadata before proceeding. The [clock and format limits](decisions/0024-common-clock.md) apply. The usual manual entry, draft and withdrawal commands use the same inventory.

For a replay correction, use the displayed one-based line number and a proxy time in milliseconds divisible by 125. This is the position of a decoded picture. The owner replay button identifies the revision and jumps to that time. Its companion moves two seconds earlier, stopping at the start of the recording. The original line and word buttons still seek to their own times.

## Supply your words

Create the private file `data/jobs/intake/edition.json`. Substitute actual values for all placeholders. The binding and expected revision are from the relevant status command. Generate a fresh request ID with `.venv/bin/python -c "import uuid; print(uuid.uuid4())"`. The sample describes shape only.

```json
{
  "binding": "<64-character binding>",
  "expected_revision": 0,
  "request_id": "<UUID v4>",
  "reason": "<private reason>",
  "action": {
    "operation": "TRANSCRIPT",
    "language": "ta-en",
    "paragraphs": [
      {"line": {"start_ms": 1000, "end_ms": 2300, "text": "<actual words>"}}
    ]
  }
}
```

Use `TRANSCRIPT` only for genuine spoken words. Use `NOTES` for your own observations. Notes do not supply spoken measurements or answers. Set the language to `en`, `hi`, `ta`, `ta-en` or `und`. Supply the entire replacement, in time order with no overlaps. A paragraph can optionally have `words`, an array of objects containing `text`, `start_ms` and `end_ms`. Include spaces in the word text so that joining the words reproduces the line. Without this evidence only line-level timing is shown.

Save and apply, then rebuild the private reader. The same request is idempotent. A changed request with a reused ID is refused. Superseded line pointers and reviews cannot move to a replacement transcript. Withdrawing the replacement makes the prior version available again. For collections use the optional `edition` field per entry, one of `original`, `amended` or `manual`. Use `reviews: false` for manual entries.

At most 200 lines, 500 code points per line, 256 changes, 2 MB per entry and 20 MB per history. After a write interruption, a partial file causes refusal. Keep it and inspect a verified backup before recovery. No rollback protection is claimed against alteration of the entire account. See [trust model](decisions/0012-verified-editions.md).

## Save a visual comparison

1. Open the current private reader with `make edition-read` or `make manual-read`. In **Actions**, use **By time**. Check the pictures left to right against the recording. Action numbers are the numbered timeline markers. A note with no verified action clock still supports a replay correction.
2. Run `make edition-observe` or `make manual-observe`. For an existing speech draft, use `.venv/bin/python -m scripts.editions observe --draft small auto`, substituting its exact model and hint.
3. Match the action number and the displayed times. Enter two picture numbers for earlier and focus, optionally a third for later. Enter each visible detail from the printed vocabulary, or `unknown`. To record no suitable comparison, enter `off_camera`, `occluded` or `inconclusive` in place of numbers. The reason stays in the private journal.
4. Rebuild the reader. Select the action or ask “What can I see at action 3?” using the relevant number. A lookup opens the owner's focus only when a detail is established. Use the matching withdrawal command for the latest active edit. Rebuild any previously saved copies separately.

[How references are checked](decisions/0016-owner-views.md) · [Revision and browser contract tests](../evidence/ad54747925327edbc7e3abf387723d101bed0eaf599189c3a9dcbaf7b782d305.txt) · [Disposable recording test](../evidence/a3a1e33bbf4a33d2abdcba06e87cf239126e438ff42331f28079cabfc0ae3c43.txt)

Comparisons use one action's existing time candidates. Alternate image-change views remain for inspection. A visible detail is a contributor judgement. No automatic transition, ingredient identification or readiness is implied. Extended shelves use `private-books-3`. Their printout lists times and revision. JSON uses `transcript-extract-4` with `ownerViews` on the corresponding line. Its owner line number starts at one. The linked action word and transcript array positions start at zero. A reader is a private snapshot, including after changes to the journal.
