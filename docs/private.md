# Process a new recording on the owner machine

This is an additional English-only workflow for a trusted local operator.
It never adds the recording to the cookbook, the evaluation or a release.
The output HTML contains the recording, voice, captions, credit and stills.
Keep the entire job and every copy of that HTML private. No login or
encryption protects a copy that someone else can read.

## Intake

Use Linux or WSL. Set up the [pinned models and dependencies](../README.md)
first. Choose a self-contained WebM, MP4, MOV or Ogg recording with one
video track and one audio track, 30–180 seconds and at most 100,000,000
bytes. The local owner must have authority for processing, including any
visible people or voices. Check any license and restrictions yourself.
Avoid filming bystanders, children, identifying details and unrelated audio.
The operator attests to permission. The program cannot determine ownership.

1. Create a fresh directory with `mkdir -m 700 -p data/jobs/intake`.
   If a previous intake exists, keep it intact and move it aside privately.
   Copy the original to `data/jobs/intake/recording` with no extension.
   Use a real file. Symlinks and arbitrary URLs are rejected.
2. Run `sha256sum data/jobs/intake/recording`. Write the following fields to
   `data/jobs/intake/permission.json` using the [permission contract](../schemas/permission.schema.json).
   Substitute actual values. The table itself grants no permission.

| Field | Value |
| --- | --- |
| authority | String `owner` for your work or `licensed` for other authorized material |
| local_processing | Boolean `true` only with actual permission |
| public_use | Boolean `false` |
| permission_ref | A private reference to your permission record or license review |
| sha256 | Exact lowercase digest of the original |
| dish | Short title |
| credit | Creator and source, license, URL and changes where applicable. This text appears in the private file. |

3. Run `make local-check`. It verifies permissions, file identity, duration,
   streams and dimensions without invoking a model. It refuses the frozen
   Jollof file. Do not re-encode any held-out material to bypass that rule.
4. With local Ollama available, run `make local-process`. The process has a
   30-minute outer deadline and no cloud adapter. It uses a single local job
   lock. A successful repeat verifies the saved result without new calls.
5. Run `make local-viewer` and open the printed HTML file directly in a
   modern browser. It works offline. `make local-smoke` exercises this private
   file with Chromium, checks for network traffic and rejects a damaged
   copy in memory. Use `make review-private` and `make review-edit-private`
   for [separate corrections](decisions/0005-owner-review.md). A revision
   never rewrites the recording, HTML or original result.

## What gets preserved

The original remains unchanged. FFmpeg fits the image inside 960 × 540
and pads it. A partial frame at the end is excluded. The 24 fps WebM
proxy is checked at every decoded timestamp. Mono audio from this proxy
goes to local faster-whisper small.en. This workflow preserves the raw
segment boundaries. The evaluated catalog has a separate, frozen
fragment joining step. Neither workflow translates. Missing visual
cues can leave a transcript-only view. No audible signal or usable speech
means no lesson.

The same detector, three time candidates, validation vocabulary, bounded
Strands calls and player apply. Each match references the private recording
and segment. See the [private contract](../schemas/private-lesson.schema.json).
The CLI checks the saved turn, original quote and image hashes, decision,
prompt configuration and content before rebuilding. Every frame and the
media are checked again by the browser. The HTML embeds the data as base64
outside the executable script. Its content policy denies network requests.
Only open files generated on your own trusted machine.

Private state stays under ignored `data/jobs/` with owner-only access.
A failed job leaves a `private/work-*` checkpoint. If transcription already
finished, a second process for the same file refuses to start. Investigate
the failure before explicitly moving the old work directory out of the way.
The same principle applies to changed permissions or damaged caches. The
owner controls retention. On withdrawal, stop processing and remove all
copies, including exported HTML and backups, under the owner's direction.
Nothing revokes a previously copied file automatically.
