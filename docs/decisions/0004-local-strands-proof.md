# ADR 0004 · Local Strands execution as a release requirement

18 December 2026. [Winter Hacks](https://www.wemakedevs.org/aws/winter)
includes Strands Agents among the AWS open-source tools that may run locally.
This is the sole AWS component in ANDAAZ. The qualifying execution is the
multimodal turn inside each alignment. No account or cloud provider is used.
See [AWS community SDK documentation](https://strandsagents.com/docs/user-guide/sdk/model-providers/ollama/).

ANDAAZ supplies a quoted ASR utterance and three labelled JPEG blocks. A fresh
Strands Agent owns each turn, supplies its system prompt, dispatches the blocks
through its OllamaModel adapter, consumes the stream, enforces turn and output
limits and returns the stop reason, usage and response. Its tools are empty.
Ollama runs Qwen3-VL locally. ANDAAZ checks the closed decision vocabulary
and resolves a letter to a source time or abstains. The text-only comparison
uses an isolated agent, another output schema and zero images.

The pinned development result and raw run receipt bind all seven original calls
to input hashes. The new [probe schema](../../schemas/strands-proof.schema.json)
extends the evidence with two explicit uncached calls for the same cue.
It retains timestamps, individual input hashes, token counts, measured SDK
times and only strictly parsed responses. The second call reverses the images.
Agreement is reported as observed, never required as evidence of accuracy.
The SDK trace records how a decision was made. A static viewer only replays it.

Before any held-out transcription we added a general English action rule
and blocked conditional and instruction-like measure extraction. This preserves
the development archive. The nine-cue bound, original visual vocabulary and
three-picture sampler stay fixed. An evaluation-only catalog path keeps the
second recording separate. Its surfaced reference times use the excerpt clock.
Neither a hash chain nor local logs attest against a complete malicious rewrite.
