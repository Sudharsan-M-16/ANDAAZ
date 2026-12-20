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
   streams and dimensions without invoking a model. It blocks the original
   Jollof and pumpkin files and both reserved proxies by hash. Do not
   re-encode held-out material to bypass that rule.
4. With local Ollama available, run `make local-process`. The process has a
   30-minute outer deadline and no cloud adapter. It uses a single local job
   lock. A successful repeat verifies the saved result without new calls.
   Use `make local-budget` to see the local allowance before starting.
5. Run `make local-viewer` and open the printed HTML file directly in a
   modern browser. It works offline. `make local-smoke` exercises this private
   file with Chromium, checks for network traffic and rejects a damaged
   copy in memory. Use `make review-private` and `make review-edit-private`
   for [separate corrections](decisions/0005-owner-review.md). A revision
   never rewrites the recording, HTML or original result.

### Local processing allowance and interruptions

New processing jobs have [one shared local allowance](decisions/0022-local-allowance.md).
One job can execute at a time. Up to five new jobs may start each day in
India, with 25 in total. A failed start still counts. Each visual cue has
at most two attempts, including any repair. A normal pause and resume use
the same allowance. An exhausted or unavailable allowance can stop a command
with exit code 4. Check `make local-budget` for the counts and any unresolved
work. Preserve the private allowance directory with the workspace.

If a crash or timeout left an unresolved run, first confirm that both the
local command and the model worker have stopped. Only then use
`make local-reconcile` and enter the displayed phrase to mark the run
cancelled. Press Enter to leave it untouched. Cancellation is final, retains
the counters and leaves the files in place. An interrupted lesson still needs
inspection. Never remove a pending marker or edit the ledger to retry.

### Inspect visual candidates with a local model

Use `make inspect-manual` for an existing timed transcript, `make inspect-edition` for an edition or `make inspect-small-auto` for a saved draft. The other draft variants follow the same suffixes as `frames-*`. The command prepares or verifies the private candidate ZIP. It reports eligible cues or reopens the latest matching run without calling the model. Use the same `EXTEND=1` option throughout if starting with extended windows.

