# Where AWS runs in ANDAAZ

The [Winter Hacks brief](https://www.wemakedevs.org/aws/winter) lists
**Strands Agents** under local AWS open source. ANDAAZ runs the Python SDK
1.70.0 on the owner's machine. No AWS account, cloud runtime, paid endpoint
or cloud credits are required. Event eligibility also depends on the entrant
and the submission. This technical check cannot decide either.

## Inspect the path

1. Local FFmpeg and faster-whisper produce the timed evidence. Python chooses
   three candidate photographs. No model may invent a time or supply a measure
   through the visual channel.
2. [StrandsLocal](../../src/andaaz/strands_local.py) constructs a tool-free
   `strands.Agent` with the [SDK's OllamaModel](https://strandsagents.com/docs/user-guide/sdk/model-providers/ollama/).
   It invokes the agent with the quote and three labelled JPEGs. The SDK runs
   one turn, formats the multimodal request, streams the response, applies
   limits and reports usage. Ollama serves `qwen3-vl:4b-instruct` on loopback.
3. [ANDAAZ validation](../../src/andaaz/alignment.py) checks a unique,
   size-bounded JSON object against the closed model contract and the supplied
   letters. Invalid answers get at most one further attempt. Timeout and
   transport failures stop. The application resolves the time from its
   verified evidence, then the viewer can play the recording.
4. The [original receipt](../../evidence/22363179c6a7ddfe0f6e664c9ad040d774f1ec3ac3994a37a59985eef44ad9cb.txt)
   has seven live calls and six selections. The model abstained on mixing.
   [Offline replay](development.md) verifies recorded choices, then regenerates
   assets without executing any agent. A cache hit in a processing run also
   uses zero new calls.

## One cue under a controlled change

[Raw live receipt](../../evidence/5425ce2ef0f4f27f4e4870da73d94ba1d03d1994a7955a8940696393dd55f0a4.txt)
and [structured trace](strands-proof.json) captured at `8d1732d` on
18 December 2026. The two runs reuse one unchanged Mugu Bondibai utterance.

| Input order in source ms | SDK cycles | Tokens in / out | Agent wall time | Output | Source time |
| --- | ---: | ---: | ---: | --- | ---: |
| 26625, 29375, 30750 | 1 | 3439 / 38 | 9761 ms | C | 30.750 s |
| 30750, 29375, 26625 | 1 | 3439 / 38 | 2369 ms | A | 30.750 s |

The letter changed when the images changed position. The chosen image shows
a stream entering the pot. Two permutations of a single development cue do
not measure overall accuracy or prove causality. These times cover
`Agent.invoke_async` only. There is no metered service charge for these
local calls. Power and hardware are outside this comparison.

## Recheck

- Run `make setup && make aws-check` offline after dependency installation.
  The [checker](../../src/andaaz/proof.py) verifies both receipt hashes,
  the SDK version, prompt configuration, all seven original request keys,
  the two fresh turn records, input and response hashes, token counts, ordering,
  decisions and timestamps. This mandatory step also runs in `make verify`
  and before release. It fails if the proof is missing or reported as cached.
  The checks detect drift, with no independent remote attestation.
- For a new live challenge use `make source && make replay`, start the
  **local** Ollama model with the recorded digest, then run `make vision-check`.
  The command makes exactly two new local turns on success. It will refuse
  another digest, provider or changed JPEG. Each attempt has a unique local
  directory under `artifacts/probes`. Inspect the raw decisions and timing,
  which can vary. Do not replace the retained trace. No cloud fallback exists.
