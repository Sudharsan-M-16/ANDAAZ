# 0017 · Keep sound searches private

[None of the automatic rules qualified](../evaluation/product/sound-linear.md). An owner can still listen to the strongest window for each search. The same window may win more than once, even on a clip with none of these sounds. Always display the number of distinct windows, scores and uncertainty. No acoustic label or owner note enters the learner archive, transcript, answers, recipe facts or public release.

## Use

1. Use an authorized private intake and finish `make local-process` or prepare normalized media under the manual workflow. The WAV must be audible and continuous. Keep separate approval for any publication.
2. With the [pinned YAMNet file](../evaluation/product/acoustic-results.md) present, run `make listen`. The optional `make acoustic-assets` obtains the reviewed files from public sources and requires network access. The analysis itself runs offline. For a manually normalized job, append `-manual` to every listening command.
3. Open the printed HTML file locally. It includes the **full normalized audio**. Play a short excerpt, or press **Find in recording** to pause at its start. The first matching sample is included, the end is excluded. Scores below 0.50 are weak. Higher scores still need a listener.
4. Use `make listen-note` to record heard, not heard, uncertain or withdrawn for a numbered search. Use `make listen-status` to see current choices. Revisions are append-only and bound to the same audio and model response. Withdrawal supersedes the earlier choice. The owner journal is local and separate from a playback backup.
5. `make listen-replay` verifies the source again and uses only the saved profile. An interrupted attempt with a valid reservation and no response needs explicit `make listen-retry`. An inconsistent or incomplete response is refused. There are two slots and no retry after success.
6. Use the existing retirement preview for removal. It accounts for audio pages, reservations, private notes and scores. Outside copies remain the owner’s responsibility. Protect the workspace from other writers. Checksums guard against mistakes and corruption, not a local attacker who replaces both files and checksums.

## Evidence

[Policy](../evaluation/product/listen-protocol.md) · [Boundary tests](../../evidence/20e26fff7e54a899ab3a85c7da0d80b39775f29328a758c75ce6aa7262f856af.txt) · [Real CPU trial](../../evidence/ddf496b2d950cb3434a0374e5dcf6be3d71fc701134f05d6611687335e3ba51c.txt) · [Offline playback and CLI replay](../../evidence/b8f6e6176ad945febda7f7017f30b2908558c3d385c9de0a0dd2cab7488d502a.txt)

One licensed 59.125 s pasta development excerpt, 945,984 PCM samples at 16 kHz. One ONNX Runtime CPU call took 136,335 µs for 123 windows. End-to-end verification, model load, call and first export took 492,283 µs with peak process RSS 282,760 KiB. Chopping (0.000068), frying (0.001334) and boiling (0.005098) all point to **one weak interval** at samples [453120, 468720), or 28.320–29.295 s. No event or accuracy claim follows. No human notes were saved on the development source.

`make listen-trial` uses only the authorized local pasta copy. `make listen-check` uses only its saved response. The second player revision clarifies coincident windows. Both widths replayed all exact samples and accepted all three keyboard jumps. In a disposable workspace, command-line notes and withdrawal left the chapter unchanged, and retirement removed both page revisions and all five other managed listening files. A new installation creates only the current page. The test measures workflow integrity, not usefulness to a real user.