The report shows the original run times in milliseconds. New runs cover source loading, frame collection, preparation, selection and assembly. Older reports show selection time alone. The attempt total sits inside selection time. Missing token counts appear as unknown. [Timing boundaries and verification](evaluation/product/selection.md#original-timing-on-reopen).

For an authorized local experiment only, add `START=1` and type `START` at the terminal. Check that the local Ollama service has request logging off and the reviewed Qwen3-VL 4B model installed. Eligible quotes and up to six JPEGs per cue go to that local process. A start consumes one local run even if no image is eligible. The command never downloads a model. A duplicate start reads the existing status. To replace the current revision with a separate run after settlement, use `RERUN=1` and type the displayed revision challenge. Old files remain private.

The newest matching `*.documents.json` in the source directory under `data/jobs/selections/` contains the private job, manifest, trace and cards. Trust a result only after the matching command reports successful verification. Do not share these files. A selected frame is an experimental suggestion. A declined view, an invalid reply, an unclear transcript and a provider failure have distinct records. A timeout requires the local reconciliation procedure above. The default reader, released media and existing lessons stay unchanged. [Selection checks and limitations](evaluation/product/selection.md).

### Include a decision in an offline private copy

After an authorized edit run `make local-reviewed-viewer`. Open the new
file it prints. The ordinary `make local-viewer` always omits decisions.
The reviewed copy retains the latest decision for each edited cue at
export time. It shows “User-confirmed” separately from a missing spoken
amount. The unknown filter still describes what the recording establishes.
Compare the record prefix and revision with `make review-private`.
An owner can leave the amount unknown again. Rebuild a reviewed copy
to see that withdrawal. Prior copies retain the earlier value.

The file includes the private amount if confirmed. Reviewer names,
reasons, request IDs, timestamps and prior decisions stay in the journal.
Keep the file private. No decision can be exported this way for either
public lesson. An empty journal refuses a reviewed copy. A failed check
requires review on the original machine. See the
[storage limits](decisions/0008-owner-boundary.md) and
[private snapshot contract](evaluation/product/owner-view.schema.json).

## What gets preserved

The original remains unchanged. FFmpeg fits the image inside 960 × 540
and pads it. The shorter declared stream limits the usable portion. For WebM
inputs without track lengths the app also checks each track’s last packet
end. A missing packet clock or more than 50,000 packets in this scan stops
the job. A
partial frame at the end is excluded. The 24 fps WebM
proxy is checked at every decoded timestamp. Mono audio from this proxy
goes to local faster-whisper small.en. This workflow preserves the raw
segment boundaries. The evaluated catalog has a separate, frozen
fragment joining step. Neither workflow translates. Missing visual
cues can leave a transcript-only view. No audible signal or usable speech
means no lesson. A [local voice check](evaluation/product/quiet.md) stops
new jobs before transcription when no speech interval passes the detector.
It preserves the full audio on acceptance and leaves prior jobs untouched.
Clear speech can be missed. Background voices and music can still confuse
recognition. If rejected, listen to the original and choose an authorized
recording with clearer spoken instructions. The unfinished proxy stays private.
Listen through the clip first. A voice can be a conversation or off-mic
background sound. Confirm English cooking instructions yourself. The
[language experiment](evaluation/product/speech-screen.md) missed distant
voices. Automatic language checks are research only.

The same detector, three time candidates, validation vocabulary, bounded
Strands calls and player apply. Each match references the private recording
and segment. See the [private contract](../schemas/private-lesson.schema.json).
The CLI checks the saved turn, original quote and image hashes, decision,
prompt configuration and content before rebuilding. Every frame and the
media are checked again by the browser. The HTML embeds the data as base64
outside the executable script. Its content policy denies network requests.
Only open files generated on your own trusted machine.

## Pause and recovery on the product branch

Private state stays under ignored `data/jobs/` with owner-only access.
Use `make local-prepare` to stop after transcription and word indexing.
Use `make local-step` to finish one additional cue or `make local-resume`
to finish the remaining cues. The latter requires an existing checkpoint.
`make local-status` verifies saved progress for the current authorized source
without ASR or vision. The active worker holds an exclusive lock, so follow
its console while it is running. Ctrl+C or a termination signal requests
a pause after media preparation, speech indexing, frame extraction or
the current cue. Finishing an active call can take time. The 30-minute
deadline allows 30 seconds for shutdown inside that limit.

For new jobs, [the speech screen](evaluation/product/audibility.md) stops automatic transcription when at least 90% of the audio is at or below −50 dBFS. A `NO_SPEECH` stop can also mean no audio track, no detected voice, no recognized words or all lines inside digital silence. Use `make manual-status` for [human entry](editions.md). Only notes are available for an absent or inaudible track. Review the audio yourself before supplying a transcript. `INPUT_SIZE` or `INPUT_INVALID` means to check the source file first.

The private `speech-screen.json` retains the original recognized segments and interval decisions. A digitally silent line also needs a silent 120 ms guard on either side to be withheld. A quiet or boundary line stays in the transcript. Keep the report private. A stopped checkpoint cannot restart inference. `make local-status` verifies a saved stop and returns code 2. Previous deliveries and timings stay unchanged.

After an interruption use `make local-status`. If only media is ready,
`make local-resume` continues with speech recognition. If finalization
was interrupted it rechecks the exact lesson bytes, every SDK turn,
permission, source and any existing integrity record before finishing.
It can finish a verified lesson without replaying the models. A partial
output, an interrupted decoder or an unaccounted speech or vision attempt
requires local review. Status never repairs a file.

A new `local-process` refuses to silently resume a paused job. The state
records the permission, source, model, output hashes and completed cues.
After a crash during a call the pending flag prevents automatic replay.
If the job needs review, preserve the work directory, check any unfinished
turns and source authority, and resolve the cause before a deliberate fresh
run. Never clear the flag or edit stored measurements. These checks detect
accidental corruption. Someone with write access can replace the entire
local job including checksums. The owner controls retention. On withdrawal,
stop processing and remove all
copies, including exported HTML and backups, under the owner's direction.
Nothing revokes a previously copied file automatically.

The local viewer supports literal transcript search and optional pause after
an individual line. New jobs may include timed word shortcuts in the
Transcript panel. Choose a word to hear it in its original line. Missing
word timing never removes a line. When available, check **Lines with amounts
or times** to locate mentions, then play a line for the full context.
These search matches can include conditions and alternatives. A match
does not confirm a value. Clear the search and uncheck the filter to
restore every line. See the [development checks](evaluation/product/measures.md).
A visual description is an unverified
interpretation. Open Compare frames to inspect the original candidates.
No original clock list, permission, model response or review log is in
the viewer. A previous job without word times still opens.

If the local processor reports gaps in the audio, check the original
around those times. The [speech clock](decisions/0010-audio-clock.md)
keeps silence across observed gaps so later cues remain aligned.
The private job records these intervals in `audio-gaps.json`.
Missing speech cannot be recovered. Substantial discontinuities stop the job.

## Withdraw managed derivatives

Keep access to private recordings limited to their authorized owners. Close other local processes. Select a single source with the same intake recording and permission used to process it. Run `make retirement-preview` privately. Check the full digest, all listed paths and the number of recordings in each file. The preview makes no removal. Do not record its output in a public log.

Only the owner with authority to remove every listed file should run `make retirement-apply`. This action is irreversible. Enter the entire confirmation from the reviewed preview. A shared reader or backup includes other chapters. Its confirmation begins with `REMOVE SHARED` and removes the whole playback file. Preserve needed material by rebuilding the authorized remaining collection first, then review a new preview. The tool leaves the original, intake, collection instructions and unrelated working recordings in place.

A mismatch, busy workspace, unsupported file, changed authority or link stops the operation. Once confirmed, a marker under `data/jobs/withdrawn` blocks future processing and backup restoration for this source identity in this workspace. Keep the marker. Exit 3 keeps the local withdrawal contract. `DELETE_PARTIAL` reports counts of confirmed targets still present and targets whose status could not be checked. Even with both counts at zero, a failed sync or marker check still needs attention. On interruption or partial failure stop processing, check the marker and inspect outstanding items from the original preview locally. No automatic retry. Keep owner inputs and any independent copies under the agreed retention and withdrawal policy.

The checks cover recognized current job, manual, draft, correction, lesson, library and snapshot formats in this workspace. Review old versions, abandoned temporary directories, alternate encodings, manually moved copies, exports, synchronized or remote copies and other devices separately. File removal does not imply overwritten storage. See [design and trust boundary](decisions/0014-withdrawal.md). `make retirement-test retirement-check` uses disposable test directories only. The second target requires the licensed development cache.


## Licensed lesson only

[Review and withdraw a separate offline lesson](evaluation/product/demo-scope.md) describes the opt-in ZIP for the pinned development excerpt. A private job, a correction or a local-use permit cannot authorize this route. Keep review documents and receipts outside the repository.

### Reading the processing times

Use `make local-status` for a paused English recording. Reopening a finished job verifies the saved work and shows media preparation, speech, detection, frame extraction, alignment, validation and assembly in milliseconds. These measure active intervals. Time spent waiting for you, a later reader build and SDK time already inside alignment should stay separate. Usage is unknown if any call lacks a token count. A zero cloud cost covers cloud requests only.

In the frame inspector, look for the original media time and the speech source, then the time to check or generate frames in this session. A human transcript has no ASR time. An earlier recording can legitimately lack stage measurements. Reopening it does not run a model to fill in missing times.
