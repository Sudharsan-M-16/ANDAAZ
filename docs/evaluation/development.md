# Development checks · Mugu Bondibai

These are development observations from a single licensed excerpt. The
reserved recording is excluded. No general quality or user study claim follows.
The [source review](source-review.md) links to the original and license.

## Frame selection

One isolated Strands agent turn sees an ASR quote and the same three JPEGs for
each prompt revision. Same local Qwen model digest, seed, sampling and output
vocabulary. Preserve abstentions. Check each description against the selected
image and record counts of choices, abstentions, validation failures and model
calls. Inspect whether a frame shows evidence relevant to the narrated state
when a candidate contains visible cues. A still cannot establish actual softness
or doneness. This inspection is AI-assisted, without an independent human labeler.

The initial run (visible-state-v1, artifacts/review/first-alignment.log) chose
six frames and abstained on the mixing step. No schema failures. The selected
images show bubbles, a liquid stream, orange lentils, a white cascade, a spoon
and a container respectively. For boiling and thickening, the choices emphasized
objects over state. Test whether prioritizing visible changes over identifying
ingredients improves those two choices without introducing unsupported details.

The general priority change in visible-state-v2 gave the same decisions as v1
(artifacts/review/second-alignment.log). A third variant makes the comparison
criteria explicit by action, without prescribing a frame. This is prompt
development on the same recording.

Version 3 moved the boiling cue to the bubbling surface. It also labeled an
addition of sugar as liquid and suggested a stream where the still showed a
container. Rejected. See artifacts/review/third-alignment.log. The next variant
avoids naming a substance from the appearance of a stream and removes the
instruction to look for falling material. Retain v1 if this does not help.

Version 4 reported a white stream for several different actions including the
mixing step, and powder on the surface where it is unclear. Rejected. See
artifacts/review/fourth-alignment.log. Retained v1 for the demonstration.
The extra specificity in its alternatives did not justify these errors.
The raw local responses are in data/processed/425d94fa…/answer-*.json.

## Retained result

- [Live process receipt](../../evidence/22363179c6a7ddfe0f6e664c9ad040d774f1ec3ac3994a37a59985eef44ad9cb.txt)
  records model identity, ASR revision, source and derivative hashes, all
  seven calls, six visual choices and one abstention. The model ran serially
  via AWS Strands 1.70.0, Ollama 0.40.23, qwen3-vl:4b-instruct on the local
  RTX 4070. No Bedrock request. [Result JSON](phase1-result.json) includes the
  candidate timestamps and hashes, utterances and attribution.
- [Candidate-order check](../../evidence/76bf3583a2c39eb07ec095b19fbe6226f74aab14d2b2a46217052f6118f855a0.txt)
  holds the narration and model fixed and reverses the three image inputs.
  The water-pouring selection moved from C to A, both referring to 30.750 s.
  This is evidence of image-sensitive selection for this example only.
- [Cached processing](../../evidence/22312cde83093e5936dbf42651b49a3697291dfff2947e2d33e2ec4c07ce3eeb.txt)
  logged zero vision calls. [Offline replay](../../evidence/687cf24599bd5a5b74733725f98b7567b436fea56f58e9885168adeb864581dc.txt)
  reproduced the same result hash. A separate rebuild with the raw recording
  and no completed media cache matched all 25 files byte for byte on this
  machine (local artifacts/review/clean-replay.log).
- Whisper spelled the title differently than the creator's title card.
  The ASR remains unedited. The dish heading uses the title card. The
  boiling and thickening stills identify the pot contents and spoon,
  respectively. Check the clip and use the narrator's cues for texture.
  No amounts were taken from on-screen ingredient cards. No acceptance
  benchmark, generalization estimate or family provenance is claimed.
