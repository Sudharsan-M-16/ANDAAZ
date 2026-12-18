# ADR 0003 · A local evidence bundle for a teaching excerpt

A version-controlled source manifest records independently reviewed rights
and expected bytes. Accept only the catalog development input. Compute time
in absolute source milliseconds with half-open intervals. Generate a
constant-rate VP9/Opus clip, mono PCM, a timed ASR transcript and a bounded
set of stills. A normalized frame is sampled on the 24 fps grid. The original
track can be up to a frame away after frame-rate conversion.

Keep immutable evidence types in contracts.py and cross-record checks in
evidence.py. Only verbatim measures recognized in the linked utterance or a
separately supplied human register can populate amounts. No human changes
were applied to this lesson. Pictures do not supply measures. The initial
English rule set deliberately misses unfamiliar wording.

Use a tool-free AWS Strands Agent with its OllamaModel, an explicit loopback
host and native Ollama JSON schema via additional_args. Strands formats and
streams the image and text blocks and enforces a single agent turn. Parse
the resulting text independently with strict Pydantic. This avoids tool calls
for structured output. The provider returns a local candidate letter plus a
closed observation or abstains. Only application code resolves the letter
to an image and time. Each cue has a fresh agent. No memory or external
tools. A future authorized Bedrock adapter can implement VisionProvider
without changing the evidence model.

These constraints validate references, limit claims and prevent model text
from becoming executable instructions. They cannot guarantee the accuracy of
speech recognition or scene interpretation. Keep both attributed and
inspectable. A damaged local cache fails validation. Hashes detect changes,
with no protection against a malicious rewrite of both evidence and hashes.

The frontend consumes a local static lesson, so no API server, cloud
deployment, or media in Git is necessary. Offline replay uses the actual
recorded decisions and requires matching source, media, and candidate bytes.
UI assets and model files remain ignored. Ordinary checks run no inference.

In the viewer, check the exported source and frame references before
resolving any URLs. Keep English measure patterns and the visual vocabulary
in data/ synchronized with the Python domain through parity tests. Use
Fetch integrity for the clip and selected stills, then play those verified
bytes via local object URLs. This loads the whole short clip before playback,
which is appropriate for this 14 MB local lesson. Captions are compared with
the utterances in browser tests. No signing or remote streaming is assumed.
